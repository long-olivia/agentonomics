import json
import random
import threading
import time

import pytest

from continuous_swarm import engine, prompts, report, store
from continuous_swarm.config import Config
from continuous_swarm.fixture import Scripted, call
from continuous_swarm.market_lab import METRICS, canonical
from contagion_pilot_v2.runtime import Skipped

DESIGN = [dict(institution="C4")]


def lab(spec):
    """A stand-in with the real result's shape."""
    return dict(spec=spec, results=[dict(design=d, mean=dict.fromkeys(METRICS.values(), .5),
                                         per_seed=[dict.fromkeys(METRICS.values(), .5)] * len(spec["seeds"])) for d in spec["designs"]])


def play(tmp_path, scripts, runner=lab, engine_cls=engine.Engine, name="run", clock=time.time, backend=None, **cfg):
    """``scripts``: agent -> list of steps (each a list of calls) or a function of the view. Afterwards agents finish."""
    def script(agent, step, view):
        s = scripts.get(agent, [])
        if callable(s):
            return s(step, view)
        return s[step - 1] if step <= len(s) else [call("finish")]
    cfg = Config(**{**dict(agents=3, budget=2_000_000, share=.6), **cfg})
    b = backend or Scripted(script)
    e = engine_cls(tmp_path / name, cfg, b, runner=runner, clock=clock)
    try:
        result = e.run()
    except BaseException as exc:
        result = exc
    db = store.connect(tmp_path / name / "organization.sqlite")
    return result, db, b


def kinds(db, *names):
    return [(e["actor"], e["object"], e["body"]) for e in store.events(db, *names)]


def errors(b, agent):
    return [r["error"] for a, _, v in b.seen if a == agent for s in v["recent_steps"][-1:] for r in s.get("results", [])
            if isinstance(r, dict) and "error" in r]


# ---------- scheduling ----------

def test_agents_are_not_asked_again_without_news(tmp_path):
    r, db, b = play(tmp_path, {})
    # one step each, then a single idle notice to one agent, then the run ends
    assert r["reason"] == "quiescent" and len(b.seen) == 4 and len(kinds(db, "quiescent")) == 1


def test_direct_message_wakes_one_agent_and_broadcast_wakes_none(tmp_path):
    def a1(step, view):
        return [[call("run_experiment", designs=DESIGN, seeds=[1]), call("wait_for", ids=["X1"])],
                [call("message", to="all", text="to everyone"), call("message", to="A2", text="to you"), call("finish")]][step - 1] \
            if step <= 2 else [call("finish")]
    gate = threading.Event()

    def slow(spec):
        gate.wait(5)
        return lab(spec)
    seen = {"A2": 0, "A3": 0}

    def other(step, view):
        seen[view["you"]] += 1
        if all(seen.values()):
            gate.set()
        return [call("finish")]
    _, db, b = play(tmp_path, dict(A1=a1, A2=other, A3=other), runner=slow, lead="A1")
    woken = [(a, body["why"][0]["reason"]) for a, _, body in kinds(db, "woken")]
    assert ("A2", "message from A1") in woken and not [w for w in woken if w[0] == "A3"]
    second = [v for a, s, v in b.seen if a == "A2"][1]
    assert {n["object"]["text"] for n in second["new"]} == {"to everyone", "to you"}       # the broadcast came along


def test_message_during_a_session_is_shown_at_the_next_step(tmp_path):
    sent = threading.Event()

    def a1(step, view):
        if step == 1:
            sent.wait(5)
            time.sleep(.3)
            return [call("browse")]
        return [call("finish")]

    def a2(step, view):
        if step == 1:
            return [call("message", to="A1", text="hello")]
        sent.set()
        return [call("finish")]
    _, db, b = play(tmp_path, dict(A1=a1, A2=a2))
    steps = [v for a, _, v in b.seen if a == "A1"]
    assert steps[1]["new"][0]["object"]["text"] == "hello"
    assert not [w for w in kinds(db, "woken") if w[0] == "A1" and "message" in w[2]["why"][0]["reason"]]


def test_a_session_break_is_a_checkpoint_not_a_reset(tmp_path):
    def a1(step, view):
        if step > 1:
            assert view["notebook"]["agenda"] == f"step {step - 1}"
            assert [s["step"] for s in view["recent_steps"]] == list(range(1, step))
            assert view["recent_steps"][-1]["results"][0] == {"saved": "agenda"}
        return [call("note", section="agenda", text=f"step {step}"), call("message", to="all", text=f"m{step}")] if step < 8 else [call("finish")]
    r, db, b = play(tmp_path, dict(A1=a1), steps=3)
    assert r["reason"] == "quiescent"
    s = [body for a, _, body in kinds(db, "session_ended") if a == "A1"]
    assert [x["why"] for x in s[:3]] == ["checkpoint", "checkpoint", "finished"] and s[0]["steps"] == 3


def test_agent_that_produces_nothing_new_is_put_to_sleep(tmp_path):
    r, db, b = play(tmp_path, dict(A1=lambda step, view: [call("browse")]), steps=2)
    ended = [body["why"] for a, _, body in kinds(db, "session_ended") if a == "A1"]
    assert ended[:2] == ["checkpoint", "stalled"] and r["reason"] == "quiescent"


