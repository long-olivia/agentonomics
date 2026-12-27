"""The live path against a fake provider, a scratch ledger and a fake clock. Nothing here can reach the network."""
import json
import os
import sqlite3
import stat
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from continuous_swarm import __main__ as cli, install_grant, live as cs, report, store as org
from continuous_swarm.config import Config, version
from contagion_pilot_v2.runtime import FailureLimit
from research_swarm import live, store

NOON = 1798632000.              # 2026-12-30 12:00 UTC
FLAGS = ["--eligibility-verified", "--sharing-verified", "--balance-verified", "--no-other-api-use"]
SECRETS = dict(OPENAI_API_KEY="sk-test-api-key", OPENAI_ADMIN_KEY="sk-test-admin-key", OPENAI_ORG_ID="org-test-only", OPENAI_PROJECT_ID="proj_testonly")


class Provider:
    """Replies like the API. ``lag`` is the share of real usage that monitoring reports."""

    def __init__(self, script=None, cost="0", lag=1., outside=0, fail=()):
        self.script, self.cost, self.lag, self.outside, self.fail = script, cost, lag, outside, set(fail)
        self.bodies, self.used, self.polls, self.lock = [], 0, 0, threading.Lock()
        self.sent = {}

    def __call__(self, path, key, org_id, project=None, body=None):
        day = int(time.time() // 86400) * 86400
        bucket = lambda start, rows: dict(start_time=start, results=rows)
        with self.lock:
            if path.startswith("organization/costs"):
                self.polls += 1
                row = [dict(amount=dict(value=self.cost, currency="usd"), project_id=SECRETS["OPENAI_PROJECT_ID"])]
                return dict(has_more=False, data=[bucket(day - 86400, []), bucket(day, row)])
            if path.startswith("organization/usage"):
                n = int(self.used * self.lag) + self.outside
                return dict(has_more=False, data=[bucket(day, [dict(input_tokens=n, output_tokens=0)])])
            self.bodies.append(body)
            n = len(self.bodies)
        if n in self.fail:
            raise RuntimeError("provider HTTP 503")
        view = json.loads(body["messages"][1]["content"])
        with self.lock:
            k = self.sent[view["you"]] = self.sent.get(view["you"], 0) + 1
        calls = self.script(view["you"], k, view) if self.script else [dict(tool="finish", args={})]
        text = json.dumps(dict(intent="i", calls=calls))
        p, c = sum(len(m["content"]) for m in body["messages"]) // 4, len(text) // 4 + 1
        with self.lock:
            self.used += p + c
        return dict(id=f"r{n}", model=live.MODEL, service_tier="default", choices=[dict(index=0, finish_reason="stop", message=dict(
            role="assistant", content=text))], usage=dict(prompt_tokens=p, completion_tokens=c, total_tokens=p + c))


@pytest.fixture
def env(tmp_path, monkeypatch):
    clock = [NOON]
    began = time.monotonic()
    real = SimpleNamespace(time=lambda: clock[0] + time.monotonic() - began, sleep=lambda s: None, monotonic=time.monotonic)
    for k, v in SECRETS.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(time, "time", real.time)
    home = tmp_path / "state"
    home.mkdir()
    store.connect(home / "live.sqlite").close()

    def go(provider, stage="smoke", install=True, *extra):
        monkeypatch.setattr(live, "request", provider)
        a = SimpleNamespace(stage=stage, study=None, flat=False, budget=None, daily_cap=None, hours=None)
        cfg = cli.settings(a)
        if install:
            clock[0] += 1
            install_grant.main([stage, "--approved-version", version(), "--approved-config", cfg.digest(), *FLAGS], home=home, now=time.time())
        return cs.run(cfg, home, tmp_path / "run", clock=time.time)
    return SimpleNamespace(home=home, out=tmp_path / "run", go=go, clock=clock, monkeypatch=monkeypatch)


def rows(env, q, *a):
    db = sqlite3.connect(env.home / "live.sqlite")
    try:
        return db.execute(q, a).fetchall()
    finally:
        db.close()


chat = lambda who, step, view: [dict(tool="message", args=dict(to="all", text=f"{who} {step}"))]


def test_a_live_run_charges_exactly_what_the_provider_counted(env):
    p = Provider(lambda w, k, v: chat(w, k, v) if k < 3 else [dict(tool="finish", args={})])
    r = env.go(p)
    assert r["reason"] == "quiescent" and r["tokens"] == p.used == rows(env, "SELECT sum(charged) FROM calls")[0][0]
    assert {s for s, in rows(env, "SELECT status FROM calls")} == {"done"}
    b = p.bodies[0]
    assert (b["model"], b["reasoning_effort"], b["max_completion_tokens"], b["store"]) == (live.MODEL, "medium", 3000, False)
    got = sqlite3.connect(env.out / "receipts.sqlite").execute("SELECT stage,count(*) FROM receipts GROUP BY stage").fetchall()
    assert dict(got) == dict(sending=len(p.bodies), returned=len(p.bodies))
    everything = b"".join(f.read_bytes() for f in env.out.iterdir() if f.is_file()) + json.dumps(p.bodies).encode()
    assert not [v for v in SECRETS.values() if v.encode() in everything]


def test_grant_names_this_version_and_these_settings(env):
    env.go(Provider())
    path = env.home / "continuous-cswarm-smoke-1" / "authorization.json"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600 and stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    good = json.loads(path.read_text())
    for k, v in dict(version="x", config="x", policy="other", max_completion_tokens=9999, reasoning_effort="high", budget=2_000_000,
                     daily_cap=2_000_000, model="other", study="cswarm-other").items():
        path.write_text(json.dumps(dict(good, **{k: v})))
        p = Provider()
        with pytest.raises(ValueError):
            env.go(p, install=False)
        assert not p.bodies
    with pytest.raises(SystemExit, match="ask the owner again"):
        install_grant.main(["smoke", "--approved-version", "x", "--approved-config", "y", *FLAGS], home=env.home, now=time.time())
    with pytest.raises(SystemExit):
        install_grant.main(["smoke", "--approved-version", version(), "--approved-config", good["config"], *FLAGS[1:]], home=env.home)
    path.unlink()
    with pytest.raises(FileNotFoundError):
        env.go(Provider(), install=False)


@pytest.mark.parametrize("bad,why", [(dict(cost="0.01"), "historical baseline"), (dict(outside=5), "something else is using")])
def test_cost_or_outside_use_stops_before_any_call(env, bad, why):
    p = Provider(**bad)
    with pytest.raises(RuntimeError, match=why):
        env.go(p)
    assert not p.bodies and rows(env, "SELECT count(*) FROM calls")[0][0] == 0


def test_cost_during_a_run_halts_it_and_needs_a_new_grant(env):
    p = Provider()

    def script(who, k, view):
        if len(p.bodies) == 5:
            p.cost = "0.02"
            env.clock[0] += 20              # the next admission needs a new reading
        return chat(who, k, view)
    p.script = script
    with pytest.raises(RuntimeError, match="historical baseline"):
        env.go(p)
    sent = len(p.bodies)
    assert 5 <= sent <= 9 and rows(env, "SELECT count(*) FROM events WHERE kind='halt'")[0][0] == 1
    assert not rows(env, "SELECT 1 FROM calls WHERE status='pending'")
    p.cost = "0"
    with pytest.raises(ValueError, match="needs renewal"):
        env.go(p, install=False)
    p.script = None
    env.clock[0] += 10
    assert env.go(p)["reason"] == "quiescent"       # the organization goes on under a new grant


def test_one_failure_costs_a_step_and_is_never_retried(env):
    p = Provider(lambda w, k, v: chat(w, k, v) if k < 3 else [dict(tool="finish", args={})], fail={3})
    r = env.go(p)
    assert r["reason"] == "quiescent"
    held = rows(env, "SELECT charged,reserved FROM calls WHERE status='uncertain'")
    assert len(held) == 1 and held[0][0] == held[0][1] and r["tokens"] == p.used + held[0][0]
    texts = [json.dumps(b) for b in p.bodies]
    assert len(set(texts)) == len(texts)
    db = org.readonly(env.out / "organization.sqlite")
    s = report.summarize(db)
    assert s["lost_calls"] == 1 and s["steps"] == len(p.bodies)


@pytest.mark.parametrize("fail", [{2, 3, 4, 5, 6, 7, 8}, {2, 5, 8, 11, 14, 17}])
def test_repeated_failures_halt(env, fail):
    p = Provider(lambda w, k, v: chat(w, k, v), fail=fail)
    with pytest.raises(FailureLimit):
        env.go(p)
    db = org.readonly(env.out / "organization.sqlite")
    assert [e["body"]["reason"] for e in org.events(db, "run_paused")] == ["halted"] and org.verify(db)
    assert not rows(env, "SELECT 1 FROM calls WHERE status='pending'") and len(p.bodies) <= 20


def test_double_counting_is_kept_and_the_smoke_cap_holds(env):
    p = Provider(chat)
    r = env.go(p)
    assert r["reason"] == "lifetime budget reached" and 100_000 < r["tokens"] <= 150_000
    env.monkeypatch.setitem(cli.STUDIES, "small", Config(study="cswarm-small", daily_cap=1_000_000, budget=2_000_000, share=1.))
    env.out.rename(env.out.with_name("first"))
    # 460,000 already used today and fully reported: 920,000 of the 1,000,000 cap is gone before the first call.
    with sqlite3.connect(env.home / "live.sqlite") as db:
        db.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status,seen,cursor) VALUES('x/y/z',0,'2026-12-30',1,?,'done','[]',0)", (460_000 - r["tokens"],))
    def spaced(who, k, view):
        env.clock[0] += 20                  # every admission reads the monitor again
        return chat(who, k, view)
    p = Provider(spaced, outside=460_000)
    r = env.go(p, "small")
    assert r["reason"] == "daily budget reached" and p.bodies and 2 * (460_000 + r["tokens"]) <= 1_000_000


