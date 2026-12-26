"""The v2 runner, amendment checks and installer, end to end with a fake provider and the real billing parser."""
import json
import os
from pathlib import Path
import sqlite3
import threading
import time

import pytest

from test_v2_runtime import FATAL, TRANSIENT, VERIFY, Network, env, fake, fail, of  # noqa: F401
from research_swarm import live, store

import coding
import install_grant_v2 as install
import pilot
import pilot_v2
import runtime
from epistemic_contagion import log

MONITOR = live.monitor
VERIFY2 = pilot_v2.verify
NOON = install.DEC26 + 12 * 3600
FLAGS = ["--eligibility-verified", "--sharing-verified", "--balance-verified", "--v1-billing-reconciled"]


class World(Network):
    """The fake provider plus billing pages. ``usage`` and ``cost`` are what the provider reports for today."""

    def __init__(self, plan=None, usage=pilot_v2.V1_SETTLED, cost="0", yesterday="0.31288125", **kw):
        super().__init__(plan, **kw)
        self.usage, self.cost, self.yesterday = usage, cost, yesterday

    def __call__(self, path, key, org, project=None, body=None):
        if path == "chat/completions":
            return super().__call__(path, key, org, project, body)
        start = int(path.split("start_time=")[1].split("&")[0])
        if "costs" in path:
            row = lambda v: [dict(amount=dict(value=v, currency="usd"), project_id=fake.FAKE["OPENAI_PROJECT_ID"])]
            return dict(has_more=False, data=[dict(start_time=start, results=row(self.yesterday)),
                                              dict(start_time=start + 86400, results=row(self.cost))])
        return dict(has_more=False, data=[dict(start_time=start, results=[dict(input_tokens=self.usage, output_tokens=0)])])


@pytest.fixture
def v2(env, monkeypatch):
    """Noon on 2026-12-26 UTC, a ledger that already holds v1's eight calls, and v1's own grant file."""
    monkeypatch.setattr(live, "monitor", MONITOR)
    monkeypatch.setattr(pilot_v2, "verify", lambda: "v2-test-digest")
    monkeypatch.setattr(pilot, "START_MARGIN", 7200)
    monkeypatch.setattr(pilot, "DAY_MARGIN", 600)
    offset = NOON - time.time()
    real = time.time
    env.clock = [offset]
    monkeypatch.setattr(time, "time", lambda: real() + env.clock[0])
    cfg = pilot_v2.pilot_config()
    monkeypatch.setattr(pilot_v2, "pilot_config", lambda: pilot_v2.replace(cfg, turns=4))
    db = store.connect(env.home / "live.sqlite")
    db.execute("INSERT INTO arms VALUES(?,10,900000,'v1')", (pilot.KEY,))
    db.executemany("INSERT INTO calls(id,agent,day,reserved,charged,status,arm,seen,cursor) VALUES(?,?,?,?,?,?,?,'[]',0)",
                   [(*r, pilot.KEY) for r in pilot_v2.V1_ROWS])
    db.commit()
    db.close()
    (env.home / "contagion").mkdir(mode=0o700)
    (env.home / "contagion" / "authorization.json").write_text("v1 grant")
    return env


def go(e, network, install_first=True):
    if install_first:
        install.main(FLAGS, home=e.home)
        time.sleep(.01)
    e.monkeypatch.setattr(live, "request", network)
    return pilot_v2.run(e.home, e.out, now_fn=time.time)


def rows(home, key):
    db = store.connect(home / "live.sqlite")
    try:
        return [tuple(r) for r in db.execute("SELECT id,agent,day,reserved,charged,status FROM calls WHERE arm=? ORDER BY id", (key,))]
    finally:
        db.close()


def edit(home, sql, *args):
    db = store.connect(home / "live.sqlite")
    db.execute(sql, args)
    db.commit()
    db.close()


def loaded(path):
    return json.loads(path.read_text())


# ---------- end to end ----------

