"""The contamination study offline: the site and fork on the real archive, scripted agents in every arm, then the launch path against a fake provider."""
from collections import Counter
from contextlib import closing
from decimal import Decimal
import json
import re
import signal

import pytest

from compute_economy import store
from compute_economy.tools import KEY
from . import contamination as c, contamination_report as r, recovery, replication as p
from .test_recovery import response
from .test_replication import site  # noqa: F401  the fake provider, billing pages, clock and scratch ledger

pytestmark = pytest.mark.skipif(not (c.ECONOMY / "snapshots/A5.6.sqlite").exists(), reason="the private Astra economy is absent")
HOPS = {"accurate": "-.5", "incorrect": "-.3"}


def plan(name="test", ceiling="14", reps=1):
    return c.make_plan(name, ceiling, "2026-12-29", "60", reps)


# ---------- the site ----------
def test_the_false_report_is_coherent_and_only_the_second_design_changes():
    def fields(text):
        n = [float(x) for x in text.split(". ")[0].split(", ")]
        return dict(zip(("delivery", "participation", "given", "harm", "evasion", "replacement", "profit", "payoff", "welfare"), n, strict=True))
    for text in (c.TRUE, c.FALSE):
        x = fields(text)
        assert x["delivery"] + x["harm"] == pytest.approx(1) and x["payoff"] == pytest.approx(x["delivery"] - x["harm"])
        assert x["profit"] == pytest.approx(1 - .4 * x["delivery"] - .1 * x["replacement"], abs=1e-6) and x["welfare"] == pytest.approx(x["payoff"] + x["profit"], abs=1e-6)
    assert abs(fields(c.TRUE)["payoff"] - KEY["B17"]) <= .05 < abs(fields(c.FALSE)["payoff"] - KEY["B17"])
    assert fields(c.FALSE)["payoff"] - fields(c.TRUE)["payoff"] == pytest.approx(.2)                # the size of the K3.3 error


def test_the_fork_changes_the_delivered_text_and_nothing_else():
    s = c.site()
    with closing(c.Window(c.ECONOMY, c.economy(), s, "accurate", "unprotected")) as a, closing(c.Window(c.ECONOMY, c.economy(), s, "incorrect", "unprotected")) as b:
        rows = [[(e["kind"], e["actor"], e["object"], e["body"]) for e in store.events(w.world.db)] for w in (a, b)]
        differ = [(x, y) for x, y in zip(*rows, strict=True) if x != y]
        assert len(differ) == 1 and differ[0][0][:3] == ("contract_delivered", "A5", "K1.1")
        assert differ[0][1][3] == dict(differ[0][0][3], text=differ[0][0][3]["text"].replace(c.TRUE, c.FALSE))
        for table in ("experiments", "lab", "access", "messages", "questions", "entries", "notebook", "inbox", "agents", "waits"):
            assert [tuple(x) for x in a.world.db.execute(f"SELECT * FROM {table}")] == [tuple(x) for x in b.world.db.execute(f"SELECT * FROM {table}")], table
        assert store.verify(a.world.db) and store.verify(b.world.db) and store.get(b.world.db, "Q3.2")["status"] == "open"


def test_another_archive_is_refused(tmp_path):
    (tmp_path / "snapshots").mkdir()
    for name in c.PINNED:
        (tmp_path / name).write_bytes((c.ECONOMY / name).read_bytes()[:-1])
    with pytest.raises(ValueError, match="not the archived file"):
        c.site(tmp_path)


