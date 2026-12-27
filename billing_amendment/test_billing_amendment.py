"""Policy count-once-v2 on the frozen live path: fake provider, scratch ledger, fake clock. Nothing here can reach the network."""
import json
import sqlite3
import threading
import time

import pytest

from billing_amendment import __main__ as cli, pair, policy
from continuous_swarm import models, store as organization
from continuous_swarm.fixture import call
from continuous_swarm_v2 import config as v2
from continuous_swarm_v2.conftest import second
from research_swarm import live, store

LIVE, MODELS = second("test_live"), second("test_models")
MODELS.env = env = LIVE.env
DAY, PRIOR = "2026-12-30", 2_612_422        # what December 26 already holds
TALK = lambda who, k, view: [call("note", section=f"s{k % 5}", text="x" * 950), call("message", to="all", text="y" * 1100)]


class Provider(MODELS.Reported):
    """Also answers the two-day usage request. ``prior`` was used earlier today, ``yesterday`` the day before."""
    prior = yesterday = 0

    def __init__(self, *a, prior=0, yesterday=0, **k):
        super().__init__(*a, model=models.MINI, **k)
        self.prior, self.yesterday, self.day = prior, yesterday, None

    def __call__(self, path, *a, **k):
        r = super().__call__(path, *a, **k)
        if path.startswith("organization/usage"):
            row = r["data"][0]["results"][0]
            row["input_tokens"] += int(self.prior * self.lag)
            if "limit=2" in path:
                start = r["data"][0]["start_time"]
                r["data"].insert(0, dict(start_time=start - 86400, results=[dict(input_tokens=self.yesterday, output_tokens=0)]))
        return r


def seed(env, tokens, day=DAY, status="done", age=7200.):
    with sqlite3.connect(env.home / "live.sqlite") as db:
        n = db.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status,seen,cursor) VALUES('x/y/z',0,?,?,?,?,'[]',0)", (day, tokens, tokens, status)).lastrowid
        db.execute("INSERT INTO events(arm,ts,agent,kind,data,refs) VALUES('x/y/z',?,0,'dispatch',?,'[]')", (time.time() - age, json.dumps(dict(call=n))))


def install(env, name, **change):
    s = cli.STUDIES[name]
    env.clock[0] += 1
    cli.grant(name, ["--approved-policy", change.get("policy", policy.digest()), "--mini-allowance-verified", str(change.get("allowance", policy.ALLOWANCE)),
                     "--approved-version", s.live.version(), "--approved-config", s.cfg.digest(), *LIVE.FLAGS], env.home, time.time())


def go(env, name, p, grant=True):
    env.monkeypatch.setattr(LIVE.cs, "REFRESH", 0)
    env.monkeypatch.setattr(cli, "RECORDS", env.home / "records")
    env.monkeypatch.setattr(live, "request", p)
    env.monkeypatch.setattr(models, "request", lambda path, key, org, project=None, body=None, timeout=30: p(path, key, org, project, body))
    if grant:
        install(env, name)
    return cli.run(name, env.home, env.out, time.time)


def stop_after(env, p, n, script=TALK):
    """The operator's stop file, dropped once n calls were sent."""
    def talk(who, k, view):
        if len(p.bodies) >= n:
            (env.out / "STOP").touch()
        return script(who, k, view)
    p.script = talk


# ---------- the rule ----------
def test_scientific_hashes_are_the_frozen_ones_and_the_policy_has_its_own():
    t, m = cli.STUDIES["trade"], cli.STUDIES["mini"]
    assert (t.live.version(), t.cfg.digest()) == (pair.base.TRADE["version"], pair.base.TRADE["config"])
    assert (m.live.version(), m.cfg.digest()) == (pair.base.SWARM["version"], pair.base.SWARM["config"])
    assert policy.digest() not in (t.live.version(), m.live.version()) and policy.limit(t.cfg.daily_cap) == t.cfg.daily_cap == 5_000_000