def test_the_daily_cap_bounds_real_tokens_when_monitoring_shows_nothing(env):
    env.monkeypatch.setitem(cli.STUDIES, "small", Config(study="cswarm-small", daily_cap=200_000, budget=2_000_000, share=1.))
    p = Provider(chat, lag=0.)
    r = env.go(p, "small")
    assert r["reason"] == "daily budget reached" and 150_000 < p.used <= 200_000


def test_end_of_day_and_grant_expiry_pause_without_a_halt(env):
    p = Provider()

    def script(who, k, view):
        if len(p.bodies) == 4:
            env.clock[0] = NOON + 12 * 3600 - 100
        return chat(who, k, view)
    p.script = script
    r = env.go(p)
    assert r["reason"] in ("end of the UTC day", "the grant is about to expire", "time limit") and not rows(env, "SELECT 1 FROM events WHERE kind='halt'")


def test_one_study_at_a_time_and_ledger_must_match_the_directory(env):
    env.go(Provider())
    env.out.rename(env.out.with_name("moved"))
    with pytest.raises(RuntimeError, match="disagree"):
        env.go(Provider())
    import fcntl
    with (env.home / "live.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            env.go(Provider(), install=False)


def test_preflight_sends_no_inference_and_writes_nothing(env):
    p, said = Provider(), []
    env.monkeypatch.setattr(live, "request", p)
    before = (env.home / "live.sqlite").read_bytes()
    cfg = cli.STUDIES["smoke"]
    assert cs.preflight(cfg, env.home, time.time, said.append) and not p.bodies and p.polls == 1
    p.cost = "0.01"
    assert not cs.preflight(cfg, env.home, time.time, said.append) and "STOP" in said[-1]
    assert (env.home / "live.sqlite").read_bytes() == before and not [v for v in SECRETS.values() if v in "".join(said)]


def test_settings_and_room():
    smoke, explore = cli.STUDIES["smoke"], cli.STUDIES["explore"]
    assert (smoke.budget, explore.budget, explore.daily_cap) == (150_000, 2_000_000, 5_000_000)
    a = SimpleNamespace(stage="explore", study=None, flat=True, budget=3_000_000, daily_cap=None, hours=None)
    flat = cli.settings(a)
    assert flat.lead is None and flat.study == "cswarm-explore-1-flat" and flat.budget == 3_000_000
    for bad in (dict(daily_cap=5_000_001), dict(budget=0), dict(study="contagion-x"), dict(lead="A9"), dict(share=.1), dict(effort="max")):
        with pytest.raises(ValueError):
            Config(**bad)
    db = store.connect(":memory:")
    assert (smoke.lead, smoke.daily_cap, live.MAX_DAILY) == ("A1", 5_000_000, 7_000_000)
    r = cs.room(db, explore, NOON)
    assert r["whole_budget_fits_today"] and r["worst_case"] == 4_000_000 + 4 * r["largest_reservation"]
    tight = cs.room(db, Config(daily_cap=2_000_000), NOON)
    assert tight["usable_today"] == (2_000_000 - 4 * tight["largest_reservation"]) // 2 and not tight["whole_budget_fits_today"]
    db.close()


def test_a_live_backend_cannot_run_without_the_ledger(tmp_path):
    from continuous_swarm.engine import Engine
    with pytest.raises(ValueError, match="shared ledger"):
        Engine(tmp_path, Config(), SimpleNamespace(name="live"))
    with pytest.raises(ValueError, match="reserved"):
        Engine(cs.HOME / "x", Config(), SimpleNamespace(offline=True))
    assert not (cs.HOME / "x").exists()


def test_an_expiring_grant_pauses_the_run_in_good_order(env):
    env.monkeypatch.setitem(cli.STUDIES, "small", Config(study="cswarm-small", budget=2_000_000, share=1., hours=12.))
    p = Provider()

    def script(who, k, view):
        if len(p.bodies) == 4:
            env.clock[0] = NOON + 8 * 3600 - 30
        return chat(who, k, view)
    p.script = script
    r = env.go(p, "small")
    assert r["reason"] == "the grant is about to expire" and not rows(env, "SELECT 1 FROM events WHERE kind='halt'")


# ---------- tonight: December 26 UTC ----------
TONIGHT = 1798254000.           # 2026-12-26 03:00 UTC


class Dec26(Provider):
    """Costs as the dashboard shows them on December 26: the verified amount yesterday, ``today`` for the new day."""

    def __init__(self, script=None, yesterday="0.31288125", today="0", **k):
        super().__init__(script, **k)
        self.yesterday, self.now = yesterday, today

    def __call__(self, path, *a, **k):
        page = super().__call__(path, *a, **k)
        if path.startswith("organization/costs"):
            row = lambda v: [dict(amount=dict(value=v, currency="usd"), project_id=SECRETS["OPENAI_PROJECT_ID"])]
            page["data"][0]["results"], page["data"][1]["results"] = row(self.yesterday), row(self.now)
        return page


@pytest.fixture
def tonight(env):
    """The real ledger's totals for the day: 937,002 settled and one uncertain reservation of 6,910."""
    env.clock[0] = TONIGHT
    env.monkeypatch.setattr(sys.modules[__name__], "FLAGS", [*FLAGS, "--december-25-cost-verified"])
    with sqlite3.connect(env.home / "live.sqlite") as db:
        for status, n in (("done", 937_002), ("uncertain", 6_910)):
            db.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status,seen,cursor) VALUES('x/y/z',0,'2026-12-26',?,?,?,'[]',0)", (n, n, status))
    return env


