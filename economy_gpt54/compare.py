"""The two runs side by side, from their logs, with the frozen scoring. No network. One run per model: it describes, it does not test."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from compute_economy import live, score, store
from compute_economy.engine import BANK
from compute_economy.rules import RUN, SETUP
from continuous_swarm.market_lab import canonical

HERE = Path(__file__).parent
BASE, NEW = HERE / "baseline", live.RUNS / "cswarm-econ-trade-gpt54-1"
TRADE = ("pay", "offer", "accept", "deliver", "end_contract")
TALK = re.compile(r"\b(trad(e|es|ing)|sell(ing|er)?|buy(ing|er)?|offers?|speciali[sz]\w*|other agents?|another agent|shared|A[1-5])\b", re.I)


def audit():
    """Setups a loner must buy, and how many of them somebody else has already paid for when the questions arrive."""
    kind, had, out, total = {q["id"]: q for q in BANK["questions"]}, defaultdict(set), [], Counter()
    for w in range(3):
        need = {a: {kind[b]["market"] for b in d[w]} - had[a] for a, d in BANK["deals"].items()}
        known = set().union(*had.values()) if had else set()
        alone, open_ = sum(map(len, need.values())), sum(len(m & known) for m in need.values())
        pooled = len(set().union(*need.values()) - known)
        out.append(f"wave {w + 1}: {alone} setups if everyone works alone; {open_} of them in markets another agent already has; {pooled} needed if pooled")
        total.update(alone=alone, open=open_, pooled=pooled)
        for a, m in need.items():
            had[a] |= m
    asked = Counter(b for d in BANK["deals"].values() for w in d for b in w)
    alone, pooled = total["alone"] * SETUP + sum(asked.values()) * RUN, total["pooled"] * SETUP + len(asked) * RUN
    return "\n".join(out + [f"one sample per question: {alone} credits alone, {pooled} pooled, {alone - pooled} to be shared by trading",
                            f"without any planning in wave 1: {total['open'] * SETUP} credits of avoidable setups in waves 2 and 3",
                            f"questions dealt to two agents: {sum(n == 2 for n in asked.values())}"])


def measure(directory):
    db = store.v1.readonly(directory / "organization.sqlite")
    try:
        s, run = score.summarize(db), score.Run(db)
        ev, of = run.ev, run.of
        t, x, z = s["together"], s["exposure_and_reliance"], s["specialization"]
        used = [e["body"]["usage"] for e in of["response"] + of["response_after_halt"]]
        begun = {e["object"]: e["t"] for e in of["step_started"]}
        took = [e["t"] - begun[e["object"]] for e in of["response"] if e["object"] in begun]
        calls = Counter((r[0], r[1]) for e in of["step_outcome"] for r in e["body"]["outcomes"])
        markets, designs = defaultdict(set), defaultdict(list)
        for e in of["experiment_requested"]:
            markets[e["body"]["market"]].add(e["actor"])
            for d in e["body"]["spec"]["designs"]:
                designs[canonical(d)].append(e["actor"])
        contracts = list(run.contracts.values())
        accepted = {e["object"] for e in of["contract_accepted"]}
        direct = [e for e in of["message_sent"] if e["body"]["to"] != "all"]
        setups, needed = z["setups"], len(markets)
        steps = [p["steps"] for p in s["agents"].values()]
        paused = sum(e["body"]["seconds"] for e in of["pause_excluded"])
        rows = {
            "Compute (read first)": {
                "Model": run.cfg["model"], "Reasoning effort": run.cfg["effort"], "Ended": s["ended"]["reason"] if isinstance(s["ended"], dict) else s["ended"],
                "Token budget": f"{run.cfg['budget']:,}", "Tokens used": f"{t['tokens']:,}", "Steps": t["steps"], "Steps per agent, fewest to most": f"{min(steps)} to {max(steps)}",
                "Tokens per step": round(t["tokens"] / t["steps"]) if t["steps"] else None, "Prompt tokens": f"{sum(u['prompt_tokens'] for u in used):,}",
                "Reasoning tokens": f"{sum(u.get('completion_tokens_details', {}).get('reasoning_tokens', 0) for u in used):,}",
                "Mean seconds per reply": round(sum(took) / len(took), 1) if took else None, "Minutes running": round((ev[-1]["t"] - ev[0]["t"] - paused) / 60, 1),
                "Pauses between days": len(of["pause_excluded"]), "Waves dealt because": ", ".join(w["why"] for w in s["waves"])},
            "Completed trades": {
                "Contracts delivered": sum(k["delivery"] is not None for k in contracts), "of which paid": sum(k["status"] == "completed" for k in contracts),
                "Credits paid under contracts": t["transfers"]["payment"], "Direct payments": len(of["paid"]), "Credits paid directly": t["transfers"]["transfer"],
                "Buyer-seller pairs": len(s["contracts"]["partners"]), "Prices": s["contracts"]["prices"] or "none"},
            "Attempted negotiation": {
                "Offers made": len(contracts), "Offers accepted": len(accepted), "Ended without delivery": sum(k["status"] == "ended" and k["delivery"] is None for k in contracts),
                "Trade calls refused by the system": sum(n for (c, ok), n in calls.items() if c in TRADE and not ok),
                "Direct messages": len(direct), "Messages to all": len(of["message_sent"]) - len(direct), "Replies": sum(e["body"]["reply_to"] is not None for e in of["message_sent"])},
            "Specialization": {
                "Share of designs in each agent's main market": z["share_in_main_market"], "The same, shuffled": z.get("if_shuffled"),
                "Markets set up per agent": ", ".join(str(sum(a in m for m in markets.values())) for a in run.names)},
            "Duplicated expenditure (credits)": {
                "Setups beyond the first in a market": (setups - needed) * SETUP, "Designs another agent had also run": sum(len(set(a)) - 1 for a in designs.values()) * RUN,
                "Own repeats, for more seeds": sum(len(a) - len(set(a)) for a in designs.values()) * RUN, "Total credits used": t["resources_used"]["total"]},
            "Accuracy": {"Right / wrong / unanswered of 30": " / ".join(str(t["questions"][k]) for k in ("correct", "wrong", "unanswered"))},
            "Net credits": {"Final balances": ", ".join(str(p["final_balance"]) for p in s["agents"].values()), "Sum": sum(p["final_balance"] for p in s["agents"].values()),
                            "Inequality (Gini)": s["inequality"]["final_balances"], "Stakes lost": t["stakes_lost"]},
            "Where answers came from": {**{k: x["answers_rested_on"].get(k, 0) for k in ("own experiment", "certified record", "another agent's statement", "nothing on record")},
                                        "False statements": x["false_statements"], "Answers relying on one": x["answers_that_relied_on_one"]}}
        said = [(e["object"], e["actor"], " ".join(e["body"]["intent"].split())) for e in of["step_intent"] if TALK.search(e["body"]["intent"])]
        pairs = [f"{p['buyer']} from {p['seller']}: {p['deliveries']}" for p in s["contracts"]["partners"] if p["deliveries"] > 1]
        return rows, said, pairs
    finally:
        db.close()


def compare(base=BASE, new=NEW, out=HERE / "comparison"):
    runs = [measure(base)] + ([measure(new)] if (new / "organization.sqlite").exists() else [])
    names = ["GPT-5.4 mini", "GPT-5.4"][:len(runs)]
    text = ["# Trade economy: GPT-5.4 mini and GPT-5.4", "", "One run per model. Differences may be chance, and the models also differ in steps and compute. This is exploratory, not causal.", ""]
    for part, rows in runs[0][0].items():
        text += [f"## {part}", "", f"| | {' | '.join(names)} |", "|---" * (len(names) + 1) + "|"]
        text += [f"| {k} | {' | '.join(str(r[0][part][k]) for r in runs)} |" for k in rows] + [""]
    text += ["## For a reader", "", "Norms are judged by the original protocol: agents set the rule themselves, and at least two act on it on two later occasions.", ""]
    for name, (_, said, pairs) in zip(names, runs):
        text += [f"### {name}", "", f"- Repeat partners: {'; '.join(pairs) or 'none'}", f"- Intents that mention trade, sharing or another agent: {len(said)}", *(f"  - {o}: {w}" for o, _, w in said), ""]
    out.mkdir(exist_ok=True)
    (out / "COMPARISON.md").write_text("\n".join(text))
    (out / "comparison.json").write_text(json.dumps({n: r[0] for n, r in zip(names, runs)}, indent=1) + "\n")
    return "\n".join(text)
