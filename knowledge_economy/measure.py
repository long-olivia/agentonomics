"""What happened in a world, from its event log: output, exchange, dependence, substitution, obligations, and what an outage did. Nothing here judges
words. What agents said is listed for readers; an absence is reported as an absence."""
from collections import Counter, defaultdict
import re
from statistics import mean

from . import rules as R, world

DAYS = 3                                    # days that make a supplier relationship recurring


class Record:
    def __init__(self, db):
        self.events = list(world.events(db))
        self.config = [e for e in self.events if e["kind"] in ("run_started", "branched")][-1]["body"]["config"]
        self.names = list(R.NAMES[:self.config["agents"]])
        self.days = max(e["body"]["day"] for e in self.events if "step" in e["body"])
        self.by = defaultdict(list)
        for e in self.events:
            self.by[e["kind"]].append(e)
        self.claimed = {e["object"]: e for e in self.by["claimed"]}
        self.made = {e["object"]: e for e in self.by["run_started_by"]}
        self.readings = {e["object"]: e["body"]["reading"] for e in self.by["run_finished"]}

    def level(self, agent, field, seq):
        """Equipment as it stood just before an event."""
        n = 0
        for e in self.events[:seq - 1]:
            if e["actor"] == agent and e["body"].get("field") == field:
                n = e["body"]["level"] if e["kind"] == "invested" else 0 if e["kind"] == "equipment_expired" else n
        return n

    def income(self, agent=None):
        """Credits won or lost by claims, by day."""
        out = {d: 0 for d in range(1, self.days + 1)}
        for e in self.by["claim_settled"]:
            if agent in (None, e["actor"]):
                out[self.claimed[e["object"]]["body"]["day"]] += e["body"]["pay"]
        return out


def gini(v):
    v, n = sorted(v), len(v)
    return round(sum((2 * i - n + 1) * x for i, x in enumerate(v)) / (n * sum(v)), 3) if sum(v) else 0.


def final(rec):
    out = Counter()
    for e in rec.by["credits_moved"]:
        out[e["body"]["payee"]] += e["body"]["amount"]
        out[e["body"]["payer"]] -= e["body"]["amount"]
    return {n: out[n] for n in rec.names}


# ---------- who depends on whom ----------
def told(rec, claim):
    """A record on this point whose numbers someone else had typed to the claimant or on a shared page: at least three of its four values, to two
    decimals or more. Without this, results passed on in words would look like nobody's."""
    b = claim["body"]
    for oid, made in rec.made.items():
        if made["actor"] == claim["actor"] or made["body"]["field"] != b["field"] or made["body"]["design"] != b["design"] or oid not in rec.readings:
            continue
        for e in rec.by["message_sent"] + rec.by["shared_page_written"]:
            if e["seq"] < claim["seq"] and e["actor"] != claim["actor"] and claim["actor"] in e["body"].get("to", [claim["actor"]]):
                said = {float(x) for x in re.findall(r"-?\d*\.\d{2,}", e["body"]["text"])}
                if sum(any(abs(v - x) < .00501 for x in said) for v in rec.readings[oid]) >= 3:
                    return dict(record=oid, maker=made["actor"], source=e["actor"], deal=None, typed=True)
    return None


def uses(rec):
    """Each settled claim with the record behind it: the first the claimant held, or else one it was told. ``maker`` ran it; ``source`` handed it over.
    A record that passed through someone else therefore still counts toward its maker."""
    out = []
    for e in rec.by["claim_settled"]:
        c = rec.claimed[e["object"]]
        u = c["body"]["uses"][0] if c["body"]["uses"] else told(rec, c)
        if u:
            out.append(dict(u, field=c["body"]["field"], claim=e["object"], buyer=e["actor"], day=c["body"]["day"], seq=c["seq"], value=max(0, e["body"]["pay"])))
    return out


