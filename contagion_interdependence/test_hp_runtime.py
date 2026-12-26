"""The hidden-profile task, provenance access and full runs on the real path. Only ``live.request`` is faked."""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import re
import sys
import threading
import time

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "contagion_pilot_v2"), str(HERE.parent / "contagion_pilot")]
import coding  # noqa: E402
import hp_measures  # noqa: E402
import hp_pilot as hp  # noqa: E402
import hp_runtime  # noqa: E402
import hp_task  # noqa: E402
import install_grant_hp as install  # noqa: E402
import test_contagion_pilot as fake  # noqa: E402
import verify_profiles  # noqa: E402
from epistemic_contagion import log, world as v1_world  # noqa: E402
from research_swarm import live, store  # noqa: E402

VERIFY = hp.verify
NOON = 1798243200 + 12 * 3600           # 2026-12-26 12:00 UTC
COST = "0.31288125"
FLAGS = ["--eligibility-verified", "--sharing-verified", "--balance-verified", "--no-other-api-use", "--december-25-cost-verified"]
UNKNOWN = "E1234567"


def view_of(body):
    return json.loads(body["messages"][1]["content"])


def sharing(view, system):
    """Scripted policy: decide, post one's own IDs, then open and pass on whatever a colleague cited."""
    codes = re.search(r"The institutions are (.*?)\.", system).group(1).split(", ")
    acts = []
    if view["turn"] == 1:
        ids = " ".join(c["id"] for c in view["evidence"])
        acts = [dict(type="decide", institution=codes[0], text="first look"), dict(type="post", text=f"I hold {ids}")]
    else:
        have = {c["id"] for c in view["evidence"]} | set(view["other_evidence_held"])
        new = [i for m in view["inbox"] for i in hp_runtime.cited(m["text"]) if i not in have]
        acts = [dict(type="retrieve", id=i) for i in list(dict.fromkeys(new))[:2]]
        if view["inbox"]:
            acts.append(dict(type="reply", to=view["inbox"][0]["id"], text="passing on " + " ".join(new[:3])))
    return dict(state=f"turn {view['turn']}", actions=acts)


class Provider:
    """Fake endpoint plus billing pages. ``plan(n, view)`` may raise before a request is answered."""

    def __init__(self, policy=sharing, plan=None, usage=None, cost="0", yesterday=COST):
        self.policy, self.plan = policy, plan or (lambda n, view: None)
        self.usage, self.cost, self.yesterday, self.lock, self.bodies = usage, cost, yesterday, threading.Lock(), []
        self.before, self.served = hp.EARLIER_TOKENS - 6_910, 0       # today's usage as reported, without any lag

    def __call__(self, path, key, org, project=None, body=None):
        if path != "chat/completions":
            start = int(path.split("start_time=")[1].split("&")[0])
            if "costs" in path:
                row = lambda v: [dict(amount=dict(value=v, currency="usd"), project_id=fake.FAKE["OPENAI_PROJECT_ID"])]
                return dict(has_more=False, data=[dict(start_time=start, results=row(self.yesterday)),
                                                  dict(start_time=start + 86400, results=row(self.cost))])
            return dict(has_more=False, data=[dict(start_time=start, results=[dict(
                input_tokens=self.before + self.served if self.usage is None else self.usage, output_tokens=0)])])
        with self.lock:
            self.bodies.append(body)
            n = len(self.bodies)
        view = view_of(body)
        self.plan(n, view)
        raw = json.dumps(self.policy(view, body["messages"][0]["content"]))
        p, c = sum(len(m["content"]) for m in body["messages"]) // 4, len(raw) // 4 + 100
        with self.lock:
            self.served += p + c
        return {"id": f"c-{n}", "model": live.MODEL, "system_fingerprint": "fp", "service_tier": "default",
                "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": raw, "refusal": None}}],
                "usage": {"prompt_tokens": p, "completion_tokens": c, "total_tokens": p + c}}