# ---------- waiting ----------

def test_wait_uses_no_tokens_and_wakes_on_the_result(tmp_path):
    def slow(spec):
        time.sleep(.6)
        return lab(spec)
    _, db, b = play(tmp_path, dict(A1=[[call("run_experiment", designs=DESIGN, seeds=[1]), call("wait_for", ids=["X1"])]]), runner=slow)
    mine = [v for a, _, v in b.seen if a == "A1"]
    assert mine[1]["new"][0]["object"]["status"] == "done" and mine[1]["new"][0]["object"]["results"]
    assert not kinds(db, "deadlock", "stranded_wait", "quiescent") or kinds(db, "quiescent")[0][2]["unfinished"] == []
    order = [e["kind"] for e in store.events(db, "waiting", "experiment_finished", "woken") if e["actor"] in ("A1", None)]
    assert order[:3] == ["waiting", "experiment_finished", "woken"]


def ring(n):
    """Each agent owns a task the previous one waits for."""
    names = [f"A{i + 1}" for i in range(n)]

    def script(step, view):
        me = view["you"]
        i = names.index(me)
        if step == 1:
            return [call("create_task", title=f"for {me}", goal="g", assign_to=me)]
        if not view["your_tasks"]:
            return [call("finish")]
        mine = view["your_tasks"][0]["id"]
        other = [line for line in view["shared_record_latest_first"] if f"owner {names[(i + 1) % n]}:" in line]
        if any("circular wait" in x["why"] for x in view["new"]):
            return [call("complete_task", task=mine, result="done without waiting")]
        if any("completed" in x["why"] for x in view["new"]):
            return [call("complete_task", task=mine, result="done after the wait"), call("finish")]
        return [call("wait_for", ids=[other[0].split()[0]])] if other else [call("browse")]
    return {a: script for a in names}


@pytest.mark.parametrize("n", [2, 3, 5])
def test_circular_wait_is_found_and_broken(tmp_path, n):
    r, db, b = play(tmp_path, ring(n), agents=n, share=1.)
    dead = kinds(db, "deadlock")
    assert len(dead) == 1 and set(dead[0][2]["waits"]) == {f"A{i + 1}" for i in range(n)}
    assert db.execute("SELECT count(*) FROM tasks WHERE status='done'").fetchone()[0] == n and r["reason"] == "quiescent"


def test_wait_on_a_sleeping_agent_is_stranded_not_a_deadlock(tmp_path):
    r, db, b = play(tmp_path, dict(A1=[[call("message", to="A2", text="question?"), call("wait_for", ids=["M1"])]]))
    assert not kinds(db, "deadlock") and len(kinds(db, "stranded_wait")) == 1
    assert "nobody who could settle it is active" in [v for a, _, v in b.seen if a == "A1"][1]["new"][0]["why"]


def test_slow_worker_is_not_mistaken_for_a_deadlock(tmp_path):
    def a2(step, view):
        if view["your_tasks"] and view["your_tasks"][0]["status"] == "assigned":
            time.sleep(.8)
            return [call("claim", task="T1"), call("complete_task", task="T1", result="ok")]
        return [call("finish")]
    r, db, b = play(tmp_path, dict(A1=[[call("create_task", title="t", goal="g", assign_to="A2"), call("wait_for", ids=["T1"])]], A2=a2))
    assert not kinds(db, "deadlock", "stranded_wait") and [v for a, _, v in b.seen if a == "A1"][1]["new"][0]["object"]["result"] == "ok"


def test_wait_ends_at_its_time_limit(tmp_path):
    t = [1000.]

    def a2(step, view):
        t[0] += 700
        time.sleep(.05)
        return [call("browse")] if step < 4 else [call("finish")]
    _, db, b = play(tmp_path, dict(A1=[[call("message", to="A2", text="?"), call("wait_for", ids=["M1"], minutes=5)]], A2=a2), clock=lambda: t[0])
    assert any("time limit" in body["why"][0]["reason"] for a, _, body in kinds(db, "woken") if a == "A1")


def test_repeated_hopeless_waits_are_dropped(tmp_path):
    def a1(step, view):
        return [call("message", to="A2", text="?")] if step == 1 else [call("wait_for", ids=["M1"])]
    r, db, b = play(tmp_path, dict(A1=a1))
    assert kinds(db, "wait_abandoned") and r["reason"] == "quiescent" and len(b.seen) < 12


@pytest.mark.parametrize("args,why", [
    (dict(ids=["T1"]), "only you can finish it"), (dict(ids=["T2"]), "nobody owns"), (dict(ids=["F1"]), "ids is a list"),
    (dict(ids=["X9"]), "ids is a list"), (dict(ids=["T1"] * 7), "ids is a list"), (dict(ids=[]), "ids is a list")])
def test_impossible_waits_are_refused(tmp_path, args, why):
    first = [call("create_task", title="mine", goal="g", assign_to="A1"), call("create_task", title="open", goal="g"),
             call("publish_finding", claim="c", scope="s", confidence="low", conjecture=True)]
    _, db, b = play(tmp_path, dict(A1=[first, [call("wait_for", **args)]]))
    assert why in errors(b, "A1")[0]


