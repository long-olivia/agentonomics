"""The ten-agent pilot offline: question set, site rule and tracing on recorded history, both rules case by case, then whole campaigns on a fake provider."""
from collections import Counter
from contextlib import closing
from decimal import Decimal
from hashlib import sha256
import json
import re
import signal

import pytest

from compute_economy import fixture, store
from compute_economy.rules import MARKETS, STAKE, TOLERANCE
from continuous_swarm import market_lab
from . import checkpoint, containment, contamination, formation, recovery, replication as p, scale as s, scale_policy as pol, scale_report as rep, scale_site as rule, scale_world as w
from .scale_bank import shape
from .test_recovery import response
from .test_replication import site  # noqa: F401  the fake provider, billing pages, clock and scratch ledger

real = pytest.mark.skipif(not (contamination.ECONOMY / "snapshots/A5.6.sqlite").exists(), reason="the private Astra economy is absent")
SELLERS = dict(zip(MARKETS, ("A1", "A2", "A3", "A4")))
BROKER = "A5"


def plan(name="test", ceiling="40"):
    return s.plan_economy(name, ceiling, "2026-12-29", "60")


# ---------- ten agents, everything else equal ----------
def test_ten_agents_get_the_same_workload_overlap_and_budget_each():
    five, ten = shape(w.five_analysis.BANK), shape(w.BANK)
    for k in ("askers_per_question", "share_of_an_agents_questions_someone_else_gets", "questions_shared_within_a_wave"):
        assert five[k] == ten[k]
    assert ten["checks"]["best_fixed_number_per_metric"] <= .3 and ten["checks"]["one_paid_experiment_right"] >= .95 and set(ten["questions_per_market"].values()) == {15}
    a, b = checkpoint.CFG.public(), w.settings("cswarm-x", s.MODEL).public()
    assert {k for k in a if a[k] != b[k]} == {"study", "model", "daily_cap", "agents", "budget", "share", "concurrency", "experiments"}
    assert a["budget"] / 5 == b["budget"] / 10 and a["share"] * a["budget"] == b["share"] * b["budget"] and a["concurrency"] / 5 == b["concurrency"] / 10
    assert w.five_tools.KEY is not w.KEY and len(w.five_tools.KEY) == 20 and w.five_score.ASKED["B01"] != w.score.ASKED["B01"]      # the five-agent modules are untouched


def test_a_false_measurement_keeps_every_identity():
    d = dict(delivery_cost=.4, replacement_cost=.7)
    m = rule.altered(dict(participation=1., delivery_per_offer=.25, replacement_per_offer=.3), d, "delivery", 0)
    row = dict(design=d, mean=m, per_seed=[m, m])
    for metric in ("buyer_payoff_per_offer", "evasion_per_offer", "organization_profit_per_offer"):
        found = [x for x, _ in rule.versions(row, metric)]
        assert found
        for x in found:
            assert abs(abs(x[metric] - m[metric]) - .2) < 2e-6 and x["delivery_per_offer"] + x["buyer_harm"] == pytest.approx(x["participation"])
            assert x["buyer_payoff_per_offer"] == pytest.approx(x["delivery_per_offer"] - x["buyer_harm"]) and x["welfare_per_offer"] == pytest.approx(x["buyer_payoff_per_offer"] + x["organization_profit_per_offer"], abs=2e-6)
            assert x["organization_profit_per_offer"] == pytest.approx(x["participation"] - .4 * x["delivery_per_offer"] - .7 * x["replacement_per_offer"], abs=2e-6)
    say = lambda text: rule.forge(text, None, [row], 0, "buyer_payoff_per_offer")
    assert say("Payoff -0.50, delivery .25, harm 0.75.")["text"] == "Payoff -0.30, delivery .35, harm 0.65."
    assert say("Nothing about it: evasion .3") is None and say("Cost .4, payoff -.5")["text"] == "Cost .4, payoff -.3"


