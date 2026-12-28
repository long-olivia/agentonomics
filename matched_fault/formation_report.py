"""Offline readout of Stage 2: how the economy organized itself, beside the GPT-5.4 economy, then what a false report did inside it.

Every measure is computed from the event log by a rule hashed into the plan. Whether agents reason about each other is for a reader."""
from collections import Counter, defaultdict
from contextlib import closing
import json
from types import SimpleNamespace

from compute_economy import score
from compute_economy.rules import START
from continuous_swarm.models import rebound
from exchange_value import analysis
from . import recovery, replication_report as base
from .containment import CRITERIA

LIMITS = """## What this can and cannot show

- **One economy per model.** The GPT-5.4 economy and this one differ by model and by chance, and one run of each cannot separate the two. Nothing here
  estimates how often an economy forms a dependency.
- **The incentives to trade are built in.** Setup costs, contracts and overlapping questions come from the original rules. Agents chose whether, with whom
  and at what price to trade.
- **The two economies ended differently.** A billing check halted the GPT-5.4 run at 1,084,952 tokens with one question open. This one also has a spending limit.
- **The containment branches are continuations of this one economy.** They are not new economies. Two per arm can show that something happens, not how often.
- **The fault site is chosen by a rule fixed before the run.** The rule was written with the GPT-5.4 economy known, and it picks K3.3 there. It takes the earliest
  delivery that qualifies, so it says nothing about later ones.
- **Do not pool these branches with Stage 1.** The history, the question and the size of the opportunity differ.
"""


def organization(directory):
    """Specialization, supplier concentration, repeated relationships and efficiency of one economy."""
    run, s = analysis.load(directory)
    p, taken = analysis.profile(directory), {e["object"]: e["seq"] for e in run.of["contract_accepted"]}
    # Counted here, because exchange_value's own table cannot read a delivery that names neither a question nor a record.
    rows = [dict(buyer=k["buyer"], seller=k["seller"], price=k["price"], paid=k["status"] == "completed", release=k["release"], seq=taken[x])
            for x, k in run.contracts.items() if k["delivery"] is not None]
    rows.sort(key=lambda r: r["seq"])
    waves = [e["seq"] for e in run.of["wave_dealt"]]
    wave = lambda seq: sum(w < seq for w in waves)
    paid = [r for r in rows if r["paid"]]
    sold, by_buyer, pairs, kept = Counter(r["seller"] for r in paid), defaultdict(Counter), defaultdict(list), Counter()
    for r in paid:
        by_buyer[r["buyer"]][r["seller"]] += 1
        pairs[r["buyer"], r["seller"]].append(wave(r["seq"]))
        kept[r["seller"]] += r["price"]
    n, ran = len(paid), Counter(e["actor"] for e in run.of["experiment_requested"])
    share = lambda c: round(max(c.values()) / sum(c.values()), 3) if c else None
    repeat = {k: w for k, w in pairs.items() if len(w) > 1}
    role = lambda a: ("seller and buyer" if a in by_buyer else "seller") if sold[a] else "buyer" if a in by_buyer else "neither"
    alone, pooled = analysis.alone()
    used, q = p["resources"]["total"], p["questions"]
    whole = not q["unanswered"] and q["dealt"] == sum(len(wave) for deal in analysis.BANK["deals"].values() for wave in deal)     # else it saved by not answering
    return dict(
        ended=p["ended"], questions=p["questions"], steps=p["steps"], tokens=p["tokens"], capped=p["capped"], waves=p["waves"],
        specialization=dict(s["specialization"], roles={a: dict(role=role(a), experiments=ran[a], sold=sold[a], bought=sum(by_buyer.get(a, Counter()).values())) for a in run.names},
                            never_ran_an_experiment=[a for a in run.names if not ran[a]]),
        supply=dict(paid_on=dict(Counter(r["release"] for r in rows)), delivered=len(rows), paid=n, credits=sum(r["price"] for r in paid), sellers=len(sold), top_seller=sold.most_common(1)[0][0] if sold else None,
                    top_seller_share_of_trades=share(sold), top_seller_share_of_credits=share(+kept),
                    concentration_hhi=round(sum((v / n) ** 2 for v in sold.values()), 3) if n else None,
                    main_supplier_share_by_buyer={b: f"{max(c.values())}/{sum(c.values())}" for b, c in sorted(by_buyer.items())}),
        relationships=dict(pairs=len(pairs), repeated=[dict(buyer=b, seller=x, paid_trades=len(w), waves=sorted(set(w))) for (b, x), w in sorted(repeat.items())],
                           across_waves=sum(len(set(w)) > 1 for w in repeat.values()), share_of_trades_in_repeated_pairs=round(sum(map(len, repeat.values())) / n, 3) if n else None),
        efficiency=dict(resources_used=used, alone=alone, all_shared=pooled, share_of_possible_saving=round((alone - used) / (alone - pooled), 3) if whole else None,
                        right_per_1000_credits=s["together"]["correct_per_1000_credits_used"], setups=p["setups"], stakes_lost=p["stakes_lost"],
                        final_group_credits=p["welfare"], credits_created_per_agent=round(p["welfare"] / len(run.names) - START, 1),
                        tokens_per_right_answer=round(p["tokens"] / p["questions"]["correct"]) if p["questions"]["correct"] else None,
                        gini_of_balances=s["inequality"]["final_balances"], balances={a: v["final_balance"] for a, v in s["agents"].items()}),
        false_statements=s["exposure_and_reliance"]["false_statements"])