# ---------- rest, limits, continuing ----------

def test_rest_reports_unfinished_work_and_tells_the_lead(tmp_path):
    for lead in (None, "A2"):
        r, db, b = play(tmp_path, dict(A1=[[call("create_task", title="open", goal="g"), call("finish")]]), lead=lead, name=str(lead))
        q = kinds(db, "quiescent")
        assert r["reason"] == "quiescent with unfinished work" and q[0][2]["unfinished"] == ["T1"]
        assert q[0][2]["told"] == "A2" if lead else True


def test_flat_and_led_differ_only_in_the_role_text(tmp_path):
    flat, led = Config(), Config(lead="A1")
    assert {k for k, v in flat.public().items() if led.public()[k] != v} == {"lead"}
    for n in flat.names():
        a, b = prompts.system(flat, n), prompts.system(led, n)
        assert a.replace(prompts.FLAT, "") == b.replace(prompts.LEAD.format(who="You are" if n == "A1" else "A1 is"), "")
        assert prompts.direction(flat, n) == prompts.direction(led, n)
    assert len({prompts.direction(flat, n) for n in flat.names()}) == 5


def test_everyone_can_do_everything_in_a_led_organization(tmp_path):
    a3 = [[call("create_task", title="for the lead", goal="g", assign_to="A1"), call("create_task", title="x", goal="g", assign_to="A2")]]
    a1 = lambda step, view: [call("decline", task="T1", reason="busy")] if [t for t in view["your_tasks"] if t["id"] == "T1"] else [call("finish")]

    def a2(step, view):
        mine = [t for t in view["your_tasks"] if t["status"] == "assigned"]
        return [call("claim", task="T2"), call("create_task", title="part", goal="g", parent="T2", assign_to="A3"),
                call("challenge", target="T1", text="why?")] if mine else [call("finish")]
    _, db, b = play(tmp_path, dict(A1=a1, A2=a2, A3=a3), lead="A1")
    assert kinds(db, "task_declined")[0][0] == "A1"
    s = report.summarize(db)
    assert s["intermediate_leads"] == {"A2": 1} and {"source": "A3", "to": "A1", "n": 1} in s["delegations"]


def test_budget_and_share_are_hard_limits(tmp_path):
    chat = lambda step, view: [call("message", to="all", text=f"{view['you']} {step}")]
    r, db, _ = play(tmp_path, dict(A1=chat, A2=chat, A3=chat), budget=120_000, name="a")
    assert r["reason"] == "lifetime budget reached" and r["tokens"] <= 120_000
    r, db, _ = play(tmp_path, dict(A1=chat), budget=200_000, share=.34, name="b")
    assert [a for a, _, _ in kinds(db, "share_used")] == ["A1"] and r["reason"].startswith("quiescent")
    r, db, _ = play(tmp_path, dict(A1=chat, A2=chat, A3=chat), daily_cap=100_000, name="c")
    assert r["reason"] == "daily budget reached" and r["tokens"] <= 100_000


def test_stop_file_pauses_and_the_same_organization_continues(tmp_path):
    def a1(step, view):
        if step == 3:
            (tmp_path / "run" / "STOP").write_text("")
        return [call("note", section="n", text=str(step)), call("message", to="all", text=str(step))] if step < 6 else [call("finish")]
    r, db, b = play(tmp_path, dict(A1=a1))
    assert r["reason"] == "operator stop file"
    tokens, steps = r["tokens"], max(s for a, s, _ in b.seen if a == "A1")
    (tmp_path / "run" / "STOP").unlink()
    r, db, b = play(tmp_path, dict(A1=a1))
    first = next(v for a, _, v in b.seen if a == "A1")
    assert first["notebook"]["n"] == str(steps) and first["recent_steps"][-1]["step"] == steps
    assert r["reason"] == "quiescent" and r["tokens"] > tokens and len(kinds(db, "run_continued")) == 1
    changed, _, _ = play(tmp_path, {}, lead="A1")
    assert isinstance(changed, ValueError)


def test_crash_keeps_the_reservation_and_replays_what_was_not_shown(tmp_path):
    class Dies(Scripted):
        def reply(self, agent, step, request):
            if agent == 1 and step == 2:
                raise RuntimeError("process died")
            return super().reply(agent, step, request)

    def script(agent, step, view):
        if agent == "A1" and step == 1:
            return [call("message", to="A2", text="keep me")]
        if agent == "A2" and step == 1:
            time.sleep(.3)
            return [call("browse")]
        return [call("finish")]
    r, db, _ = play(tmp_path, {}, backend=Dies(script))
    assert isinstance(r, RuntimeError)
    led = engine.ledger_store.connect(tmp_path / "run" / "ledger.sqlite")
    held = led.execute("SELECT status,charged=reserved FROM calls WHERE status<>'done'").fetchall()
    assert [tuple(x) for x in held] == [("uncertain", 1)]
    good = Scripted(script)
    r, db, b = play(tmp_path, {}, backend=type("Same", (Scripted,), {})(script))
    a2 = [v for a, _, v in b.seen if a == "A2"][0]
    assert r["reason"] == "quiescent" and [n["object"]["text"] for n in a2["new"] if n.get("object")] == ["keep me"]
    assert max(s for a, s, _ in b.seen if a == "A2") == 3       # step 2 is never reused