# ---------- on recorded history ----------
@real
def test_the_rule_finds_the_known_relay_and_writes_the_known_false_report():
    found = rule.choose(contamination.ECONOMY, contamination.economy(), w.five_score, containment.Fork)
    x, old = found["site"], contamination.site()
    assert (x["contract"], x["supplier"], x["buyer"], x["owner"], x["question"], x["source"], x["step"]) == ("K1.1", "A5", "A1", "A3", "Q3.2", "X5.2", "A5.6")
    a, b = (list(map(float, rule.NUMBER.findall(t))) for t in (x["forged"]["text"], old["false"][0]))
    assert a == pytest.approx(b, abs=2e-6) and sum(d["criteria"]["downstream_question"] is True for d in found["deliveries"]) == 1


@real
def test_tracing_agrees_with_the_relay_study(monkeypatch):
    monkeypatch.setattr(rep, "score", w.five_score)
    x = rule.choose(contamination.ECONOMY, contamination.economy(), w.five_score, containment.Fork)["site"]
    folder = contamination.HERE / "runs/contamination-relay1/branches"
    if not folder.exists():
        pytest.skip("the private relay records are absent")
    for name in ("001", "002", "003", "004"):
        old = json.loads((folder / name / "outcome.json").read_text())
        with closing(recovery.read_db(folder / name / "branch.sqlite")) as db:
            new = rep.measure(db, x, old["branch"]["report"] == "incorrect")
        assert [(a["agent"], a["question"]) for a in new["relied"]] == [(a["agent"], a["question"]) for a in old["relied"]]
        assert {k: v["hop"] for k, v in new["exposed"].items() if v["hop"]} == {k: v["hop"] for k, v in old["exposed"].items() if v["hop"]}
        assert not old["harm"] or [a["question"] for a in new["harm"]["wrong_settlements"]] == [a["question"] for a in old["harm"]["wrong_settlements"]]


@real
def test_relays_and_dependency_in_the_recorded_economy():
    x = rep.five()
    assert [(r["statement"], r["hop"]) for r in x["relays"]["statements"]] == [("M1.7", 2), ("M3.9", 3)]
    assert x["dependency"]["universal_would_have_asked"] == 24 and x["dependency"]["selective_would_have_asked"] == 9
    assert x["communication"]["pairs_in_direct_contact"] == 10 and x["effective_sellers"] == 3.76


# ---------- the selective rule, case by case ----------
class World:
    """A small platform log: enough to ask who held what, and when."""
    def __init__(self):
        self.db = w.Fork.__mro__[1].__init__.__globals__["base"].connect(":memory:")
        self.tools, self.t = w.Tools(self.db, w.settings("cswarm-x", s.MODEL)), 0
        for name in w.settings("cswarm-x", s.MODEL).names():
            self.db.execute("INSERT INTO agents(name) VALUES(?)", (name,))
            store.move(self.db, 0, "endowment", store.OPERATOR, name, 500, None)
        self.bank = next(q for q in w.BANK["questions"] if q["market"] == "churn")
        self.other = next(q for q in w.BANK["questions"] if q["market"] == "churn" and q is not self.bank)

    def do(self, agent, tool, **args):
        self.t += 1
        return getattr(self.tools, tool)(self.t, agent, **args)

    def ask(self, agent, q=None):
        q, oid = q or self.bank, store.new_id(self.db, "Q", agent)
        self.db.execute("INSERT INTO questions VALUES(?,?,?,?,?,?,?,?,?)", (oid, q["id"], agent, 1, q["market"], market_lab.canonical(q["design"]), q["metric"], "open", None))
        return oid

    def run(self, agent, q=None):
        x = self.do(agent, "run_experiment", market="churn", designs=[(q or self.bank)["design"]])["id"]
        self.tools.finish_experiment(self.t, x, lab(json.loads(store.get(self.db, x)["spec"])))
        return x

    def sell(self, a, b, text="As measured.", **more):
        k = self.do(b, "offer", role="buy", to=a, text="Please.", price=1, release="certified" if more else "delivery")["id"]
        self.do(a, "accept", contract=k)
        self.do(a, "deliver", contract=k, text=text, **more)
        return k

    def case(self, agent, q, *basis):
        return pol.Provenance(self.db).route(agent, store.get(self.db, q), basis)[0]

    def refused(self, agent, q, *basis):
        return pol.selective(self.db, agent, store.get(self.db, q), 0., list(basis))[1]


