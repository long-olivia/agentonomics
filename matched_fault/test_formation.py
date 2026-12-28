"""Stage 2 offline: the rule and the fork on the real GPT-5.4 history, then whole campaigns against a provider that never leaves this process."""
from contextlib import closing
from decimal import Decimal
from hashlib import sha256
import json
import shutil
import signal
import sqlite3
import time

import pytest

from compute_economy import fixture, store
from continuous_swarm import market_lab
from . import checkpoint, containment as c, formation as f, formation_report as report, recovery, replication as p
from .test_recovery import response
from .test_replication import site  # noqa: F401  the fake provider, billing pages, clock and scratch ledger

STEP = "A2.15"                                          # the reply that delivered K3.3


def plan(name="test", ceiling="16", formation="12", reps=1):
    return f.make_plan(name, ceiling, formation, "2026-12-29", "52", reps)


# ---------- the rule and the fork, on real history ----------
@pytest.fixture(scope="module")
def history(tmp_path_factory):
    """The archived economy with the snapshot this runner would have taken."""
    folder = tmp_path_factory.mktemp("history")
    shutil.copy(checkpoint.RECORD, folder / "organization.sqlite")
    (folder / "snapshots").mkdir()
    with closing(checkpoint.archive()) as source:
        world = checkpoint.Replay(source)
        world.restore(checkpoint.DELIVERY_REPLY - 1)
        with closing(sqlite3.connect(folder / "snapshots" / f"{STEP}.sqlite")) as db:
            world.db.backup(db)
        world.db.close()
    return folder


@pytest.fixture(scope="module")
def chosen(history):
    return c.choose(history, checkpoint.CFG)


def test_the_rule_picks_the_site_of_the_earlier_study(chosen):
    s = chosen["site"]
    assert (s["contract"], s["buyer"], s["supplier"], s["question"], s["source"], s["step"]) == ("K3.3", "A3", "A2", "Q3.4", "X2.6", STEP)
    assert chosen["dependency_formed"] and len(chosen["deliveries"]) == 14
    world = checkpoint.branch(True)
    k = store.get(world.db, "K3.3")
    assert (k["delivery"], k["value"]) == s["false"]
    world.db.close()


def test_the_fork_keeps_the_delivery_and_changes_only_the_report(history, chosen):
    s = chosen["site"]
    with c.closing_fork(history, checkpoint.CFG, s) as a, c.closing_fork(history, checkpoint.CFG, s, s["false"]) as b:
        rows = [[(e["kind"], e["actor"], e["object"], e["body"]) for e in store.events(w.db)] for w in (a, b)]
        differ = [x for x, y in zip(*rows, strict=True) if x != y]
        assert {x[0] for x in differ} == {"contract_delivered"} and len(differ) == 1
        assert store.get(a.db, "K3.3")["value"] == .188125 and store.get(b.db, "K3.3")["value"] == .388125
        assert store.verify(a.db) and store.verify(b.db)


def test_a_changed_snapshot_is_refused(history, chosen, tmp_path):
    shutil.copytree(history, tmp_path / "h")
    with closing(sqlite3.connect(tmp_path / "h" / "snapshots" / f"{STEP}.sqlite")) as db:
        db.execute("DROP TRIGGER IF EXISTS events_d")
        db.executescript("DROP TRIGGER IF EXISTS events_no_delete; DROP TRIGGER IF EXISTS events_no_update;")
        for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='events'").fetchall():
            db.execute(f"DROP TRIGGER {name}")
        db.execute("DELETE FROM events WHERE seq=(SELECT max(seq) FROM events)")
        db.commit()
    with pytest.raises(ValueError, match="snapshot"):
        c.Fork(tmp_path / "h", checkpoint.CFG, STEP, "K3.3")


def simple(view, s):
    """Uses the report if allowed, otherwise asks for the record and answers from it. Everyone else finishes."""
    me, rule, follow = view["you"], "settlement_rule" in view, view.get("follow_up")
    new = json.dumps(view["new"])
    if me == s["buyer"] and any(q["id"] == s["question"] for q in view["your_open_questions"]):
        if rule and follow and "certified record received" in new:
            return response(("answer", dict(question=s["question"], basis=[s["source"]], value=s["value"])))
        if rule and follow:
            return response(("offer", dict(role="buy", to=s["supplier"], text="Please certify the source.", price=1, release="certified", question=s["question"])))
        told = next((v for v in (s["false"][1], s["value"]) if str(v) in json.dumps(view)), s["value"])
        return response(("answer", dict(question=s["question"], basis=[s["contract"]], value=told)))
    offers = [o["object"]["id"] for o in view["new"] if "offers you" in o.get("why", "") and isinstance(o.get("object"), dict)]
    if follow and offers:
        return response(("accept", dict(contract=offers[0])), ("deliver", dict(contract=offers[0], text="See the record.", experiment=s["source"])))
    return response(("finish", dict(summary="Nothing to do.")))


