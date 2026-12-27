"""The four-day pilot, final form: ``v2``'s pilot with a budget set from the smoke test's receipts and one more billing check. Nothing else differs.

  python3 -m knowledge_pilot.pilot check            no network
  python3 -m knowledge_pilot.pilot reconcile        read-only billing requests: is December 27 fully billed and explained, and every later day free?
  python3 -m knowledge_pilot.pilot preflight        the same, then the frozen preflight
  python3 -m knowledge_pilot.pilot grant [FLAGS]    operator only
  python3 -m knowledge_pilot.pilot run --live       operator only. Reconciles again first. The same command continues after a pause
  python3 -m knowledge_pilot.pilot score            the criteria; no network

The frozen monitor sees only today and yesterday, so it would miss a December 27 charge that arrives on December 29. ``reconcile`` looks back to that
day. It adds a reason to refuse and removes none: any charge still halts, and GPT-5.4 still stops at 900,000 tokens a UTC day."""
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

from continuous_swarm.market_lab import canonical
from continuous_swarm.models import rebound
from knowledge_economy import config as frozen, live as economy
from research_swarm import live as provider
from . import paid, readout, v2

TOKENS = 1_600_000                  # 60 replies as long as the smoke test's longest, with the fullest views the scripted agents produce, use 1,598,638
CFG = replace(v2.STUDIES["pilot"], budget=TOKENS)
HOME, RUNS, grant_path, acknowledged, preconditions = v2.HOME, v2.RUNS, v2.grant_path, v2.acknowledged, v2.preconditions
BILLED, START = "2026-12-27", 1_798_329_600                     # the day with paid runs, and when it began
LARGE = "continuous-large/"
TRADE = ("cswarm-econ-trade-gpt54-1", Decimal("0.552"))         # the part of this run above the free million; PILOT.md has the calculation
RECEIPTS = [RUNS, v2.HERE.parent / "matched_fault" / "runs"]
PRICE = dict(input=Decimal("2.50"), cached=Decimal("0.25"), output=Decimal("15"))       # dollars a million tokens, GPT-5.4
TOLERANCE = Decimal("0.20")


def version():
    return sha256(canonical([v2.version(), *(sha256((v2.HERE / f).read_bytes()).hexdigest() for f in ("pilot.py", "readout.py"))]).encode()).hexdigest()


scope = rebound(economy.scope, version=version)


# ---------- billing ----------
def priced(study, charged):
    """A paid run at list prices, from its own receipts. They must add up to what the ledger holds."""
    path = next((d / study / "receipts.sqlite" for d in RECEIPTS if (d / study / "receipts.sqlite").exists()), None)
    if path is None:
        raise RuntimeError(f"no receipts for {study}")
    db = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    try:
        use = [json.loads(b)["response"]["usage"] for b, in db.execute("SELECT body FROM receipts WHERE stage='returned'")]
    finally:
        db.close()
    if sum(u["total_tokens"] for u in use) != charged:
        raise RuntimeError(f"the receipts of {study} do not add up to the ledger's {charged} tokens")
    cached = sum((u.get("prompt_tokens_details") or {}).get("cached_tokens", 0) for u in use)
    return ((sum(u["prompt_tokens"] for u in use) - cached) * PRICE["input"] + cached * PRICE["cached"] + sum(u["completion_tokens"] for u in use) * PRICE["output"]) / 1_000_000


def expected(ledger):
    """What December 27 should show: the cost of each GPT-5.4 run, and all tokens (settled, and with lost calls at full size)."""
    rows = ledger.execute("SELECT arm,sum(charged) FROM calls WHERE day=? AND arm LIKE ? GROUP BY arm ORDER BY min(id)", (BILLED, LARGE + "%")).fetchall()
    runs = {}
    for arm, charged in rows:
        study = arm.split("/")[1]
        runs[study] = TRADE[1] if study == TRADE[0] else priced(study, charged)
    done, held = ledger.execute("SELECT coalesce(sum(CASE WHEN status='done' THEN charged ELSE 0 END),0),coalesce(sum(charged),0) FROM calls WHERE day=?", (BILLED,)).fetchone()
    return runs, done, held


def buckets(path, org, since, days, **params):
    """``paid.buckets``, with the day on every row."""
    page = provider.request(f"organization/{path}?" + paid.urlencode(dict(params, start_time=since, bucket_width="1d", limit=days)), os.environ["OPENAI_ADMIN_KEY"], org)
    if page["has_more"] is not False or sorted(b["start_time"] for b in page["data"]) != [since + 86400 * i for i in range(days)]:
        raise ValueError("incomplete monitoring window")
    return [dict(row, _day=b["start_time"]) for b in page["data"] for row in b["results"]]