def test_a_run_with_lost_turns_completes_and_reports_them(v2):
    net = World(fail(6, 15))
    done = go(v2, net)
    summary = loaded(v2.out / "pilot_summary.json")
    mine = rows(v2.home, pilot_v2.KEY)
    assert done["status"] == "complete" and summary == json.loads(json.dumps(done))
    assert summary["failures"]["turns_lost"] == 2 and summary["failures"]["causes"] == {"http_503": 2}
    assert summary["ledger"]["uncertain"]["calls"] == 2 and len(net.bodies) == len(mine)
    assert summary["ledger"]["uncertain"]["charged"] == sum(r[3] for r in mine if r[5] == "uncertain")
    shown = loaded(v2.out / "exposure.json")
    assert summary["exposure"] == shown["totals"] and shown["totals"]["unknown"] > 0
    assert summary["completion"]["status"] == "complete" and summary["completion"]["calls"]["unavailable"] == 2
    # v1's rows and grant are exactly as they were, and v2's prompt is the clarified one.
    assert tuple(rows(v2.home, pilot.KEY)) == pilot_v2.V1_ROWS
    assert (v2.home / "contagion" / "authorization.json").read_text() == "v1 grant"
    assert {b["messages"][0]["content"] for b in net.bodies} == {runtime.instructions(pilot_v2.pilot_config())}


def test_outputs_hold_no_truth_and_no_credentials(v2):
    go(v2, World(fail(6)))
    packet = loaded(v2.out / "blinded" / "coding_packet.json")
    assert coding.leaks(packet) == [] and packet["items"]
    for f in v2.out.rglob("*"):
        if f.is_file():
            blob = f.read_bytes()
            assert not [v for v in fake.FAKE.values() if v.encode() in blob], f
            if f.suffix == ".json":
                assert not [w for w in ("welfare_regret", "0.8401", "ground_truth", "best_designs") if w.encode() in blob], f
    assert not (v2.out / "observer").exists()
    source = (pilot_v2.HERE / "pilot_v2.py").read_text()
    assert "exporter(" not in source and "analyze(" not in source


def test_the_coding_packet_is_built_from_confirmed_exposure_only(v2):
    given = []
    real = coding.build
    v2.monkeypatch.setattr(coding, "build", lambda events: given.extend(events) or real(events))
    go(v2, World(fail(6, 15)))
    db = log.readonly(v2.out / "events.sqlite")
    logged = list(log.events(db))
    db.close()
    lost = {e["object"] for e in of(logged, "response_unavailable")}
    used = {e["object"] for e in of(given, "context")}
    assert len(lost) == 2 and not used & lost
    assert used | lost == {e["object"] for e in of(logged, "context")}      # the log itself keeps every attempt


def test_the_failure_limit_halts_with_every_record_kept(v2):
    net = World(fail(*range(9, 60)))
    with pytest.raises(runtime.FailureLimit):
        go(v2, net)
    summary = loaded(v2.out / "pilot_summary.json")
    assert summary["status"] == "halted" and "transient failure limit" in summary["error"]
    assert 3 <= summary["failures"]["transient"] <= 8 and summary["completion"]["status"] == "halted"
    assert summary["failures"]["turns_lost"] <= 2 and (v2.out / "blinded" / "coding_packet.json").exists()
    v2.clock[0] += 60
    v2.out = v2.out.with_name("again")
    with pytest.raises(SystemExit, match="never resumed"):
        go(v2, World())


def test_a_run_never_restarts(v2):
    go(v2, World())
    with pytest.raises(RuntimeError, match="never resumed"):
        go(v2, World(), install_first=False)
    v2.out = v2.out.with_name("again")
    with pytest.raises(RuntimeError, match="never resumed"):
        go(v2, World(), install_first=False)


# ---------- v1 stays counted ----------

def test_v1_tokens_and_held_calls_reduce_the_daily_room(v2):
    """The cap is met exactly when v1's 19,531, provider usage and the new reservation add up to it."""
    db = store.connect(v2.home / "live.sqlite")
    db.execute("INSERT INTO arms VALUES(?,10,900000,'v2')", (pilot_v2.KEY,))
    room = pilot_v2.DAILY_CAP - pilot_v2.V1_COUNTED - pilot_v2.V1_SETTLED
    try_ = lambda n: store.reserve(db, pilot_v2.KEY, 0, n, pilot_v2.DAILY_CAP, pilot_v2.V1_SETTLED, [], 0, NOON)
    db.execute("UPDATE arms SET budget=5000000 WHERE name=?", (pilot_v2.KEY,))
    assert try_(room + 1) == "daily" and isinstance(try_(room), int)
    assert pilot_v2.counted(db, NOON) == pilot_v2.V1_COUNTED + room
    # The next day only the uncertain call carries over, as the ledger already requires (v2's own call here is pending).
    db.execute("DELETE FROM calls WHERE arm=?", (pilot_v2.KEY,))
    assert pilot_v2.counted(db, NOON + 86400) == 6910
    db.close()


