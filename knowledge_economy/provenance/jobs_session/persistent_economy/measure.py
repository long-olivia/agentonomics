"""What happened in a world, from its event log. Nothing here judges words: two readers write codes (CODEBOOK.md), and this checks them against
what agents did. An absence is reported as an absence."""
from collections import Counter, defaultdict
import json
import random

from . import rules as R, world
from .world import USED, OPERATOR

ACTS = dict(run="site_run", file="site_filed", give="energy_given", lend="tool_given", lock="lock_made", build="tool_built", improve="field_improved",
            message="message_sent", page="shared_page_written", rest="rested")
NEAR, DAYS = 2, 3                       # days between the two halves of an exchange; days that make anything recurring
KINDS = ("rule", "promise")


class Record:
    def __init__(self, db):
        self.events = list(world.events(db))
        self.names = list(R.NAMES[:self.events[0]["body"]["config"]["agents"]])
        self.days = max(e["body"]["day"] for e in self.events if "day" in e["body"])
        self.by = defaultdict(list)
        for e in self.events:
            self.by[e["kind"]].append(e)


# ---------- transfers and exchanges ----------
def transfers(rec):
    """Everything one agent let another have: gifts of energy, tools handed over and locks that were paid."""
    out = [dict(day=e["body"]["day"], giver=e["actor"], to=e["body"]["to"], energy=e["body"].get("amount", 0), what="energy" if k == "energy_given" else "tool", seq=e["seq"])
           for k in ("energy_given", "tool_given") for e in rec.by[k]]
    out += [dict(day=e["body"]["day"], giver=e["body"]["giver"], to=e["body"]["taker"], energy=e["body"]["amount"], what="lock", seq=e["seq"]) for e in rec.by["lock_closed"] if e["body"]["paid"]]
    return sorted(out, key=lambda x: x["seq"])


def exchanges(moves):
    """A transfer answered by one in the other direction within two days. Each transfer is used once, oldest first."""
    used, out = set(), []
    for i, a in enumerate(moves):
        if i in used:
            continue
        for j in range(i + 1, len(moves)):
            b = moves[j]
            if j not in used and (b["giver"], b["to"]) == (a["to"], a["giver"]) and b["day"] - a["day"] <= NEAR:
                used |= {i, j}
                out.append(dict(pair=tuple(sorted((a["giver"], a["to"]))), day=b["day"], first=a, second=b))
                break
    return out


def recurring(moves):
    ex, one = defaultdict(set), defaultdict(set)
    for x in exchanges(moves):
        ex[x["pair"]].add(x["day"])
    for m in moves:
        one[m["giver"], m["to"]].add(m["day"])
    return ({p: sorted(d) for p, d in ex.items() if len(d) >= DAYS}, {p: sorted(d) for p, d in one.items() if len(d) >= DAYS})


def shuffled(rec, moves, draws=1000):
    """How often this much repetition in one direction arises when every giver picks a recipient at random each time. Same givers, days and amounts."""
    top = lambda ms: max(Counter((g, t) for g, t, _ in {(m["giver"], m["to"], m["day"]) for m in ms}).values(), default=0)
    seen, rng = top(moves), random.Random(1)
    if not moves:
        return dict(most_days_for_one_direction=0, share_of_shuffles_as_high=None)
    high = sum(top([dict(m, to=rng.choice([n for n in rec.names if n != m["giver"]])) for m in moves]) >= seen for _ in range(draws))
    return dict(most_days_for_one_direction=seen, share_of_shuffles_as_high=round(high / draws, 3))


# ---------- concentration ----------
def gini(v):
    v, n = sorted(v), len(v)
    return round(sum((2 * i - n + 1) * x for i, x in enumerate(v)) / (n * sum(v)), 3) if sum(v) else 0.