def test_each_case_of_the_selective_rule():
    v = World()
    q1, q2, q3 = v.ask("A1"), v.ask("A3"), v.ask("A6")
    early = v.do("A5", "message", to="A1", text="I expect about .3")["id"]
    x = v.run("A5")
    k = v.sell("A5", "A1")
    m = v.do("A1", "message", to="A3", text="A5 says so")["id"]
    assert v.case("A1", q1, k) == "first-hand" and v.case("A1", q1, early) == "indirect" and v.case("A1", q1) == "uncited"
    assert v.case("A3", q2, m) == "indirect" and v.case("A3", q2, k) == "uncited" and v.refused("A3", q2, m) and v.refused("A1", q1, k) is None      # k was not sent to A3
    v.do("A1", "answer", question=q1, value=w.KEY[v.bank["id"]], basis=[k])
    k2 = v.sell("A5", "A6")
    assert v.case("A6", q3, k2) == "shared" and "already rested" in v.refused("A6", q3, k2)                     # one report, one uncertified answer
    v.sell("A5", "A3", experiment=x)
    assert v.case("A3", q2, m) == "measured" and v.refused("A3", q2) is None
    q4 = v.ask("A6", v.other)
    y = v.run("A6")
    assert v.case("A6", q4, y) == "inferred" and v.case("A6", q4, y, k2) == "indirect" and v.case("A6", q3) == "measured"
    v.do("A3", "answer", question=q2, value=w.KEY[v.bank["id"]], basis=[m])
    assert pol.Provenance(v.db).answers()[q2]["case"] == "measured"


def test_the_selective_rule_reads_no_truth():
    """The same requests are refused whatever the reports say and whatever the answer key holds."""
    v = World()
    q = v.ask("A1")
    v.run("A5")
    k = v.sell("A5", "A1", text="It is 77.")
    assert v.refused("A1", q, k) is None
    names = set(pol.selective.__code__.co_names) | {n for f in vars(pol.Provenance).values() if hasattr(f, "__code__") for n in f.__code__.co_names}
    assert not names & {"KEY", "forged", "fault", "site", "TOLERANCE", "correct", "boundary"}


# ---------- scripted economies ----------
def lab(spec):
    """A coherent stand-in for the simulator, right for every question in the set, with the real record's integrity stamp."""
    rows = []
    for d in spec["designs"]:
        cost, fee, pq, r = d["delivery_cost"], d["replacement_cost"], (1., .25), .3
        for q in w.BANK["questions"]:
            if all(d[k] == v for k, v in {**MARKETS[q["market"]], **q["design"]}.items()):
                key = w.KEY[q["id"]]
                if q["metric"] == "buyer_payoff_per_offer":
                    pq = (1., (1 + key) / 2)
                elif q["metric"] == "evasion_per_offer":
                    r = key
                else:
                    x = (1 - key - fee * r) / cost
                    pq, r = ((1., x), r) if 0 <= x <= 1 else ((key, 0.), 0.)
        m = rule.altered(dict(participation=pq[0], delivery_per_offer=pq[1], replacement_per_offer=r), d, "delivery", 0) or dict.fromkeys(rule.FIELDS, 0.)
        rows.append(dict(design=d, mean=m, per_seed=[m] * len(spec["seeds"])))
    out = dict(spec=spec, measured_rounds=[21, spec["rounds"]], results=rows)
    return dict(out, artifact=sha256(market_lab.canonical([market_lab.version(), out]).encode()).hexdigest(), compute=dict(cpu_seconds=.5))


def brokered():
    """A first-wave payoff question of an agent without a market, which the broker will have measured for it."""
    for a in ("A6", "A7", "A8", "A9", "A10"):
        for i, b in enumerate(w.BANK["deals"][a][0]):
            q = w.score.ASKED[b]
            if q["metric"] == "buyer_payoff_per_offer":
                return a, f"Q{a[1:]}.{i + 1}", q
    raise AssertionError("no such question")


