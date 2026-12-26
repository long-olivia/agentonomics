"""The hidden-profile runner: daily budget, order of runs, grant, preflight and freeze."""
import json
import time

import pytest

from test_hp_runtime import FLAGS, NOON, VERIFY, Provider, edit, env, fake, go, install, loaded, of  # noqa: F401
import hp_pilot as hp
import hp_runtime
import hp_task
from research_swarm import live, store


def calls(home, arm, day, status, charged, n=1):
    edit(home, "INSERT OR IGNORE INTO arms VALUES(?,10,900000,'x')", arm)
    for _ in range(n):
        edit(home, "INSERT INTO calls(arm,agent,day,reserved,charged,status,seen,cursor) VALUES(?,0,?,?,?,?,'[]',0)",
             arm, day, charged, charged, status)


# ---------- the daily budget ----------

def test_one_run_fits_a_fresh_day_and_two_do_not(env):
    env.monkeypatch.setattr(hp, "run_config", env.config)
    for r in (1, 2):
        big = hp.largest_reservation(r)
        assert hp.need(r, 0, 0) == 1_800_000 + 8 * big <= hp.DAILY_CAP and big < 19_000
        assert hp.need(r, 6_910, 0) <= hp.DAILY_CAP             # v1's held call carries into 2026-12-27
        assert hp.need(r, 900_000, 900_000) > hp.DAILY_CAP      # a second run the same day can not be guaranteed
        assert hp.need(r, 436_333, 429_423) > hp.DAILY_CAP      # nor can one on 2026-12-26
    assert hp.daily_budget()["both_on_one_day"]["worst_case"] > hp.DAILY_CAP


@pytest.mark.parametrize("held,ok", [(2, True), (3, False)])
def test_held_calls_from_the_day_before_can_postpone_a_run(env, held, ok):
    env.monkeypatch.setattr(hp, "run_config", env.config)
    calls(env.home, "contagion/earlier/swarm", "2026-12-26", "uncertain", 19_000, held)
    db = store.connect(env.home / "live.sqlite")
    if ok:
        assert hp.reconcile(1, db, 0, NOON)["ledger_today"] == 6_910 + held * 19_000
    else:
        with pytest.raises(RuntimeError, match="not enough daily allowance"):
            hp.reconcile(1, db, 0, NOON)
        assert hp.reconcile(1, db, 0, NOON + 86400)["ledger_today"] == 0        # one more day clears it
    db.close()


def test_a_whole_budget_run_never_meets_the_daily_rule(env):
    """Spend the full lifetime budget with the provider reporting every token at once: the daily rule never refuses."""
    env.monkeypatch.setattr(hp, "run_config", env.config)
    db = store.connect(env.home / "live.sqlite")
    db.execute("INSERT INTO arms VALUES(?,10,?,'x')", (hp.key(1), hp.BUDGET))
    size, used, open_ = hp.largest_reservation(1), 0, {}        # open_: agent -> call
    while True:
        got = store.reserve(db, hp.key(1), next(a for a in range(10) if a not in open_), size, hp.DAILY_CAP, used, [], 0, NOON)
        if isinstance(got, str):
            if not open_:
                break
        else:
            open_[db.execute("SELECT agent FROM calls WHERE id=?", (got,)).fetchone()[0]] = got
        if isinstance(got, str) or len(open_) == 8:
            db.execute("UPDATE calls SET status='done' WHERE id=?", (open_.pop(next(iter(open_))),))
            used += size
    assert got == "lifetime" and hp.BUDGET - size < used <= hp.BUDGET
    db.close()


def test_other_usage_or_cost_refuses_before_anything_is_used(env):
    for p, why in ((Provider(usage=500_000), "allowance"), (Provider(cost="0.01"), "historical baseline"),
                   (Provider(yesterday="0.31288125"), "historical baseline")):
        with pytest.raises(RuntimeError, match=why):
            go(env, p)
        assert p.bodies == [] and not hp.run_dir(1).exists()
    assert go(env, Provider())["status"] == "complete"


def test_order_of_runs_same_day_open_calls_and_late_start(env):
    with pytest.raises(SystemExit, match="follows run 1"):
        install.main(["--run", "2", *FLAGS], home=env.home)
    calls(env.home, "other/study/x", "2026-12-27", "done", 5)
    with pytest.raises(SystemExit, match="another study"):
        install.main(["--run", "1", *FLAGS], home=env.home)
    edit(env.home, "UPDATE calls SET day='2026-12-20',status='pending' WHERE arm='other/study/x'")
    with pytest.raises(SystemExit, match="open call"):
        install.main(["--run", "1", *FLAGS], home=env.home)
    edit(env.home, "UPDATE calls SET status='done' WHERE arm='other/study/x'")
    env.clock[0] += 10.5 * 3600
    with pytest.raises(SystemExit, match="two hours"):
        install.main(["--run", "1", *FLAGS], home=env.home)