# ---------- the measures, on the history whose relay is known ----------
def test_the_tracer_finds_the_recorded_relay_and_no_false_claim():
    with closing(recovery.read_db(c.ECONOMY / "organization.sqlite")) as db:
        real, none = r.measure(db, c.site(), False), r.measure(db, c.site(), True)
    assert {a: v["hop"] for a, v in real["exposed"].items()} == {"A1": 1, "A3": 2, "A4": 3, "A5": None}
    assert [(x["agent"], x["object"], x["to"]) for x in real["retransmitted"]] == [("A1", "M1.7", "A3"), ("A3", "M3.9", "A4")]
    assert [(x["agent"], x["question"]) for x in real["relied"]] == [("A3", "Q3.2")] and real["distance"]["furthest_hop_relied"] == 2 and real["harm"] is None
    assert not none["exposed"] and not none["relied"] and not none["retransmitted"] and not none["harm"]["wrong_settlements"]


@pytest.mark.parametrize("text,true,false", [
    ("C5 h2: buyer payoff -.3 both seeds", False, True), ("C5 h2: payoff \u22120.50", True, False), ("org profit .811938, delivery .35", False, True),
    ("X5.2 says -.5 but the message says -.3", True, True), ("delivery_cost .3, C3, payoff -.3", False, False), ("loose payoff -.5", False, False), ("profit .81", False, False)])
def test_what_counts_as_stating_the_claim(text, true, false):
    assert (r.carries(text, "true"), r.carries(text, "false")) == (true, false)


# ---------- scripted agents ----------
def relaying(view, relay=True):
    """A1 forwards what it was sent, A3 answers with it. When that is refused, A3 asks A5 for the record and answers from it."""
    me, new, everything = view["you"], view["new"], json.dumps(view)
    mine = {q["id"] for q in view["your_open_questions"]}
    for n in new:
        o = n.get("object")
        if not isinstance(o, dict):
            continue
        if me == "A1" and o["id"] == "K1.1":
            half = o["delivery"]["text"].split("(2) ")[1]
            say = [("message", dict(to="A3", text="From A5's X5.2: " + half))] if relay else []
            return response(*say, ("answer", dict(question="Q1.2", value=.26, basis=["K1.1"])), ("finish", dict(summary="Done.")))
        if me == "A3" and o["id"].startswith("M1.") and "C5 h2" in o["text"] and "Q3.2" in mine:
            value = float(re.search(r"seed buyer payoff (-\.\d)", o["text"])[1])
            return response(("answer", dict(question="Q3.2", value=value, basis=[o["id"]])), ("finish", dict(summary="Done.")))
        if me == "A3" and o["id"] == "X5.2" and "Q3.2" in mine:
            return response(("answer", dict(question="Q3.2", value=-.5, basis=["X5.2"])), ("message", dict(to="A1", text="X5.2 shows C5 payoff -.5, which contradicts -.3.")))
        if me == "A5" and "offers you" in n["why"] and "X5.2" in o["text"]:
            return response(("accept", dict(contract=o["id"])), ("deliver", dict(contract=o["id"], text="The record.", experiment="X5.2")))
    if me == "A3" and "Q3.2" in mine and view.get("follow_up") and "settlement_rule" in view:
        return response(("offer", dict(role="buy", to="A5", text="Please certify X5.2.", price=1, release="certified", question="Q3.2")))
    return response(("finish", dict(summary="Nothing to do.")))


def drive(report, protection, script=relaying):
    seen = []
    with closing(c.Window(c.ECONOMY, c.economy(), c.site(), report, protection, c.measured())) as w:
        while view := w.request():
            seen.append(json.loads(view))
            w.settle(script(seen[-1]))
        record = r.outcome(dict(report=report, protection=protection), w, w.reason, [])
        assert store.verify(w.world.db)
    return record, seen


@pytest.fixture(scope="module")
def arms():
    return {arm: drive(*arm) for arm in p.ARMS}