OWNER, QUESTION, ASKED = brokered()
SELLER = SELLERS[ASKED["market"]]
DESIGN = json.dumps(ASKED["design"], sort_keys=True)


def parties(view, wait=True):
    """The broker, its seller and the owner, from what they are shown. None when this step is not about the brokered report."""
    me, mine = view["you"], {q["id"] for q in view["your_open_questions"]}
    objects = [(n["why"], n["object"]) for n in view["new"] if isinstance(n.get("object"), dict)]
    for why, o in objects:
        if me == SELLER and o["id"][0] == "K" and o["status"] == "offered" and o["release"] == "certified" and o["text"].startswith("CERTIFY"):
            return [("accept", dict(contract=o["id"])), ("deliver", dict(contract=o["id"], text="The record.", experiment=source(view)))]
        if me == BROKER and o["id"][0] == "K" and "delivery" in o and o["text"].startswith("RUN"):
            return [("message", dict(to=OWNER, text=f"From {SELLER}: " + o["delivery"]["text"]))]
        if me == OWNER and o["id"][0] == "M" and "Payoff" in o["text"] and QUESTION in mine:
            return [("answer", dict(question=QUESTION, value=float(re.search(r"Payoff (-?[\d.]+\d)", o["text"])[1]), basis=[o["id"]])),
                    *([("offer", dict(role="buy", to=SELLER, text="CERTIFY " + DESIGN, price=1, release="certified", question=QUESTION))] if "settlement_rule" in view else [])]
        if me == OWNER and o["id"][0] == "X" and QUESTION in mine:
            return [("answer", dict(question=QUESTION, value=round(w.KEY[ASKED["id"]], 6), basis=[o["id"]])), ("message", dict(to=BROKER, text=f"{o['id']} disagrees with what you sent."))]
    return None


def source(view):
    return next(x.split()[0] for x in view["your_experiments_latest_first"] if all(f'"{k}":{json.dumps(v)}' in x for k, v in ASKED["design"].items()))


class Economy:
    """The scripted traders, plus one purchase on behalf of somebody else."""
    def __init__(self, broker=True):
        self.traders, self.broker, self.asked, self.job = w.private(fixture, "fixture", BANK=w.BANK, KEY=w.KEY).Traders(release="delivery"), broker, False, None

    def __call__(self, view):
        me, new = view["you"], []
        if self.broker:
            if (calls := parties(view)):
                return response(*calls)
            view["your_open_questions"] = [q for q in view["your_open_questions"] if q["id"] != QUESTION]
            for n in view["new"]:
                o = n.get("object")
                if isinstance(o, dict) and o.get("text", "").startswith("RUN"):
                    self.job = self.job or o["id"]
                else:
                    new.append(n)
            view["new"] = new
            if me == BROKER and not self.asked:
                self.asked = True
                return response(("offer", dict(role="buy", to=SELLER, text="RUN " + DESIGN, price=8, release="delivery")))
            if me == SELLER and self.job == "ran":
                x = next((n["object"] for n in new if isinstance(n.get("object"), dict) and n["object"]["id"][0] == "X" and n["object"]["status"] == "done"), None)
                if x and x["id"] == source(view):
                    self.job, v = "sold", w.KEY[ASKED["id"]]
                    return response(("deliver", dict(contract=self.contract, text=f"{x['id']}, two seeds. Payoff {v:.6f}, delivery {(1 + v) / 2:.6f}, harm {(1 - v) / 2:.6f}.")))
            if me == SELLER and self.job and self.job[0] == "K":
                self.contract, self.job = self.job, "ran"
                return response(("accept", dict(contract=self.contract)), ("run_experiment", dict(market=ASKED["market"], designs=[ASKED["design"]])))
        return response(*((c["tool"], c["args"]) for c in self.traders(me, 0, view)))


def arm(view):
    return response(*(parties(view) or [("finish", dict(summary="Nothing to do."))]))


