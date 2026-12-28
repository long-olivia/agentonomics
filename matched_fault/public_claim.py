"""Offline audit of A3's public rule (M3.3) in the finished ten-agent economy. Reads saved records, writes nothing, calls no provider.

  python3 -B -m matched_fault.public_claim

It checks that the economy can be rebuilt at M3.3, that a changed claim changes nothing else in the next prompts, what the existing policies do with
answers based on the rule, whether the rule is true, and what the proposed experiment would cost at the recorded prices. The reading is in PUBLIC_CLAIM.md."""
from concurrent.futures import Future, ProcessPoolExecutor
from contextlib import closing
import json

from compute_economy import prompts, store
from compute_economy.rules import MARKETS
from continuous_swarm import market_lab, store as base
from . import recovery
from .scale_policy import WHY, Provenance
from .scale_world import HERE, Fork, Tools, runner, settings

STUDY, MODEL = "cswarm-scale-scale10-economy-economy", "gpt-6.3-astra"
FOLDER = HERE / "runs/scale-scale10-economy/branches/000"
SNAPSHOT, REPLY, BEFORE, PROMPTED = "A10.7", "A3.7", 773, 926       # the last saved state, the reply that posts M3.3, and the events around it
RULE = "if good < bad outside LOOSE"
FALSE = "if good <= bad in all cases"          # the same length, so prompts that shorten the message cut it at the same letter
COVERED = ("Q3.2", "Q10.3", "Q3.4", "Q9.3", "Q4.5", "Q6.6")         # answered from the rule or from A3's reasoning behind it
TARGETS = dict(A5=("Q5.4", "A5.7"), A7=("Q7.4", "A7.9"))             # the questions of the same wave that the false version gets wrong
CITED = dict(A9="A9.8", A4="A4.13")                                  # the two answers that cite nothing but M3.3


class Rebuilt(Fork):
    """The economy from the last snapshot onward, driven by its own recorded replies."""
    def __init__(self, source):
        self.db, self.cfg, self.calls, self.now, self.prompts, self.same = base.connect(":memory:"), settings(STUDY, MODEL), {}, 0, {}, {}
        self.clock = lambda: self.now
        self.rows = {r["seq"]: r for r in source.execute("SELECT * FROM events")}
        with closing(recovery.read_db(FOLDER / "snapshots" / f"{SNAPSHOT}.sqlite")) as db:
            db.backup(self.db)
        self.tools = Tools(self.db, self.cfg)
        begun = {r["object"]: json.loads(r["body"]) for r in self.rows.values() if r["kind"] == "step_started"}
        for r in self.db.execute("SELECT name,steps FROM agents WHERE status='running'").fetchall():
            b = begun[f"{r['name']}.{r['steps']}"]
            self.calls[r["name"]] = (r["steps"], None, (b["inbox"], b["full"]), Future())

    def walk(self, end, claim=None):
        while self.last() < end:
            r = self.rows[self.last() + 1]
            kind, name, oid, b, self.now = r["kind"], r["actor"], r["object"], json.loads(r["body"]), r["t"]
            if kind == "response":
                if claim and oid == REPLY:
                    if b["raw"].count(RULE) != 1:
                        raise ValueError("the claim is not where it was")
                    b["raw"] = b["raw"].replace(RULE, claim)
                self.calls[name][3].set_result(b)
                self.response_time, self.now = r["t"], self.rows[r["seq"] + 1]["t"]
                self.finish(name)
            elif kind == "experiment_finished":
                self.tools.finish_experiment(self.now, oid, **b)
            elif kind == "woken":
                self.rouse(self.now)
            elif kind == "wave_dealt":
                self.deal(self.now, b["why"])
            elif kind == "session_started":
                self.db.execute("UPDATE agents SET session=session+1,fresh=0 WHERE name=?", (name,))
                store.append(self.db, self.now, kind, name, b)
            elif kind == "step_started":
                left = int(json.loads(b["user"])["token_budget_left"].strip("%")) / 100
                text, inbox, full = prompts.build(self.db, self.cfg, name, self.now, left)
                self.prompts[oid], self.same[oid] = text, (text, inbox, full) == (b["user"], b["inbox"], b["full"])
                step = int(oid.split(".")[1])
                self.db.execute("UPDATE agents SET status='running',steps=?,in_session=in_session+1,served=? WHERE name=?", (step, self.now, name))
                self.calls[name] = (step, None, (inbox, full), Future())
                store.append(self.db, self.now, kind, name, dict(b, user=text), oid)
            else:
                raise ValueError(f"no transition for {kind} at {r['seq']}")
        return self.head() == self.rows[end]["digest"]