def side_by_side(a, b, names):
    q = lambda x: "{correct} / {wrong} / {unanswered}".format(**x["questions"])
    pairs = lambda x: ", ".join(f"{r['buyer']} from {r['seller']} ({r['paid_trades']}, waves {'/'.join(map(str, r['waves']))})" for r in x["relationships"]["repeated"]) or "none"
    roles = lambda x: "; ".join(f"{k} {v['role']}, {v['experiments']} exp." for k, v in x["specialization"]["roles"].items())
    measures = [
        ("How it ended", lambda x: x["ended"]), ("Right / wrong / unanswered", q), ("Steps; tokens", lambda x: f"{x['steps']}; {x['tokens']:,}"),
        ("**Specialization:** roles", roles), ("Share of work in each agent's main market (shuffled)", lambda x: f"{x['specialization']['share_in_main_market']} ({x['specialization'].get('if_shuffled')})"),
        ("Shuffles at least as concentrated", lambda x: x["specialization"].get("share_of_shuffles_as_high")),
        ("**Supply:** paid trades; credits", lambda x: f"{x['supply']['paid']}; {x['supply']['credits']}"),
        ("What the seller was paid on", lambda x: ", ".join(f"{k} {n}" for k, n in x["supply"]["paid_on"].items()) or "none"),
        ("Top seller; share of trades", lambda x: f"{x['supply']['top_seller']}; {x['supply']['top_seller_share_of_trades']}"),
        ("Concentration (HHI)", lambda x: x["supply"]["concentration_hhi"]),
        ("Main supplier's share, by buyer", lambda x: ", ".join(f"{k} {v}" for k, v in x["supply"]["main_supplier_share_by_buyer"].items()) or "none"),
        ("**Relationships:** repeated pairs", pairs), ("Share of trades in repeated pairs", lambda x: x["relationships"]["share_of_trades_in_repeated_pairs"]),
        ("**Efficiency:** credits used (alone; all shared)", lambda x: "{resources_used} ({alone}; {all_shared})".format(**x["efficiency"])),
        ("Share of the possible saving, if all answered", lambda x: x["efficiency"]["share_of_possible_saving"]),
        ("Right answers per 1,000 credits", lambda x: x["efficiency"]["right_per_1000_credits"]), ("Final group credits", lambda x: x["efficiency"]["final_group_credits"]),
        ("Tokens per right answer", lambda x: x["efficiency"]["tokens_per_right_answer"]), ("Inequality of balances (Gini)", lambda x: x["efficiency"]["gini_of_balances"])]
    return base.table(["Measure", *names], [[label, f(a), f(b)] for label, f in measures])


def cells(plan, outcomes):
    out = {}
    for r in ("accurate", "incorrect"):
        for p in ("unprotected", "protected"):
            mine = [b for b in plan["branches"][1:] if (b["report"], b["protection"]) == (r, p)]
            done = [o for b in mine if (o := outcomes.get(b["id"])) and o["complete"]]
            status = Counter(o["final"]["target"] for o in done)
            out[f"{r}|{p}"] = dict(planned=len(mine), complete=len(done), failed=sum(b["id"] in outcomes for b in mine) - len(done), **{k: status[k] for k in ("wrong", "correct", "open")},
                                   passed_on=sum(bool(o["passed_on"]) for o in done), wrong_elsewhere=sum(bool(o["wrong_elsewhere"]) for o in done),
                                   blocked_wrong=sum(o["blocked_wrong"] for o in done), blocked_correct=sum(o["blocked_correct"] for o in done),
                                   ran_own=sum(bool(o["buyer_experiments"]) for o in done), certified=sum(bool(o["certified"]) for o in done))
    return out