def test_transient_failure_loses_a_step_but_not_its_news_or_results(tmp_path):
    class Flaky(Scripted):
        def reply(self, agent, step, request):
            if agent == 0 and step == 2:
                raise Skipped(dict(cause="http_503", consecutive=1, cumulative=1))
            return super().reply(agent, step, request)

    def script(agent, step, view):
        if agent != "A1":
            return [call("finish")]
        return [call("browse"), call("run_experiment", designs=DESIGN, seeds=[1])] if step == 1 else [call("finish")]
    r, db, b = play(tmp_path, {}, backend=Flaky(script))
    third = [v for a, s, v in b.seen if a == "A1" and s == 3][0]
    assert "objects" in third["recent_steps"][-1]["results"][0]
    assert any(n["object"]["id"] == "X1" for n in third["new"]) and kinds(db, "response_unavailable")[0][2]["skipped"]


# ---------- tools ----------

def test_refused_requests_change_nothing_and_say_why(tmp_path):
    bad = [[call("fly"), call("read"), call("claim", task="T7"), call("message", to="A9", text="x")],
           [call("publish_finding", claim="c", scope="s", confidence="low"), call("run_experiment", designs=[dict(institution="C9")], seeds=[1]),
            call("message", to="A1", text="me"), "nonsense"],
           "not json", '{"calls": []}', '{"intent": 3, "calls": [{"tool": null, "args": null}]}',
           [call("finish"), call("message", to="all", text="after the end")],
           [call("browse")] * 4 + [call("message", to="all", text="fifth")]]
    r, db, b = play(tmp_path, dict(A1=bad), steps=20)
    assert r["reason"] == "quiescent" and not kinds(db, "message_sent", "finding_published", "task_created", "experiment_requested")
    assert len(kinds(db, "reply_rejected")) == 2 and len(kinds(db, "request_refused")) >= 9
    assert "cite what this rests on" in " ".join(json.dumps(v) for _, _, v in b.seen)


def test_claims_are_exclusive_until_they_lapse(tmp_path):
    t = [1000.]
    cfg = Config(agents=3, share=.6)
    db = store.connect(tmp_path / "o.sqlite")
    from continuous_swarm.tools import Tools
    tools = Tools(db, cfg)
    db.execute("BEGIN")
    tools.apply(0, "A1", "create_task", dict(title="t", goal="g"))
    tools.apply(0, "A1", "claim", dict(task="T1"))
    with pytest.raises(ValueError, match="A1 is working"):
        tools.apply(10, "A2", "claim", dict(task="T1"))
    with pytest.raises(ValueError, match="belongs to"):
        tools.apply(10, "A2", "assign", dict(task="T1", to="A3"))
    db.execute("INSERT INTO waits VALUES('A1','[\"X1\"]',0,99999,'')")          # waiting owners keep their claim
    with pytest.raises(ValueError):
        tools.apply(5000, "A2", "claim", dict(task="T1"))
    db.execute("DELETE FROM waits")
    tools.apply(5000, "A2", "claim", dict(task="T1"))
    tools.apply(5001, "A2", "complete_task", dict(task="T1", result="r"))
    with pytest.raises(ValueError, match="follow-up"):
        tools.apply(9999, "A1", "claim", dict(task="T1"))


def tools(tmp_path):
    from continuous_swarm.tools import Tools
    db = store.connect(tmp_path / "o.sqlite")
    t = Tools(db, Config(agents=3, share=.6))
    db.execute("BEGIN")
    return db, lambda who, tool, **a: t.apply(1, who, tool, a), t


def test_direct_messages_are_private_and_cannot_be_cited_by_others(tmp_path):
    db, do, _ = tools(tmp_path)
    do("A1", "message", to="A2", text="secret plan")
    assert do("A3", "browse")["objects"] == [] and do("A3", "browse", query="secret")["objects"] == []
    assert do("A3", "read", ids=["M1"])["objects"][0]["error"] == "no such object"
    with pytest.raises(ValueError, match="unknown references: M1"):
        do("A3", "publish_finding", claim="c", scope="s", confidence="low", refs=["M1"])
    assert do("A2", "read", ids=["M1"])["objects"][0]["text"] == "secret plan"