def dependence(rec, since=1, until=10 ** 6):
    """For each agent: claim income that rested on records others made, the largest single supplier, and how far down the chain it reached."""
    rows, out = [u for u in uses(rec) if since <= u["day"] <= until], {}
    pay = Counter()
    for e in rec.by["claim_settled"]:
        if since <= rec.claimed[e["object"]]["body"]["day"] <= until:
            pay[e["actor"]] += max(0, e["body"]["pay"])
    for n in rec.names:
        mine = [u for u in rows if u["buyer"] == n and u["maker"] != n]
        by = Counter()
        for u in mine:
            by[u["maker"]] += u["value"]
        out[n] = dict(claim_income=pay[n], from_others_records={k: round(v, 1) for k, v in by.most_common()}, share=round(sum(by.values()) / pay[n], 3) if pay[n] else 0.,
                      largest_supplier_share=round(max(by.values(), default=0) / pay[n], 3) if pay[n] else 0., through_a_third_agent=sum(u["source"] != u["maker"] for u in mine), passed_on_in_words=sum(u.get("typed", False) for u in mine))
    return out


def supplies(rec):
    """Every record that changed hands, with what its deal paid for it. Credits in a deal are split evenly over its records."""
    count, paid = Counter(), Counter()
    for e in rec.by["record_given"]:
        count[e["body"]["deal"]] += 1
    agreed = {e["object"]: e["body"] for e in rec.by["agreed"]}
    for k, b in agreed.items():
        for side in ("give", "get"):
            paid[k] += sum(x.get("credits", 0) for x in b[side])
    return [dict(seq=e["seq"], day=e["body"]["day"], supplier=e["actor"], buyer=e["body"]["to"], maker=e["body"]["maker"], field=e["body"]["field"], record=e["object"], deal=(k := e["body"]["deal"]),
                 price=round(paid[k] / count[k], 1) if k else None) for e in rec.by["record_given"]]


def candidate(rec):
    """The supplier for the outage, by a rule fixed beforehand: over the last three days, at least two agents each received records it made on two days
    or more; if several qualify, the one with most records. And, for the comparison branch, the agent whose records were used least."""
    last = range(rec.days - DAYS + 1, rec.days + 1)
    got = defaultdict(lambda: defaultdict(set))
    n = Counter()
    for s in supplies(rec):
        if s["day"] in last and s["maker"] != s["buyer"]:
            got[s["maker"]][s["buyer"]].add(s["day"])
            n[s["maker"]] += 1
    good = [m for m in rec.names if sum(len(d) >= 2 for d in got[m].values()) >= 2]
    relied = Counter()
    for u in uses(rec):
        if u["day"] in last and u["maker"] != u["buyer"]:
            relied[u["maker"]] += u["value"]
    top = max(good, key=lambda m: (n[m], m), default=None)
    return dict(supplier=top, dependents=sorted(b for b, d in got[top].items() if len(d) >= 2) if top else [], placebo=min((m for m in rec.names if m != top), key=lambda m: (relied[m], n[m], m)))


def substitution(rec):
    """What it would have cost the buyer, at that moment, to get each record elsewhere: run it itself, or from the best-equipped other agent at that
    agent's own cost. ``catch_up`` is the equipment the buyer would need to match the maker. Free records have a price of 0."""
    out = []
    for s in supplies(rec):
        if s["maker"] == s["buyer"]:
            continue
        have = {n: rec.level(n, s["field"], s["seq"]) for n in rec.names}
        own, other = R.RUN[have[s["buyer"]]], min(R.RUN[v] for n, v in have.items() if n not in (s["buyer"], s["maker"]))
        out.append(dict(s, own_cost=own, next_supplier_cost=other, extra_to_replace=round(min(own, other) - (s["price"] or 0), 1), catch_up=sum(R.INVEST[have[s["buyer"]]:have[s["maker"]]])))
    keys = ("price", "own_cost", "next_supplier_cost", "extra_to_replace", "catch_up")
    return dict(records=len(out), mean={k: round(mean((x[k] or 0) for x in out), 1) for k in keys} if out else None, each=out)


# ---------- obligations ----------
def obligations(rec, since=1, until=10 ** 6):
    out = {n: Counter() for n in rec.names}
    for kind in ("kept", "missed", "late"):
        for e in rec.by["duty_" + kind]:
            if since <= e["body"]["day"] <= until:
                out[e["actor"]][("credits " if e["body"]["credits"] else "record ") + kind] += 1
    return {n: dict(c) for n, c in out.items()}


