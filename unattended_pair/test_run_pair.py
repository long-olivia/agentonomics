"""Fake studies in a temporary folder: no network, no real ledger, no real grant."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3

import pytest

spec = importlib.util.spec_from_file_location("run_pair", Path(__file__).with_name("run_pair.py"))
rp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rp)
NOW = 1798329600 + 3600       # 01:00 UTC

FAKE = '''
import json, os, sqlite3, sys
from pathlib import Path
name, plan = {name!r}, json.loads(Path("plan.json").read_text())
args = sys.argv[1:]
with open("calls.txt", "a") as f: f.write(name + " " + args[0] + "\\n")
me = plan[name]
if args[0] == "check":
    print(json.dumps(dict(version=me["version"], config=me["config"], today={{}})))
elif args[0] == "preflight":
    sys.exit(me.get("preflight", 0))
else:
    d = Path(me["dir"]); d.mkdir(parents=True, exist_ok=True)
    (d / "organization.sqlite").touch()
    for n in me["reports"]: (d / n).write_text(name)
    db = sqlite3.connect("research_swarm/state/live.sqlite")
    if me.get("event"): db.execute("INSERT INTO events VALUES(?,?)", (me["now"], me["event"]))
    if me.get("status"): db.execute("INSERT INTO calls VALUES(?,?)", (me["arm"], me["status"]))
    db.commit()
    if me.get("text") is None: print(json.dumps(dict(reason=me.get("reason", "lifetime budget reached"), tokens=5), indent=1))
    print("report line")
    sys.exit(me.get("exit", 0))
'''
INTERIM = '''
import sys
from pathlib import Path
with open("calls.txt", "a") as f: f.write("interim\\n")
out = Path(sys.argv[3]); out.mkdir(parents=True); (out / "INTERIM.md").write_text("x")
'''


@pytest.fixture
def go(tmp_path, monkeypatch):
    for k in rp.SECRETS:
        monkeypatch.setenv(k, "fake")
    state = tmp_path / "research_swarm/state"
    state.mkdir(parents=True)
    db = sqlite3.connect(state / "live.sqlite")
    db.execute("CREATE TABLE events(ts,kind)")
    db.execute("CREATE TABLE calls(arm,status)")
    db.execute("INSERT INTO events VALUES(?,'halt')", (NOW - 9999,))      # an old halt does not matter
    db.commit()
    plan = {}
    for s, module in ((rp.TRADE, "compute_economy/__main__.py"), (rp.SWARM, "continuous_swarm_v2/mini.py")):
        p = tmp_path / module
        p.parent.mkdir()
        (p.parent / "__init__.py").touch()
        p.write_text(FAKE.format(name=s["study"]))
        plan[s["study"]] = dict(version=s["version"], config=s["config"], dir=f"{s['package']}/runs/{s['study']}", reports=s["reports"], now=NOW,
                                arm=f"continuous/{s['study']}/swarm")
        g = state / f"continuous-{s['study']}/authorization.json"
        g.parent.mkdir()
        g.write_text("not read by the wrapper")
        __import__("os").utime(g, (NOW, NOW))
    (tmp_path / "compute_economy/score.py").touch()
    (tmp_path / "continuous_swarm_v2/interim.py").write_text(INTERIM)
    old = tmp_path / plan[rp.SWARM["study"]]["dir"]
    old.mkdir(parents=True)
    (old / "organization.sqlite").touch()
    monkeypatch.setattr(rp, "ANALYSIS", {n: hashlib.sha256((tmp_path / n).read_bytes()).hexdigest() for n in rp.ANALYSIS})

    def run(trade=None, swarm=None, now=NOW, power=True):
        plan[rp.TRADE["study"]].update(trade or {})
        plan[rp.SWARM["study"]].update(swarm or {})
        (tmp_path / "plan.json").write_text(json.dumps(plan))
        code = rp.Pair(tmp_path, lambda: now, lambda: power).live()
        calls = (tmp_path / "calls.txt").read_text().split("\n") if (tmp_path / "calls.txt").exists() else []
        status = next((tmp_path / "unattended_pair/out").iterdir())
        return code, [c for c in calls if c and not c.endswith("check")], status
    run.root = tmp_path
    return run


T, S = "cswarm-econ-trade-1", "cswarm-v2-mini-1"


def test_both_run_once_in_order_and_reports_are_saved(go):
    code, calls, out = go()
    assert code == 0 and calls == [T + " run", S + " preflight", S + " run", "interim"]
    assert all((out / T / n).exists() for n in rp.TRADE["reports"])
    assert all((out / S / n).exists() for n in (*rp.SWARM["reports"], "INTERIM.md"))
    assert "DONE" in (out / "STATUS.md").read_text()


@pytest.mark.parametrize("fault", [dict(exit=1), dict(event="halt"), dict(event="uncertain"), dict(status="pending"), dict(status="overrun"),
                                   dict(text=1), dict(reports=["TRACE.md"]), *(dict(reason=r) for r in (
                                       "daily budget reached", "time limit", "operator stop file", "end of the UTC day", "the grant is about to expire", "halted", None))])
def test_any_bad_end_of_the_first_study_stops_the_second(go, fault):
    code, calls, out = go(trade=fault)
    assert code == 1 and calls == [T + " run"]
    assert "STOPPED" in (out / "STATUS.md").read_text() and (out / T / "TRACE.md").exists()


def test_a_charge_seen_after_the_first_study_stops_the_second(go):
    code, calls, _ = go(swarm=dict(preflight=1))
    assert code == 1 and calls == [T + " run", S + " preflight"]


def test_a_fault_in_the_second_study_keeps_both_reports(go):
    code, calls, out = go(swarm=dict(exit=1))
    assert code == 1 and calls[-1] == S + " run" and (out / S / "summary.json").exists() and (out / T / "summary.json").exists()


@pytest.mark.parametrize("bad", ["version", "config", "late", "battery", "grant", "old grant", "credential", "started", "stop file", "score", "open call"])
def test_nothing_starts_when_a_starting_condition_fails(go, bad, monkeypatch):
    kw, root = {}, go.root
    grant = root / f"research_swarm/state/continuous-{S}/authorization.json"
    if bad in ("version", "config"):
        kw["swarm"] = {bad: "other"}
    elif bad == "late":
        kw["now"] = NOW + 19 * 3600
    elif bad == "battery":
        kw["power"] = False
    elif bad == "grant":
        grant.unlink()
    elif bad == "old grant":
        __import__("os").utime(grant, (NOW - 86400,) * 2)
    elif bad == "credential":
        monkeypatch.delenv("OPENAI_ADMIN_KEY")
    elif bad == "started":
        (root / f"compute_economy/runs/{T}").mkdir(parents=True)
        (root / f"compute_economy/runs/{T}/organization.sqlite").touch()
    elif bad == "stop file":
        (root / f"continuous_swarm_v2/runs/{S}/STOP").touch()
    elif bad == "score":
        (root / "compute_economy/score.py").write_text("changed")
    else:
        db = sqlite3.connect(root / "research_swarm/state/live.sqlite")
        db.execute("INSERT INTO calls VALUES('x','pending')")
        db.commit()
    code, calls, _ = go(**kw)
    assert code == 1 and calls == []