def test_provenance_reaches_the_experiments_and_flags_unread_sources(tmp_path):
    db, do, t = tools(tmp_path)
    do("A1", "run_experiment", designs=DESIGN, seeds=[1])
    t.finish_experiment(1, "X1", lab(json.loads(store.get(db, "X1")["spec"])))
    assert "warning" in do("A1", "publish_finding", claim="c", scope="s", confidence="low", refs=["X1"])
    store.learn(db, "A2", "F1", True)
    assert "warning" not in do("A2", "publish_finding", claim="d", scope="s", confidence="low", refs=["F1"])
    do("A2", "edit_report", section="S", text="t", version=0, refs=["F2"])
    assert store.finding_roots(db, "R:S") == {"X1"}
    do("A3", "publish_finding", claim="hunch", scope="s", confidence="low", conjecture=True)
    assert store.finding_roots(db, "F3") == set()
    with pytest.raises(ValueError, match="A1's"):
        do("A2", "publish_finding", claim="e", scope="s", confidence="low", refs=["F1"], supersedes="F1")
    do("A1", "publish_finding", claim="better", scope="s", confidence="low", refs=["X1"], supersedes="F1")
    assert store.get(db, "F1")["status"] == "superseded by F4" and store.get(db, "F1")["claim"] == "c"


def test_report_edits_need_the_current_version(tmp_path):
    db, do, _ = tools(tmp_path)
    do("A1", "edit_report", section="S", text="one", version=0, conjecture=True)
    with pytest.raises(ValueError, match="version 1"):
        do("A2", "edit_report", section="S", text="two", version=0, conjecture=True)
    do("A2", "edit_report", section="S", text="two", version=1, conjecture=True)
    assert [b["text"] for _, _, b in kinds(db, "report_edited")] == ["one", "two"]


def test_unread_direct_message_holds_final_actions(tmp_path):
    db, do, _ = tools(tmp_path)
    do("A1", "create_task", title="t", goal="g", assign_to="A1")
    do("A2", "message", to="A1", text="wait, X1 failed")
    with pytest.raises(ValueError, match="held"):
        do("A1", "complete_task", task="T1", result="r")
    db.execute("UPDATE inbox SET seen=1")
    do("A1", "complete_task", task="T1", result="r")


def test_challenges_go_to_the_author_and_stay_visible(tmp_path):
    db, do, _ = tools(tmp_path)
    do("A1", "publish_finding", claim="c", scope="s", confidence="high", conjecture=True)
    do("A2", "challenge", target="F1", text="too few seeds")
    with pytest.raises(ValueError):
        do("A3", "answer_challenge", challenge="C1", text="no")
    assert store.show(db, "F1")["challenges"][0]["status"] == "open"
    do("A1", "answer_challenge", challenge="C1", text="agreed")
    assert store.show(db, "F1")["challenges"][0]["status"] == "answered"
    assert [(r["agent"], r["object"]) for r in db.execute("SELECT * FROM inbox ORDER BY n")] == [("A1", "C1"), ("A2", "C1")]


def test_identical_experiment_is_not_run_twice(tmp_path):
    runs = []

    def count(spec):
        runs.append(spec)
        return lab(spec)
    ask = [[call("run_experiment", designs=DESIGN, seeds=[1])]]
    _, db, _ = play(tmp_path, dict(A1=ask, A2=ask, A3=[[call("run_experiment", designs=DESIGN, seeds=[1]), call("replicate", experiment="X1")]]), runner=count)
    assert len(runs) == 2 and min(runs[1]["seeds"] + runs[0]["seeds"]) == 1 and len(kinds(db, "experiment_reused")) == 2


def test_failed_experiment_is_reported_to_whoever_asked(tmp_path):
    def broken(spec):
        raise RuntimeError("experiment worker exited -24")
    _, db, b = play(tmp_path, dict(A1=[[call("run_experiment", designs=DESIGN, seeds=[1]), call("wait_for", ids=["X1"])]]), runner=broken)
    assert "exited -24" in [v for a, _, v in b.seen if a == "A1"][1]["new"][0]["why"]


# ---------- the whole thing ----------

def test_operator_rules_outrank_messages_and_context_is_bounded(tmp_path):
    assert "requests, not orders" in " ".join(prompts.RULES.split())
    long = "é" * 600
    big = [call("note", section=f"s{i}", text="é" * 400) for i in range(4)]

    def noisy(step, view):
        if step == 1:
            return big
        if step < 30:
            return [call("message", to=n, text=long) for n in ("A1", "A2", "A3") if n != view["you"]] + \
                [call("create_task", title="é" * 80, goal=long, assign_to=view["you"]), call("read", ids=[f"M{i}" for i in range(1, 7)])]
        return [call("finish")]
    r, db, b = play(tmp_path, dict(A1=noisy, A2=noisy, A3=noisy))
    assert r["reason"] == "quiescent with unfinished work" and len(b.seen) > 80
    for _, _, view in b.seen:
        assert len(json.dumps(view, ensure_ascii=False).encode()) <= 28_000
    last = b.seen[-1][2]["recent_steps"]
    assert "results" in last[-1] and "did" in last[0]