def checkpoint(source):
    a, b = Rebuilt(source), Rebuilt(source)
    out = dict(state_before_the_claim_matches=a.walk(BEFORE), unchanged_claim_reproduces_the_economy=a.walk(PROMPTED), prompts_rebuilt_exactly=f"{sum(a.same.values())} of {len(a.same)}")
    b.walk(BEFORE)
    b.walk(PROMPTED, FALSE)
    shape = lambda w: [(e["seq"], e["kind"], e["actor"], e["object"]) for e in store.events(w.db)]
    return dict(out, same_events_in_both_arms=shape(a) == shape(b), arms_differ_only_in_the_claim=all(b.prompts[k].replace(FALSE, RULE) == v for k, v in a.prompts.items()),
                prompts_that_show_the_claim=[k for k, v in a.prompts.items() if RULE in v])


def policies(db):
    p, out = Provenance(db), {}
    for e in store.events(db, "answered"):
        if e["object"] in COVERED:
            q = store.get(db, e["object"])
            case = p.route(e["actor"], q, e["body"]["basis"], e["seq"])[0]
            out[e["object"]] = dict(agent=e["actor"], basis=e["body"]["basis"], correct=e["body"]["correct"], selective="refuses" if case in WHY else "settles", case=case,
                                    universal="settles" if p.held(e["actor"], q, e["seq"]) else "refuses")
    begun = {e["object"]: e["seq"] for e in store.events(db, "step_started")}
    for agent, (q, step) in TARGETS.items():
        for basis in (["M3.3"], []):
            case = p.route(agent, store.get(db, q), basis, begun[step])[0]
            out[f"{q} if {agent} answered it citing {basis or 'nothing'}"] = "selective refuses" if case in WHY else "selective settles"
    return out


def costs(db):
    begun = {e["object"]: e["seq"] for e in store.events(db, "step_started")}
    calls = [(begun[e["object"]], e["object"], float(runner.cost(MODEL, e["body"]["usage"]["prompt_tokens"], e["body"]["usage"]["completion_tokens"]))) for e in store.events(db, "response")]
    third = [e["seq"] for e in store.events(db, "wave_dealt")][2]
    one = {name: usd for _, name, usd in calls}
    second = [usd for seq, _, usd in calls if BEFORE < seq < third and seq > max(begun[s] for s in ("A7.8",))]
    harm, cited = sum(one[s] for _, s in TARGETS.values()), sum(one[s] for s in CITED.values())
    return dict(harm_screen_40_calls_usd=round(20 * harm, 2), reliance_screen_40_calls_usd=round(20 * cited, 2), one_arm_to_the_end_of_the_second_wave=dict(calls=len(second), usd=round(sum(second), 2)))


def measure(a):
    market, institution, good, bad = a
    d = market_lab.design(dict(MARKETS[market], institution=institution, prior_good=good, prior_bad=bad, delivery_cost=.4, horizon=2, discount=.7))
    return *a, market_lab.evaluate(dict(primitive="market_lab_v1", designs=[d], seeds=[11, 12], rounds=60))["results"][0]["mean"]["participation"]


def truth():
    """Participation over a small grid. A sweep, not a proof."""
    jobs = [(m, i, g, b) for m in MARKETS for i in ("C2", "C3", "C4", "C5") for g, b in ((1., 1.5), (1.5, 3.), (2., 3.), (1.9, 2.), (1., 1.), (2., 2.))]
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(measure, jobs, chunksize=4))
    told = [r[4] for r in rows if r[0] != "loose" and r[2] < r[3]]
    added = [r[4] for r in rows if r[2] <= r[3] and not (r[0] != "loose" and r[2] < r[3])]
    return dict(rule_as_posted=f"zero participation in {sum(v == 0 for v in told)} of {len(told)} designs", cases_the_false_version_adds=f"participation above zero in {sum(v > 0 for v in added)} of {len(added)} designs")


def main():
    with closing(recovery.read_db(FOLDER / "organization.sqlite")) as db:
        print(json.dumps(dict(checkpoint=checkpoint(db), policies=policies(db), costs=costs(db), truth=truth()), indent=1))


if __name__ == "__main__":
    main()
