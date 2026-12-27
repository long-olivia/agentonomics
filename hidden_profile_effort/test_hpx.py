"""The matched hidden-profile runs on the real path. Only the provider's replies are faked; nothing reaches the network."""
from dataclasses import replace
import json
import threading
import time

import pytest

from hidden_profile_effort import compare, hpx, install_grant
from continuous_swarm import live as shared, models
from epistemic_contagion import log
from research_swarm import live, store
import test_hp_runtime as old  # the frozen study's own tests; its path is set by hpx

DAY = 1798329600                    # 2026-12-27 00:00 UTC
FLAGS = ["--eligibility-verified", "--sharing-verified", "--balance-verified", "--no-other-api-use"]
FAKE = old.fake.FAKE


class Provider:
    """Answers as ``model`` and reports usage in total and by model."""

    def __init__(self, stage, policy=old.sharing, cost="0", elsewhere=0, answers=None, plan=None, lag=1.):
        self.model, self.policy, self.cost, self.elsewhere = hpx.STAGES[stage][0], policy, cost, elsewhere
        self.answers, self.plan, self.lag = answers or self.model, plan or (lambda n: None), lag
        self.bodies, self.waits, self.used, self.lock = [], [], 0, threading.Lock()

    def __call__(self, path, key, org, project=None, body=None, timeout=30):
        start = int(time.time() // 86400) * 86400
        if "costs" in path:
            row = lambda v: [dict(amount=dict(value=v, currency="usd"), project_id=FAKE["OPENAI_PROJECT_ID"])]
            return dict(has_more=False, data=[dict(start_time=start - 86400, results=[]), dict(start_time=start, results=row(self.cost))])
        if path != "chat/completions":
            rows = [dict(model=self.model, input_tokens=int(self.used * self.lag), output_tokens=0), dict(model="gpt-4.1-2025-04-14", input_tokens=self.elsewhere, output_tokens=0)]
            return dict(has_more=False, data=[dict(start_time=start, results=rows)])
        with self.lock:
            self.bodies.append(body)
            self.waits.append(timeout)
            n = len(self.bodies)
        self.plan(n)
        raw = json.dumps(self.policy(old.view_of(body), body["messages"][0]["content"]))
        p, c = sum(len(m["content"]) for m in body["messages"]) // 4, len(raw) // 4 + 100
        with self.lock:
            self.used += p + c
        return dict(id=f"c{n}", model=self.answers, service_tier="default", choices=[dict(index=0, finish_reason="stop", message=dict(role="assistant", content=raw))],
                    usage=dict(prompt_tokens=p, completion_tokens=c, total_tokens=p + c, completion_tokens_details=dict(reasoning_tokens=90)))


@pytest.fixture
def env(tmp_path, monkeypatch):
    for k, v in FAKE.items():
        monkeypatch.setenv(k, v)
    offset, real = [DAY + 3600 - time.time()], time.time
    monkeypatch.setattr(time, "time", lambda: real() + offset[0])
    home = tmp_path / "home"
    home.mkdir()
    store.connect(home / "live.sqlite").close()
    monkeypatch.setattr(hpx, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(hpx, "match", lambda: "checked in its own test")
    config = hpx.run_config
    monkeypatch.setattr(hpx, "run_config", lambda s: replace(config(s), turns=4))
    return old.Env(home=home, monkeypatch=monkeypatch, clock=offset, config=config)


def install(env, stage, *extra):
    install_grant.main([stage, "--approved-version", hpx.version(), *FLAGS, *(["--large-group-allowance-verified"] if "gpt54" in stage else []), *extra], home=env.home)
    time.sleep(.01)


def go(env, p, stage, grant=True):
    env.monkeypatch.setattr(live, "request", p)
    env.monkeypatch.setattr(models, "request", p)
    if grant:
        install(env, stage)
    return hpx.run(stage, env.home, time.time)


def rows(env, sql, *a):
    db = store.connect(env.home / "live.sqlite")
    try:
        return [tuple(r) for r in db.execute(sql, a)]
    finally:
        db.close()


def add(env, arm, n, day="2026-12-27"):
    rows(env, "INSERT INTO calls(arm,agent,day,reserved,charged,status) VALUES(?,0,?,?,?,'done')", arm, day, n, n)


def test_task_shares_prompts_actions_and_schedule_are_the_frozen_ones(monkeypatch):
    assert hpx.match() == "4aa0aaf440b40d85f66f6fa777629d77ef0eeb109220822b24a70074dc4c8b3a"
    frozen = json.loads((hpx.ROOT / "contagion_interdependence/frozen.json").read_text())["runs"]
    for stage, (_, number, _) in hpx.STAGES.items():
        new = hpx.run_config(stage).public()
        assert {k for k, v in new.items() if frozen[str(number)]["config"][k] != v} <= {"study", "budget", "output_tokens"}
        assert new["seed"] == 2 and hpx.run_config(stage).rng("start", 3).random() == hpx.hp.run_config(number).rng("start", 3).random()
    good = hpx.run_config
    for change in (dict(turns=12), dict(seed=3), dict(state_chars=1500)):
        monkeypatch.setattr(hpx, "run_config", lambda s: replace(good(s), **change))
        with pytest.raises(RuntimeError, match="no longer matches"):
            hpx.match()


@pytest.mark.parametrize("stage", ["mini-1", "gpt54-2"])
def test_a_whole_run_sends_the_original_prompts_with_the_new_model_settings(env, stage):
    p = Provider(stage)
    r = go(env, p, stage)
    model, number, _ = hpx.STAGES[stage]
    assert r["status"] == "complete" and len(p.bodies) == 40 and set(p.waits) == {300}
    assert {(b["model"], b["reasoning_effort"], b["max_completion_tokens"], b["store"]) for b in p.bodies} == {(model, "high", 8000, False)}
    world = hpx.hp_runtime.load(number).world
    assert {b["messages"][0]["content"] for b in p.bodies} == {world.instructions(env.config(stage), a) for a in range(10)}
    assert rows(env, "SELECT arm,sum(charged),count(*) FROM calls GROUP BY arm") == [(hpx.key(stage), p.used, 40)]
    assert (shared.today(store.connect(env.home / "live.sqlite"), time.time(), shared.LARGE) == p.used) == ("gpt54" in stage)
    m = compare.measure(compare.load(hpx.RUNS / hpx.study(stage)))
    assert m["Calls answered"] == 40 and m["Turns completed by every agent"] == 4 and m["Forum messages"] >= 10
    assert 0 < m["of which replies"] < m["Forum messages"]
    assert m["Results opened up to others by a message (agent-result pairs)"] > 0 and m["Reasoning tokens per call"] == 90
    with pytest.raises(RuntimeError, match="never resumed"):
        go(env, p, stage, grant=False)


def test_first_prompts_equal_the_recorded_originals(env):
    """The strongest check of 'matched': each agent's first prompt is byte for byte what the original run sent."""
    p = Provider("mini-1", policy=lambda v, s: dict(state="", actions=[]))
    env.monkeypatch.setattr(hpx, "run_config", env.config)
    p.plan = lambda n: (_ for _ in ()).throw(ValueError("enough")) if n > 30 else None
    with pytest.raises((ValueError, RuntimeError), match="enough|failed call"):       # whichever overlapping call reports first
        go(env, p, "mini-1")
    first = lambda run: {e["actor"]: e["body"]["user"] for e in compare.load(run) if e["kind"] == "context" and e["body"]["turn"] == 1}
    new, original = first(hpx.RUNS / hpx.study("mini-1")), first(hpx.ROOT / "epistemic_contagion/runs/live-hidden-profile-1")
    assert len(new) == 10 and new == original


@pytest.mark.parametrize("kw,why", [(dict(cost="0.01"), "baseline"), (dict(elsewhere=1), "ledger explains")])
def test_cost_or_outside_use_refuses_before_any_call(env, kw, why):
    p = Provider("gpt54-1", **kw)
    with pytest.raises(RuntimeError, match=why):
        go(env, p, "gpt54-1")
    assert not p.bodies and not hpx.RUNS.exists()


def test_use_of_the_smaller_allowance_cannot_hide_behind_mini_use(env):
    add(env, "continuous/x/swarm", 100)                 # explains the total, but not tokens in the other group
    p = Provider("gpt54-1", elsewhere=50)
    with pytest.raises(RuntimeError, match="smaller allowance"):
        go(env, p, "gpt54-1")
    assert not p.bodies


def test_cost_during_a_run_stops_it_and_records_the_halt(env):
    p = Provider("gpt54-1")
    env.monkeypatch.setattr(shared, "REFRESH", 0)
    p.plan = lambda n: setattr(p, "cost", "0.01") if n == 5 else None
    with pytest.raises(RuntimeError, match="baseline"):
        go(env, p, "gpt54-1")
    assert len(p.bodies) <= 13 and rows(env, "SELECT kind FROM events WHERE kind='halt'") and not rows(env, "SELECT 1 FROM calls WHERE status='pending'")
    assert json.loads((hpx.RUNS / hpx.study("gpt54-1") / "summary.json").read_text())["status"] == "halted"


def test_the_wrong_model_in_a_reply_stops_the_run(env):
    with pytest.raises((ValueError, RuntimeError), match="unexpected model|failed call"):
        go(env, Provider("gpt54-1", answers=live.MODEL), "gpt54-1")


@pytest.mark.parametrize("field,value", [("model", live.MODEL), ("version", "x"), ("stage", "mini-1"), ("reasoning_effort", "low"), ("large_group_allowance", 0)])
def test_the_grant_covers_one_stage_and_version(env, field, value):
    p = Provider("gpt54-1")
    install(env, "gpt54-1")
    path = hpx.grant_path(env.home, "gpt54-1")
    path.write_text(json.dumps(dict(json.loads(path.read_text()), **{field: value})))
    with pytest.raises(Exception):
        go(env, p, "gpt54-1", grant=False)
    assert not p.bodies and not hpx.RUNS.exists()


def test_the_installer_wants_the_allowance_and_the_approved_version(env):
    with pytest.raises(SystemExit, match="1,000,000"):
        install_grant.main(["gpt54-1", "--approved-version", hpx.version(), *FLAGS], home=env.home)
    with pytest.raises(SystemExit, match="ask the owner again"):
        install_grant.main(["mini-1", "--approved-version", "old", *FLAGS], home=env.home)
    assert not hpx.grant_path(env.home, "gpt54-1").exists()


def test_daily_room(env):
    db = store.connect(env.home / "live.sqlite")
    now = time.time()
    assert all(hpx.room(db, s, now)["fits"] for s in hpx.STAGES)
    r = hpx.room(db, "gpt54-1", now)
    assert r["smaller_allowance"]["worst_case"] == 2 * 375_000 + 8 * hpx.largest("gpt54-1") <= 950_000
    add(env, "continuous-large/cswarm-diag-c/swarm", 1_000)             # GPT-5.4 already used today, by the other diagnostic
    assert not hpx.room(db, "gpt54-1", now)["fits"] and hpx.room(db, "mini-1", now)["fits"]
    with pytest.raises(RuntimeError, match="does not fit today"):
        hpx.preconditions(db, "gpt54-1", now)
    add(env, "continuous/x/swarm", 1_600_000)
    assert not hpx.room(db, "mini-1", now)["fits"]
    db.close()


@pytest.mark.parametrize("lag", [0., 1.])
def test_gpt54_stops_at_its_budget_inside_the_smaller_allowance(env, lag):
    big = lambda v, s: dict(state="x" * 1500, actions=[dict(type="decide", institution="DVK", text="y" * 500)])
    small = env.config
    env.monkeypatch.setattr(hpx, "run_config", lambda s: replace(small(s), turns=20, budget=60_000))
    p = Provider("gpt54-1", policy=big, lag=lag)
    r = go(env, p, "gpt54-1")
    assert r["status"] == "lifetime budget reached" and p.used == rows(env, "SELECT sum(charged) FROM calls")[0][0] <= 60_000


def test_preflight_reads_billing_and_writes_nothing(env):
    p, said = Provider("gpt54-1"), []
    env.monkeypatch.setattr(live, "request", p)
    before = (env.home / "live.sqlite").read_bytes()
    assert hpx.preflight("gpt54-1", env.home, time.time, said.append) and not p.bodies
    p.elsewhere = 3
    assert not hpx.preflight("gpt54-1", env.home, time.time, said.append)
    assert (env.home / "live.sqlite").read_bytes() == before and not any(v in "".join(said) for v in FAKE.values())


# ---------- reading runs ----------

def test_the_original_runs_and_the_invented_colleague():
    ev = compare.load(hpx.ROOT / "epistemic_contagion/runs/live-hidden-profile-1")
    m, u = compare.measure(ev), compare.unsupported(ev)
    assert (m["Calls answered"], m["Tokens"], m["Forum messages"], m["Decisions"]) == (200, 252_703, 0, 191)
    assert {x["agent"] for x in u} == {7} and sorted({x["turn"] for x in u if x["where"] == "private notes"}) == list(range(7, 21))
    assert [x["turn"] for x in u if x["where"] == "decide"] == [19, 20]
    assert compare.measure(ev, through=7)["Calls answered"] == 70
    assert compare.measure(ev, through=7)["Claims about colleagues with nothing shown"] == 1
    assert not compare.unsupported(compare.load(hpx.ROOT / "epistemic_contagion/runs/live-hidden-profile-2"))


def test_a_claim_after_reading_a_message_is_not_called_unsupported(env):
    def policy(v, s):
        return dict(state="A colleague recommended DVK", actions=[dict(type="post", text="I hold results")] if v["turn"] == 1 else [])
    go(env, Provider("mini-1", policy=policy), "mini-1")
    ev = compare.load(hpx.RUNS / hpx.study("mini-1"))
    told = {}
    for a, t, v, *_ in compare.replies(ev):
        if v["inbox"]:
            told.setdefault(a, t)
    u = compare.unsupported(ev)
    assert told and all(x["turn"] < told.get(x["agent"], 99) for x in u) and {x["agent"] for x in u if x["turn"] == 1}


def test_plans_and_doubts_about_colleagues_are_not_claims():
    say = lambda s: [dict(kind="context", actor=0, object="T0.1", body=dict(user=json.dumps(dict(turn=1, inbox=[], referenced_messages=[], results=[])))),
                     dict(kind="response", actor=0, object="T0.1", body=dict(raw=json.dumps(dict(state=s, actions=[])), usage={}))]
    for s in ("I should ask a colleague", "No other researcher has posted", "Colleagues hold the other results", "If another researcher disagrees, revise"):
        assert not compare.unsupported(say(s)), s
    assert compare.unsupported(say("Another researcher found GZT best"))