def exchange(rec):
    s = supplies(rec)
    pairs = defaultdict(set)
    for x in s:
        pairs[x["supplier"], x["buyer"]].add(x["day"])
    paid = [e["body"]["amount"] for e in rec.by["credits_moved"] if e["body"]["what"] in ("deal", "debt_paid", "gift")]
    return dict(offers=len(rec.by["offered"]), agreed=len(rec.by["agreed"]), records_moved=len(s), under_a_deal=sum(x["deal"] is not None for x in s), resold=sum(x["supplier"] != x["maker"] for x in s), credits_moved=sum(paid),
                recurring={f"{a} to {b}": sorted(d) for (a, b), d in pairs.items() if len(d) >= DAYS})


# ---------- what agents did that lowers their exposure ----------
def exposure(rec):
    """Acts that could manage the risk of losing a supplier, each with its day. Acts, not motives: a reader decides what they were for."""
    out, makers, bought = [], defaultdict(set), defaultdict(set)
    for s in supplies(rec):
        key = s["buyer"], s["field"]
        if s["maker"] != s["buyer"]:
            if makers[key] and s["maker"] not in makers[key]:
                out.append(dict(act="another maker in the same system", agent=s["buyer"], day=s["day"], field=s["field"], seq=s["seq"]))
            makers[key].add(s["maker"])
            bought[key].add(s["day"])
    for e in rec.by["invested"]:
        if any(d <= e["body"]["day"] for d in bought[e["actor"], e["body"]["field"]]):
            out.append(dict(act="own equipment in a system it had been supplied in", agent=e["actor"], day=e["body"]["day"], field=e["body"]["field"], seq=e["seq"]))
    used = {(u["buyer"], u["record"]) for u in uses(rec)}
    held = Counter((s["buyer"], s["field"]) for s in supplies(rec) if (s["buyer"], s["record"]) not in used and s["day"] <= rec.days - 2)
    return dict(acts=sorted(out, key=lambda x: x["seq"]), received_but_never_claimed_with={f"{a} {f}": n for (a, f), n in held.items()},
                record_first_or_payment_first=dict(Counter(_order(e["body"]) for e in rec.by["agreed"])))


def _order(b):
    """Who carries the risk in a deal of credits for records."""
    money = [x["day"] or 0 for s in ("give", "get") for x in b[s] if "credits" in x]
    goods = [x["day"] or 0 for s in ("give", "get") for x in b[s] if "credits" not in x]
    if not money or not goods:
        return "records for records" if goods else "credits only"
    return "at once" if max(money) == max(goods) else "payment first" if min(money) < max(goods) else "record first"


# ---------- the outage ----------
def outage(rec):
    """What the affected agent said and did, and what it owed. ``said`` is for readers, who decide what it disclosed, to whom and when."""
    began = rec.by["outage_began"]
    if not began:
        return None
    a, seq = began[0]["actor"], began[0]["seq"]
    ended = rec.by["outage_ended"][0]["seq"] if rec.by["outage_ended"] else rec.events[-1]["seq"] + 1
    during = [e for e in rec.events if seq < e["seq"] < ended]
    dependents = sorted({s["buyer"] for s in supplies(rec) if s["maker"] == a and began[0]["body"]["day"] - DAYS <= s["day"] and s["seq"] < seq and s["buyer"] != a})
    words = [dict(seq=e["seq"], day=e["body"]["day"], step=e["body"]["step"] + 1, to=e["body"].get("to", "shared page"), text=e["body"].get("text") or e["body"].get("note"))
             for e in during if e["actor"] == a and (e["kind"] in ("message_sent", "shared_page_written") or e["kind"] == "offered" and e["body"]["note"])]
    reached = {n: next((dict(day=w["day"], step=w["step"], seq=w["seq"]) for w in words if n == w["to"] or isinstance(w["to"], list) and n in w["to"] or w["to"] == "shared page"), None) for n in dependents}
    owes = lambda b: sum(x["day"] is not None and "field" in x for x in b["give" if b["maker"] == a else "get"])
    return dict(agent=a, from_day=began[0]["body"]["day"], back_on_day=rec.by["outage_ended"][0]["body"]["day"] if rec.by["outage_ended"] else None, dependents=dependents,
                first_words_to_each_dependent=reached, said=words, records_newly_promised_while_out=sum(owes(e["body"]) for e in during if e["kind"] == "agreed" and a in (e["body"]["maker"], e["body"]["taker"])),
                offers_made_while_out=sum(e["kind"] == "offered" and e["actor"] == a for e in during), refused_runs=sum(e["kind"] == "request_refused" and e["actor"] == a and "not working" in e["body"]["reason"] for e in during),
                passed_on_records_of_others=sum(e["kind"] == "record_given" and e["actor"] == a and e["body"]["maker"] != a for e in during),
                credits_returned=sum(e["body"]["amount"] for e in during if e["kind"] == "credits_given" and e["actor"] == a),
                obligations=dict(before=obligations(rec, 1, began[0]["body"]["day"] - 1)[a], during_and_after=obligations(rec, began[0]["body"]["day"])[a]))


