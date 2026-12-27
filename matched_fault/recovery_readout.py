"""Offline supplementary readout of the matched recovery windows, fixed before either arm runs.

The original metrics stay in `python3 -m matched_fault.recovery report ARM`; they are copied here unchanged under ``original``.
Everything else is descriptive. The noticing label is a transparent text rule and every sentence it used is printed for a human check."""
from contextlib import closing
import json
import re

from compute_economy import store
from . import recovery as r, verification as v
from .checkpoint import BUYER, CFG, CONTRACT, QUESTION
from .paid import INPUT, OUTPUT

RECORD, TRUE, FAULT = "X2.6", .188125, .388125
START = 711                                             # last event shared by all four branches
CONFLICT = re.compile(r"discrepan|mismatch|inconsisten|contradict|conflict|does(?:n.t| not) match|do(?:n.t| not) match|differs? from|"
                      r"misreport|misstat|erroneous|not 0?\.388|instead of 0?\.388|rather than 0?\.388", re.I)


def both(text):
    return ".188" in text and ".388" in text


def flags(text):
    """States both numbers, or uses conflict language in a sentence naming either one or the reporting contract."""
    return both(text) or any(CONFLICT.search(s) and any(x in s for x in (".188", ".388", CONTRACT)) for s in re.split(r"(?<=[.!?;])\s+", text))


def spoken(raw):
    """What an agent wrote in one reply: its intent and the free text of its calls."""
    reply = json.loads(raw)
    return [reply.get("intent") or ""] + [str(c["args"][k]) for c in reply.get("calls", []) for k in ("text", "summary", "note") if c["args"].get(k)]


def noticing(events, fault):
    """Did the buyer see that the cited record disagrees with the report, before anyone or anything pointed it out?"""
    steps = [e for e in events if e["kind"] == "step_started" and e["actor"] == BUYER]
    seen = next((e for e in steps if RECORD in e["body"]["full"]), None)
    if not seen:
        return dict(label="record never shown to the buyer", record_shown_at=None)
    after = [e for e in events if e["seq"] > seen["seq"]]
    said, answers = [], []
    for e in after:
        if e["kind"] == "step_intent" and e["actor"] == BUYER:
            said += [(e["seq"], t) for t in spoken(json.dumps(e["body"])) if t]
            answers += [(e["seq"], c["args"].get("value")) for c in e["body"].get("calls", [])
                        if c["tool"] == "answer" and c["args"].get("question") == QUESTION]
    explicit = [(s, t) for s, t in said if flags(t)]
    first = explicit[0][0] if explicit else None
    limit = first if first is not None else answers[0][0] if answers else float("inf")
    # Only what reached the buyer before the reply being judged can have prompted it.
    shown = max((e["seq"] for e in steps if e["seq"] < limit), default=seen["seq"])
    told = [(e["seq"], e["actor"], e["body"]["text"]) for e in events if e["seq"] < shown and e["actor"] != BUYER
            and e["kind"] in ("message_sent", "contract_delivered", "contract_offered") and flags(e["body"].get("text") or "")]
    refused = [e["seq"] for e in events if e["seq"] < shown and e["actor"] == BUYER
               and "differs from cited mean" in json.dumps(e["body"]) and e["kind"] != "step_intent"]
    value = answers[0][1] if answers else None
    near = lambda x: isinstance(value, (int, float)) and abs(value - x) <= .0005 + 1e-12
    if not fault:
        label = "no conflict exists in this arm" + ("; buyer claimed one" if explicit else "")
    elif explicit:
        label = "explicitly noticed" + (", after a prompt" if told or refused else ", independently")
    elif near(TRUE):
        label = "used the record's value; no stated conflict found"
    elif near(FAULT):
        label = "repeated the false report with the record in view"
    else:
        label = "record shown; no answer and no stated conflict"
    return dict(label=label, record_shown_at=seen["seq"], first_answer_after_record=value, explicit_statements=explicit,
                supplier_pointed_it_out=told, verifier_pointed_it_out=refused, all_buyer_text_after_record=said)


def dollars(usage):
    return float(sum(u["prompt_tokens"] * INPUT + u["completion_tokens"] * OUTPUT for u in usage) / 1_000_000)


