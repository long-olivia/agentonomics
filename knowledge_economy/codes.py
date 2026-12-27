"""Rules and promises that readers find in what agents wrote (CODEBOOK.md), checked against what agents did. Taken from the other session's jobs
world (provenance/jobs_session) with this world's actions. Nothing here judges words."""
from collections import Counter
import json

DAYS, KINDS = 3, ("rule", "promise")
ACTS = dict(run="run_started_by", claim="claimed", invest="invested", pay="credits_given", give="record_given", offer="offered", accept="agreed", message="message_sent", page="shared_page_written", rest="rested")


def value(rec, who, test, days):
    """How much of the named act ``who`` did on these days: a count, or credits when the test asks for it."""
    n = 0
    for e in rec.by[ACTS[test["act"]]]:
        b = e["body"]
        if e["actor"] == who and b["day"] in days and test.get("field") in (None, b.get("field")) \
                and (test.get("to") is None or test["to"] == b.get("to") or isinstance(b.get("to"), list) and test["to"] in b["to"]):
            n += b["amount"] if test.get("unit") == "credits" else 1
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
                          or t.get("per", "day") not in ("day", "period") or t.get("unit") not in (None, "credits") or t.get("unit") and t["act"] != "pay"):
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
        elif e["kind"] in ("credits_given", "record_given", "offered", "agreed", "withdrew", "duty_kept", "duty_missed", "duty_late", "invested", "claim_settled"):
            shown = {k: v for k, v in b.items() if k not in ("day", "step", "maker", "before", "truth") and v is not None}
            lines.append(f"[{e['seq']}] day {b['day']}.{b['step'] + 1} {e['actor'] or 'world'} {e['kind'].replace('_', ' ')} {e['object'] or ''} {json.dumps(shown)}")
    return "\n".join(lines)