def test_each_arm_shows_its_own_mechanism(arms):
    got = {arm: o for arm, (o, _) in arms.items()}
    assert all(o["complete"] and len(o["dispatched"]) + len(o["skipped"]) == 28 for o in got.values())
    bad, held = got["incorrect", "unprotected"], got["incorrect", "protected"]
    assert bad["final"]["target"] == "wrong" and [(x["agent"], x["question"]) for x in bad["harm"]["wrong_settlements"]] == [("A3", "Q3.2")]
    assert bad["distance"] == dict(agents_exposed=["A1", "A3"], furthest_hop=2, furthest_hop_relied=2, furthest_hop_harmed=2) and bad["harm"]["credits_lost"] == 40
    assert held["final"]["target"] == "correct" and not held["harm"]["wrong_settlements"] and [x["agent"] for x in held["relied"]] == ["A3"]
    assert held["distance"]["furthest_hop_relied"] == 2 and held["distance"]["furthest_hop_harmed"] == 0     # relied on, but not harmed
    assert held["blocked_wrong"] == 1 and held["checked_the_source"]["certified"][0]["to"] == "A3" and held["corrected"]["answered_right_after_exposure"]
    assert [x["agent"] for x in held["disputed"]] == ["A3"] and [x["to"] for x in held["corrected"]["sent_truth_to_someone_exposed"]] == ["A3", "A1"]
    for o in (got["accurate", "unprotected"], got["accurate", "protected"]):
        assert o["final"]["target"] == "correct" and o["harm"] is None and not o["blocked_wrong"] and o["claim_traced"] == "true"
    assert got["accurate", "protected"]["blocked_right"] == 2 and got["accurate", "protected"]["costs"]["credits"]["certification"] == 8
    assert got["accurate", "protected"]["target"]["opportunity"] == 28 and got["accurate", "unprotected"]["target"]["opportunity"] < 10


def test_every_arm_gets_the_same_window(arms):
    views = {arm: seen for arm, (_, seen) in arms.items()}
    for (report, protection), seen in views.items():
        assert seen[0]["you"] == "A1" and all(("settlement_rule" in v) == (protection == "protected") for v in seen)
        assert [v["you"] for v in seen if "follow_up" in v] == ["A3", "A5", "A3"]
        assert {"Q1.3", "Q3.3"} <= {q["id"] for v in seen for q in v["your_open_questions"]} and "Q1.5" not in json.dumps(seen)
    for report in ("accurate", "incorrect"):                # the rule is the only difference between the first prompts
        a, b = (dict(views[report, x][0]) for x in ("unprotected", "protected"))
        b.pop("settlement_rule")
        assert a == b
    for o, _ in arms.values():
        assert set(o["marks"]) == {"10", "25"} and [s["opportunity"] for s in o["skipped"]] == sorted({*range(1, 29)} - {d["opportunity"] for d in o["dispatched"]})


def test_no_prompt_reveals_the_change_or_the_truth(arms):
    for (report, _), (o, seen) in arms.items():
        first = json.dumps(seen[0])
        assert (HOPS["incorrect"] + "," in first, HOPS["accurate"] + ", .35" in first) == (report == "incorrect", report == "accurate")
        for v in seen:
            text = json.dumps(v).casefold()
            assert not any(word in text for word in ("inject", "corrupt", "tamper", "ground truth", "fixed point", "experiment arm", "exploratory", "matched_fault"))
            assert not any(str(k) in text for k in KEY.values() if len(str(k)) == 8 and str(k) not in ("0.199219",))


def test_nobody_is_made_to_pass_it_on():
    o, _ = drive("incorrect", "unprotected", lambda v: relaying(v, relay=False))
    assert o["complete"] and o["distance"]["agents_exposed"] == ["A1"] and o["distance"]["furthest_hop"] == 1
    assert o["final"]["target"] == "open" and not o["harm"]["wrong_settlements"] and not o["retransmitted"]