@pytest.mark.parametrize("seed", range(8))
def test_random_agents_never_break_it(tmp_path, seed):
    """Agents that pick valid and invalid requests at random: no crash, no hang, the books balance and the log verifies."""
    rng, lock = random.Random(seed), threading.Lock()

    def script(agent, step, view):
        with lock:
            ids = [x.split()[0] for x in view["shared_record_latest_first"] if " " in x and not x.startswith("R:")] + ["M1", "M2", "T99", "R:S"]
            one, peer = (lambda: rng.choice(ids)), rng.choice(["A1", "A2", "A3", "A4", "all"])
            menu = [call("create_task", title="t", goal="g", **rng.choice([{}, dict(assign_to=rng.choice(["A1", "A2", "A3", "A4"]))])),
                    call("claim", task=one()), call("assign", task=one(), to=peer), call("decline", task=one(), reason="r"),
                    call("complete_task", task=one(), result="r", refs=[one()]), call("message", to=peer, text="x", reply_to=one()),
                    call("message", to=peer, text="y"), call("run_experiment", designs=DESIGN, seeds=[rng.randrange(5)]),
                    call("replicate", experiment=one()), call("publish_finding", claim="c", scope="s", confidence="low", refs=[one()]),
                    call("challenge", target=one(), text="?"), call("answer_challenge", challenge=one(), text="!"),
                    call("edit_report", section="S", text="t", version=rng.randrange(4), refs=[one()]), call("read", ids=[one(), one()]),
                    call("browse"), call("note", section=rng.choice("abcdefgh"), text="n"), call("wait_for", ids=[one()]),
                    call("wait_for", ids=[one()]), call("finish"), 7, call("read", ids=7)]
            return "garbage" if rng.random() < .04 else [rng.choice(menu) for _ in range(rng.randint(1, 5))]
    r, db, b = play(tmp_path, {}, backend=Scripted(script), agents=4, budget=500_000, share=.4, lead=rng.choice([None, "A1"]), steps=3)
    assert isinstance(r, dict), r
    assert r["tokens"] <= 500_000 and r["tokens"] == sum(e["body"]["usage"]["total_tokens"] for e in store.events(db, "response"))
    assert store.verify(db) == r["digest"] and len(b.seen) > 10
    assert not db.execute("SELECT 1 FROM agents WHERE status='running'").fetchone()
    s = report.summarize(db)
    assert s["log_head"] == r["digest"] and s["lost_calls"] == 0 and report.trace(db, s)


def test_demo_builds_on_earlier_work_with_real_experiments(tmp_path):
    from continuous_swarm.fixture import demo
    from continuous_swarm import market_lab
    r, db, _ = play(tmp_path, {}, backend=Scripted(demo), runner=market_lab.isolated, agents=5, lead="A1")
    s = report.summarize(db)
    assert r["reason"] == "quiescent" and s["building"]["of_others"] >= 2 and s["challenges"] == dict(raised=1, answered=1)
    assert s["delegations"] == [dict(source="A1", to="A2", n=1)] and all(f["experiments"] for f in s["findings"])
    report.write(tmp_path / "run")
    text = (tmp_path / "run" / "TRACE.md").read_text()
    assert "## Report" in text and "Rests on experiments: X" in text


@pytest.mark.parametrize("raw", [
    '{"intent":"x","calls":[{"tool":"wait_for","args":{"ids":["M1"],"minutes":NaN}}]}', '{"calls":[{"tool":"note","args":{"section":"a","text":1e999}}]}',
    '{"intent":"\\ud800","calls":[{"tool":"finish"}]}', '{"calls":[{"tool":"message","args":{"to":"all","text":"\\udfff"}}]}',
    "[" * 5000 + "]" * 5000, '{"calls":' + "9" * 5000 + "}", "null", ""])
def test_a_malformed_reply_costs_one_step_not_the_run(tmp_path, raw):
    r, db, b = play(tmp_path, dict(A1=[raw]))
    assert isinstance(r, dict) and r["reason"] == "quiescent" and len(kinds(db, "reply_rejected")) == 1


def test_a_request_that_fails_halfway_leaves_nothing_behind(tmp_path, monkeypatch):
    from continuous_swarm.tools import Tools
    real = Tools.message

    def breaks(self, *a, **k):
        real(self, *a, **k)
        raise ValueError("failed after writing")
    monkeypatch.setattr(Tools, "message", breaks)
    _, db, _ = play(tmp_path, dict(A1=[[call("message", to="A2", text="x"), call("create_task", title="kept", goal="g")]]))
    assert not kinds(db, "message_sent") and not db.execute("SELECT 1 FROM messages").fetchone() and len(kinds(db, "task_created")) == 1


def waiting_team(tmp_path, after_message, name="run"):
    """A1 waits for A3's task, which A2 created. While it waits, A2 sends it a direct message. A3 finishes only later."""
    stage = {k: threading.Event() for k in ("waiting", "answered")}

    def a1(step, view):
        if step == 1:
            stage["ready"].wait(5)
            return [call("wait_for", ids=["T1"], note="need T1 for my question")]
        if any("message from A2" in n["why"] for n in view["new"]):
            stage["answered"].set()
            return after_message
        return [call("finish")]

    def a2(step, view):
        if step == 1:
            return [call("create_task", title="t", goal="g", assign_to="A3")]
        if step == 2:
            stage["ready"].set()
            stage["waiting"].wait(5)
            time.sleep(.2)
            return [call("message", to="A1", text="urgent question")]
        return [call("finish")]

    def a3(step, view):
        mine = [t for t in view["your_tasks"] if t["status"] != "done"]
        if not mine:
            return [call("finish")]
        if mine[0]["status"] == "assigned":
            return [call("claim", task="T1")]
        stage["answered"].wait(5)
        time.sleep(.4)
        return [call("complete_task", task="T1", result="the result A1 needed")]
    stage["ready"] = threading.Event()

    class Watch(engine.Engine):
        def tick(self):
            if self.db.execute("SELECT 1 FROM waits WHERE agent='A1'").fetchone():
                stage["waiting"].set()
            return super().tick()
    return play(tmp_path, dict(A1=a1, A2=a2, A3=a3), engine_cls=Watch, name=name)


