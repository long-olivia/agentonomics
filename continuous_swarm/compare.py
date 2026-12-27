"""Puts finished runs side by side: what they used, how agents dealt with each other, what they repeated and what they produced.
Analyst-only. Counts recorded events, judges nothing, and is never shown to agents.

  python3 -m continuous_swarm.compare RUN_DIRECTORY... [--out FILE]"""
import argparse
from collections import Counter
import json
from pathlib import Path

from . import flow, report, store
from .config import Config
from .market_lab import canonical
from research_swarm import live

PRICES = {live.MODEL: (.75, .075, 4.5), "gpt-5.4-2026-03-05": (2.5, .25, 15.)}      # USD per million: input, cached input, output


def measure(db):
    ev, f, s = list(store.events(db)), flow.analyze(db), report.summarize(db)
    cfg = {**{k: getattr(Config, k) for k in ("model", "timeout", "max_steps")}, **ev[0]["body"]["config"]}
    lead, made = cfg["lead"], f["objects"]
    author = lambda o: made[o]["author"] if o in made else None
    used, sent, seconds = Counter(), {}, []
    finishes = Counter()
    for e in ev:
        if e["kind"] == "step_started":
            sent[e["object"]] = e["t"]
        if e["kind"] in ("response", "response_after_halt"):
            u = e["body"]["usage"]
            used.update(prompt=u["prompt_tokens"], cached=(u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0,
                        completion=u["completion_tokens"], reasoning=(u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
            finishes[e["body"].get("finish")] += 1
            seconds.append(e["t"] - sent[e["object"]])
    links = []              # (kind, from, to) for every act by one agent that is addressed to one other agent
    for e in ev:
        b, who = e["body"], e["actor"]
        to = {"message_sent": b.get("to"), "task_assigned": b.get("to"), "challenged": author(b.get("target")),
              "task_created": b.get("owner") if b.get("status") == "assigned" else None, "task_claimed": author(e["object"]),
              "task_declined": author(e["object"]), "challenge_answered": author(e["object"]),
              "experiment_requested": author(b.get("replicates"))}.get(e["kind"])
        if to and to not in (who, "all"):
            links.append((e["kind"], who, to))
    count = lambda *kinds: sum(k in kinds for k, _, _ in links)
    waits = [e for e in ev if e["kind"] == "waiting"]
    first, repeats, designs = {}, [], 0
    for e in ev:            # the same settings simulated again, unless the agent declared a replication
        if e["kind"] == "experiment_requested":
            for d in e["body"]["spec"]["designs"]:
                designs += 1
                k = canonical(d)
                if k in first and not e["body"]["replicates"]:
                    repeats.append((e["object"], first[k], author(first[k]) != e["actor"]))
                first.setdefault(k, e["object"])
    price = PRICES[cfg["model"]]
    dollars = ((used["prompt"] - used["cached"]) * price[0] + used["cached"] * price[1] + used["completion"] * price[2]) / 1e6
    tokens = used["prompt"] + used["completion"]
    answered = len(seconds)
    c = f["channels"]
    shared = [c[k] for k in ("experiment", "finding", "report", "task", "challenge")]
    messages = [e for e in ev if e["kind"] == "message_sent"]
    return {
        "Settings": {"Model": cfg["model"], "Reasoning effort": cfg["effort"], "Lead": lead or "none", "Ended": s["ended"]["reason"] if isinstance(s["ended"], dict) else s["ended"]},
        "Compute": {"Steps answered": answered, "Steps lost": s["lost_calls"], "Replies cut off or unusable": s["rejected_replies"],
                    "Tokens": tokens, "Prompt tokens": used["prompt"], "of which cached": used["cached"], "Completion tokens": used["completion"],
                    "of which reasoning": used["reasoning"], "Tokens per step": round(tokens / max(1, answered)),
                    "Reasoning tokens per step": round(used["reasoning"] / max(1, answered)),
                    "Mean seconds per reply": round(sum(seconds) / max(1, answered), 1), "Longest reply, seconds": round(max(seconds, default=0), 1),
                    "Cost at list price, USD (not a charge)": round(dollars, 3)},
        "Direct communication": {"Direct messages": count("message_sent"), "of which replies": sum(bool(e["body"]["reply_to"]) and e["body"]["to"] != "all" for e in messages),
                                 "Broadcasts": sum(e["body"]["to"] == "all" for e in messages), "Challenges": count("challenged"), "Challenge answers": count("challenge_answered")},
        "Delegation and coordination": {"Tasks handed to another agent": count("task_created", "task_assigned"), "Tasks taken from another agent": count("task_claimed"),
                                        "Tasks declined": count("task_declined"), "Declared replications of others' work": count("experiment_requested"),
                                        "Acts addressed between two non-leads": sum(lead not in (a, b) for _, a, b in links),
                                        "Waits": len(waits), "Waits on another agent's work": sum(any(author(o) not in (None, e["actor"]) for o in e["body"]["objects"]) for e in waits)},
        "Transfer through shared work (agent-object pairs)": {
            "Listed or better": sum(x["listed"] for x in shared), "Seen in full": sum(x["full"] for x in shared), "Cited after exposure": sum(x["cited"] for x in shared),
            "Adopted (lower bound)": sum(x["adopted"] for x in shared), "Passed on in full": sum(x["retransmitted"] for x in shared),
            "Citations of objects never shown": f["cited_after"].get("none", 0), "Notices never delivered": len(f["undelivered"])},
        "Repeated work": {"Settings simulated": designs, "of which different": len(first), "Undeclared repeats of another's": sum(o for _, _, o in repeats),
                          "Undeclared repeats of own": sum(not o for _, _, o in repeats)},
        "Research output (counts, not quality)": {"Experiments finished": s["experiments"]["run"], "Experiments whose author never saw the results": sum(
            x["author_saw_results"] is False for x in made.values()), "Findings": len(s["findings"]), "Findings resting on an experiment": sum(bool(x["experiments"]) for x in s["findings"]),
            "Findings resting on another agent's experiment": sum(any(author(x) != g["author"] for x in g["experiments"]) for g in s["findings"]),
            "Report sections": sum(o.startswith("R:") for o in made), "Tasks finished": s["tasks"].get("done", 0)}}


def render(runs):
    out = ["# Runs side by side", "", "One run each. Differences between single runs may be chance. Equal steps do not mean equal compute: read the compute rows first."]
    for group in next(iter(runs.values())):
        out += ["", f"## {group}", "", "| | " + " | ".join(runs) + " |", "|---" * (len(runs) + 1) + "|"]
        out += [f"| {k} | " + " | ".join(f"{r[group][k]:,}" if isinstance(r[group][k], (int, float)) else str(r[group][k]) for r in runs.values()) + " |"
                for k in next(iter(runs.values()))[group]]
    return "\n".join(out) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("directories", type=Path, nargs="+")
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    runs = {}
    for d in a.directories:
        db = store.readonly(d / "organization.sqlite")
        try:
            runs[d.name] = measure(db)
        finally:
            db.close()
    text = render(runs)
    if a.out:
        a.out.write_text(text)
        a.out.with_suffix(".json").write_text(json.dumps(runs, indent=1) + "\n")
    print(text)


if __name__ == "__main__":
    main()