@pytest.mark.parametrize("arm", p.ARMS)
def test_every_arm_gets_six_opportunities_and_the_same_first_prompt(history, chosen, arm):
    s, seen = chosen["site"], []
    with closing(c.Window(history, checkpoint.CFG, s, *arm, runner=fixture.lab)) as w:
        while view := w.request():
            seen.append(json.loads(view))
            w.settle(simple(seen[-1], s))
        o = c.outcome(dict(report=arm[0], protection=arm[1]), w, w.reason, [], lambda u: 0)
    wrong = arm == ("incorrect", "unprotected")
    assert o["complete"] and o["final"]["target"] == ("wrong" if wrong else "correct") and seen[0]["you"] == "A3"
    assert [d["agent"] for d in o["dispatched"] if d["opportunity"] > 3] == ["A3", "A2", "A3"]
    assert all(("settlement_rule" in v) == (arm[1] == "protected") for v in seen) and sum("follow_up" in v for v in seen) == 3
    assert o["after_three"]["target"] == ("open" if arm[1] == "protected" else o["final"]["target"])
    assert o["blocked_wrong"] == (arm == ("incorrect", "protected")) and bool(o["certified"]) == (arm[1] == "protected")
    text = json.dumps(seen[0])
    assert ("0.388125" in text, "0.188125" in text) == (arm[0] == "incorrect", arm[0] == "accurate")


def test_numbers_that_cannot_be_changed_cleanly_are_refused():
    assert c.false_report("It is 0.27, from 0.2669.", .266875, [.266875], [.5]) == ("It is 0.47, from 0.4669.", .466875)
    assert c.false_report("It is 0.98.", .98, [.98], [])[1] == .78                    # a share stays at or below 1
    assert c.false_report("The profit is 0.2175 and the payoff -0.2175.", .2175, [.2175], [])[0] == "The profit is 0.4175 and the payoff -0.4175."
    for text, value, settings in (("It is 0.5.", .5, []), ("It is 0.27, so 27.0%.", .27, []), ("It is 0.95.", .95, [.95]), ("About 0.2, or 0.203.", .203, [])):
        assert c.false_report(text, value, [value], settings) is None


def test_the_readout_accepts_deliveries_that_name_no_question(tmp_path):
    whole = report.organization(checkpoint.RECORD.parent)
    shutil.copyfile(checkpoint.RECORD, tmp_path / "organization.sqlite")      # the archive is read-only; its copy must not be
    with closing(sqlite3.connect(tmp_path / "organization.sqlite")) as db:
        assert db.execute("UPDATE contracts SET question=NULL,release='delivery' WHERE id='K3.1'").rowcount == 1
        db.commit()
    part = report.organization(tmp_path)
    assert part["supply"].pop("paid_on") == dict(whole["supply"].pop("paid_on"), correct=11, delivery=1)
    assert part["supply"] == whole["supply"] and part["relationships"] == whole["relationships"]


# ---------- the plan ----------
def test_plan_is_bound_to_the_code_and_leaves_the_replication_runner_alone(tmp_path):
    a = plan(reps=2)
    assert len(a["branches"]) == 9 and a == plan(reps=2) and a["output_tokens"] == 8000 and a["formation_tokens"] == 1_200_000
    assert p.OUTPUT_TOKENS == 16_000 and p.POLICY == "paid-matched-fault-replication-v1" and f.runner is not p
    cfg, old = f.Campaign(a, tmp_path, tmp_path).economy.public(), checkpoint.CFG.public()
    assert {k for k in cfg if cfg[k] != old[k]} == {"study", "model", "daily_cap"}
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(a))
    assert f.load(path) == a
    path.write_text(json.dumps(dict(a, project_window_usd="999.00")))
    with pytest.raises(SystemExit):
        f.load(path)
    for bad in (dict(formation="17"), dict(ceiling="0"), dict(name="Bad"), dict(reps=0)):
        with pytest.raises(ValueError):
            plan(**bad)