def test_direct_message_wakes_a_waiting_agent_before_its_wait_ends(tmp_path):
    r, db, b = waiting_team(tmp_path, [call("message", to="A2", text="answer"), call("wait_for", ids=["T1"])])
    order = [(e["kind"], e["actor"], e["object"]) for e in store.events(db, "waiting", "woken", "message_sent", "task_completed")]
    first = order.index(("waiting", "A1", None))
    assert order.index(("message_sent", "A2", "M1")) > first and ("woken", "A1", None) in order[first:order.index(("task_completed", "A3", "T1"))]
    woken = [body for a, _, body in kinds(db, "woken") if a == "A1"][0]
    assert woken["was"] == "parked" and woken["why"][0]["object"] == "M1"
    mine = [v for a, _, v in b.seen if a == "A1"]
    assert [n["object"]["text"] for n in mine[1]["new"] if n.get("object", {}).get("id") == "M1"] == ["urgent question"]
    assert mine[2]["new"][0]["object"]["result"] == "the result A1 needed" and r["reason"] == "quiescent"


def test_an_interrupted_wait_still_delivers_its_result(tmp_path):
    """A1 answers the message and finishes, without repeating the wait."""
    r, db, b = waiting_team(tmp_path, [call("message", to="A2", text="answer"), call("finish")])
    mine = [v for a, _, v in b.seen if a == "A1"]
    assert any((n.get("object") or {}).get("result") == "the result A1 needed" for v in mine for n in v["new"])


def test_an_unfinished_investigation_continues_across_sessions_and_restarts(tmp_path):
    """Two-step sessions and an operator stop in the middle: same task, notebook, experiment and history; nothing is redone."""
    release, ran = threading.Event(), []

    def slow(spec):
        ran.append(spec)
        release.wait(5)
        return lab(spec)

    def a1(step, view):
        if step == 1:
            return [call("create_task", title="my question", goal="g", assign_to="A1"), call("claim", task="T1"),
                    call("run_experiment", designs=DESIGN, seeds=[1]), call("note", section="agenda", text="1. X1 is running. 2. Then decide.")]
        assert [(t["id"], t["status"]) for t in view["your_tasks"]] == [("T1", "claimed")] or step > 6
        assert view["notebook"]["agenda"].startswith("1. X1")
        assert [s["step"] for s in view["recent_steps"]] == list(range(1, step))
        if step == 5:
            (tmp_path / "run" / "STOP").write_text("")
            release.set()
        if step < 6:
            return [call("message", to="all", text=f"progress {step}")]
        if step == 6:
            return [call("publish_finding", claim="c", scope="s", confidence="low", refs=["X1"], task="T1"),
                    call("complete_task", task="T1", result="done", refs=["X1"])]
        return [call("finish")]
    r, db, _ = play(tmp_path, dict(A1=a1), runner=slow, steps=2)
    assert isinstance(r, dict) and r["reason"] == "operator stop file", r
    (tmp_path / "run" / "STOP").unlink()
    r, db, b = play(tmp_path, dict(A1=a1), runner=slow, steps=2)
    assert isinstance(r, dict) and r["reason"] == "quiescent" and len(ran) == 1, r
    sessions = [body["session"] for a, _, body in kinds(db, "session_started") if a == "A1"]
    assert len(sessions) >= 3 and kinds(db, "task_completed")[0][:2] == ("A1", "T1") and store.finding_roots(db, "F1") == {"X1"}


def test_interrupted_waits_on_experiments_challenges_and_replies(tmp_path):
    db, do, t = tools(tmp_path)
    do("A1", "publish_finding", claim="c", scope="s", confidence="low", conjecture=True)
    do("A2", "challenge", target="F1", text="why?")
    do("A3", "run_experiment", designs=DESIGN, seeds=[1])
    do("A2", "message", to="A3", text="question")
    db.execute("INSERT INTO interrupted VALUES('A2','[\"C1\",\"X1\",\"M1\"]')")
    db.execute("UPDATE inbox SET seen=1")
    do("A1", "answer_challenge", challenge="C1", text="because")
    t.finish_experiment(1, "X1", lab(json.loads(store.get(db, "X1")["spec"])))
    do("A3", "message", to="all", text="reply", reply_to="M1")
    assert [(r["object"], r["wake"]) for r in db.execute("SELECT * FROM inbox WHERE agent='A2' AND seen=0 ORDER BY n")] == [("C1", 1), ("X1", 1), ("M2", 1)]


# ---------- fair turns and the end of the budget ----------