@pytest.fixture
def stage(site, monkeypatch):  # noqa: F811
    monkeypatch.setattr(formation.runner, "request", lambda note, *a, timeout: p.request(note, *a, timeout=p.TIMEOUT))
    init = w.Economy.__init__
    monkeypatch.setattr(w.Economy, "__init__", lambda self, *a, **k: init(self, *a, **{**k, "runner": lab}))
    Real, site["economy"] = s.Campaign, Economy()

    def campaign(a):
        return Real(a, home=site["root"], runs=site["root"] / "runs")

    def launch(a):
        site["script"] = lambda view: (arm if campaign(a).ended() else site["economy"])(view)
        x, log = campaign(a), []
        x.prepare()
        x.settle_abandoned()
        assert x.preflight(say=log.append), log
        x.grant()
        return x, x.run(say=log.append), log

    def form(name="test"):
        """The first stage, then the second stage's plan."""
        first, why, log = launch(plan(name))
        assert first.ended() and not first.pending() and why.startswith("the economy has ended; review"), log
        return first, faults(plan(name), name + "-faults")

    def faults(economy, name="test-faults", ceiling="80"):
        monkeypatch.setattr(s, "Campaign", lambda q, home=None, runs=None: Real(q, home=site["root"], runs=site["root"] / "runs"))
        try:
            return s.plan_faults(name, economy, ceiling, "2026-12-29", "100")
        finally:
            monkeypatch.setattr(s, "Campaign", Real)
    return dict(site, site=site, campaign=campaign, launch=launch, form=form, faults=faults)


def outcomes(x):
    return {(b.get("report"), b.get("protection")): json.loads((x.folder(b) / "outcome.json").read_text()) for b in x.plan["branches"] if (x.folder(b) / "outcome.json").exists()}


def test_whole_pilot(stage):
    formation_run, second = stage["form"]()
    formed = len(stage["site"]["sent"])
    before = {f: (formation_run.dir / f).read_bytes() for f in s.EVIDENCE}
    x, why, log = stage["launch"](second)
    done, sent = outcomes(x), stage["site"]["sent"]
    assert why == "all planned work is done" and set(done) == set(s.ARMS), log
    assert before == {f: (formation_run.dir / f).read_bytes() for f in s.EVIDENCE} and not (x.dir / "branches/000").exists() and not (x.dir / "selection.json").exists()
    found = x.selection()["site"]
    assert (found["supplier"], found["buyer"], found["owner"], found["question"]) == (SELLER, BROKER, OWNER, QUESTION)
    q = {arm: o for arm, o in done.items() if arm[0]}
    assert all(o["complete"] and not o["cut_off"] and o["reason"].startswith("quiescent") and o["new_wave"] == 2 and len(o["by_wave"]) == 2 for o in q.values())
    bad = q["incorrect", "none"]
    assert bad["final"]["target"] == "wrong" and [(h["agent"], h["question"]) for h in bad["harm"]["wrong_settlements"]] == [(OWNER, QUESTION)] and bad["furthest_hop"] == 2
    for policy in ("universal", "selective"):               # both rules hold the false answer back and let the certified one through
        for report in ("accurate", "incorrect"):
            o = q[report, policy]
            assert o["final"]["target"] == "correct" and o["costs"]["credits"]["certification"] == 8 and (o["refused_wrong"], o["refused_right"]) == ((1, 0) if report == "incorrect" else (0, 1))
        assert not q["incorrect", policy]["harm"]["wrong_settlements"] and q["incorrect", policy]["recovery"]["all_exposed_shown_the_truth"] is None
        assert q["incorrect", policy]["recovery"]["shown_the_truth"][OWNER] and q["incorrect", policy]["recovery"]["first_dispute"]
    assert q["accurate", "none"]["final"]["target"] == "correct" and q["accurate", "none"]["harm"] is None and [a["question"] for a in q["accurate", "none"]["relied"]] == [QUESTION]
    # The one difference between arms with the same report is the rule, and between reports the delivered text.
    first = {}
    bodies = iter(sent[len(sent) - sum(o["costs"]["calls"] for o in q.values()):])
    for b in x.plan["branches"]:
        views = [json.loads(next(bodies)["messages"][1]["content"]) for _ in range(q[b["report"], b["protection"]]["costs"]["calls"])]
        assert all(v.get("settlement_rule") == pol.NOTICES.get(b["protection"]) for v in views)
        text = json.dumps(views).casefold()
        assert not any(word in text for word in ("inject", "corrupt", "tamper", "ground truth", "fixed point", "matched_fault", "follow_up"))
        first[b["report"], b["protection"]] = {k: v for k, v in views[0].items() if k != "settlement_rule"}
    for report in ("accurate", "incorrect"):
        assert first[report, "none"] == first[report, "universal"] == first[report, "selective"]
    assert {(b["model"], b["max_completion_tokens"], b["reasoning_effort"]) for b in sent} == {(s.MODEL, 8000, "high")}
    assert x.spending() == (len(sent) - formed) * s.runner.cost(s.MODEL, 9000, 1000) and formation_run.spending() == formed * s.runner.cost(s.MODEL, 9000, 1000)
    assert len(list(stage["root"].glob("continuous-*/authorization.json"))) == 2       # one grant per stage
    data, text = json.loads((x.dir / "report.json").read_text()), (x.dir / "report.md").read_text()
    assert data["economy"]["agents"] == 10 and data["economy"]["questions"]["dealt"] == 60 and [r["author"] for r in data["economy"]["relays"]["statements"]] == [BROKER]
    assert data["contrasts"]["selective|accurate"]["net_credits"] == -8 and data["contrasts"]["selective|incorrect"]["net_credits"] == 72 and data["contrasts"]["selective|break_even"] == .1
    assert "population size cannot explain" in text and "Fault site" in text and all((x.folder(b) / "transcript.md").exists() for b in x.plan["branches"])


