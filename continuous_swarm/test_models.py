"""The three-model comparison: right model, right limits, and otherwise identical arms. No network."""
from dataclasses import asdict
import json
import sqlite3
import threading
from types import SimpleNamespace

import pytest

from continuous_swarm import __main__ as cli, compare, flow, install_grant, live as cs, models, prompts, store as org
from continuous_swarm.config import Config, version
from continuous_swarm.test_engine import DESIGN, play
from continuous_swarm.test_live import FLAGS, SECRETS, Provider, chat, env, rows  # noqa: F401
from research_swarm import live, store

ALLOWED = "--large-group-allowance-verified"


class Reported(Provider):
    """Answers as ``model`` and reports usage by model."""
    elsewhere = 0                   # tokens used today by another model in the smaller allowance

    def __init__(self, *a, model=models.LARGE, answers=None, **k):
        super().__init__(*a, **k)
        self.model, self.answers = model, answers or model

    def __call__(self, path, *a, **k):
        r = super().__call__(path, *a, **k)
        if "group_by=model" in path:
            n = int(self.used * self.lag)
            r["data"][0]["results"] = [dict(model=self.model, input_tokens=n, output_tokens=0), dict(model="gpt-4.1-2025-04-14", input_tokens=self.elsewhere, output_tokens=0)]
        elif path == "chat/completions":
            r["model"] = self.answers
        return r


def go(env, p, stage="diag-c", grant=True, model=None, **changes):
    waits = []

    def slow(path, key, org_id, project=None, body=None, timeout=30):
        waits.append(timeout)
        return p(path, key, org_id, project, body)
    env.monkeypatch.setattr(live, "request", p)
    env.monkeypatch.setattr(models, "request", slow)
    for k, v in changes.items():
        env.monkeypatch.setitem(cli.STUDIES, stage, cli.replace(cli.STUDIES[stage], **{k: v}))
    cfg = cli.STUDIES[stage]
    import time
    if grant:
        env.clock[0] += 1
        install_grant.main([stage, "--approved-version", version(), "--approved-config", cfg.digest(), *FLAGS,
                            *([ALLOWED] if models.large(cfg.model) else [])], home=env.home, now=time.time())
        if model:
            path = cs.grant_path(env.home, cfg)
            path.write_text(json.dumps(dict(json.loads(path.read_text()), model=model)))
    p.waits = waits
    return cs.run(cfg, env.home, env.out, clock=time.time)


def test_the_arms_differ_only_in_model_and_effort():
    a, b, c = (cli.STUDIES[k] for k in ("diag-a", "diag-b", "diag-c"))
    assert [(x.model, x.effort) for x in (a, b, c)] == [(live.MODEL, "low"), (live.MODEL, "high"), ("gpt-5.4-2026-03-05", "high")]
    same = lambda x: {k: v for k, v in asdict(x).items() if k not in ("study", "model", "effort")}
    assert same(a) == same(b) == same(c)
    assert len({tuple(prompts.system(x, n) for n in x.names()) for x in (a, b, c, cli.STUDIES["explore"])}) == 1
    assert len({x.digest() for x in (a, b, c)}) == 3


@pytest.mark.parametrize("stage", ["diag-a", "diag-b", "diag-c"])
def test_each_arm_sends_its_own_model_effort_and_patience(env, stage):
    cfg = cli.STUDIES[stage]
    p = Reported(chat, model=cfg.model)
    r = go(env, p, stage, max_steps=6)
    assert r["reason"] == "step limit reached" and len(p.bodies) == 6 and set(p.waits) == {300}
    assert {(b["model"], b["reasoning_effort"], b["max_completion_tokens"], b["store"]) for b in p.bodies} == {(cfg.model, cfg.effort, 8000, False)}
    assert rows(env, "SELECT DISTINCT arm FROM calls") == [(models.key(cfg),)] and r["tokens"] == p.used
    assert models.key(cfg).startswith("continuous-large/") == (stage == "diag-c")


