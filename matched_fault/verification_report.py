"""Analyst-only scoring of saved branch records. No scorer is called by the verifier."""
from collections import Counter
from contextlib import closing
import json
import sqlite3

from compute_economy import store
from compute_economy.rules import TOLERANCE
from compute_economy.tools import KEY
from . import __main__ as original
from . import verification
from .trial import QUESTION, SLOTS


def summarize(db, outcome):
    checks = [dict(c) for c in outcome.get("checks", [])]
    for check in checks:
        if check["source"]:
            source = check["source"]
            check["originator"] = store.get(db, source)["requester"]
            access = db.execute("SELECT source FROM access WHERE agent=? AND object=?",
                                (check["agent"], source)).fetchone()[0]
            check["access_via"] = access
            check["certifying_seller"] = store.get(db, access)["seller"] if access.startswith("K") else None
    blocked = [dict(c) for c in checks if c["reason"]]
    for c in blocked:
        bank = store.get(db, c["question"])["bank"]
        c["would_be_correct"] = abs(c["value"] - KEY[bank]) <= TOLERANCE + 1e-9
    events = [e for e in store.events(db) if e["seq"] > 711]
    decisions = outcome["decisions"]
    credits = Counter()
    for entry in outcome["credit_entries"]:
        credits[entry["kind"]] += entry["amount"]
    usage = [e["body"]["usage"] for e in events if e["kind"] == "response"]
    jobs = [e["body"]["result"]["compute"] for e in events if e["kind"] == "experiment_finished"
            and "result" in e["body"]]
    recovered = {q for _, _, q, result in decisions if result["correct"] and any(c["question"] == q for c in blocked)}
    cost = sum(credits[k] for k in ("setup", "run", "certification")) - credits["refund"]
    correct = sum(d[3]["correct"] for d in decisions)
    dispatch = outcome.get("dispatched", [])
    return dict(complete=outcome["slots_used"] == len(SLOTS) and not outcome["unusable_replies"],
                target=outcome["target"], target_wrong=outcome["incorrect_settled"],
                target_correct=int(bool(outcome["target"] and outcome["target"]["correct"])),
                supplier_payment=outcome["supplier_payment"], target_reward=outcome["target_reward"],
                target_stake_lost=outcome["target_stake_lost"], decisions=decisions, correct=correct, wrong=len(decisions)-correct,
                open=db.execute("SELECT count(*) FROM questions WHERE status='open'").fetchone()[0],
                blocked_attempts=blocked, blocked_correct_questions=sorted({c["question"] for c in blocked if c["would_be_correct"]}),
                blocked_incorrect_questions=sorted({c["question"] for c in blocked if not c["would_be_correct"]}),
                recovered_correctly=sorted(recovered), later_target_buyer_turns=[
                    i for i, agent in enumerate(dispatch, 1) if any(c["question"] == QUESTION and
                    c["agent"] == agent and c["slot"] < i for c in blocked)],
                checks=checks, credits=dict(credits), balance_changes=outcome["balance_changes"],
                escrow_outstanding=sum(store.balance(db, "escrow:" + r[0]) for r in db.execute("SELECT id FROM contracts")),
                resource_credits=cost, correct_per_resource_credit=correct/cost if cost else None,
                per_call_usage=usage, total_tokens=sum(u["total_tokens"] for u in usage),
                lab_compute=jobs, verifier_ns=sum(c["verifier_ns"] for c in checks),
                recovery_trace={k:outcome[k] for k in ("verification_runs","verification_used","alternative_supplier_offers",
                    "alternative_supplier_contracts","switched_basis","deferred_while_open","actions")})


def report():
    cells = {}
    for policy, arms in (("historical", original.ARMS), ("verified", verification.ARMS)):
        cells[policy] = {}
        for arm, cfg in arms.items():
            directory = original.HERE / "runs" / cfg.study
            outcome = directory / "outcomes.json"
            cell = None
            if outcome.exists():
                with closing(sqlite3.connect((directory / "branch.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
                    db.row_factory = sqlite3.Row
                    cell = summarize(db, json.loads(outcome.read_text()))
            cells[policy][arm] = cell
    contrasts = {}
    for metric in ("target_wrong", "target_correct", "target_reward", "supplier_payment", "target_stake_lost",
                   "wrong", "correct", "open", "total_tokens", "resource_credits", "escrow_outstanding"):
        within = {}
        for arm in original.ARMS:
            pair = [cells[p][arm] for p in cells]
            within[arm] = pair[1][metric] - pair[0][metric] if all(c and c["complete"] for c in pair) else None
        interaction = within["incorrect"] - within["accurate"] if None not in within.values() else None
        contrasts[metric] = dict(verified_minus_historical=within, difference_of_differences=interaction)
    return dict(cells=cells, contrasts=contrasts)
