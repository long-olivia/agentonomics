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

def test_both_runs_fit_december_26_with_everything_counted_twice(env):
    env.monkeypatch.setattr(hp, "run_config", env.config)
    b = hp.daily_budget()
    one, two = b["hidden-profile-1"], b["hidden-profile-2"]
    assert (b["daily_cap"], b["earlier_tokens_today"], hp.live.MAX_DAILY) == (5_000_000, 436_333, 7_000_000)
    assert one["worst_case"] == 2 * 436_333 + 1_800_000 + 8 * 18_912 == 2_823_962
    assert two["worst_case"] == 2 * 436_333 + 3_600_000 + 8 * 18_926 == 4_624_074
    assert one["fits"] and two["fits"] and two["room"] == 375_926 and b["most_actual_tokens_that_day"] == 2_236_333
    text = (hp.HERE / "AMENDMENT_CONTAGION_OPS_004.md").read_text()
    assert all(f"{n:,}" in text for n in (2_823_962, 4_624_074, 375_926, 2_176_038, 2_236_333, 151_296, 151_408))


def test_reconcile_counts_ledger_and_provider_and_assumes_reporting_catches_up(env):
    env.monkeypatch.setattr(hp, "run_config", env.config)
    db = store.connect(env.home / "live.sqlite")
    for external in (0, 391_880, 429_423, 436_333):
        got = hp.reconcile(1, db, external, NOON)
        assert (got["ledger_today"], got["provider_today"], got["worst_case"]) == (436_333, external, 2_823_962)
    with pytest.raises(RuntimeError, match="something else used the API"):
        hp.reconcile(1, db, 436_334, NOON)
    calls(env.home, hp.key(1), hp.EARLIER_DAY, "done", 900_000)         # run 1 used everything
    assert hp.reconcile(2, db, 1_336_333, NOON)["worst_case"] == 4_624_074
    calls(env.home, "x/y/z", hp.EARLIER_DAY, "uncertain", 187_964)
    with pytest.raises(RuntimeError, match="not enough daily allowance"):
        hp.reconcile(2, db, 1_336_333, NOON)
    db.close()


def test_two_whole_budgets_never_meet_the_daily_rule(env):
    """Spend both lifetime budgets on one day with every token reported at once: the daily rule never refuses."""
    env.monkeypatch.setattr(hp, "run_config", env.config)
    db = store.connect(env.home / "live.sqlite")
    external = 436_333
    for r in (1, 2):
        db.execute("INSERT INTO arms VALUES(?,10,?,'x')", (hp.key(r), hp.BUDGET))
        size, used, open_ = hp.largest_reservation(r), 0, {}        # open_: agent -> call
        while True:
            free = next(a for a in range(10) if a not in open_)
            got = store.reserve(db, hp.key(r), free, size, hp.DAILY_CAP, external, [], 0, NOON)
            if isinstance(got, str):
                assert got == "lifetime"
                if not open_:
                    break
            else:
                open_[free] = got
            if isinstance(got, str) or len(open_) == 8:
                db.execute("UPDATE calls SET status='done' WHERE id=?", (open_.pop(next(iter(open_))),))
                used += size
                external += size
        assert hp.BUDGET - size < used <= hp.BUDGET
    db.close()


def test_the_cap_still_refuses_a_call_above_it(env):
    db = store.connect(env.home / "live.sqlite")
    db.execute("INSERT INTO arms VALUES(?,10,900000,'x')", (hp.key(1),))
    room = hp.DAILY_CAP - 436_333 - 19_000
    assert store.reserve(db, hp.key(1), 0, 19_000, hp.DAILY_CAP, room + 1, [], 0, NOON) == "daily"
    assert isinstance(store.reserve(db, hp.key(1), 0, 19_000, hp.DAILY_CAP, room, [], 0, NOON), int)
    db.close()