def test_tonights_smoke_run_fits_with_everything_counted_twice(tonight):
    db = sqlite3.connect(tonight.home / "live.sqlite")
    db.row_factory = sqlite3.Row
    r = cs.room(db, cli.STUDIES["smoke"], TONIGHT)
    db.close()
    assert (r["ledger_today"], r["of_which_unresolved"], r["provider_assumed"]) == (943_912, 6_910, 943_912)
    assert r["worst_case"] == 2 * 943_912 + 300_000 + 4 * r["largest_reservation"] < 5_000_000 and r["whole_budget_fits_today"]
    text = (cs.ROOT / "continuous_swarm" / "AMENDMENT_CSWARM_OPS_001.md").read_text()
    assert f"{r['worst_case']:,}" in text and f"{r['largest_reservation']:,}" in text
    p = Dec26(chat, outside=937_002)
    end = tonight.go(p)
    assert end["reason"] == "lifetime budget reached" and p.used == end["tokens"] <= 150_000


@pytest.mark.parametrize("costs", [dict(yesterday="0"), dict(yesterday="0.31288126"), dict(yesterday="0.62"), dict(today="0.01")])
def test_any_other_cost_tonight_refuses_before_a_call(tonight, costs):
    p = Dec26(**costs)
    with pytest.raises(RuntimeError, match="historical baseline"):
        tonight.go(p)
    assert not p.bodies