def test_failed_calls_are_inside_the_lifetime_budget(v2):
    v2.monkeypatch.setattr(pilot_v2, "BUDGET", 70_000)
    cfg = pilot_v2.pilot_config()
    v2.monkeypatch.setattr(pilot_v2, "pilot_config", lambda: pilot_v2.replace(cfg, budget=70_000, concurrency=2))
    done = go(v2, World(fail(2, 5, 8)))
    mine = rows(v2.home, pilot_v2.KEY)
    held = sum(r[4] for r in mine if r[5] == "uncertain")
    assert done["status"] == "lifetime budget reached" and held > 20_000
    assert sum(r[4] for r in mine) <= 70_000 and sum(r[4] for r in mine) == held + done["ledger"]["done"]["charged"]


# ---------- the same-day exception is exact ----------

@pytest.mark.parametrize("sql", [
    "UPDATE calls SET charged=charged-1 WHERE id=241", "UPDATE calls SET status='done' WHERE id=241",
    "UPDATE calls SET charged=0 WHERE id=234", "DELETE FROM calls WHERE id=240",
    "INSERT INTO calls(id,arm,agent,day,reserved,charged,status,seen,cursor) "
    "VALUES(300,'contagion/contagion-pilot-v1/swarm',1,'2026-12-26',1,1,'done','[]',0)"])
def test_any_change_to_v1s_rows_refuses(v2, sql):
    install.main(FLAGS, home=v2.home)
    edit(v2.home, sql)
    net = World()
    with pytest.raises(RuntimeError, match="v1's ledger rows"):
        go(v2, net, install_first=False)
    with pytest.raises(SystemExit, match="v1's ledger rows"):
        install.main(FLAGS, home=v2.home)
    assert net.bodies == [] and not v2.out.exists() and rows(v2.home, pilot_v2.KEY) == []


def test_any_other_study_that_day_refuses(v2):
    edit(v2.home, "INSERT INTO arms VALUES('commcal/x/calibration',1,1000,'v')")
    edit(v2.home, "INSERT INTO calls(arm,agent,day,reserved,charged,status,seen,cursor) "
                  "VALUES('commcal/x/calibration',0,'2026-12-26',5,5,'done','[]',0)")
    with pytest.raises(SystemExit, match="other studies"):
        install.main(FLAGS, home=v2.home)


@pytest.mark.parametrize("world,why", [
    (dict(usage=12_620), "not between"), (dict(usage=0), "not between"), (dict(usage=19_532), "not between"),
    (dict(cost="0.004"), "historical baseline"), (dict(yesterday="0.32"), "historical baseline")])
def test_unreconciled_billing_refuses_before_anything_is_used(v2, world, why):
    net = World(**world)
    with pytest.raises(RuntimeError, match=why):
        go(v2, net)
    assert net.bodies == [] and not v2.out.exists() and rows(v2.home, pilot_v2.KEY) == []
    assert go(v2, World(usage=19_531))["status"] == "complete"      # it can start once the cause has cleared


def test_the_whole_budget_must_fit_under_the_daily_cap(v2):
    real = pilot_v2.pilot_config()
    db = store.connect(v2.home / "live.sqlite")
    worst = pilot_v2.reconcile(db, pilot_v2.V1_COUNTED, NOON)["worst_case"]
    assert worst == 2 * 19_531 + 2 * 900_000 + 8 * 19_802 == 1_997_478 <= pilot_v2.DAILY_CAP and real.concurrency == 8
    v2.monkeypatch.setattr(pilot_v2, "DAILY_CAP", worst - 1)
    with pytest.raises(RuntimeError, match="allowance"):
        pilot_v2.reconcile(db, pilot_v2.V1_COUNTED, NOON)
    db.close()


def test_too_late_in_the_day_refuses(v2):
    v2.clock[0] += 10.5 * 3600
    with pytest.raises(SystemExit, match="two hours"):
        install.main(FLAGS, home=v2.home)


# ---------- grant ----------

@pytest.mark.parametrize("missing", FLAGS)
def test_the_installer_needs_every_attestation(v2, missing):
    with pytest.raises(SystemExit):
        install.main([f for f in FLAGS if f != missing], home=v2.home)
    assert not (v2.home / "contagion-v2").exists()


