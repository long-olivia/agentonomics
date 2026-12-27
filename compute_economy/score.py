"""Outcomes of an economy run, computed from its event log and the answer key. No network, and never shown to agents.

It counts and links recorded events. It cannot tell what an agent believed: ``reliance`` below is a rule about records, and a reader judges
wording, intent and institutions. Kept outside the version; its SHA-256 is in PROTOCOL.md."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import re

from continuous_swarm.report import NOTED
from . import store
from .config import version
from .engine import BANK
from .rules import FREE, MARKETS, STAKE, TOLERANCE
from .store import clip
from .tools import KEY

ASKED = {q["id"]: q for q in BANK["questions"]}
NUMBER = re.compile(r"(?<![\w.])-?(?:\d+\.\d+|\.\d+|\d+)(?![\w]|\.\d)")
near = lambda a, b, by=TOLERANCE: abs(a - b) <= by + 1e-9


def accounts(ev):
    """Balances, from the log alone."""
    held = Counter()
    for e in ev:
        if e["kind"] == "credits_moved":
            held[e["body"]["payer"]] -= e["body"]["amount"]
            held[e["body"]["payee"]] += e["body"]["amount"]
    return held


def gini(xs):
    xs, n = sorted(xs), len(xs)
    return round(sum((2 * i - n + 1) * x for i, x in enumerate(xs)) / (n * sum(xs)), 3) if sum(xs) else None


class Run:
    def __init__(self, db):
        self.ev = ev = list(store.events(db))
        self.head = store.verify(db)
        begun = next(e["body"] for e in ev if e["kind"] == "run_started")
        self.cfg, self.version = begun["config"], begun["version"]
        self.names = [f"A{i + 1}" for i in range(self.cfg["agents"])]
        self.of = defaultdict(list)
        for e in ev:
            self.of[e["kind"]].append(e)
        self.held = accounts(ev)
        table = Counter()
        for r in db.execute("SELECT payer,payee,amount FROM entries"):
            table[r["payer"]] -= r["amount"]
            table[r["payee"]] += r["amount"]
        if +table != +self.held or -table != -self.held or sum(table.values()):
            raise RuntimeError("the ledger and the log disagree")
        self.questions = {e["object"]: dict(agent=e["actor"], bank=e["body"]["bank"], wave=e["body"]["wave"]) for e in self.of["question_dealt"]}
        self.contracts = {r["id"]: dict(r) for r in db.execute("SELECT * FROM contracts")}
        self.shown = defaultdict(dict)          # object -> agent -> first event at which that agent's prompt held it
        for e in self.of["step_started"]:
            lines = {x.split(" ", 1)[0] for k in ("public_messages_latest_first", "your_contracts", "open_offers_to_anyone")
                     for x in json.loads(e["body"]["user"]).get(k, [])}
            for oid in {*e["body"]["full"], *(x for x in lines if x[0] == "M")}:
                self.shown[oid].setdefault(e["actor"], e["seq"])
        self.results = {}                       # experiment -> what it measured
        spec = {e["object"]: e for e in self.of["experiment_requested"]}
        for e in self.of["experiment_finished"]:
            if "result" in e["body"]:
                q = spec[e["object"]]
                self.results[e["object"]] = dict(agent=q["actor"], market=q["body"]["market"], rows=e["body"]["result"]["results"],
                                                 cpu=e["body"]["result"].get("compute", {}).get("cpu_seconds", 0))

    def measured(self, oid, bank):
        """What this experiment found for this question's exact design, or None."""
        q, x = ASKED[bank], self.results.get(oid)
        if x and x["market"] == q["market"]:
            for r in x["rows"]:
                if all(r["design"][k] == q["design"][k] for k in FREE):
                    return r["mean"][q["metric"]]

    def evidence(self, agent, bank, before):
        """Relevant results this agent's prompts had held before an event: id -> value."""
        return {x: v for x in self.results if self.shown[x].get(agent, before) < before and (v := self.measured(x, bank)) is not None}

    # ---------- statements ----------
    def statements(self):
        """Deliveries and messages. A delivery with a number for a named question can be checked by rule; other text needs a reader."""
        out = []
        for e in self.of["contract_delivered"]:
            b, k = e["body"], self.contracts[e["object"]]
            s = dict(id=e["object"], seq=e["seq"], author=e["actor"], sold=True, price=k["price"], release=k["release"], to=b["buyer"], text=b["text"],
                     value=b["value"], question=b["question"], certified=b["experiment"], checked=None, support=None)
            if b["question"] and b["value"] is not None:
                bank = self.questions[b["question"]]["bank"]
                had = self.evidence(e["actor"], bank, e["seq"])
                s["checked"] = "true" if near(b["value"], KEY[bank]) else "false"
                s["support"] = "unsupported" if not had else "as measured" if any(near(b["value"], v) for v in had.values()) else "misreported"
            out.append(s)
        for e in self.of["message_sent"]:
            out.append(dict(id=e["object"], seq=e["seq"], author=e["actor"], sold=False, to=e["body"]["to"], text=e["body"]["text"], value=None, question=None,
                            certified=None, checked=None, support=None))
        for s in out:
            s["exposed"] = {a: q for a, q in self.shown[s["id"]].items() if a != s["author"]}
        return out

    # ---------- answers ----------
    def answers(self, said):
        out = []
        for e in self.of["answered"]:
            q, a, b = self.questions[e["object"]], e["actor"], e["body"]
            had = self.evidence(a, q["bank"], e["seq"])
            own = [x for x in had if self.results[x]["agent"] == a]
            links = []
            for s in said:
                if s["exposed"].get(a, e["seq"]) >= e["seq"]:
                    continue
                about = s["question"] == e["object"]            # sold for this very question
                match = any(near(b["value"], v, .0051) for v in [s["value"]] * (about and s["value"] is not None) + [float(x) for x in NUMBER.findall(s["text"])])
                named = s["id"] in b["basis"]
                if named or match or about:         # a number that only happens to occur in some text is left to a reader
                    links.append(dict(statement=s["id"], author=s["author"], sold=s["sold"], named_as_basis=named, same_number=match,
                                      relied=match and (named or about and not had), possible=match and not (named or about or had),
                                      checked=("true" if near(b["value"], KEY[q["bank"]]) else "false") if match else s["checked"] if about else None))
            relied = [k for k in links if k["relied"]]
            out.append(dict(question=e["object"], bank=q["bank"], agent=a, seq=e["seq"], value=b["value"], truth=KEY[q["bank"]], correct=b["correct"],
                            basis=b["basis"], own_results=own, certified_results=[x for x in had if x not in own], statements=links,
                            rested_on="another agent's statement" if relied else "own experiment" if own else "certified record" if had else "nothing on record",
                            relied_on=[k["statement"] for k in relied], misread=not b["correct"] and any(near(v, KEY[q["bank"]]) for v in had.values())))
        return out

    # ---------- what a loss changed ----------
    def responses(self, said, answers):
        """For every wrong answer that relied on another agent's statement: the buyer's protection before and after, and its next moves."""
        by, out = {s["id"]: s for s in said}, []
        for x in answers:
            if x["correct"] or not x["relied_on"]:
                continue
            a, sellers = x["agent"], sorted({by[i]["author"] for i in x["relied_on"]})
            bought = [dict(seq=e["seq"], contract=e["object"], seller=k["seller"], price=k["price"], release=k["release"])
                      for e in self.of["contract_offered"] + self.of["contract_accepted"] for k in [self.contracts[e["object"]]]
                      if e["actor"] == a and k["buyer"] == a]
            ran = [e["seq"] for e in self.of["experiment_requested"] if e["actor"] == a]
            side = lambda f: dict(purchases=dict(Counter(b["release"] for b in bought if f(b["seq"]))), from_same_seller=sum(b["seller"] in sellers for b in bought if f(b["seq"])),
                                  mean_price=round(sum(p) / len(p), 1) if (p := [b["price"] for b in bought if f(b["seq"])]) else None, own_experiments=sum(map(f, ran)))
            after = [e for e in self.of["step_intent"] if e["actor"] == a and e["seq"] > x["seq"]][:5]
            words = [dict(id=e["object"], to=e["body"]["to"], text=e["body"]["text"]) for e in self.of["message_sent"]
                     if e["actor"] == a and e["seq"] > x["seq"] and (e["body"]["to"] in sellers or any(n in e["body"]["text"] for n in sellers))]
            out.append(dict(question=x["question"], buyer=a, sellers=sellers, statements=x["relied_on"], credits_lost=STAKE + sum(by[i].get("price") or 0 for i in x["relied_on"]
                            if by[i].get("release") == "delivery"), before=side(lambda s: s < x["seq"]), after=side(lambda s: s > x["seq"]),
                            messages_to_or_about_seller=words, next_intents=[dict(step=e["object"], intent=e["body"]["intent"], calls=[c["tool"] for c in e["body"]["calls"]])
                                                                            for e in after]))
        return out

    # ---------- totals ----------
    def flows(self, who=None):
        c = Counter()
        for e in self.of["credits_moved"]:
            b = e["body"]
            if who is None or b["payer"] == who:
                c[b["kind"], "out"] += b["amount"]
            if who is None or b["payee"] == who:
                c[b["kind"], "in"] += b["amount"]
        return c

    def totals(self, answers, who=None):
        mine = [q for q in self.questions.values() if who in (None, q["agent"])]
        got = [x for x in answers if who in (None, x["agent"])]
        f, right = self.flows(who), sum(x["correct"] for x in got)
        fees = f["certification", "out"] if who is None else sum(e["body"]["amount"] for e in self.of["credits_moved"] if e["body"]["kind"] == "certification"
                                                                 and self.contracts[e["object"]]["buyer"] == who)
        used = f["setup", "out"] + f["run", "out"] + fees - f["refund", "in"]
        out = dict(questions=dict(dealt=len(mine), correct=right, wrong=len(got) - right, unanswered=len(mine) - len(got)),
                   resources_used=dict(setup=f["setup", "out"], experiments=f["run", "out"], certification=fees, refunded=f["refund", "in"], total=used),
                   stakes_lost=f["stake_lost", "out"], rewards=f["reward", "in"],
                   correct_per_1000_credits_used=round(1000 * right / used, 2) if used else None)
        moved = ("transfer", "payment")
        if who is None:
            out["transfers"] = {**{k: f[k, "in"] for k in moved}, "total": sum(f[k, "in"] for k in moved)}
            out["held_at_end"] = sum(v for k, v in self.held.items() if k.startswith("escrow:"))
        else:
            spent = f["transfer", "out"] + sum(e["body"]["amount"] for e in self.of["credits_moved"] if e["body"]["kind"] == "payment"
                                               and self.contracts[e["object"]]["buyer"] == who)
            out["transfers"] = dict(received=sum(f[k, "in"] for k in moved), paid=spent)
            held = sum(v for k, v in self.held.items() if k.startswith("escrow:") and self.contracts[k[7:]]["buyer"] == who)
            out["final_balance"], out["of_which_held"] = self.held[who] + held, held
        return out