def test_other_usage_or_cost_refuses_before_anything_is_used(env):
    for p, why in ((Provider(usage=436_334), "something else"), (Provider(cost="0.01"), "historical baseline"),
                   (Provider(yesterday="0"), "historical baseline"), (Provider(yesterday="0.31288126"), "historical baseline")):
        with pytest.raises(RuntimeError, match=why):
            go(env, p)
        assert p.bodies == [] and not hp.run_dir(1).exists()
    assert go(env, Provider())["status"] == "complete"


def test_a_new_cost_during_the_day_stops_run_2(env):
    go(env, Provider())
    p = Provider(cost="0.01")
    with pytest.raises(RuntimeError, match="historical baseline"):
        go(env, p, run=2)
    assert p.bodies == [] and not hp.run_dir(2).exists()


def test_the_december_25_cost_is_acknowledged_only_on_december_26_and_only_by_the_operator(env):
    with pytest.raises(SystemExit, match="december-25-cost-verified"):
        install.main(["--run", "1", *FLAGS[:-1]], home=env.home)
    assert hp.acknowledged(NOON, "proj_x") == dict(day=1798156800, amount="0.31288125", project="proj_x")
    assert hp.acknowledged(NOON + 86400, "proj_x") is None and hp.acknowledged(NOON - 86400, "proj_x") is None


def test_order_of_runs_same_day_open_calls_and_late_start(env):
    def refused(run, why):
        with pytest.raises(SystemExit, match=why):
            install.main(["--run", str(run), *FLAGS], home=env.home)
    refused(2, "follows run 1")
    calls(env.home, "other/study/x", hp.EARLIER_DAY, "done", 5)
    refused(1, "another study")
    edit(env.home, "UPDATE calls SET day='2026-12-20',status='pending' WHERE arm='other/study/x'")
    refused(1, "open call")
    edit(env.home, "DELETE FROM calls WHERE arm='other/study/x'")
    for change in ("charged=charged+1", "status='uncertain'", "day='2026-12-25'"):
        edit(env.home, f"UPDATE calls SET {change} WHERE id=(SELECT max(id) FROM calls)")
        refused(1, "differ from the record")
        edit(env.home, "UPDATE calls SET charged=416802-(SELECT sum(charged) FROM calls WHERE arm=? AND id<>(SELECT max(id) FROM calls)),"
                       "status='done',day=? WHERE id=(SELECT max(id) FROM calls)", hp.v2.KEY, hp.EARLIER_DAY)
    calls(env.home, hp.key(1), hp.EARLIER_DAY, "done", 5)
    refused(2, "no recorded end")                       # run 1 was cut off without a summary
    hp.run_dir(1).mkdir(parents=True)
    (hp.run_dir(1) / "pilot_summary.json").write_text('{"status":"complete","finished":1}')
    install.main(["--run", "2", *FLAGS], home=env.home)
    refused(1, "never resumed")
    calls(env.home, hp.key(1), hp.EARLIER_DAY, "pending", 5)
    refused(2, "open call")
    edit(env.home, "UPDATE calls SET status='uncertain' WHERE status='pending'")
    env.clock[0] += 10.5 * 3600
    refused(2, "two hours")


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
    assert (g["study"], g["run"], g["budget"], g["daily_cap"]) == ("hidden-profile-1", 1, 900_000, 5_000_000)
    assert g["acknowledged_cost"] == dict(project=g["project"], day=1798156800, amount="0.31288125") and not (env.home / hp.grant_path(2)).exists()


@pytest.mark.parametrize("field,value", [("protocol", "x"), ("code", hp.v2.runtime.version()), ("run", 2), ("run", True), ("budget", 900_001),
                                         ("policy", "contagion-ops-003"), ("daily_cap", 2_000_000), ("acknowledged_cost", None), ("no_other_api_use", 1), ("max_transient_failures", 6)])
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
    assert {k for k in a if a[k] != b[k]} == {"study", "daily_cap"} and a["daily_cap"] == 5_000_000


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