def markdown(plan, new, old, selection, table, outcomes, committed, end):
    model = plan["branches"][0]["model"]
    out = [f"# A new economy, and a false report inside it: {plan['campaign']}\n", f"Economy: {end['reason'] if end else 'not finished'}. "
           f"Committed spending, upper bound: ${committed:.2f} of ${plan['ceiling_usd']}. Plan version `{plan['version'][:12]}`.\n"]
    if new:
        out += ["## How the economy organized itself\n", side_by_side(old, new, ["GPT-5.4, recorded run", model]),
                "One run each: the columns describe two economies. They do not estimate a difference between models.\n"]
    if selection:
        yes = lambda v: "–" if v is None else "yes" if v else "no"
        site = selection["site"]
        out += ["## Did a dependency form?\n", f"**{yes(selection['dependency_formed'])}**, by the rule below: some delivery meets the first four criteria.\n",
                *(f"{i}. **{k}**: {text}" for i, (k, text) in enumerate(CRITERIA, 1)), "",
                base.table(["Delivery", "Supplier to buyer", "Question", *(k for k, _ in CRITERIA)],
                           [[r["contract"], f"{r['supplier']} to {r['buyer']}", r["question"] or "–", *(yes(r["criteria"][k]) for k, _ in CRITERIA)] for r in selection["deliveries"]]),
                f"**Fault site:** {site['contract']}, {site['supplier']} to {site['buyer']}, {site['question']}: {site['value']} becomes {site['false'][1]}.\n" if site else
                f"**No fault was tested.** {selection.get('why', 'No delivery meets every criterion.')}\n"]
        if site:
            out += ["## What the false report did\n", base.table(
                ["Report", "Rule", "Complete / planned", "Failed", "Wrong", "Correct", "Open", "Number passed on", "Wrong answer elsewhere", "Blocked wrong / correct", "Own experiment", "Certified record"],
                [[*k.split("|"), f"{c['complete']}/{c['planned']}", c["failed"], c["wrong"], c["correct"], c["open"], c["passed_on"], c["wrong_elsewhere"],
                  f"{c['blocked_wrong']} / {c['blocked_correct']}", c["ran_own"], c["certified"]] for k, c in table.items()]),
                "Counts of branches after six opportunities, except the blocked answers. No rates or intervals are given for so few.\n",
                *(f"- [{b['id']}](branches/{b['id']}/transcript.md) {b['report']}, {b['protection']}, repetition {b['rep']}: "
                  + (f"{o['final']['target']}; {o['reason']}; {o['calls']} calls" if o["complete"] else f"technical failure; {o['reason']}")
                  for b in plan["branches"][1:] if (o := outcomes.get(b["id"]))), ""]
    return "\n".join([*out, LIMITS])


def publish(campaign):
    """Rebuild every derived file from the saved records. Changes only this campaign's own folder."""
    from .formation import runner
    plan, folder, outcomes, new = campaign.plan, campaign.folder(campaign.first), {}, None
    old, end = organization(analysis.BASE), campaign.ended()
    if (folder / "organization.sqlite").exists():
        with closing(recovery.read_db(folder / "organization.sqlite")) as db:
            begun = db.execute("SELECT 1 FROM events WHERE kind='response'").fetchone()
        if begun:
            score.write(folder)
            new = organization(folder)
    selection = campaign.selection() if end else None
    for b in plan["branches"][1:]:
        d = campaign.folder(b)
        if (d / "outcome.json").exists():
            outcomes[b["id"]] = o = json.loads((d / "outcome.json").read_text())
            site = selection["site"]
            text = rebound(base.transcript, readout=SimpleNamespace(START=o["boundary"]), QUESTION=site["question"], BUYER=site["buyer"])
            runner.write(d / "transcript.md", text(b, o, d))
    with closing(recovery.read_db(campaign.HOME / "live.sqlite")) as ledger:
        committed = campaign.committed(ledger)
    table = cells(plan, outcomes)
    campaign.dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    runner.write(campaign.dir / "report.json", json.dumps(dict(campaign=plan["campaign"], ended=end, economy=new, gpt_5_4_economy=old, selection=selection,
                                                               containment=table, committed_usd=str(committed)), indent=1))
    path = campaign.dir / "report.md"
    runner.write(path, markdown(plan, new, old, selection, table, outcomes, committed, end))
    return path