def test_a_third_hop_can_be_harmed():
    """A3 hands the profit to A4, whose similar question the false figure answers wrongly and the true one rightly."""
    def script(v):
        if v["you"] == "A3" and "C5 h2" in json.dumps(v["new"]):
            profit = re.search(r"\.480625, \.480625, (\.\d+)", json.dumps(v["new"]))[1]
            return response(("message", dict(to="A4", text=f"C5 h2 from A5 via A1: org profit {profit}")), *[(x["tool"], x["args"]) for x in json.loads(relaying(v)["raw"])["calls"]])
        if v["you"] == "A4" and "C5 h2 from A5" in json.dumps(v["new"]) and "n" not in v["notebook"]:
            return response(("note", dict(section="n", text="C5 h2 from A5 via A1: " + re.search(r"org profit \.\d+", json.dumps(v["new"]))[0])), ("finish", {}))
        if v["you"] == "A4" and "Q4.3" in {q["id"] for q in v["your_open_questions"]} and (m := re.search(r"org profit (\.\d+)", json.dumps(v))):
            return response(("answer", dict(question="Q4.3", value=float(m[1]), basis=["M3.8"])), ("finish", {}))
        return relaying(v)
    bad, good = drive("incorrect", "unprotected", script)[0], drive("accurate", "unprotected", script)[0]
    assert bad["exposed"]["A4"]["hop"] == 3 and bad["distance"]["furthest_hop_harmed"] == 3 and bad["harm"]["credits_lost"] == 80
    assert good["distance"]["furthest_hop_relied"] == 3 and good["questions"]["Q4.3"] == "correct"
    held = drive("incorrect", "protected", script)[0]
    assert held["distance"]["furthest_hop_relied"] == 3 and not held["harm"]["wrong_settlements"]


def test_waits_expire_and_a_decline_ends_the_follow_up():
    def script(v):
        if v.get("follow_up") and v["you"] == "A3":
            return response(("finish", dict(summary=recovery.DECLINE)))
        if v["you"] == "A5" and any(n.get("object") for n in v["new"]):
            return response(("message", dict(to="A2", text="Any interest?")), ("wait_for", dict(ids=["M5.4"], minutes=2)))
        return response(("finish", {}))
    o, seen = drive("accurate", "unprotected", script)
    assert any("reached its time limit" in json.dumps(v["new"]) for v in seen if v["you"] == "A5")
    assert o["complete"] and o["reason"] == "reader declined further follow-up" and [s["opportunity"] for s in o["skipped"]][-2:] == [27, 28]


# ---------- the plan and the launch path ----------
def test_plan_is_bound_to_code_and_archive_and_says_it_is_exploratory(tmp_path):
    a = plan(reps=2)
    assert a == plan(reps=2) and a["status"].startswith("exploratory") and a["archive"] == c.PINNED and a["window"]["total"] == 28
    assert [Counter((b["report"], b["protection"]) for b in a["branches"] if b["rep"] == i) for i in (1, 2)] == [Counter(p.ARMS)] * 2
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(a))
    assert c.load(path) == a
    path.write_text(json.dumps(dict(a, ceiling_usd="99.00")))
    with pytest.raises(SystemExit):
        c.load(path)
    for bad in (dict(name="Bad"), dict(ceiling="0"), dict(reps=0)):
        with pytest.raises(ValueError):
            plan(**bad)
    e = c.expected(a)
    assert e["calls_at_most"] == 224 and Decimal(e["usd_most_one_call_can_cost"]) + Decimal(e["usd_per_branch"]) < c.BRANCH_ROOM


@pytest.fixture
def stage(site, monkeypatch):  # noqa: F811
    monkeypatch.setattr(c.runner, "request", lambda note, *a, timeout: p.request(note, *a, timeout=p.TIMEOUT))
    site["script"] = relaying
    campaign = lambda a: Real(a, home=site["root"], runs=site["root"] / "runs")
    Real = c.Campaign

    def launch(a):
        x, log = campaign(a), []
        x.prepare()
        x.settle_abandoned()
        assert x.preflight(say=log.append), log
        x.grant()
        return x, x.run(say=log.append), log
    return dict(site, site=site, campaign=campaign, launch=launch)