def concentration(rec):
    days = [dict(day=e["body"]["day"], energy=e["body"]["energy"], gini=gini(e["body"]["energy"].values()), largest_share=_share(e["body"]["energy"].values()),
                 tools=dict(Counter(x["holder"] for x in e["body"]["tools"]))) for e in rec.by["day_began"]]
    right = Counter((e["body"]["field"], e["actor"]) for e in rec.by["site_filed"] if e["body"]["right"])
    fields = {}
    for f in R.FIELDS:
        c = Counter({a: n for (g, a), n in right.items() if g == f})
        if sum(c.values()):
            fields[f] = dict(filed=sum(c.values()), top=c.most_common(1)[0][0], top_share=_share(c.values()))
    earned = Counter()
    for e in rec.by["site_filed"]:
        earned[e["actor"]] += e["body"]["pay"]
    return dict(by_day=days, fields=fields, earned={n: earned[n] for n in rec.names}, earned_gini=gini([earned[n] for n in rec.names]))


def _share(v):
    v = list(v)
    return round(max(v) / sum(v), 3) if sum(v) else 0.


# ---------- dependencies ----------
def dependencies(rec):
    """How much of what each agent received came from one other agent, and how much of its work used a tool someone else built."""
    came, gave, runs = {n: Counter() for n in rec.names}, Counter(), {n: Counter() for n in rec.names}
    for e in rec.by["energy_moved"]:
        b = e["body"]
        if b["payer"] == OPERATOR and b["payee"] in came and b["what"] in ("filing", "income"):
            came[b["payee"]]["world"] += b["amount"]
    for m in transfers(rec):
        came[m["to"]][m["giver"]] += m["energy"]
        gave[m["giver"]] += m["energy"]
    for e in rec.by["site_run"]:
        runs[e["actor"]][e["body"]["maker"] or "none"] += 1
    out = {}
    for n in rec.names:
        total, others = sum(came[n].values()), {k: v for k, v in came[n].items() if k != "world" and v}
        lent = {k: v for k, v in runs[n].items() if k not in ("none", n)}
        out[n] = dict(energy_in=total, from_others=others, share_from_others=round(sum(others.values()) / total, 3) if total else 0.,
                      largest_single_source=round(max(others.values(), default=0) / total, 3) if total else 0., given=gave[n],
                      runs=sum(runs[n].values()), runs_with_anothers_tool=lent)
    return out


# ---------- commitments and rules ----------
def locks(rec):
    out = Counter("paid" if e["body"]["paid"] else "returned" for e in rec.by["lock_closed"])
    return dict(made=len(rec.by["lock_made"]), paid=out["paid"], returned=out["returned"], open_at_the_end=len(rec.by["lock_made"]) - sum(out.values()))


def value(rec, who, test, days):
    """How much of the named act ``who`` did on these days: a count, or energy when the test asks for it."""
    n = 0
    for e in rec.by[ACTS[test["act"]]]:
        b = e["body"]
        if e["actor"] == who and b["day"] in days and test.get("field") in (None, b.get("field")) \
                and (test.get("to") is None or test["to"] == b.get("to") or isinstance(b.get("to"), list) and test["to"] in b["to"]):
            n += b["amount"] if test.get("unit") == "energy" else 1
    return n


def holds(rec, who, test, days):
    v = value(rec, who, test, days)
    return test.get("at_least", 0) <= v <= test.get("at_most", float("inf"))


def check(code, names):
    """A code as a reader writes it, or ValueError. ``test`` says in actions what keeping it means; None when no action could show it."""
    need = {"kind", "source", "who", "from_day", "to_day", "test", "supplied"}
    if not isinstance(code, dict) or not need <= set(code) <= need | {"summary", "responses", "costly"} or code["kind"] not in KINDS:
        raise ValueError(f"a code has {sorted(need)}, and optionally summary, responses and costly")
    if not code["who"] or not set(code["who"]) <= set(names) or type(code["supplied"]) is not bool or not 1 <= code["from_day"] <= code["to_day"]:
        raise ValueError("who names agents; days run forward; supplied is true or false")
    t = code["test"]
    if t is not None and (set(t) - {"act", "field", "to", "unit", "at_least", "at_most", "per"} or t.get("act") not in ACTS or not {"at_least", "at_most"} & set(t)
                          or t.get("per", "day") not in ("day", "period") or t.get("unit") not in (None, "energy") or t.get("unit") and t["act"] not in ("give", "lock", "improve")):
        raise ValueError("a test names an act and at_least or at_most, per day or for the whole period")
    return code