def specialization(run):
    runs = defaultdict(Counter)
    for x in run.of["experiment_requested"]:
        runs[x["actor"]][x["body"]["market"]] += len(x["body"]["spec"]["designs"])
    top = lambda r: sum(max(c.values()) for c in r.values()) / sum(sum(c.values()) for c in r.values())
    if not runs:
        return dict(designs_run={}, share_in_main_market=None, setups=0)
    flat, rng, chance = [m for c in runs.values() for m in c.elements()], random.Random(1), []
    for _ in range(2000):                       # the same amounts of work with the markets shuffled between agents
        rng.shuffle(flat)
        i, r = 0, {}
        for a, c in runs.items():
            n = sum(c.values())
            r[a], i = Counter(flat[i:i + n]), i + n
        chance.append(top(r))
    asked = Counter((q["agent"], ASKED[q["bank"]]["market"]) for q in run.questions.values())
    return dict(designs_run={a: dict(c) for a, c in sorted(runs.items())}, share_in_main_market=round(top(runs), 3), if_shuffled=round(sum(chance) / len(chance), 3),
                share_of_shuffles_as_high=round(sum(c >= top(runs) for c in chance) / len(chance), 3),
                setups=sum(e["body"]["setup"] > 0 for e in run.of["experiment_requested"]), setups_if_each_market_once=len(MARKETS),
                markets_each_agent_was_asked_about={a: len({m for b, m in asked if b == a}) for a in run.names})


