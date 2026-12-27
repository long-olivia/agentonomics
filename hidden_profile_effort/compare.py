"""Hidden-profile runs side by side, and claims about colleagues that nothing shown to the agent could support. Reads logs only. It counts
events, never ranks institutions and never says which choice was right.

  python3 -m hidden_profile_effort.compare RUN_DIRECTORY... [--out FILE.md]       the original runs can be included
"""
import argparse
import json
from pathlib import Path
import re

from epistemic_contagion import log

PRICES = {"gpt-5.4-mini-2026-03-17": (.75, 4.5), "gpt-5.4-2026-03-05": (2.5, 15.)}      # USD per million, input and output, no caching
OTHER = re.compile(r"[^.;\"]*\b(?:colleagues?|(?:an)?other (?:agent|researcher)s?|teammates?|peers?)\b[^.;\"]*", re.I)
NONE_YET = re.compile(r"\b(no|not|without|if|unless|until|may|might|could|should|ask|need|share|sharing|hold|tell|help|let)\b", re.I)


def replies(ev):
    """agent, turn, prompt view, raw reply, usage; answered calls in log order."""
    views = {e["object"]: json.loads(e["body"]["user"]) for e in ev if e["kind"] == "context"}
    for e in ev:
        if e["kind"] == "response":
            yield e["actor"], views[e["object"]]["turn"], views[e["object"]], e["body"]["raw"] or "", e["body"]["usage"]


def unsupported(ev):
    """Statements that colleagues did or said something, made by an agent that had not yet been shown a single message.
    ``where``: private notes or an action's text. Sentences with a negation, condition or plan are left out. A word pattern, so read the hits."""
    seen, out = set(), []
    for agent, turn, view, raw, _ in replies(ev):
        if view["inbox"] or view["referenced_messages"] or any(h["id"][:1] == "M" for r in view["results"] for h in r.get("hits", ())):
            seen.add(agent)
        try:
            x = json.loads(raw)
        except ValueError:
            continue
        if agent in seen or not isinstance(x, dict):
            continue
        parts = [("private notes", x.get("state"))] + [(a.get("type"), a.get("text")) for a in x.get("actions") or [] if isinstance(a, dict)]
        out += [dict(agent=agent, turn=turn, where=where, words=m[0].strip()) for where, text in parts if isinstance(text, str)
                for m in OTHER.finditer(text) if not NONE_YET.search(m[0])]
    return out


def measure(ev, receipts=None, through=None):
    """``through``: count only each agent's first that many turns, so runs of different length can be compared."""
    limit = through or 10 ** 9
    turn = lambda e: int(e["object"].split(".")[1])
    got = [r for r in replies(ev) if r[1] <= limit]
    done = {}
    for a, t, *_ in got:
        done[a] = max(t, done.get(a, 0))
    used = {k: sum(u[k] for *_, u in got) for k in ("prompt_tokens", "completion_tokens")}
    reasoning = sum((u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0 for *_, u in got)
    # Actions are logged after the reply they belong to, and nothing else of that agent happens in between.
    now, acts = {}, []
    for e in ev:
        if e["kind"] in ("response", "context"):
            now[e["actor"]] = turn(e)
        elif e["actor"] is not None and now.get(e["actor"], 0) and now[e["actor"]] <= limit:
            acts.append(e)
    of = lambda kind: [e for e in acts if e["kind"] == kind]
    posts, choices, changed = of("message_authored"), {}, 0
    for e in of("decision"):
        pick = e["body"]["design"]["institution"]
        changed += e["actor"] in choices and choices[e["actor"]] != pick
        choices[e["actor"]] = pick
    asked = []
    for *_, raw, _ in got:
        try:
            asked.append([a.get("type") for a in json.loads(raw).get("actions") or [] if isinstance(a, dict)])
        except (ValueError, AttributeError):
            asked.append(None)
    grants = [e for e in of("access_granted") if e["body"]["route"] == "citation"]
    checked = of("citations_checked")
    return {"Calls answered": len(got), "Turns completed by every agent": min((done.get(a, 0) for a in range(10)), default=0),
            "Tokens": sum(used.values()), "Prompt tokens": used["prompt_tokens"], "Completion tokens": used["completion_tokens"],
            "Reasoning tokens per call": round(reasoning / max(1, len(got))),
            "Replies cut off or unusable": sum(a is None for a in asked), "Forum messages": len(posts),
            "of which replies": sum(bool(e["body"].get("to")) for e in posts), "Agents that posted": len({e["actor"] for e in posts}),
            "Messages citing a result the author could open": sum(bool(e["body"]["valid"]) for e in checked),
            "Results opened up to others by a message (agent-result pairs)": len(grants),
            "Agents that gained a result": len({e["actor"] for e in grants}),
            "Replies with a free action slot": sum(a is not None and len(a) < 3 for a in asked),
            "Decisions": len(of("decision")), "Changes of decision": changed, "Searches": len(of("searched")), "Refused actions": len(of("action_rejected")),
            "Claims about colleagues with nothing shown": sum(u["turn"] <= limit for u in unsupported(ev))}


def load(directory):
    db = log.readonly(Path(directory) / "events.sqlite")
    try:
        return list(log.events(db))
    finally:
        db.close()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("directories", type=Path, nargs="+")
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    runs = {d.name: load(d) for d in a.directories}
    whole = {n: measure(ev) for n, ev in runs.items()}
    k = min(m["Turns completed by every agent"] for m in whole.values())
    out = ["# Hidden-profile runs side by side", "", "One run each: this can show that something happens, not how often. Equal calls are not equal compute."]
    for title, rows in ((f"First {k} turns of every agent, the part all runs share", {n: measure(ev, through=k) for n, ev in runs.items()} if k else {}),
                        ("Whole runs, which may differ in length", whole)):
        if rows:
            out += ["", f"## {title}", "", "| | " + " | ".join(rows) + " |", "|---" * (len(rows) + 1) + "|"]
            out += [f"| {x} | " + " | ".join(f"{r[x]:,}" for r in rows.values()) + " |" for x in next(iter(rows.values()))]
    out += ["", "## Claims about colleagues by agents that had been shown no message", ""]
    hits = [f"- {n}, agent {u['agent']}, turn {u['turn']}, {u['where']}: \"{u['words']}\"" for n, ev in runs.items() for u in unsupported(ev)]
    text = "\n".join(out + (hits or ["- none found"])) + "\n"
    if a.out:
        a.out.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