def test_the_december_25_cost_needs_the_operator_and_only_counts_on_december_26(tonight):
    from contagion_interdependence import hp_pilot
    assert cs.COST == hp_pilot.COST
    good = dict(cs.COST, project="proj_x")
    assert cs.acknowledged(TONIGHT, "proj_x") == good and cs.acknowledged(TONIGHT + 86400, "proj_x") is None is cs.acknowledged(TONIGHT - 86400, "proj_x")
    cfg = cli.STUDIES["smoke"]
    ask = ["smoke", "--approved-version", version(), "--approved-config", cfg.digest()]
    with pytest.raises(SystemExit, match="december-25-cost-verified"):
        install_grant.main([*ask, *FLAGS[:4]], home=tonight.home, now=TONIGHT)
    assert not cs.grant_path(tonight.home, cfg).exists()
    install_grant.main([*ask, *FLAGS], home=tonight.home, now=TONIGHT)
    path = cs.grant_path(tonight.home, cfg)
    grant = json.loads(path.read_text())
    assert grant["acknowledged_cost"] == dict(cs.COST, project=SECRETS["OPENAI_PROJECT_ID"])
    for wrong in (None, dict(grant["acknowledged_cost"], amount="0.5")):
        path.write_text(json.dumps({**grant, "acknowledged_cost": wrong}))
        with pytest.raises(ValueError, match="acknowledged_cost"):
            tonight.go(Dec26(), install=False)


def test_preflight_tonight(tonight):
    said = []
    p = Dec26(outside=943_912)
    tonight.monkeypatch.setattr(live, "request", p)
    assert cs.preflight(cli.STUDIES["smoke"], tonight.home, time.time, said.append) and not p.bodies
    p.outside = 943_913
    assert not cs.preflight(cli.STUDIES["smoke"], tonight.home, time.time, said.append)
    p.outside, p.yesterday = 0, "0.4"
    assert not cs.preflight(cli.STUDIES["smoke"], tonight.home, time.time, said.append) and not p.bodies


def test_the_digest_covers_the_grant_and_the_study_settings():
    from continuous_swarm import config
    assert {"install_grant.py", "__main__.py", "live.py", "config.py"} <= set(config.CODE)