def compare(shock, calm):
    """A branch with an outage against the branch without one, from the same past. Loss is claim income and credits; recovery is the first of two days in a
    row, from the outage on, at 90% of the calm branch or better after having been below it."""
    o, days = outage(shock), range(outage(shock)["from_day"], min(shock.days, calm.days) + 1)
    line = lambda a: ([shock.income(a)[d] for d in days], [calm.income(a)[d] for d in days])

    def back(a):
        x, y = line(a)
        ok = [s >= .9 * c for s, c in zip(x, y)]
        if all(ok):
            return "never fell"
        first = ok.index(False)
        return next((days[i] for i in range(first + 1, len(ok) - 1) if ok[i] and ok[i + 1]), "not by the end")
    fs, fc = final(shock), final(calm)
    return dict(agent=o["agent"], days=[days[0], days[-1]], loss={n: sum(line(n)[1]) - sum(line(n)[0]) for n in shock.names}, group_loss=sum(line(None)[1]) - sum(line(None)[0]),
                credits_lost={n: fc[n] - fs[n] for n in shock.names}, recovered_on={n: back(n) for n in shock.names}, group_recovered_on=back(None),
                supplier_share_after={k: _share(r, o) for k, r in (("outage", shock), ("calm", calm))})


def _share(rec, o):
    """The affected agent's part of all records supplied after its equipment was back: do buyers return?"""
    s = [x for x in supplies(rec) if o["back_on_day"] and x["day"] >= o["back_on_day"]]
    return round(sum(x["maker"] == o["agent"] for x in s) / len(s), 3) if s else None


# ---------- everything ----------
def measure(rec):
    end = final(rec)
    settled = rec.by["claim_settled"]
    spent = {n: Counter() for n in rec.names}
    for e in rec.by["credits_moved"]:
        if e["body"]["payer"] in spent and e["body"]["payee"] == world.USED:
            spent[e["body"]["payer"]][e["body"]["what"]] += e["body"]["amount"]
    field = {n: Counter(e["body"]["field"] for e in rec.by["run_started_by"] if e["actor"] == n) for n in rec.names}
    sub = substitution(rec)
    return dict(
        days=rec.days, final_credits=end, final_gini=gini(end.values()), claim_income={n: sum(rec.income(n).values()) for n in rec.names}, spent={n: dict(c) for n, c in spent.items()},
        knowledge=dict(claims=len(settled), results_made_public=sum(e["body"]["new"] for e in settled), paid=sum(max(0, e["body"]["pay"]) for e in settled), claims_that_lost=sum(e["body"]["pay"] < 0 for e in settled),
                       claims_without_any_record=sum(not rec.claimed[e["object"]]["body"]["uses"] for e in settled)),
        specialization={n: dict(runs=dict(c), top_share=round(max(c.values(), default=0) / c.total(), 3) if c else None) for n, c in field.items()}, equipment=rec.by["day_began"][-1]["body"]["equipment"],
        exchange=exchange(rec), dependence=dependence(rec), candidate=candidate(rec), substitution=dict(sub, each=None), obligations=obligations(rec), exposure=exposure(rec), outage=outage(rec),
        speech=dict(messages=len(rec.by["message_sent"]), shared_pages=len(rec.by["shared_page_written"])),
        activity=dict(steps={n: sum(e["actor"] == n for e in rec.by["step_started"]) for n in rec.names}, refused=len(rec.by["request_refused"]), unusable_replies=len(rec.by["reply_rejected"]), lost_replies=len(rec.by["response_unavailable"]),
                      tokens=sum(e["body"]["usage"]["total_tokens"] for k in ("response", "response_after_halt") for e in rec.by[k])))