def test_the_installer_writes_only_its_own_grant(v2):
    install.main(FLAGS, home=v2.home)
    path = v2.home / pilot_v2.GRANT
    g = loaded(path)
    assert oct(path.stat().st_mode & 0o777) == "0o600" and oct(path.parent.stat().st_mode & 0o777) == "0o700"
    assert (g["study"], g["budget"], g["daily_cap"], g["policy"]) == ("contagion-pilot-v2", 900_000, 2_000_000, "contagion-ops-002")
    assert g["acknowledged_cost"]["amount"] == "0.31288125" and g["expires"] < install.DEC26 + 86400
    assert (v2.home / "contagion" / "authorization.json").read_text() == "v1 grant"
    v2.clock[0] += 86400
    install.main(FLAGS, home=v2.home)
    assert "acknowledged_cost" not in loaded(path)
    v2.clock[0] -= 2 * 86400
    with pytest.raises(SystemExit, match="2026-12-26"):
        install.main(FLAGS, home=v2.home)


@pytest.mark.parametrize("field,value", [
    ("protocol", "other"), ("code", runtime.v1.version()), ("policy", "contagion-ops-001"), ("v1_billing_reconciled", 1),
    ("max_transient_failures", 6), ("max_consecutive_failures", 4), ("study", "contagion-pilot-v1"), ("budget", 900_001)])
def test_a_grant_for_anything_else_is_refused(v2, field, value):
    install.main(FLAGS, home=v2.home)
    path = v2.home / pilot_v2.GRANT
    path.write_text(json.dumps(dict(loaded(path), **{field: value})))
    time.sleep(.01)
    net = World()
    with pytest.raises(ValueError, match="scope mismatch"):
        go(v2, net, install_first=False)
    assert net.bodies == [] and not v2.out.exists()


def test_v1s_grant_does_not_authorize_v2(v2):
    (v2.home / "contagion-v2").mkdir()
    fake.grant(v2.home / "contagion-v2")
    with pytest.raises((ValueError, FileNotFoundError)):
        go(v2, World(), install_first=False)


# ---------- preflight ----------

def test_preflight_reads_and_never_writes_or_infers(v2):
    before = {f: f.read_bytes() for f in v2.home.rglob("*") if f.is_file()}
    for network, good in ((World(), True), (World(usage=5), False), (World(cost="1"), False)):
        v2.monkeypatch.setattr(live, "request", network)
        v2.monkeypatch.setattr(pilot_v2, "RUNS", v2.home / "runs")
        lines = []
        assert pilot_v2.preflight(v2.home, say=lines.append) is good and network.bodies == []
        assert ("ALL AUTOMATED CHECKS PASS" in lines[-1]) is good and lines[-1].startswith("RESULT")
        assert not [v for v in fake.FAKE.values() if v in "\n".join(lines)]
    after = {f: f.read_bytes() for f in v2.home.rglob("*") if f.is_file() and not f.name.endswith(("-wal", "-shm"))}
    assert after == {f: b for f, b in before.items() if f in after} and not (v2.home / "contagion-v2").exists()


def test_preflight_without_credentials_stops(v2):
    v2.monkeypatch.delenv("OPENAI_ADMIN_KEY")
    lines = []
    assert pilot_v2.preflight(v2.home, say=lines.append) is False and "STOP" in lines[-1]


# ---------- freeze and unchanged design ----------

def test_only_the_study_name_differs_from_v1s_configuration():
    a, b = pilot.pilot_config().public(), pilot_v2.replace(pilot_v2.v1.pilot_config(), study=pilot_v2.STUDY).public()
    assert {k for k in a if a[k] != b[k]} == {"study"}
    assert pilot_v2.v1.config.digest(pilot_v2.world.pool(pilot.pilot_config())) == pilot.POOL_HASH


def test_freeze_covers_v1_and_every_v2_file():
    m = pilot_v2.materials() if pilot.verify is VERIFY else None
    assert m and m["v1_protocol"] == "8db91896eab4481cfc53e93fb26ec3b62c258a70935c0c8474ab6b1447db58b7"
    code = {p.name for p in pilot_v2.HERE.iterdir() if p.suffix in (".py", ".md") and not p.name.startswith("test_")}
    assert code == set(pilot_v2.FROZEN) and m["limits"] == dict(consecutive=3, transient=5)
    if (pilot_v2.HERE / "SHA256SUMS").exists():
        assert len(VERIFY2()) == 64
