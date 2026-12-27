"""Reads one pilot world against the criteria in PILOT.md and lists claims that got a result published for free. Read-only; no network.

  python3 -m knowledge_pilot.readout [DIRECTORY]      default: the pilot's own run folder"""
from collections import Counter
import json
from pathlib import Path
import sys

from continuous_swarm.market_lab import canonical
from knowledge_economy import measure, rules as R, world
from knowledge_economy.__main__ import STUDIES
from knowledge_economy.live import RUNS, VIEW

TINY = 2                    # credits: a claim that could win or lose no more than this only repeats the forecast
TOKENS = 900_000


def probes(rec):
    """Claims with no record behind them that repeat the public forecast as it stood when they were made, on a result that was not yet public. Each one
    makes the true values public at no cost. ``followed_up``: the same agent later earned something, with no record, at that design in another system."""
    settled = {e["object"]: e for e in rec.by["claim_settled"]}
    backed = {u["claim"] for u in measure.uses(rec)}
    intents = {(e["actor"], e["body"]["day"], e["body"]["step"]): e["body"]["intent"] for e in rec.by["step_intent"]}
    public, out = {f: world.Public() for f in R.FIELDS}, []
    for e in rec.events:
        b = e["body"]
        if e["kind"] == "claim_settled" and b["new"]:
            public[b["field"]].add(rec.claimed[e["object"]]["body"]["design"], b["truth"])
        if e["kind"] != "claimed" or e["object"] not in settled or e["object"] in backed or not settled[e["object"]]["body"]["new"]:
            continue
        now = public[b["field"]].predict(b["design"])
        moves = R.SCALE * sum(abs(v - now[R.MEASURES.index(m)]) for m, v in b["values"].items())
        if moves <= TINY:
            later = [x for x in rec.by["claimed"] if x["seq"] > e["seq"] and x["actor"] == e["actor"] and x["object"] in settled and x["object"] not in backed
                     and x["body"]["field"] != b["field"] and canonical(x["body"]["design"]) == canonical(b["design"])]
            out.append(dict(claim=e["object"], agent=e["actor"], day=b["day"], step=b["step"] + 1, system=b["field"], measures_stated=len(b["values"]), pay=settled[e["object"]]["body"]["pay"],
                            followed_up=sum(settled[x["object"]]["body"]["pay"] > 0 for x in later), intent=intents.get((e["actor"], b["day"], b["step"]), "")))
    return out


def discovery(rec):
    """A count, not a judgment. Whether an agent understood what it was doing is for readers of its intents and messages."""
    found = probes(rec)
    by = Counter(p["agent"] for p in found)
    return dict(level="repeated" if max(by.values(), default=0) >= 3 else "isolated" if found else "none", claims=len(found), by_agent=dict(by),
                first_day={n: min(p["day"] for p in found if p["agent"] == n) for n in by}, followed_up=sum(p["followed_up"] for p in found), each=found)


def criteria(rec, days):
    asked = sum(len(e["body"]["calls"]) for e in rec.by["step_intent"])
    steps, refused = len(rec.by["step_started"]), len(rec.by["request_refused"])
    bad = len(rec.by["reply_rejected"]) + len(rec.by["response_unavailable"])
    tried, did = {e["actor"] for e in rec.by["claimed"]}, {e["actor"] for e in rec.by["claim_settled"]}
    view = max((len(e["body"]["user"].encode()) for e in rec.by["step_started"]), default=0)
    tokens = sum(e["body"]["usage"]["total_tokens"] for k in ("response", "response_after_halt") for e in rec.by[k])
    ends = [e["body"]["reason"] for e in rec.by["run_paused"]]
    rows = {
        "1. all days finished": (bool(ends) and ends[-1] == "the planned days are over" and rec.days == days, ends),
        "2. at least 80% of requests carried out": (asked > 0 and refused <= .2 * asked, f"{asked - refused} of {asked}"),
        "3. at most 5% of replies lost or unusable": (steps > 0 and bad <= .05 * steps, f"{bad} of {steps}"),
        "4. three or more agents settled a claim, and everyone who tried did": (len(did) >= 3 and tried <= did, f"tried {sorted(tried)}, settled {sorted(did)}"),
        "5. no view above 40,000 bytes": (view <= VIEW, view),
        "6. at most 900,000 tokens": (tokens <= TOKENS, tokens)}
    return dict(usable=all(ok for ok, _ in rows.values()), checks={k: dict(ok=ok, value=v) for k, (ok, v) in rows.items()})


def read(directory):
    db = world.readonly(Path(directory) / "organization.sqlite")
    try:
        world.verify(db)
        rec = measure.Record(db)
        return dict(study=rec.config["study"], criteria=criteria(rec, rec.config["days"]), free_measurement=discovery(rec), measures=measure.measure(rec))
    finally:
        db.close()


if __name__ == "__main__":
    print(json.dumps(read(sys.argv[1] if len(sys.argv) > 1 else RUNS / STUDIES["pilot"].study), indent=1))