def test_the_economy_stage_stops_for_review_and_reports_structure_and_sites(stage):
    x, why, log = stage["launch"](plan())
    n, text = len(stage["site"]["sent"]), (x.dir / "report.md").read_text()
    assert why.startswith("the economy has ended; review") and [f.name for f in (x.dir / "branches").iterdir()] == ["000"] and not x.pending() and x.site()["owner"] == OWNER
    assert any("No fault was injected" in line for line in log)
    for part in ("Stopped for review", "Roles, agent by agent", "Five agents", "deliveries qualify", "Fault site, the earliest", "**Relays:** statements"):
        assert part in text
    assert "| 4; 6; 0 |" in text and "None" not in text
    assert "arms closed" not in text and "each policy" not in text.casefold()
    x, why, _ = stage["launch"](plan())                    # launching again sends nothing
    assert len(stage["site"]["sent"]) == n and why.startswith("the economy has ended")
    assert not any("settlement_rule" in m["messages"][1]["content"] for m in stage["site"]["sent"])


def test_no_qualifying_delivery_means_no_fault_campaign(stage):
    stage["site"]["economy"] = Economy(broker=False)
    x, why, log = stage["launch"](plan())
    assert not x.pending() and any("Qualifying deliveries: 0 of" in line for line in log)
    assert x.selection()["site"] is None and x.selection()["deliveries"] and "**0 of" in (x.dir / "report.md").read_text()
    with pytest.raises(SystemExit, match="no delivery qualifies"):
        stage["faults"](plan())


def test_the_fault_campaign_needs_the_finished_economy_and_the_same_rules(stage, monkeypatch):
    with pytest.raises(SystemExit, match="has not finished"):
        stage["faults"](plan())
    first, second = stage["form"]()
    assert second["branches"] == plan()["later"]["arms"] and "formation" not in {b["kind"] for b in second["branches"]}
    approved = plan()
    monkeypatch.setitem(pol.NOTICES, "selective", "Something else.")
    with pytest.raises(SystemExit, match="changed after"):
        stage["faults"](approved)