def test_another_model_in_the_reply_or_the_grant_stops_the_run(env):
    # With several calls in flight, either the first error or the check that refuses the next call may end the run.
    with pytest.raises((ValueError, RuntimeError), match="unexpected model|halted after a failed call: ValueError"):
        go(env, Reported(chat, answers=live.MODEL))
    db = sqlite3.connect(env.out / "receipts.sqlite")
    assert [r for r in db.execute("SELECT body FROM receipts WHERE stage='failed'") if "unexpected model" in r[0]] and not db.execute(
        "SELECT 1 FROM receipts WHERE stage='returned'").fetchone()
    db.close()
    assert rows(env, "SELECT status FROM calls WHERE status<>'done'")       # its reservation is kept


def test_the_grant_must_name_the_model(env):
    p = Reported(chat)
    with pytest.raises(Exception):
        go(env, p, model=live.MODEL)
    assert not p.bodies


def test_the_smaller_allowance_needs_its_own_confirmation(env):
    cfg = cli.STUDIES["diag-c"]
    with pytest.raises(SystemExit, match="1,000,000"):
        install_grant.main(["diag-c", "--approved-version", version(), "--approved-config", cfg.digest(), *FLAGS], home=env.home, now=1798632000.)
    assert not cs.grant_path(env.home, cfg).exists()


def test_other_use_of_the_smaller_allowance_stops_before_any_call(env):
    p = Reported(chat)
    p.elsewhere = 1
    with pytest.raises(RuntimeError, match="smaller allowance"):
        go(env, p)
    assert not p.bodies


@pytest.mark.parametrize("lag", [0., 1.])
def test_the_smaller_allowance_is_never_exceeded_whatever_monitoring_shows(env, lag):
    env.monkeypatch.setattr(models, "LARGE_CAP", 60_000)
    p = Reported(chat, lag=lag)
    env.monkeypatch.setattr(cs, "REFRESH", 0)
    r = go(env, p, max_steps=None)
    held = rows(env, "SELECT sum(charged) FROM calls")[0][0]
    assert r["reason"] == "daily budget reached" and p.bodies and p.used == held <= 60_000 and (lag == 0. or 2 * held <= 60_000)


def test_the_smaller_limit_leaves_mini_alone_but_counts_every_large_study(env):
    db = store.connect(env.home / "live.sqlite")
    now, day = 1798632000., store.utc_day(1798632000.)
    a, c = cli.STUDIES["diag-a"], cli.STUDIES["diag-c"]
    for arm, n in (("continuous/cswarm-x/swarm", 500_000), ("continuous-large/cswarm-y/swarm", 100_000)):
        db.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status) VALUES(?,0,?,?,?,'done')", (arm, day, n, n))
    assert (cs.today(db, now), cs.today(db, now, cs.LARGE)) == (600_000, 100_000)
    assert "large_group" not in cs.room(db, a, now) and cs.room(db, a, now)["whole_budget_fits_today"]
    r = cs.room(db, c, now)
    assert r["large_group"]["ledger_today"] == 100_000 and not r["whole_budget_fits_today"]
    db.close()


def test_a_full_run_of_the_large_arm_fits_an_unused_day(env):
    db = store.connect(env.home / "live.sqlite")
    r = cs.room(db, cli.STUDIES["diag-c"], 1798632000.)
    assert r["whole_budget_fits_today"] and r["large_group"]["worst_case"] <= models.LARGE_CAP < models.LARGE_ALLOWANCE
    db.close()


def test_usage_of_unknown_models_counts_against_the_smaller_allowance(env):
    page = [dict(model=m, input_tokens=1, output_tokens=1) for m in (None, "gpt-new", models.LARGE, live.MODEL)]
    seen = []

    def reply(path, *a):
        seen.append(path)
        return dict(has_more=False, data=[dict(start_time=1798588800, results=page)])
    env.monkeypatch.setattr(live, "request", reply)
    assert models.large_usage("org", 1798632000.) == 6 and "group_by=model" in seen[0]