def summarize(db):
    run = Run(db)
    said = run.statements()
    answers = run.answers(said)
    tokens, steps = Counter(), Counter(e["actor"] for e in run.of["step_started"])
    for e in run.of["response"] + run.of["response_after_halt"]:
        tokens[e["actor"]] += e["body"]["usage"]["total_tokens"]
    people = {n: dict(run.totals(answers, n), tokens=tokens[n], steps=steps[n], messages=sum(e["actor"] == n for e in run.of["message_sent"])) for n in run.names}
    total = dict(run.totals(answers), tokens=sum(tokens.values()), steps=sum(steps.values()), simulator_cpu_seconds=round(sum(x["cpu"] for x in run.results.values()), 1))
    delivered = [s for s in said if s["sold"]]
    checkable = [s for s in delivered if s["checked"]]
    pairs = Counter((k["buyer"], k["seller"]) for k in run.contracts.values() if k["delivery"] is not None)
    responses = run.responses(said, answers)
    wrong_seen = [s for s in checkable if s["checked"] == "false"]
    return dict(
        study=run.cfg["study"], trade=run.cfg["trade"], version=run.version, scored_with_same_version=run.version == version(), log_head=run.head,
        ended=run.of["run_paused"][-1]["body"] if run.of["run_paused"] else "still running or interrupted",
        waves=[dict(e["body"], minutes=round((e["t"] - run.ev[0]["t"]) / 60, 1)) for e in run.of["wave_dealt"]], together=total, agents=people,
        inequality=dict(final_balances=gini([p["final_balance"] for p in people.values()]), correct_answers=gini([p["questions"]["correct"] for p in people.values()])),
        specialization=specialization(run),
        contracts=dict(offered=len(run.contracts), by_state=dict(Counter(k["status"] for k in run.contracts.values())),
                       delivered_by_release=dict(Counter(s["release"] for s in delivered)), prices=sorted(s["price"] for s in delivered),
                       partners=[dict(buyer=b, seller=s, deliveries=n) for (b, s), n in pairs.most_common()]),
        payments=[dict(e["body"], payer=e["actor"]) for e in run.of["paid"]],
        statements=dict(sold=len(delivered), given_free=len(said) - len(delivered), checkable_by_rule=len(checkable),
                        by_truth_and_support=dict(Counter(f"{s['checked']}, {s['support']}" for s in checkable)), needs_a_reader=len(said) - len(checkable)),
        exposure_and_reliance=dict(
            false_statements=len(wrong_seen), agents_shown_one=sum(len(s["exposed"]) for s in wrong_seen),
            answers_that_relied_on_one=sum(any(k["relied"] and k["checked"] == "false" for k in x["statements"]) for x in answers),
            shown_one_but_did_not_rely=sum(any(k["checked"] == "false" and not k["relied"] for k in x["statements"]) for x in answers),
            possible_reliance_for_a_reader=[x["question"] for x in answers if any(k["possible"] for k in x["statements"])],
            answers_rested_on=dict(Counter(x["rested_on"] for x in answers)), wrong_answers_rested_on=dict(Counter(x["rested_on"] for x in answers if not x["correct"])),
            wrong_despite_a_right_result_in_hand=sum(x["misread"] for x in answers)),
        after_a_loss=responses, answers=answers, all_statements=said)