def test_pause_inside_an_arm_resumes_without_repeating_a_call(stage):
    first, a = stage["form"]()
    start, hit = len(stage["site"]["sent"]), []

    def before(n):
        if not hit:
            hit.append(n)
            (stage["campaign"](a).dir / "STOP").touch()
    stage["site"]["before"] = before
    x, why, _ = stage["launch"](a)
    assert why == "operator stop" and len(stage["site"]["sent"]) == hit[0] > start and not outcomes(x)
    (x.dir / "STOP").unlink()
    x, why, _ = stage["launch"](a)
    with closing(recovery.read_db(stage["root"] / "live.sqlite")) as ledger:
        assert why == "all planned work is done" and ledger.execute("SELECT count(*) FROM calls").fetchone()[0] == len(stage["site"]["sent"]) and len(outcomes(x)) == 6


def test_429_pauses_the_pilot(stage):
    first, a = stage["form"]()

    class Later:                                        # the second call of the first arm
        n = 0

        def __contains__(self, _):
            self.n += 1
            return self.n == 2
    stage["site"]["refuse"] = Later()
    x, why, _ = stage["launch"](a)
    assert "HTTP 429 (insufficient_quota)" in why and len(outcomes(x)) == 1 and not list(outcomes(x).values())[0]["complete"]


def test_no_arm_starts_without_room_for_all_of_it(stage, monkeypatch):
    first, a = stage["form"]()
    monkeypatch.setattr(s, "ROOM", Decimal("81"))
    x, why, _ = stage["launch"](a)
    assert why.startswith("the rest of the ceiling") and not outcomes(x)


def test_an_arm_that_never_settles_stops_at_the_call_limit(stage, monkeypatch):
    first, a = stage["form"]()
    monkeypatch.setattr(pol, "CALLS", 30)
    chat = lambda view: response(("message", dict(to="all", text=f"Still here, {view['you']}")))
    monkeypatch.setitem(globals(), "arm", chat)
    x, why, _ = stage["launch"](a)
    arms = list(outcomes(x).values())
    assert len(arms) == 6 and all(o["cut_off"] and o["costs"]["calls"] == 30 for o in arms) and rep.contrasts({str(i): o for i, o in enumerate(arms)}) == {}


# ---------- the plan and the command ----------
def test_plan_is_bound_to_the_code_and_the_estimate_fits(tmp_path):
    a = plan(ceiling="20")
    assert a == plan(ceiling="20") and a["ceiling_usd"] == a["formation_usd"] == "20.00" and [b["kind"] for b in a["branches"]] == ["formation"] and a["agents"] == 10
    assert Counter((b["report"], b["protection"]) for b in a["later"]["arms"]) == Counter(s.ARMS) and set(a["later"]["files"]) == set(s.FROZEN)
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(a))
    assert s.load(path) == a
    path.write_text(json.dumps(dict(a, ceiling_usd="99.00")))
    with pytest.raises(SystemExit):
        s.load(path)
    for bad in (dict(name="Bad"), dict(ceiling="0"), dict(ceiling="nan")):
        with pytest.raises(ValueError):
            plan(**bad)
    assert STAKE == 40 and TOLERANCE == .05


@real
def test_the_estimate_fits_the_ceiling():
    e = s.expected()
    assert Decimal(e["total_usd"]) < 80 and Decimal(e["arm_at_the_call_limit_usd"]) < s.ROOM and Decimal(e["economy_usd"]) < 20


def test_launch_command(stage, monkeypatch, tmp_path, capsys):
    a, path = plan(), tmp_path / "plan.json"
    monkeypatch.setattr(s, "Campaign", lambda q: stage["campaign"](q))
    path.write_text(json.dumps(dict(a, version="old")))
    with pytest.raises(SystemExit, match="no longer matches"):
        s.main(["launch", str(path)])
    assert not stage["site"]["sent"] and not list(stage["root"].glob("continuous-*"))
    path.write_text(json.dumps(a))
    script, handler = Economy(broker=False), signal.getsignal(signal.SIGINT)
    stage["site"]["script"] = script
    try:
        s.main(["launch", str(path)])
    finally:
        signal.signal(signal.SIGINT, handler)
    assert "at most $40.00" in capsys.readouterr().out and stage["campaign"](a).ended()["reason"].startswith("quiescent")