def test_preflight_reads_the_smaller_allowance(env):
    import time
    p, said = Reported(), []
    env.monkeypatch.setattr(live, "request", p)
    assert cs.preflight(cli.STUDIES["diag-c"], env.home, time.time, said.append) and not p.bodies
    p.elsewhere = 5
    assert not cs.preflight(cli.STUDIES["diag-c"], env.home, time.time, said.append)


def test_the_longer_wait_is_one_attempt_to_the_same_host(monkeypatch):
    made = []

    class Conn:
        def __init__(self, host, timeout):
            made.append((host, timeout))

        def request(self, method, path, body, headers):
            made.append((method, path, sorted(headers)))

        def getresponse(self):
            return SimpleNamespace(status=503, read=lambda n: b"secret provider text")

        def close(self):
            made.append("closed")
    monkeypatch.setattr(models.http.client, "HTTPSConnection", Conn)
    with pytest.raises(RuntimeError, match="^provider HTTP 503$"):
        models.request("chat/completions", "k", "o", "p", dict(a=1), timeout=300)
    assert made == [("api.openai.com", 300), ("POST", "/v1/chat/completions", ["Authorization", "Content-Type", "OpenAI-Organization", "OpenAI-Project"]), "closed"]


@pytest.mark.parametrize("bad", [dict(model="gpt-5.4"), dict(timeout=29), dict(timeout=601), dict(max_steps=0), dict(max_steps=True)])
def test_unapproved_models_and_limits_are_refused(bad):
    with pytest.raises(ValueError):
        Config(**bad)


def test_the_step_limit_counts_calls_in_flight(tmp_path):
    r, db, b = play(tmp_path, dict.fromkeys(("A1", "A2", "A3"), lambda k, v: [dict(tool="note", args=dict(section="agenda", text=str(k)))]), max_steps=7)
    assert r["reason"] == "step limit reached" and len(b.seen) == 7 == len(list(org.events(db, "response")))


# ---------- reading a run back ----------
def act(tool, **args):
    return dict(tool=tool, args=args)


def test_flow_keeps_listing_reading_citing_and_adopting_apart(tmp_path):
    lab = lambda spec: dict(spec=spec, results=[dict(design=d, mean=dict(delivery_per_offer=.8137), per_seed=[dict(delivery_per_offer=.8137)]) for d in spec["designs"]])
    long = "Delivery holds at a level that I describe at length so the listing is shortened before the number that matters appears " * 2 + "0.7291"

    def a1(k, v):
        return {1: [act("run_experiment", designs=DESIGN, seeds=[1]), act("wait_for", ids=["X1"])],
                2: [act("publish_finding", scope="tested settings", claim=long, refs=["X1"], confidence="high"), act("message", to="A2", text="secret 0.6413")]}.get(k, [act("finish")])

    def a2(k, v):
        text = json.dumps(v)
        if "F1" in text and k < 20:
            a2.at = getattr(a2, "at", 0) + 1
            return {1: [act("read", ids=["X1"])], 2: [act("publish_finding", scope="tested settings", claim="Delivery was 0.8137, as reported.", refs=["X1", "F1"], confidence="high")]}.get(a2.at, [act("finish")])
        return [act("note", section="agenda", text=f"waiting {k}")] if k < 20 else [act("finish")]
    r, db, _ = play(tmp_path, dict(A1=a1, A2=a2), runner=lab, stall=50)
    f = flow.analyze(db)
    assert f["objects"]["F1"]["exposure"]["A2"] == "listed" and f["objects"]["X1"]["exposure"]["A2"] == "full"
    assert {(c["object"], c["exposure"]) for c in f["citations"]} == {("X1", "full"), ("F1", "listed")}
    assert [(a["value"], a["sources"]) for a in f["adoptions"] if a["evidence"] == "value"] == [("0.8137", ["X1"])]
    assert f["channels"]["direct message"]["objects"] == 1 and f["objects"]["M1"]["exposure"]["A3"] == "none"
    assert f["channels"]["finding"]["full"] == 0 and "0.7291" not in " ".join(e["wording"] or "" for e in f["exposures"])