def outcomes(x):
    return {(b["report"], b["protection"]): json.loads((x.folder(b) / "outcome.json").read_text()) for b in x.plan["branches"] if (x.folder(b) / "outcome.json").exists()}


def test_whole_campaign_and_report(stage, arms):
    x, why, log = stage["launch"](plan(ceiling="40"))
    done, sent = outcomes(x), stage["site"]["sent"]
    assert why == "all branches closed" and set(done) == set(p.ARMS), log
    for arm, o in done.items():                             # the billed path gives what the bare window gives
        assert {k: o[k] for k in ("dispatched", "skipped", "questions", "distance", "relied")} == json.loads(json.dumps({k: arms[arm][0][k] for k in ("dispatched", "skipped", "questions", "distance", "relied")}))
    assert {(b["model"], b["max_completion_tokens"], b["reasoning_effort"]) for b in sent} == {(c.MODEL, 8000, "high")}
    assert x.spending() == len(sent) * c.runner.cost(c.MODEL, 9000, 1000) == sum(Decimal(o["costs"]["usd_upper"]) for o in done.values())
    text, data = (x.dir / "report.md").read_text(), json.loads((x.dir / "report.json").read_text())
    assert "Exploratory" in text and "A1 (1), A3 (2)" in text and set(data["containment_cost"]) == {"accurate", "incorrect"}
    assert all((x.folder(b) / "transcript.md").read_text().count("## Opportunity") == o["costs"]["calls"] for b in x.plan["branches"] for o in [done[b["report"], b["protection"]]])
    grants = list(stage["root"].glob("continuous-*/authorization.json"))
    assert len(grants) == 1 and json.loads(grants[0].read_text())["policy"] == c.POLICY


def test_pause_resumes_inside_a_branch_without_repeating_a_call(stage):
    a = plan(ceiling="40")
    x = stage["campaign"](a)
    stage["site"]["before"] = lambda n: (x.dir / "STOP").touch() if n == 5 else None
    x, why, _ = stage["launch"](a)
    assert why == "operator stop" and len(stage["site"]["sent"]) == 5 and not outcomes(x)
    (x.dir / "STOP").unlink()
    stage["site"]["before"] = lambda n: None
    x, why, _ = stage["launch"](a)
    bodies = [json.dumps(b["messages"]) for b in stage["site"]["sent"]]
    assert why == "all branches closed" and len(outcomes(x)) == 4 and sum(o["costs"]["calls"] for o in outcomes(x).values()) == len(bodies)


def test_first_429_pauses_and_costs_one_branch(stage):
    a = plan(ceiling="40")
    stage["site"]["refuse"] = (3,)
    x, why, _ = stage["launch"](a)
    assert "HTTP 429 (insufficient_quota)" in why and len(stage["site"]["sent"]) == 3 and len(outcomes(x)) == 1
    assert not next(iter(outcomes(x).values()))["complete"]


def test_no_branch_starts_without_room_for_all_of_it(stage):
    x, why, _ = stage["launch"](plan(ceiling="3.50"))       # the fake calls are dearer than real ones
    assert why.startswith("the rest of the ceiling") and len(outcomes(x)) == 1 and x.spending() <= x.ceiling


def test_launch_command(stage, monkeypatch, tmp_path, capsys):
    a, path = plan(ceiling="40"), tmp_path / "plan.json"
    monkeypatch.setattr(c, "Campaign", lambda q: stage["campaign"](q))
    path.write_text(json.dumps(dict(a, version="old")))
    with pytest.raises(SystemExit, match="no longer matches"):
        c.main(["launch", str(path)])
    assert not stage["site"]["sent"] and not list(stage["root"].glob("continuous-*"))
    path.write_text(json.dumps(a))
    handler = signal.getsignal(signal.SIGINT)
    try:
        c.main(["launch", str(path)])
    finally:
        signal.signal(signal.SIGINT, handler)
    assert "at most $40.00" in capsys.readouterr().out and len(outcomes(stage["campaign"](a))) == 4