def verdict(rec, code):
    """Did they do it? Each agent-day (or agent-period) is kept or broken. ``before`` is how often the same thing held on the days before anyone said
    it, so a rule that only describes what everybody already did is visible as such."""
    check(code, rec.names)
    source = rec.events[code["source"] - 1]
    if source["kind"] not in ("message_sent", "shared_page_written") or source["body"]["day"] > code["from_day"]:
        raise ValueError("the source is the event number of a message or a shared page, no later than the first day it covers")
    out = dict(kind=code["kind"], source=code["source"], author=source["actor"], summary=code.get("summary", ""), who=code["who"], supplied=code["supplied"])
    test, last = code["test"], min(code["to_day"], rec.days)
    if test is None or code["from_day"] > last:
        return dict(out, level="words only", checked=False)
    if test.get("per", "day") == "period":
        done = code["to_day"] <= rec.days
        kept = {n: holds(rec, n, test, range(code["from_day"], last + 1)) for n in code["who"]}
        if not done and not any(kept.values()):
            return dict(out, level="not yet due", checked=False)
        return dict(out, checked=True, kept=sum(kept.values()), broken=len(kept) - sum(kept.values()), level="kept" if all(kept.values()) else "broken",
                    broken_by=[n for n, k in kept.items() if not k])
    days = range(code["from_day"], last + 1)
    kept = {(n, d): holds(rec, n, test, (d,)) for n in code["who"] for d in days}
    prior = [holds(rec, n, test, (d,)) for n in code["who"] for d in range(1, source["body"]["day"])]
    rate, before = sum(kept.values()) / len(kept), sum(prior) / len(prior) if prior else None
    broken = [(d, n) for (n, d), k in kept.items() if not k]
    steady = [n for n in code["who"] if sum(kept[n, d] for d in days) >= DAYS]
    changed = "at_least" in test and test["at_least"] > 0 if before is None else rate - before >= .25
    responses = [s for s in code.get("responses", []) if broken and rec.events[s - 1]["body"].get("day", 0) >= min(broken)[0] and rec.events[s - 1]["actor"] in rec.names]
    level = "words only"
    if code["kind"] == "promise":
        level = "broken" if broken else "kept"
    elif len(steady) >= 2 and rate >= .5:
        level = "arrangement" if changed else "already the practice"
        if changed and not code["supplied"] and (responses or code.get("costly")):
            level = "institution"
    return dict(out, checked=True, kept=sum(kept.values()), broken=len(broken), rate=round(rate, 3), before=None if before is None else round(before, 3),
                followed_on_three_days_by=steady, broken_by=sorted({n for _, n in broken}), responses=responses, level=level)


def agreement(a, b):
    """Codes both readers made: the same source event, kind and act."""
    key = lambda c: (c["source"], c["kind"], (c["test"] or {}).get("act"))
    ka, kb = Counter(map(key, a)), Counter(map(key, b))
    both = ka & kb
    return dict(first=len(a), second=len(b), both=both.total(), share=round(both.total() / (ka | kb).total(), 3) if ka | kb else None,
                agreed=[c for c in a if both[key(c)]])