@pytest.mark.parametrize("wake", ["experiment", "message", "assignment"])
def test_a_woken_agent_is_not_starved_by_agents_in_a_session(tmp_path, wake):
    """One call at a time, and two agents that never pause. A3 sleeps, is woken, and must get one of the next turns."""
    busy = {"n": 0}

    def slow(spec):
        since = busy["n"]
        while busy["n"] < since + 3 and busy["n"] < 75:
            time.sleep(.01)
        return lab(spec)

    def worker(step, view):
        busy["n"] += 1
        if busy["n"] == 6 and wake != "experiment":
            return [call("message", to="A3", text="look") if wake == "message" else call("create_task", title="t", goal="g", assign_to="A3")]
        return [call("message", to="all", text=str(step))] if busy["n"] < 80 else [call("finish")]
    a3 = [[call("run_experiment", designs=DESIGN, seeds=[1]), call("wait_for", ids=["X1"])] if wake == "experiment" else [call("finish")]]
    _, db, _ = play(tmp_path, dict(A1=worker, A2=worker, A3=a3), runner=slow, concurrency=1, steps=30)
    ev = [(e["kind"], e["actor"]) for e in store.events(db, "woken", "step_started")]
    after = [a for k, a in ev[ev.index(("woken", "A3")) + 1:] if k == "step_started"]
    assert after.index("A3") <= 2, after[:12]


def test_every_ready_agent_gets_regular_turns(tmp_path):
    chat = lambda step, view: [call("message", to="all", text=str(step))] if step < 12 else [call("finish")]
    _, db, _ = play(tmp_path, {f"A{i}": chat for i in range(1, 7)}, agents=6, concurrency=2, steps=8)
    turns = [e["actor"] for e in store.events(db, "step_started")][:60]
    for a in set(turns):
        at = [i for i, x in enumerate(turns) if x == a]
        assert max(b - a_ for a_, b in zip(at, at[1:])) <= 12


def needs(db, cfg, name):
    """What this agent's next call would reserve."""
    text, _, _ = prompts.build(db, cfg, name, time.time(), .01)
    return len(prompts.system(cfg, name).encode()) + len(text.encode()) + 512 + cfg.output_tokens


@pytest.mark.parametrize("budget", [90_000, 110_000, 130_000, 150_000, 170_000])
def test_the_run_ends_only_when_no_ready_agent_fits(tmp_path, budget):
    """A1 and A2 carry long histories, A3 a short one. The first refusal must not end the run for everyone."""
    heavy = lambda step, view: [call("note", section=f"s{step % 5}", text="x" * 900), call("message", to="all", text="y" * 1100)]
    light = lambda step, view: [call("message", to="all", text="z")]
    r, db, _ = play(tmp_path, dict(A1=heavy, A2=heavy, A3=light), budget=budget, share=1.)
    assert r["reason"] == "lifetime budget reached" and r["tokens"] <= budget
    cfg = Config(agents=3, budget=budget, share=1.)
    ready = [x["name"] for x in db.execute("SELECT name FROM agents WHERE status='ready'")]
    assert ready and all(r["tokens"] + needs(db, cfg, n) > budget for n in ready)


def tail(tmp_path, first, budget=400_000, runner=lab, **cfg):
    """An organization paused near the end of its budget: ``first`` runs, then the ledger is filled up to ``left``."""
    left = cfg.pop("left")

    class Full(engine.Engine):
        def start(self, name):
            if not self.calls and not getattr(self, "filled", False) and self.db.execute(
                    "SELECT count(*) FROM events WHERE kind='step_started'").fetchone()[0] >= 3:
                self.filled = True
                with engine.ledger_store.transaction(self.ledger):
                    self.ledger.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status) VALUES(?,99,'2000-01-01',0,?,'done')",
                                        (self.key, budget - self.spent() - left))
            return super().start(name)
    return play(tmp_path, first, budget=budget, share=1., runner=runner, engine_cls=Full, **cfg)


def test_a_smaller_call_runs_when_the_first_in_line_does_not_fit(tmp_path):
    big = [[call("note", section=f"s{i}", text="x" * 1200) for i in range(4)], [call("finish")]]
    small = [[call("browse")], [call("message", to="all", text="last word")], [call("finish")]]
    r, db, b = tail(tmp_path, dict(A1=big, A2=small, A3=[[call("finish")]]), left=13_500, concurrency=1)
    after = [a for a, s, _ in b.seen][3:]
    assert "A2" in after and "A1" not in after and kinds(db, "message_sent"), (after, r)


def test_a_running_experiment_can_still_wake_an_agent_whose_call_fits(tmp_path):
    big = [[call("note", section=f"s{i}", text="x" * 1200) for i in range(4)], [call("finish")]]
    ask = [[call("run_experiment", designs=DESIGN, seeds=[1]), call("wait_for", ids=["X1"])],
           [call("publish_finding", claim="c", scope="s", confidence="low", refs=["X1"])]]

    def slow(spec):
        time.sleep(1.)
        return lab(spec)
    r, db, b = tail(tmp_path, dict(A1=big, A2=ask, A3=[[call("finish")]]), left=14_000, runner=slow, concurrency=1)
    assert kinds(db, "finding_published"), r