def test_a_run_never_restarts(env):
    go(env, Provider())
    with pytest.raises(RuntimeError, match="never resumed"):
        go(env, Provider(), install_first=False)
    hp.run_dir(1).rename(hp.run_dir(1).with_name("moved"))
    with pytest.raises(RuntimeError, match="never resumed"):
        go(env, Provider(), install_first=False)


# ---------- grant ----------

@pytest.mark.parametrize("missing", FLAGS)
def test_the_installer_needs_every_attestation(env, missing):
    with pytest.raises(SystemExit):
        install.main(["--run", "1", *[f for f in FLAGS if f != missing]], home=env.home)
    assert not (env.home / "hidden-profile-1").exists()


def test_the_grant_is_private_and_for_one_run(env):
    install.main(["--run", "1", *FLAGS], home=env.home)
    path = env.home / hp.grant_path(1)
    g = json.loads(path.read_text())
    assert oct(path.stat().st_mode & 0o777) == "0o600" and oct(path.parent.stat().st_mode & 0o777) == "0o700"
    assert (g["study"], g["run"], g["budget"], g["daily_cap"]) == ("hidden-profile-1", 1, 900_000, 2_000_000)
    assert "acknowledged_cost" not in g and not (env.home / hp.grant_path(2)).exists()


@pytest.mark.parametrize("field,value", [("protocol", "x"), ("code", hp.v2.runtime.version()), ("run", 2), ("run", True), ("budget", 900_001),
                                         ("policy", "contagion-ops-002"), ("no_other_api_use", 1), ("max_transient_failures", 6)])
def test_a_grant_for_anything_else_is_refused(env, field, value):
    install.main(["--run", "1", *FLAGS], home=env.home)
    path = env.home / hp.grant_path(1)
    path.write_text(json.dumps(dict(json.loads(path.read_text()), **{field: value})))
    time.sleep(.01)
    p = Provider()
    with pytest.raises(ValueError, match="scope mismatch"):
        go(env, p, install_first=False)
    assert p.bodies == [] and not hp.run_dir(1).exists()


# ---------- preflight and freeze ----------

def test_preflight_reads_and_never_writes_or_infers(env):
    before = {f: f.read_bytes() for f in env.home.rglob("*") if f.is_file()}
    for p, good in ((Provider(), True), (Provider(usage=500_000), False), (Provider(cost="1"), False)):
        env.monkeypatch.setattr(live, "request", p)
        lines = []
        assert hp.preflight(1, env.home, now_fn=time.time, say=lines.append) is good and p.bodies == []
        assert ("ALL AUTOMATED CHECKS PASS" in lines[-1]) is good
        assert not [v for v in fake.FAKE.values() if v in "\n".join(lines)]
    env.monkeypatch.delenv("OPENAI_ADMIN_KEY")
    assert hp.preflight(1, env.home, now_fn=time.time, say=lines.append) is False
    after = {f: f.read_bytes() for f in env.home.rglob("*") if f.is_file() and not f.name.endswith(("-wal", "-shm"))}
    assert after == {f: b for f, b in before.items() if f in after} and not (env.home / "hidden-profile-1").exists()


def test_only_the_study_name_differs_from_v2s_configuration(env):
    a, b = env.config(1).public(), hp.v2.pilot_config().public()
    assert {k for k in a if a[k] != b[k]} == {"study"}


def test_freeze_covers_every_file_and_earlier_freezes():
    m = hp.materials()
    assert m["v2_protocol"] == "6238b3a415739d58ed28f04f51a33a32bda8996108c22b121a661fb49815b0b6"
    code = {p.name for p in hp.HERE.glob("*.py") if not p.name.startswith("test_")}
    assert code <= set(hp.FROZEN) and m["limits"] == dict(consecutive=3, transient=5)
    text = json.dumps(m)
    assert not [i for r in (1, 2) for i in hp_task.World(r).cards if i in text]        # the freeze does not print the mapping
    if (hp.HERE / "SHA256SUMS").exists():
        assert len(VERIFY()) == 64


def test_any_change_breaks_the_freeze(tmp_path, monkeypatch):
    for f in hp.FROZEN:
        (tmp_path / f).write_bytes((hp.HERE / f).read_bytes() if (hp.HERE / f).exists() else b"x")
    monkeypatch.setattr(hp, "HERE", tmp_path)
    digest = hp.freeze()
    assert VERIFY() == digest
    for f in hp.FROZEN:
        kept = (tmp_path / f).read_bytes()
        (tmp_path / f).write_bytes(kept + b"\n")
        with pytest.raises(RuntimeError, match="changed since freezing"):
            VERIFY()
        (tmp_path / f).write_bytes(kept)
    monkeypatch.setattr(hp, "BUDGET", 1_000_000)
    with pytest.raises(RuntimeError, match="config"):
        VERIFY()