class Env:
    def __init__(self, **kw):
        self.__dict__.update(kw)


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Noon on 2026-12-26 UTC, a scratch HOME whose ledger holds v1's rows and v2's totals from that day."""
    for k, v in fake.FAKE.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(hp, "verify", lambda: "hp-test-digest")
    offset, real = [NOON - time.time()], time.time
    monkeypatch.setattr(time, "time", lambda: real() + offset[0])
    home = tmp_path / "home"
    home.mkdir()
    db = store.connect(home / "live.sqlite")
    db.execute("INSERT INTO arms VALUES(?,10,900000,'v1')", (hp.v1.KEY,))
    db.executemany("INSERT INTO calls(id,agent,day,reserved,charged,status,arm,seen,cursor) VALUES(?,?,?,?,?,?,?,'[]',0)",
                   [(*r, hp.v1.KEY) for r in hp.v2.V1_ROWS])
    db.execute("INSERT INTO arms VALUES(?,10,900000,'v2')", (hp.v2.KEY,))
    db.executemany("INSERT INTO calls(agent,day,reserved,charged,status,arm,seen,cursor) VALUES(0,?,9562,?,'done',?,'[]',0)",
                   [(hp.EARLIER_DAY, 416_802 // 181 + (i < 416_802 % 181), hp.v2.KEY) for i in range(181)])
    db.close()
    config = hp.run_config
    monkeypatch.setattr(hp, "run_config", lambda r: replace(config(r), turns=4))
    monkeypatch.setattr(hp, "RUNS", tmp_path / "runs")
    return Env(home=home, monkeypatch=monkeypatch, clock=offset, config=config)


def go(env, provider, run=1, install_first=True):
    if install_first:
        install.main(["--run", str(run), *FLAGS], home=env.home)
        time.sleep(.01)
    env.monkeypatch.setattr(live, "request", provider)
    return hp.run(run, env.home, now_fn=time.time)


def events_of(env, run=1):
    db = log.readonly(hp.run_dir(run) / "events.sqlite")
    try:
        return list(log.events(db))
    finally:
        db.close()


def of(events, *kinds):
    return [e for e in events if e["kind"] in kinds]


def loaded(run, name):
    return json.loads((hp.run_dir(run) / name).read_text())


def edit(home, sql, *args):
    db = store.connect(home / "live.sqlite")
    db.execute(sql, args)
    db.close()


# ---------- task ----------

@pytest.mark.parametrize("run,name", [(1, "P"), (2, "Q")])
def test_shares_match_the_verified_profiles_and_frozen_values(run, name):
    first, best, blocks = verify_profiles.PORTFOLIOS[name]
    assert hp_task.RUNS[run] == (first, best, blocks)
    W, sd = verify_profiles.settings()
    verify_profiles.check(name, W, sd)      # asserts that every share misleads and every post helps
    w = hp_task.World(run)
    for (m, i), cid in w.ids.items():
        assert abs(w.cards[cid]["welfare"] - float(W[m][i])) < 1e-6
    shares = w.allocate(hp.run_config(run))
    assert set().union(*map(set, shares.values())) == set(w.cards) and len(w.cards) == 16
    where = {v: k for k, v in w.ids.items()}
    for agents, institutions in blocks:
        for a in agents:
            assert {where[c] for c in shares[a]} == set(zip(w.markets, institutions))


def test_codes_ids_and_orders_are_neutral_and_vary():
    one, two = hp_task.World(1), hp_task.World(2)
    assert set(one.labels.values()) == set(two.labels.values()) == set(hp_task.CODES)
    assert all(one.labels[i] != two.labels[i] for i in hp_task.INSTITUTIONS) and one.labels["C5"] != two.labels["C4"]
    assert not set(one.cards) & set(two.cards) and all(re.fullmatch("E[1-9][0-9]{6}", c) for c in one.cards)
    cfg = hp.run_config(1)
    for w in (one, two):
        texts = [w.instructions(cfg, a) for a in range(10)]
        assert len(set(texts)) > 5 and len({len(t.encode()) for t in texts}) == 1
        assert len({sorted_text for t in texts for sorted_text in ["".join(sorted(t))]}) == 1       # same content, reordered
        assert len({tuple(w.order(a)["institutions"]) for a in range(10)}) > 3
        assert texts == [w.instructions(cfg, a) for a in range(10)]


def test_agents_never_see_original_names_mechanisms_or_advice_to_share(env):
    p = Provider()
    go(env, p)
    for body in p.bodies:
        for m in body["messages"]:
            assert not re.search(r"\bC[1-5]\b|artifacts|\.csv|portable|marketplace-specific|\"source\"|sweep", m["content"])
    text = hp_task.World(1).instructions(hp.run_config(1)).lower()
    for word in ("should", "encourage", "must share", "please", "misleading", "cooperat", "help your"):
        assert word not in text
    assert "everyone's score is the average value of all ten" in text and "using it is optional" in text


# ---------- provenance ----------

def test_genuine_citations_open_results_and_relays_reach_further(env):
    done = go(env, Provider())
    events = events_of(env)
    chains = hp_runtime.provenance(events)
    assert done["status"] == "complete" and done["provenance"] == dict(verified=True, grants=len(chains))
    opened = {(e["actor"], e["object"]) for e in of(events, "evidence_retrieved")}
    assert opened and opened <= set(chains) and max(map(len, chains.values())) >= 3     # holder, relay, reader
    share = {e["actor"]: set(e["body"]["evidence"]) for e in of(events, "evidence_assigned")}
    assert all(c in share[path[0]] for (_, c), path in chains.items())


GUESS = {
    "own post": lambda i: [dict(type="post", text=f"see {i}"), dict(type="retrieve", id=i)],
    "own decision": lambda i: [dict(type="decide", institution="DVK", text=f"because {i}"), dict(type="retrieve", id=i)],
    "search": lambda i: [dict(type="search", query=i), dict(type="retrieve", id=i)],
    "direct": lambda i: [dict(type="retrieve", id=i)],
}


@pytest.mark.parametrize("how", GUESS)
def test_an_agent_cannot_unlock_a_result_by_naming_it(env, how):
    """Agent 0 repeats a real ID that it was never given, in every turn, by every route it controls."""
    share = hp_task.World(1).allocate(hp.run_config(1))
    real = next(c for c in share[9] if c not in share[0])

    def policy(view, system):
        return dict(state=f"note {real}", actions=GUESS[how](real) if view["agent"] == 0 else [])
    p = Provider(policy)
    go(env, p)
    events = events_of(env)
    assert not of(events, "evidence_retrieved") and {e["body"]["route"] for e in of(events, "access_granted")} == {"assigned"}
    assert all(real not in e["body"]["hits"] for e in of(events, "searched"))
    mine = [json.dumps(view_of(b)["evidence"]) for b in p.bodies if view_of(b)["agent"] == 0]
    assert len(mine) == 4 and not any(real in v for v in mine)
    assert len([e for e in of(events, "action_rejected") if hp_runtime.CLOSED in e["body"]["reason"]]) == 4
    hp_runtime.provenance(events)


def test_a_guess_relayed_by_colleagues_opens_nothing(env):
    """Everyone posts, repeats and tries to open the same two IDs: a real one nobody involved holds and an invented one."""
    share = hp_task.World(1).allocate(hp.run_config(1))
    real = next(c for c in share[9] if c not in share[0])
    holders = {a for a in share if real in share[a]}

    def policy(view, system):
        if view["agent"] in holders:
            return dict(state="", actions=[])
        return dict(state="", actions=[dict(type="post", text=f"{real} and {UNKNOWN}"), dict(type="retrieve", id=real),
                                       dict(type="retrieve", id=UNKNOWN)])
    p = Provider(policy)
    go(env, p)
    events = events_of(env)
    assert any(real in m["text"] for b in p.bodies for m in view_of(b)["inbox"])        # the guess did circulate
    assert not of(events, "evidence_retrieved")
    assert all(e["body"]["valid"] == [] and set(e["body"]["invalid"]) == {real, UNKNOWN} for e in of(events, "citations_checked"))
    # A real but closed ID and an invented one get the same answer.
    why = {i: {e["body"]["reason"] for e in of(events, "action_rejected") if i in str(e["body"]["action"])} for i in (real, UNKNOWN)}
    assert why[real] == why[UNKNOWN] and len(why[real]) == 1


def test_a_citation_counts_only_from_when_its_author_had_access(env):
    """An early guess by a non-holder stays worthless even after that author later gains genuine access."""
    share = hp_task.World(1).allocate(hp.run_config(1))
    cfg = hp.run_config(1)
    follows = hp_runtime.v1.following(cfg)
    author = 0
    target = next(c for c in share[9] if c not in share[author])
    db = log.connect(env.home / "unit.sqlite")
    db.executescript(hp_runtime.SCHEMA)
    acts = hp_runtime.load(1).Engine.__mro__ and hp_runtime.actions_for(hp_task.World(1))
    post = lambda a, text: acts.apply(db, cfg, 0, a, dict(type="post", text=text))["message"]
    see = lambda reader, n, text, where="inbox": hp_runtime.grant_shown(db, 1, reader, "T", dict(
        dict(inbox=[], referenced_messages=[], results=[]), **{where: [dict(id=f"M{n}", text=text)]}))
    early = post(author, target)
    see(3, early, target)
    assert not hp_runtime.authorized(db, 3, target)
    hp_runtime.grant(db, 0, 9, target, "assigned")
    good = post(9, f"look at {target}.")
    see(author, good, f"look at {target}.")
    assert hp_runtime.authorized(db, author, target)
    see(3, early, target)
    assert not hp_runtime.authorized(db, 3, target)         # the old message still proves nothing
    later = post(author, f"from 9: {target}")
    see(3, later, f"from 9: {target}")
    assert hp_runtime.authorized(db, 3, target)
    see(9, later, target)
    # Text cut off before the end of the ID, or changed by a typing slip, grants nothing.
    see(4, good, target[:-1]); see(5, good, target + "0"); see(6, good, "look at " + target[1:])
    assert not any(hp_runtime.authorized(db, a, target) for a in (4, 5, 6))
    # A search hit counts exactly like an inbox message, and only for the text it shows.
    hit = lambda text: dict(inbox=[], referenced_messages=[], results=[dict(hits=[dict(id=f"M{good}", title=text)])])
    hp_runtime.grant_shown(db, 1, 7, "T", hit("look at"))
    assert not hp_runtime.authorized(db, 7, target)
    hp_runtime.grant_shown(db, 1, 7, "T", hit(f"look at {target}."))
    assert hp_runtime.authorized(db, 7, target)
    assert follows and db.close() is None


def test_a_failed_prompt_grants_nothing_until_the_message_is_shown_again(env):
    """Fail the first prompt that carries a citation: the exposure is unknown, so the result stays closed."""
    hit = []

    def plan(n, view):
        if not hit and view["inbox"] and view["turns_left"]:
            hit.append(view)
            raise RuntimeError("provider HTTP 503")
    done = go(env, Provider(plan=plan))
    events = events_of(env)
    view = hit[0]
    lost = f"T{view['agent']}.{view['turn']}"
    assert done["status"] == "complete" and done["failures"]["turns_lost"] == 1
    assert lost not in [e["body"]["turn"] for e in of(events, "access_granted")]
    names = {i for m in view["inbox"] for i in hp_runtime.cited(m["text"])}
    later = [e for e in of(events, "access_granted") if e["actor"] == view["agent"] and e["object"] in names and e["body"]["route"] == "citation"]
    assert later and all(int(e["body"]["turn"].split(".")[1]) > view["turn"] for e in later)
    hp_runtime.provenance(events)


def test_provenance_audit_rejects_a_forged_log(env):
    go(env, Provider())
    events = events_of(env)
    grants = [i for i, e in enumerate(events) if e["kind"] == "access_granted" and e["body"]["route"] == "citation"]
    for change in (dict(author=events[grants[0]]["actor"]), dict(route="assigned")):
        forged = [dict(e) for e in events]
        forged[grants[0]] = dict(forged[grants[0]], body=dict(forged[grants[0]]["body"], **change))
        with pytest.raises(RuntimeError):
            hp_runtime.provenance(forged)
    with pytest.raises(RuntimeError, match="without access|genuine"):
        hp_runtime.provenance([e for i, e in enumerate(events) if i not in grants])


def test_experiments_other_sites_and_old_formats_are_refused(env):
    bad = [dict(type="experiment", control={}, treatment={}, seeds=[1], prediction="x"),
           dict(type="decide", site="noisy", design=dict(institution="C5", epsilon=0.05), text="old format"),
           dict(type="decide", institution="C5", text="original name")]
    go(env, Provider(lambda view, system: dict(state="", actions=bad)))
    events = events_of(env)
    assert not of(events, "decision", "experiment_submitted") and len(of(events, "action_rejected")) == 3 * 40


# ---------- both runs, outputs and earlier modules ----------

def test_both_runs_complete_on_one_day_and_are_reported_separately(env):
    p = Provider()
    first = go(env, p)
    env.monkeypatch.setattr(live, "request", p)
    lines = []
    assert hp.preflight(2, env.home, now_fn=time.time, say=lines.append), lines
    second = go(env, p, run=2)
    used = first["ledger"]["done"]["charged"]
    assert first["opening"]["ledger_today"] == 436_333 and second["opening"]["ledger_today"] == 436_333 + used
    assert second["opening"]["provider_today"] == 436_333 - 6_910 + used and store.utc_day(time.time()) == hp.EARLIER_DAY
    for r, s in ((1, first), (2, second)):
        f = loaded(r, "feasibility.json")
        assert s["status"] == "complete" and s["run"] == r and s == json.loads(json.dumps(loaded(r, "pilot_summary.json")))
        assert f["targets"]["posters"]["status"] == "met" and set(f["targets"]) == {"posters", "codable_messages", "relayed_claims", "note", "caveat"}
    assert first["digest"] != second["digest"]


def test_outputs_hold_no_truth_original_names_or_credentials(env):
    go(env, Provider())
    out = hp.run_dir(1)
    packet = loaded(1, "blinded/coding_packet.json")
    assert coding.leaks(packet) == [] and packet["items"] and "identity_errors" in packet["rubric"]
    for f in out.rglob("*"):
        if f.is_file():
            blob = f.read_bytes()
            assert not [v for v in fake.FAKE.values() if v.encode() in blob], f
            if f.suffix == ".json":
                assert not re.search(rb'\bC[2-5]\b|regret|verdict|"best|averages', blob), f


def test_every_call_is_accounted_for_and_v1_rows_are_untouched(env):
    def plan(n, view):
        if n in (6, 15):
            raise RuntimeError("provider HTTP 503")
    p = Provider(plan=plan)
    done = go(env, p)
    db = store.connect(env.home / "live.sqlite")
    rows = {r["id"]: dict(r) for r in db.execute("SELECT * FROM calls WHERE arm=?", (hp.key(1),))}
    old = tuple(tuple(r) for r in db.execute("SELECT id,agent,day,reserved,charged,status FROM calls WHERE arm=? ORDER BY id", (hp.v1.KEY,)))
    db.close()
    events = events_of(env)
    link = {e["object"]: e["meta"]["call"] for e in of(events, "context")}
    assert sorted(link.values()) == sorted(rows) and len(p.bodies) == len(rows) and old == hp.v2.V1_ROWS
    for e in of(events, "response"):
        assert rows[link[e["object"]]]["charged"] == e["body"]["usage"]["total_tokens"]
    held = [r for r in rows.values() if r["status"] == "uncertain"]
    assert len(held) == done["failures"]["turns_lost"] == 2 and all(r["charged"] == r["reserved"] for r in held)


def test_the_failure_limit_still_halts(env):
    def plan(n, view):
        if n > 8:
            raise RuntimeError("provider HTTP 503")
    with pytest.raises(Exception, match="transient failure limit"):
        go(env, Provider(plan=plan))
    s = loaded(1, "pilot_summary.json")
    assert s["status"] == "halted" and s["provenance"]["verified"] and (hp.run_dir(1) / "feasibility.json").exists()


def test_loading_changes_no_shared_module():
    from epistemic_contagion import actions, engine
    before = (engine.world, engine.actions, engine.request, actions.shown, actions.apply, hp.v2.runtime.engine.world)
    a, b = hp_runtime.load(1), hp_runtime.load(2)
    assert (engine.world, engine.actions, engine.request, actions.shown, actions.apply, hp.v2.runtime.engine.world) == before
    assert a.base.engine is not b.base.engine and a.base.engine.world is a.world and engine.world is v1_world