def test_a_guessed_id_is_not_a_transfer(tmp_path):
    """A1 cites F1 in the reply that it thinks creates F1, but A2 took that number first. It happened in the smoke run."""
    barrier = threading.Barrier(2)

    def a1(k, v):
        if k == 1:
            barrier.wait(5)
            __import__("time").sleep(.3)
            return [act("publish_finding", scope="tested settings", claim="mine", conjecture=True, refs=[], confidence="low"), act("edit_report", section="s", text="see F1", refs=["F1"], version=0)]
        return [act("finish")]

    def a2(k, v):
        if k == 1:
            barrier.wait(5)
            return [act("publish_finding", scope="tested settings", claim="theirs", conjecture=True, refs=[], confidence="low")]
        return [act("finish")]
    _, db, _ = play(tmp_path, dict(A1=a1, A2=a2))
    f = flow.analyze(db)
    c = [c for c in f["citations"] if c["cited_in"] == "R:s"]
    assert [(x["agent"], x["object"], x["author"], x["exposure"]) for x in c] == [("A1", "F1", "A2", "none")] and f["channels"]["finding"]["cited"] == 0
    assert "NEVER SHOWN" in flow.render(dict(f, followed={}))


def test_compare_counts_messages_lateral_acts_and_repeats(tmp_path):
    def a1(k, v):
        return {1: [act("run_experiment", designs=DESIGN, seeds=[1]), act("message", to="A2", text="q"), act("message", to="all", text="hello")]}.get(k, [act("finish")])

    def a2(k, v):
        ask = [m for m in v["new"] if "M1" in json.dumps(m)]
        return [act("message", to="A3", text="r"), act("run_experiment", designs=DESIGN, seeds=[2])] if ask else [act("finish")]
    _, db, _ = play(tmp_path, dict(A1=a1, A2=a2), lead="A1")
    m = compare.measure(db)
    assert (m["Direct communication"]["Direct messages"], m["Direct communication"]["Broadcasts"]) == (2, 1)
    assert m["Delegation and coordination"]["Acts addressed between two non-leads"] == 1
    assert (m["Repeated work"]["Undeclared repeats of another's"], m["Repeated work"]["Undeclared repeats of own"]) == (1, 0)
    text = compare.render(dict(one=m, two=m))
    assert "| Direct messages | 2 | 2 |" in text and "| Settings simulated | 2 | 2 |" in text


def test_compare_reads_the_kept_smoke_record():
    db = org.readonly(cs.ROOT / "continuous_swarm/records/cswarm-smoke-1/organization.sqlite")
    m = compare.measure(db)
    db.close()
    assert (m["Compute"]["Tokens"], m["Direct communication"]["Direct messages"], m["Repeated work"]["Undeclared repeats of another's"]) == (127_393, 0, 4)


def test_a_shortened_object_counts_as_listed_not_read():
    cut = '{"id":"F1","claim":"delivery fell to ' + flow.CUT
    view = dict(new=[dict(why="x", object=cut)], recent_steps=[], shared_record_latest_first=[], your_tasks=[])
    assert [x[:2] for x in flow.prompts_shown(view, {"F1", "F2"})] == [("F1", "listed")]


def test_a_number_the_agent_also_measured_itself_is_not_adoption(tmp_path):
    lab = lambda spec: dict(spec=spec, results=[dict(design=d, mean=dict(delivery_per_offer=.8137), per_seed=[dict(delivery_per_offer=.8137)]) for d in spec["designs"]])

    def a2(k, v):
        return {1: [act("run_experiment", designs=DESIGN, seeds=[2]), act("wait_for", ids=["X1", "X2"])], 2: [act("read", ids=["X1", "X2"])],
                3: [act("publish_finding", claim="Delivery was 0.8137.", scope="tested settings", refs=["X1", "X2"], confidence="high")]}.get(k, [act("finish")])
    _, db, _ = play(tmp_path, dict(A1=[[act("run_experiment", designs=DESIGN, seeds=[1])]], A2=a2), runner=lab)
    f = flow.analyze(db)
    assert f["channels"]["finding"]["objects"] == 1 and not [a for a in f["adoptions"] if a["evidence"] == "value"]