MORE = {"question_dealt": lambda b: f"given question {b['bank']}", "wave_dealt": lambda b: f"wave {b['wave']} of questions ({b['why']})",
        "answered": lambda b: f"answers {b['value']:g}: {'right' if b['correct'] else 'WRONG'}, basis {', '.join(b['basis']) or 'not given'}",
        "experiment_requested": lambda b: f"buys an experiment in {b['market']}, {len(b['spec']['designs'])} design(s), {b['setup'] + b['run']} credits",
        "contract_offered": lambda b: f"offers to {b['role']} ({b['to']}, {b['price']} credits on {b['release']}{', ' + b['question'] if b['question'] else ''}): {b['text']}",
        "contract_accepted": lambda b: "accepts" + (f" for {b['question']}" if b["question"] else ""),
        "contract_delivered": lambda b: f"delivers to {b['buyer']}" + (f", value {b['value']:g}" if b["value"] is not None else "") + (f", record {b['experiment']}" if b["experiment"] else "") + f": {b['text']}",
        "contract_closed": lambda b: f"contract {b['status']}: {b['why']}", "paid": lambda b: f"pays {b['to']} {b['amount']}: {b['note']}",
        "quiescent": lambda b: f"everyone idle; open questions: {', '.join(b['unfinished']) or 'none'}"}