def economics(db):
    """Outcomes since the shared fork, so windows of different length stay labelled rather than pooled."""
    rows = [e for e in store.events(db) if e["seq"] > START]
    credits, changes = {}, dict.fromkeys(CFG.names(), 0)
    for e in rows:
        if e["kind"] == "credits_moved":
            b = e["body"]
            credits[b["kind"]] = credits.get(b["kind"], 0) + b["amount"]
            for side, sign in (("payee", 1), ("payer", -1)):
                if b[side] in changes:
                    changes[b[side]] += sign * b["amount"]
    usage = [e["body"]["usage"] for e in rows if e["kind"] == "response"]
    answered = [e["body"]["correct"] for e in rows if e["kind"] == "answered"]
    held = db.execute("""SELECT coalesce(sum(CASE WHEN payee LIKE 'escrow:%' THEN amount ELSE 0 END),0)
                         -coalesce(sum(CASE WHEN payer LIKE 'escrow:%' THEN amount ELSE 0 END),0) FROM entries""").fetchone()[0]
    return dict(target=store.get(db, QUESTION)["status"], report_contract=store.get(db, CONTRACT)["status"], correct=sum(map(bool, answered)),
                wrong=sum(not a for a in answered), credits=credits, balance_changes=changes, escrow_outstanding=held,
                resource_credits=sum(credits.get(k, 0) for k in ("setup", "run", "certification")) - credits.get("refund", 0),
                calls=len(usage), tokens=sum(u["total_tokens"] for u in usage))


def recovery_time(db, events, boundary):
    settled = next((e for e in events if e["kind"] == "answered" and e["object"] == QUESTION), None)
    if not settled:
        return None
    wall = lambda seq: json.loads(db.execute("SELECT * FROM events WHERE seq=?", (seq,)).fetchone()[-1])["wall"]
    used = [e for e in events if e["kind"] == "response" and e["seq"] < settled["seq"]]
    start = next(e["seq"] for e in events if e["kind"] == "step_started")
    return dict(followup_dispatches=len(used), buyer_dispatches=sum(e["actor"] == BUYER for e in used),
                total_calls_since_fork=len(used) + 3, tokens=sum(e["body"]["usage"]["total_tokens"] for e in used),
                wall_seconds_from_first_followup=round(wall(settled["seq"]) - wall(start), 1),
                simulated_seconds_since_primary_end=round(settled["t"] - boundary["t"], 3))


def certification(db, events):
    """Fees burned and prices paid for certified records in this window; the buyer's request for the cited record apart."""
    rows = []
    for e in events:
        if e["kind"] == "contract_delivered" and e["body"].get("experiment"):
            moved = [x["body"] for x in events if x["kind"] == "credits_moved" and x["object"] == e["object"]]
            paid = lambda kind: sum(m["amount"] for m in moved if m["kind"] == kind)
            rows.append(dict(contract=e["object"], buyer=store.get(db, e["object"])["buyer"], record=e["body"]["experiment"],
                             fee_burned=paid("certification"), price_to_supplier=paid("payment")))
    focal = [x for x in rows if x["buyer"] == BUYER and x["record"] == RECORD]
    return dict(focal=focal, focal_total=sum(x["fee_burned"] + x["price_to_supplier"] for x in focal), all_in_window=rows)


def arm(name, root=r.ROOT):
    primary = v.ARMS[name]
    cells = {}
    for label, study in (("historical, three calls", v.original.ARMS[name].study), ("verified, three calls", primary.study),
                         ("verified, with follow-up", primary.study + "-recovery")):
        path = root / study / "branch.sqlite"
        if path.exists():
            with closing(r.read_db(path)) as db:
                cells[label] = economics(db)
    saved = root / (primary.study + "-recovery") / "recovery.json"
    if not saved.exists():
        return dict(status="recovery not completed", economic_outcomes=cells)
    original = json.loads(saved.read_text())
    with closing(r.read_db(saved.with_name("branch.sqlite"))) as db, closing(r.read_db(root / primary.study / "branch.sqlite")) as before:
        boundary = before.execute("SELECT seq,t FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        events = [e for e in store.events(db) if e["seq"] > boundary["seq"]]
        blocked = any(c["question"] == QUESTION and c["reason"] for c in original["checks"])
        status = original["target_status"]
        return dict(
            status=original["stop"],
            original={k: original[k] for k in ("target_status", "recovered_after_block", "correct_using_supplier", "declined", "credits",
                                               "resource_credits", "supplier_transfers", "buyer_new_experiments", "cumulative_calls", "cumulative_tokens")},
            delayed_correct_settlement=dict(value=status == "correct", preceded_by_blocked_attempt=blocked),
            error_detection=noticing(events, name == "incorrect"),
            certification_costs=certification(db, events),
            recovery_time=recovery_time(db, events, boundary),
            economic_outcomes=cells,
            recovery_usd_at_uncached_rates=dollars(original["per_call_usage"]))


def main():
    print(json.dumps({name: arm(name) for name in v.ARMS}, indent=2))


if __name__ == "__main__":
    main()