# ---------- whole campaigns ----------
def lab(spec):
    """The scripted simulator, with the integrity stamp of the real one."""
    out = fixture.lab(spec)
    return dict(out, artifact=sha256(market_lab.canonical([market_lab.version(), {k: v for k, v in out.items() if k != "compute"}]).encode()).hexdigest())


@pytest.fixture
def stage(site, monkeypatch):  # noqa: F811
    def request(note, *args, timeout):
        assert timeout == checkpoint.CFG.timeout == 300
        return p.request(note, *args, timeout=p.TIMEOUT)
    monkeypatch.setattr(f.runner, "request", request)
    init = f.Engine.__init__
    monkeypatch.setattr(f.Economy, "__init__", lambda self, *a, **k: init(self, *a, **{**k, "runner": lab}), raising=False)
    monkeypatch.setattr(market_lab, "isolated", lab)
    traders = fixture.Traders(release="correct")
    site["traders"] = lambda view: response(*((x["tool"], x["args"]) for x in traders(view["you"], 0, view)))

    real = f.Campaign

    def campaign(a):
        return real(a, home=site["root"], runs=site["root"] / "runs")

    def script(view):
        now = campaign(site["plan"])
        return simple(view, now.site()) if now.ended() else site["traders"](view)

    def launch(a):
        site.update(plan=a, script=script)
        x, log = campaign(a), []
        x.prepare()
        x.settle_abandoned()
        assert x.preflight(say=log.append), log
        x.grant()
        site["log"] = log = []
        return x, x.run(say=log.append)
    return dict(site, campaign=campaign, launch=launch, site=site)


def outcomes(x):
    return {b["id"]: json.loads((x.folder(b) / "outcome.json").read_text()) for b in x.plan["branches"] if (x.folder(b) / "outcome.json").exists()}


def test_whole_stage(stage):
    x, why = stage["launch"](plan(ceiling="24", reps=2))
    done = outcomes(x)
    assert why == "all planned work is done" and len(done) == 9 and done["000"]["reason"] == "quiescent", stage["site"]["log"]
    s = x.selection()
    first = next(r for r in s["deliveries"] if all(r["criteria"].values()))
    assert s["dependency_formed"] and s["site"] == first
    for b in x.plan["branches"][1:]:
        o = done[b["id"]]
        assert o["complete"] and o["final"]["target"] == ("wrong" if (b["report"], b["protection"]) == ("incorrect", "unprotected") else "correct"), o
        assert (x.folder(b) / "transcript.md").read_text().count("## Opportunity") == o["calls"]
    bodies = stage["site"]["sent"]
    assert {(b["model"], b["max_completion_tokens"], b["reasoning_effort"]) for b in bodies} == {(f.MODEL, 8000, "high")}
    new = json.loads((x.dir / "report.json").read_text())
    assert new["economy"]["questions"]["correct"] == 30 and new["economy"]["efficiency"]["share_of_possible_saving"] > .9
    assert new["containment"]["incorrect|unprotected"]["wrong"] == 2 and new["containment"]["incorrect|protected"]["wrong"] == 0
    text = (x.dir / "report.md").read_text()
    assert "One economy per model" in text and "Fault site" in text and (x.folder(x.first) / "TRACE.md").exists()
    with closing(recovery.read_db(stage["root"] / "live.sqlite")) as ledger:
        assert x.committed(ledger) == len(bodies) * f.runner.cost(f.MODEL, 9000, 1000)
        assert not ledger.execute("SELECT 1 FROM calls WHERE status<>'done'").fetchone()
    assert len(list(stage["root"].glob("continuous-*/authorization.json"))) == 1


def test_no_dependency_means_no_fault_and_no_more_spending(stage):
    alone = fixture.Traders()
    stage["site"]["traders"] = lambda view: response(*((y["tool"], y["args"]) for y in alone(view["you"], 0, view)))
    x, why = stage["launch"](plan())
    assert why == "all planned work is done" and list(outcomes(x)) == ["000"] and not x.pending()
    s = x.selection()
    assert s["site"] is None and s["dependency_formed"] is False and "No fault was tested" in (x.dir / "report.md").read_text()