@pytest.mark.parametrize("settled,held,reported,want", [(100, 0, 0, 100), (100, 0, 60, 100), (100, 0, 100, 100), (100, 30, 100, 130), (100, 30, 120, 150)])
def test_reported_tokens_count_once_and_held_ones_always_count(settled, held, reported, want):
    assert policy.counted(settled, held, reported) == want >= settled + held


@pytest.mark.parametrize("bad", [131, -1, None, 1.5])
def test_unexplained_or_missing_usage_is_refused(bad):
    with pytest.raises(policy.Refused):
        policy.counted(100, 30, bad)


def test_the_cap_only_ever_goes_down(monkeypatch):
    assert policy.limit(9_000_000) == live.MAX_DAILY == 7_000_000 and policy.limit(1) == 1
    monkeypatch.setattr(policy, "ALLOWANCE", 2_500_000)
    assert policy.limit(5_000_000) == 500_000


def test_concurrent_reservations_never_pass_the_cap(env):
    db = store.connect(env.home / "live.sqlite")
    db.executemany("INSERT INTO arms VALUES(?,?,?,?)", [(f"a/{i}/swarm", 1, 10_000, "f") for i in range(40)])
    db.close()
    seed(env, 500)
    got, gate = [], threading.Barrier(40)

    def one(i):
        mine = store.connect(env.home / "live.sqlite")
        gate.wait()
        got.append(policy.reserve(mine, f"a/{i}/swarm", 0, 100, 2_000, 500, [], 0, time.time()))
        mine.close()
    threads = [threading.Thread(target=one, args=(i,)) for i in range(40)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sum(type(x) is int for x in got) == 15 and got.count("daily") == 25
    assert LIVE.rows(env, "SELECT sum(charged) FROM calls")[0][0] == 2_000


# ---------- whole runs on a day like today ----------
@pytest.mark.parametrize("name", ["trade", "mini"])
@pytest.mark.parametrize("lag", [0., .5, 1.])
def test_a_whole_budget_runs_after_todays_use_however_late_reporting_is(env, name, lag):
    seed(env, PRIOR, age=60. if lag < 1 else 7200.)
    s = cli.STUDIES[name]
    with sqlite3.connect(env.home / "live.sqlite") as db:
        assert s.live.room(db, s.cfg, time.time())["usable_today"] == 0         # the frozen rule allows nothing
    p = Provider(TALK, prior=PRIOR, lag=lag)
    r = go(env, name, p)
    assert r["reason"] in ("lifetime budget reached", "every agent used its share") and 1_050_000 < r["tokens"] == p.used <= 1_200_000
    assert PRIOR + p.used <= 5_000_000 and not LIVE.rows(env, "SELECT 1 FROM calls WHERE status<>'done'")


def test_the_daily_cap_still_pauses_a_run(env):
    seed(env, 4_700_000)
    p = Provider(TALK, prior=4_700_000)
    r = go(env, "mini", p)
    assert r["reason"] == "daily budget reached" and p.bodies and 4_700_000 + p.used <= 5_000_000


# ---------- fail closed ----------
@pytest.mark.parametrize("bad", [dict(cost="0.01"), dict(outside=20_000), dict(yesterday=50_000)])
def test_a_charge_or_unexplained_use_stops_before_anything_is_created(env, bad):
    p = Provider(TALK, **bad)
    with pytest.raises(RuntimeError, match="nothing was started"):
        go(env, "trade", p)
    assert not p.bodies and not env.out.exists() and not LIVE.rows(env, "SELECT 1 FROM calls")


@pytest.mark.parametrize("change", [dict(cost="0.02"), dict(outside=2_000_000)])
def test_a_charge_or_outside_use_during_a_run_halts_it(env, change):
    p = Provider()

    def script(who, k, view):
        if len(p.bodies) == 6:
            p.__dict__.update(change)
        return TALK(who, k, view)
    p.script = script
    with pytest.raises(RuntimeError):
        go(env, "mini", p)
    assert 6 <= len(p.bodies) <= 10 and len(LIVE.rows(env, "SELECT 1 FROM events WHERE kind='halt'")) == 1
    assert not LIVE.rows(env, "SELECT 1 FROM calls WHERE status='pending'")
    n = len(p.bodies)
    p.cost, p.outside = "0", 0
    with pytest.raises(ValueError, match="needs renewal"):
        go(env, "mini", p, grant=False)
    assert len(p.bodies) == n


def test_old_settled_use_the_provider_never_reports_is_refused(env):
    seed(env, 1_000_000)
    with pytest.raises(RuntimeError, match="nothing was started"):
        go(env, "mini", Provider(TALK, prior=0))


def test_a_lost_reply_keeps_its_whole_reservation(env):
    p = Provider(TALK, fail={3})
    stop_after(env, p, 12)
    r = go(env, "mini", p)
    held = LIVE.rows(env, "SELECT charged,reserved FROM calls WHERE status='uncertain'")
    assert len(held) == 1 and held[0][0] == held[0][1] and r["tokens"] == p.used + held[0][0]


def test_only_one_study_at_a_time(env):
    import fcntl
    p = Provider(TALK)
    with (env.home / "live.lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        with pytest.raises(BlockingIOError):
            go(env, "mini", p)
    assert not p.bodies


def test_grants_name_the_policy_and_do_not_carry_over_between_policies(env):
    p = Provider(TALK)
    stop_after(env, p, 1)
    s = cli.STUDIES["mini"]
    with pytest.raises(SystemExit, match="policy"):
        install(env, "mini", policy="x")
    with pytest.raises(SystemExit, match="allowance"):
        install(env, "mini", allowance=2_500_000)
    s.grant.main(["mini", "--approved-version", s.live.version(), "--approved-config", s.cfg.digest(), *LIVE.FLAGS], home=env.home, now=time.time())
    env.clock[0] += 1
    with pytest.raises(ValueError, match="policy"):
        go(env, "mini", p, grant=False)             # a frozen-rule grant
    install(env, "mini")
    env.clock[0] += 1
    with pytest.raises(ValueError, match="policy"):
        s.live.run(s.cfg, env.home, env.out, clock=time.time)       # this policy's grant on the frozen path
    path = s.live.grant_path(env.home, s.cfg)
    path.write_text(json.dumps(dict(json.loads(path.read_text()), policy_sha256="x")))
    with pytest.raises(ValueError, match="policy_sha256"):
        go(env, "mini", p, grant=False)
    assert not p.bodies


# ---------- UTC rollover ----------
def test_a_run_stops_before_midnight_and_needs_a_new_grant_the_next_day(env):
    env.clock[0] += 10.98 * 3600                    # 22:59
    env.monkeypatch.setattr(LIVE.cs, "DAY_MARGIN", 3000)        # a wider margin, so that small clock steps reach it
    p = Provider()

    def script(who, k, view):
        env.clock[0] += 14      # four open calls together stay within a reading's 60 seconds
        return TALK(who, k, view)
    p.script = script
    assert go(env, "mini", p)["reason"] == "end of the UTC day"
    first = p.used
    assert {d for d, in LIVE.rows(env, "SELECT DISTINCT day FROM calls")} == {DAY}
    env.clock[0] += 3600
    p.yesterday, p.used = first, 0
    stop_after(env, p, len(p.bodies) + 3)
    with pytest.raises(ValueError, match="needs renewal"):
        go(env, "mini", p, grant=False)
    r = go(env, "mini", p)
    assert r["reason"] == "operator stop file" and r["tokens"] == first + p.used


def test_calls_around_midnight_count_on_the_new_day(env):
    seed(env, 700, "2026-12-29", "uncertain")
    seed(env, 900, "2026-12-29")
    seed(env, 50)
    with sqlite3.connect(env.home / "live.sqlite") as db:
        db.execute("INSERT INTO crossing VALUES(2,?,900)", (DAY,))
        assert policy.books(db, time.time()) == (950, 700)
        assert policy.books(db, time.time() + 86400) == (0, 0)


# ---------- the paused run ----------
def paused(env):
    """A run started and paused under the frozen rule."""
    s, p = cli.STUDIES["mini"], Provider(TALK)
    stop_after(env, p, 12)
    env.monkeypatch.setattr(live, "request", p)
    env.monkeypatch.setattr(models, "request", lambda path, key, org, project=None, body=None, timeout=30: p(path, key, org, project, body))
    s.grant.main(["mini", "--approved-version", s.live.version(), "--approved-config", s.cfg.digest(), *LIVE.FLAGS], home=env.home, now=time.time())
    env.clock[0] += 1
    assert s.live.run(s.cfg, env.home, env.out, clock=time.time)["reason"] == "operator stop file"
    (env.out / "STOP").unlink()
    p.script = TALK
    return p


def history(env):
    db = organization.readonly(env.out / "organization.sqlite")
    ev = [tuple(r) for r in db.execute("SELECT * FROM events ORDER BY seq")]
    db.close()
    return ev, LIVE.rows(env, "SELECT * FROM events ORDER BY id"), LIVE.rows(env, "SELECT * FROM calls ORDER BY id"), LIVE.rows(env, "SELECT * FROM arms")


def test_a_paused_run_continues_with_its_history_config_and_budget_intact(env):
    p = paused(env)
    old, spent = history(env), p.used
    r = go(env, "mini", p)
    new = history(env)
    for a, b in zip(old[:3], new[:3]):
        assert b[:len(a)] == a and len(b) > len(a)          # everything recorded before is byte for byte the same
    assert new[3] == old[3] and r["reason"] in ("lifetime budget reached", "every agent used its share")
    assert spent < r["tokens"] == p.used <= cli.STUDIES["mini"].cfg.budget
    note, = [json.loads(d) for d, in LIVE.rows(env, "SELECT data FROM events WHERE kind='accounting_policy'")]
    assert (note["from"], note["to"], note["policy_sha256"]) == ("current-rule-v1", policy.NAME, policy.digest())
    assert note["continued"]["lifetime_spent"] == spent and note["version"] == v2.version()
    folder, = (env.home / "records").iterdir()
    db = organization.readonly(folder / "organization.sqlite")
    assert [tuple(x) for x in db.execute("SELECT * FROM events ORDER BY seq")] == old[0] and organization.verify(db) == note["continued"]["log_head"]
    db.close()


@pytest.mark.parametrize("fault", ["tokens", "budget"])
def test_a_paused_run_whose_records_disagree_is_not_continued(env, fault):
    p = paused(env)
    n, old = len(p.bodies), history(env)[0]
    with sqlite3.connect(env.home / "live.sqlite") as db:
        if fault == "tokens":
            db.execute("UPDATE calls SET charged=charged+1 WHERE id=1")
        else:
            db.execute("UPDATE arms SET budget=2000000")
    with pytest.raises(RuntimeError):
        go(env, "mini", p)
    assert len(p.bodies) == n and history(env)[0] == old


# ---------- commands ----------
def test_the_pair_sends_only_run_and_preflight_through_the_policy(monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(pair.base.Pair, "call", lambda self, name, args: seen.append(args))
    x = pair.Pair(clock=lambda: LIVE.NOON + 11 * 3600)
    for args in (pair.base.TRADE["run"], pair.base.SWARM["run"], ["continuous_swarm_v2.mini", "preflight"], pair.base.TRADE["check"]):
        x.call("n", args)
    assert seen == [["billing_amendment", "run", "trade", "--live"], ["billing_amendment", "run", "mini", "--live"], ["billing_amendment", "preflight", "mini"],
                    ["compute_economy", "check", "trade"]]
    assert x.live() == 1 and "Nothing was started" in capsys.readouterr().out


def test_no_command_runs_without_its_exact_form(monkeypatch):
    monkeypatch.setattr(cli, "run", lambda *a: pytest.fail("ran"))
    for bad in ([], ["run", "trade"], ["run", "solo", "--live"], ["run", "mini", "--live", "x"], ["pair"], ["grant", "solo"]):
        with pytest.raises(SystemExit):
            cli.main(bad)