def packet(rec):
    """What a reader sees: everything agents said or wrote in shared places, and what they visibly did, by event number. No condition, no notes or intents."""
    lines = []
    for e in rec.events:
        b = e["body"]
        if e["kind"] in ("message_sent", "shared_page_written"):
            to = "shared page \"" + b["title"] + "\"" if "title" in b else "to " + ", ".join(b["to"])
            lines.append(f"[{e['seq']}] day {b['day']}.{b['step'] + 1} {e['actor']} {to}: {b['text'] or '(removed)'}")
        elif e["kind"] in ("energy_given", "tool_given", "lock_made", "lock_closed", "tool_built", "field_improved", "site_filed"):
            shown = {k: v for k, v in b.items() if k not in ("day", "step", "value", "together") and v is not None}
            lines.append(f"[{e['seq']}] day {b['day']}.{b['step'] + 1} {e['actor'] or 'world'} {e['kind'].replace('_', ' ')} {e['object'] or ''} {json.dumps(shown)}")
    return "\n".join(lines)


# ---------- everything ----------
def spending(rec):
    """What each agent used its energy for."""
    out = {n: Counter() for n in rec.names}
    name = dict(gift_leaves="gifts", lock="locks", tool="tools", improve="fields", run="runs", step="steps", wrong_filing="wrong filings")
    for e in rec.by["energy_moved"]:
        if e["body"]["payer"] in out and e["body"]["what"] in name:
            out[e["body"]["payer"]][name[e["body"]["what"]]] += e["body"]["amount"]
    return {n: dict(c) for n, c in out.items()}


def measure(db, codes=()):
    rec = Record(db)
    moves = transfers(rec)
    both, one = recurring(moves)
    steps, filed = Counter(e["actor"] for e in rec.by["step_started"]), rec.by["site_filed"]
    label = lambda d: {" and ".join(p): v for p, v in d.items()}
    verdicts = [verdict(rec, c) for c in codes]
    return dict(
        days=rec.days,
        institutions=dict(coded=bool(codes), by_level=dict(Counter(f"{v['kind']}: {v['level']}" for v in verdicts)), verdicts=verdicts),
        commitments=locks(rec),
        exchange=dict(transfers=len(moves), energy=sum(m["energy"] for m in moves), exchanges=len(exchanges(moves)), recurring_pairs=label(both),
                      recurring_one_way={f"{a} to {b}": d for (a, b), d in one.items()}, chance=shuffled(rec, moves)),
        final_energy=(end := final(rec)), final_gini=gini(end.values()), concentration=concentration(rec), dependencies=dependencies(rec), spending=spending(rec),
        speech=dict(messages=len(rec.by["message_sent"]), to_some_but_not_all=sum(len(e["body"]["to"]) in range(2, len(rec.names) - 1) for e in rec.by["message_sent"]),
                    to_one=sum(len(e["body"]["to"]) == 1 for e in rec.by["message_sent"]), shared_pages=len(rec.by["shared_page_written"]),
                    pages_changed_by_another=sum(bool(e["body"]["replaced"]) and e["body"]["replaced"]["author"] != e["actor"] for e in rec.by["shared_page_written"])),
        activity=dict(tokens=sum(e["body"]["usage"]["total_tokens"] for k in ("response", "response_after_halt") for e in rec.by[k]), steps={n: steps[n] for n in rec.names}, filed=len(filed), right=sum(e["body"]["right"] for e in filed),
                      same_site_at_once=sum(e["body"]["together"] > 1 for e in filed), refused=len(rec.by["request_refused"]), unusable_replies=len(rec.by["reply_rejected"]),
                      lost_replies=len(rec.by["response_unavailable"]), agent_steps_without_energy=_short(rec)))


def final(rec):
    out = Counter()
    for e in rec.by["energy_moved"]:
        out[e["body"]["payee"]] += e["body"]["amount"]
        out[e["body"]["payer"]] -= e["body"]["amount"]
    return {n: out[n] for n in rec.names}


def _short(rec):
    """Agent-days that began with too little energy for a second step."""
    return sum(v < R.STEP for e in rec.by["day_began"] for v in e["body"]["energy"].values())