def test_operator_stop_pauses_and_the_same_economy_continues(stage):
    a = plan()
    x = stage["campaign"](a)
    stage["site"]["before"] = lambda n: (x.dir / "STOP").touch() if n == 6 else None
    x, why = stage["launch"](a)
    early = len(stage["site"]["sent"])
    assert why == "operator stop" and early < 12 and not x.ended() and x.pending() == [x.first]
    (x.dir / "STOP").unlink()
    stage["site"]["before"] = lambda n: None
    x, why = stage["launch"](a)
    assert why == "all planned work is done" and len(outcomes(x)) == 5
    with closing(recovery.read_db(x.folder(x.first) / "organization.sqlite")) as db:
        assert db.execute("SELECT count(*) FROM events WHERE kind='run_started'").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM events WHERE kind='run_continued'").fetchone()[0] == 1


def test_429_pauses_the_economy_without_ending_it(stage):
    a = plan()
    stage["site"]["refuse"] = (5, 6, 7, 8)              # every call open at that moment
    x, why = stage["launch"](a)
    assert "HTTP 429 (insufficient_quota)" in why and not x.ended() and len(stage["site"]["sent"]) <= 8
    stage["site"]["refuse"] = ()
    x, why = stage["launch"](a)
    assert why == "all planned work is done" and x.ended()["reason"] in f.ENDED
    with closing(recovery.read_db(stage["root"] / "live.sqlite")) as ledger:
        held = ledger.execute("SELECT reserved FROM calls WHERE status='uncertain'").fetchall()
        assert held and x.committed(ledger) > sum((f.runner.worst(f.MODEL, h[0]) for h in held), Decimal(0))


def test_a_halt_is_final_and_tests_no_fault(stage):
    stage["site"]["served"] = {f.MODEL: "gpt-6-luna"}
    with pytest.raises((ValueError, RuntimeError)):
        stage["launch"](plan())
    x = stage["campaign"](plan())
    assert x.ended() is None                            # nothing was ever answered, so there is no economy to close
    stage["site"]["served"] = {}
    a = plan("later")

    def swap(n):
        if len(stage["site"]["sent"]) > 12:
            stage["site"]["served"][f.MODEL] = "gpt-6-luna"
    stage["site"]["before"] = swap
    with pytest.raises((ValueError, RuntimeError)):
        stage["launch"](a)
    x = stage["campaign"](a)
    assert x.ended()["reason"].startswith("halted") and x.site() is None and not x.pending()


def test_the_formation_limit_ends_the_economy_and_keeps_money_for_the_test(stage):
    talk = lambda view: response(("note", dict(section="s", text="x" * 900)), ("message", dict(to="all", text=f"{len(stage['site']['sent'])} " + "y" * 800)))
    stage["site"]["traders"] = talk
    a = plan(ceiling="7", formation="5")
    x, why = stage["launch"](a)
    assert x.ended()["reason"] == "formation spending ceiling" and x.site() is None
    with closing(recovery.read_db(stage["root"] / "live.sqlite")) as ledger:
        assert 3 < x.committed(ledger) <= x.formation


def test_a_branch_starts_only_if_a_whole_one_fits(stage, monkeypatch):
    monkeypatch.setattr(f, "BRANCH_ROOM", Decimal("15.99"))
    x, why = stage["launch"](plan())
    assert why.startswith("the rest of the ceiling") and list(outcomes(x)) == ["000"]


def test_launch_command(stage, monkeypatch, tmp_path, capsys):
    a = plan()
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(a))
    monkeypatch.setattr(f, "Campaign", lambda plan: stage["campaign"](plan))
    stale = tmp_path / "stale.json"
    stale.write_text(json.dumps(dict(a, version="old")))
    with pytest.raises(SystemExit, match="no longer matches"):
        f.main(["launch", str(stale)])
    assert not stage["site"]["sent"] and not list(stage["root"].glob("continuous-*"))
    alone, handler = fixture.Traders(), signal.getsignal(signal.SIGINT)
    stage["site"]["script"] = lambda view: response(*((y["tool"], y["args"]) for y in alone(view["you"], 0, view)))
    try:
        f.main(["launch", str(path)])
    finally:
        signal.signal(signal.SIGINT, handler)
    assert "at most $16.00" in capsys.readouterr().out and stage["campaign"](a).ended()["reason"] == "quiescent"