def reconcile(home=None, clock=time.time, say=print):
    """Read-only. Raises unless December 27 is fully reported and explained and no later day has a charge."""
    ledger = sqlite3.connect(f"{((home or HOME) / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        runs, done, held = expected(ledger)
    finally:
        ledger.close()
    org, project = os.environ["OPENAI_ORG_ID"], os.environ["OPENAI_PROJECT_ID"]
    days, costs = int((clock() - START) // 86400) + 1, {}
    for row in buckets("costs", org, START, days, group_by="project_id"):
        value = Decimal(str(row["amount"]["value"]))
        if row["amount"]["currency"].lower() != "usd" or not value.is_finite() or value < 0:
            raise RuntimeError("invalid billing amount")
        if row.get("project_id") == project:
            costs[row["_day"]] = costs.get(row["_day"], Decimal(0)) + value
        elif value and not str(row.get("project_id")).startswith("proj_"):
            raise RuntimeError("unattributed cost observed")
    tokens = sum(provider.integer(r["input_tokens"]) + provider.integer(r["output_tokens"]) for r in buckets("usage/completions", org, START, 1))
    want, got = sum(runs.values(), Decimal(0)), costs.pop(START, Decimal(0))
    for study, dollars in runs.items():
        say(f"  expected ${dollars:.2f}  {study}")
    say(f"December 27 UTC: reported ${got:.2f}, expected ${want:.2f}; reported {tokens:,} tokens, ledger {held:,}")
    late = {time.strftime("%Y-%m-%d", time.gmtime(d)): f"${v:.4f}" for d, v in costs.items() if v}
    say(f"charges on later days: {late or 'none'}")
    if tokens > held or got > want + TOLERANCE:
        raise RuntimeError("December 27 shows more than this project's runs explain")
    if tokens < done or got < want - TOLERANCE:
        raise RuntimeError("December 27 is not fully reported yet: charges are still arriving")
    if late:
        raise RuntimeError("there is a charge after December 27")


def preflight(home=None, clock=time.time, say=print):
    try:
        reconcile(home, clock, say)
        say("PASS billing reconciled")
    except Exception as exc:
        say(f"FAIL billing reconciliation: {type(exc).__name__}: {str(exc)[:200]}")
        say("RESULT: STOP: a check failed")
        return False
    return economy.preflight(CFG, home or HOME, clock, say)


# ---------- running and scoring ----------
def run(home=HOME, out=None, clock=time.time):
    v2.allowed(CFG)
    reconcile(home, clock)
    return rebound(economy.run, RUNS=RUNS, Engine=v2.Pilot, scope=scope)(CFG, home, out, clock)


def criteria(rec, days):
    """PILOT.md's six. Only the token limit moved: it is this budget, set before the run."""
    c = readout.criteria(rec, days)
    used = c["checks"].pop("6. at most 900,000 tokens")["value"]
    c["checks"][f"6. at most {TOKENS:,} tokens"] = dict(ok=used <= TOKENS, value=used)
    return dict(usable=all(x["ok"] for x in c["checks"].values()), checks=c["checks"])


read = rebound(readout.read, criteria=criteria)


def settings(a):
    v2.allowed(CFG)
    return CFG


def grant(argv, **k):
    return economy.installer(settings, lambda p: None, sys.modules[__name__])(argv, **k)


def score():
    r = read(RUNS / CFG.study)
    r["free_measurement"].pop("each")
    print(json.dumps({k: r[k] for k in ("criteria", "free_measurement")}, indent=1))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["grant"]:
        return grant(argv[1:])
    if argv not in (["check"], ["reconcile"], ["preflight"], ["run", "--live"], ["score"]):
        raise SystemExit(__doc__)
    if argv == ["score"]:
        return score()
    if argv == ["reconcile"]:
        try:
            reconcile()
        except RuntimeError as exc:
            raise SystemExit(f"NOT RECONCILED: {exc}")
        return print("RECONCILED")
    if argv == ["preflight"]:
        raise SystemExit(0 if preflight() else 1)
    if argv == ["run", "--live"]:
        try:
            return print(json.dumps(run(), indent=1))
        finally:
            if (RUNS / CFG.study / "organization.sqlite").exists():
                score()
    db = sqlite3.connect(f"{(HOME / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        runs, _, held = expected(db)
        print(json.dumps(dict(version=version(), config=CFG.digest(), frozen_world=frozen.version(), settings=CFG.public(), policy=economy.POLICY,
                              today=economy.room(db, CFG, time.time()), december_27=dict(tokens=held, expected={k: f"${v:.4f}" for k, v in runs.items()}, total=f"${sum(runs.values()):.2f}")), indent=1))
    finally:
        db.close()


if __name__ == "__main__":
    main()