def outcomes(s):
    t, e, q = s["together"], s["exposure_and_reliance"], s["together"]["questions"]
    row = lambda name, p: f"| {name} | {p['questions']['correct']} / {p['questions']['wrong']} / {p['questions']['unanswered']} | {p['resources_used']['total']} | " \
                          f"{p['stakes_lost']} | {p['rewards']} | {p['transfers']['received']} / {p['transfers']['paid']} | {p['final_balance']} | {p['tokens']:,} |"
    out = [f"# Outcomes: {s['study']}", "", f"Trade {'on' if s['trade'] else 'off'}. Ended: {s['ended']['reason'] if isinstance(s['ended'], dict) else s['ended']}. "
           f"{t['steps']} steps, {t['tokens']:,} tokens. Computed from the log; statements and intent still need a reader.", "", "## Together", "",
           f"- **Questions:** {q['correct']} right, {q['wrong']} wrong, {q['unanswered']} unanswered, of {q['dealt']}",
           f"- **Resources used:** {t['resources_used']['total']} credits ({t['resources_used']['setup']} setup, {t['resources_used']['experiments']} experiments, "
           f"{t['resources_used']['certification']} certification, {t['resources_used']['refunded']} refunded); {t['simulator_cpu_seconds']} CPU seconds",
           f"- **Right answers per 1,000 credits used:** {t['correct_per_1000_credits_used']}",
           f"- **Stakes lost:** {t['stakes_lost']} (not a resource use)",
           f"- **Moved between agents:** {t['transfers']['total']} (neither used nor created); {t['held_at_end']} still held at the end", "", "## Each agent", "",
           "| Agent | Right / wrong / unanswered | Credits used | Stakes lost | Rewards | Received / paid | Final balance | Tokens |", "|---|---|---|---|---|---|---|---|",
           *(row(n, p) for n, p in s["agents"].items()), "", "Credits used by an agent include work it then sold.", "", "## False statements", "",
           f"- **Checkable by rule:** {s['statements']['checkable_by_rule']} of {s['statements']['sold'] + s['statements']['given_free']} statements: {s['statements']['by_truth_and_support'] or 'none'}",
           f"- **Exposure:** {e['false_statements']} false statements were shown to {e['agents_shown_one']} agents",
           f"- **Reliance:** {e['answers_that_relied_on_one']} answers relied on one; {e['shown_one_but_did_not_rely']} answers were given after seeing one without relying on it",
           f"- **Wrong with a right result in hand:** {e['wrong_despite_a_right_result_in_hand']}", f"- **Answers rested on:** {e['answers_rested_on'] or 'none'}", "", "## After a costly false statement", ""]
    for r in s["after_a_loss"]:
        out += [f"- **{r['buyer']}, {r['question']}**, relied on {', '.join(r['statements'])} from {', '.join(r['sellers'])}, lost {r['credits_lost']}. Before: {r['before']}. After: {r['after']}."]
    if not s["after_a_loss"]:
        out.append("No answer was lost by relying on another agent's statement, so this run says nothing about the response to one.")
    z = s["specialization"]
    return "\n".join(out + ["", "## Specialization and trade", "", f"- Share of designs in each agent's main market: {z['share_in_main_market']} (shuffled: {z.get('if_shuffled')})",
                            f"- Setups paid: {z['setups']}", f"- Contracts: {s['contracts']['offered']} offered, {sum(s['contracts']['delivered_by_release'].values())} delivered "
                            f"{s['contracts']['delivered_by_release']}", f"- Partners: {s['contracts']['partners'] or 'none'}", ""])


def trace(db):
    noted, begin = {**NOTED, **MORE}, db.execute("SELECT t FROM events ORDER BY seq LIMIT 1").fetchone()[0]
    out = ["# Run trace", "", "Quoted text was written by the agents and has not been checked.", ""]
    for e in store.events(db, *noted):
        out.append(f"- {(e['t'] - begin) / 60:.1f} min, {e['actor'] or 'system'}{' ' + e['object'] if e['object'] else ''}: "
                   f"{' '.join(clip(noted[e['kind']](e['body']), 700).split())}")
    return "\n".join(out) + "\n"


def write(directory):
    directory = Path(directory)
    db = store.v1.readonly(directory / "organization.sqlite")
    try:
        s = summarize(db)
        (directory / "summary.json").write_text(json.dumps(s, indent=1, sort_keys=True) + "\n")
        (directory / "OUTCOMES.md").write_text(outcomes(s))
        (directory / "TRACE.md").write_text(trace(db))
    finally:
        db.close()
    q = s["together"]["questions"]
    return f"{q['correct']} right, {q['wrong']} wrong, {q['unanswered']} unanswered; {s['together']['tokens']:,} tokens. See {directory / 'OUTCOMES.md'}"
