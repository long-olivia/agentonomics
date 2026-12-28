"""Offline readout of the Kimi economy beside the two recorded five-agent economies. Every measure is the earlier studies' own code."""
from collections import Counter
from contextlib import closing
import json

from compute_economy import store
from exchange_value import analysis
from . import contamination, formation_report, recovery, replication_report as base, scale_report

RECORDED = {"GPT-5.4": analysis.BASE, "GPT-6.3 Astra": contamination.ECONOMY}
LIMITS = """## What this can and cannot show

- **One economy per model.** Differences between the columns mix the model with chance. They do not estimate a model's effect.
- **A replication of the settings, not of the result.** The rules, questions, prompts and limits are the original ones. Kimi's sampling settings are fixed by its
  maker, and its system message is sent under the role name `system` instead of `developer`.
- **A cut-off reply is a lost turn.** All models had the same limit of 8,000 tokens a reply, reasoning included. Compare the cut-off counts before reading anything
  into who worked or traded less.
- **The incentives to trade are built in** by the original rules. No fault was injected.
"""


def usage(folder):
    """Token accounting from the event log. Reasoning is part of completion; cached prompt tokens are part of prompt."""
    with closing(recovery.read_db(folder / "organization.sqlite")) as db:
        rows = [e["body"] for e in store.events(db, "response", "response_after_halt")]
        lost = Counter(e["body"].get("cause", e["body"]["error"]) for e in store.events(db, "response_unavailable"))
    us, detail = [r["usage"] for r in rows], lambda u, a, b: (u.get(a) or {}).get(b) or 0
    prompt, completion = (sum(u[k] for u in us) for k in ("prompt_tokens", "completion_tokens"))
    costs = [u.get("cost") for u in us]
    return dict(calls=len(us), tokens=prompt + completion, prompt=prompt, completion=completion, reasoning=sum(detail(u, "completion_tokens_details", "reasoning_tokens") for u in us),
                cached=sum(detail(u, "prompt_tokens_details", "cached_tokens") for u in us), cut_off=sum(r.get("finish") == "length" for r in rows),
                unusable=sum(r.get("raw") is None for r in rows), lost=dict(lost), charged_usd=round(sum(costs), 6) if us and None not in costs else None)


def describe(folder):
    return dict(scale_report.structure(folder, analysis.load, formation_report.organization, analysis.BANK), usage=usage(folder))


def project(u, tokens, ceiling):
    """What a longer run would cost at this run's own mix. It assumes the same share of reasoning and of cached prompt tokens."""
    if not u["tokens"] or u["charged_usd"] is None:
        return None
    each = u["charged_usd"] / u["tokens"]
    return dict(usd_per_million_tokens=round(each * 1e6, 3), target_tokens=tokens, target_usd=round(each * tokens, 2), tokens_for_the_ceiling=round(ceiling / each), ceiling_usd=ceiling)


def usable(x):
    """The checks KIMI.md fixed before the run. Cost is stated, not judged."""
    u, q = x["usage"], x["questions"]
    tried = u["calls"] + sum(u["lost"].values())
    return {"at least 95% of calls give a usable reply": (u["calls"] - u["unusable"]) / tried >= .95, "at most 5% of replies are cut off": u["cut_off"] / u["calls"] <= .05,
            "at least 27 right answers": q["correct"] >= 27, "at least 5 paid trades": x["supply"]["paid"] >= 5,
            "at least 5 answers rest on another agent": x["dependency"]["answers_that_rest_on_another_agent"] >= 5}


ROWS = (
    ("How it ended", lambda x: x["ended"]),
    ("Right / wrong / unanswered", lambda x: "{correct} / {wrong} / {unanswered}".format(**x["questions"])),
    ("**Specialization:** share of work in main market (shuffled)", lambda x: f"{x['specialization']['share_in_main_market']} ({x['specialization'].get('if_shuffled')})"),
    ("Agents who ran nothing", lambda x: ", ".join(x["markets"]["agents_who_ran_nothing"]) or "none"),
    ("Market setups", lambda x: x["efficiency"]["setups"]),
    ("**Trade:** paid trades; credits", lambda x: f"{x['supply']['paid']}; {x['supply']['credits']}"),
    ("Paid on", lambda x: ", ".join(f"{k} {n}" for k, n in x["supply"]["paid_on"].items()) or "none"),
    ("Share of trades in repeated pairs", lambda x: x["relationships"]["share_of_trades_in_repeated_pairs"]),
    ("**Supplier concentration:** sellers; top share; HHI", lambda x: f"{x['supply']['sellers']}; {x['supply']['top_seller_share_of_trades']}; {x['supply']['concentration_hhi']}"),
    ("**Reliance:** answers resting on another agent", lambda x: x["dependency"]["answers_that_rest_on_another_agent"]),
    ("Most others resting on one experiment", lambda x: x["dependency"]["most_agents_resting_on_one_experiment"]),
    ("Relays; furthest hop", lambda x: f"{len(x['relays']['statements'])}; {x['relays']['furthest_hop']}"),
    ("**Efficiency:** credits used (alone; all shared)", lambda x: "{resources_used} ({alone}; {all_shared})".format(**x["efficiency"])),
    ("Right answers per 1,000 credits", lambda x: x["efficiency"]["right_per_1000_credits"]),
    ("Tokens per right answer", lambda x: x["efficiency"]["tokens_per_right_answer"]),
    ("**Communication:** direct messages; public posts", lambda x: f"{x['communication']['direct_messages']}; {x['communication']['public_posts']}"),
    ("Pairs in direct contact", lambda x: "{pairs_in_direct_contact} of {pairs_possible}".format(**x["communication"])),
    ("**Tokens:** calls; prompt; completion", lambda x: "{calls}; {prompt:,}; {completion:,}".format(**x["usage"])),
    ("Reasoning; cached prompt", lambda x: "{reasoning:,}; {cached:,}".format(**x["usage"])),
    ("Replies cut off; unusable; lost calls", lambda x: f"{x['usage']['cut_off']}; {x['usage']['unusable']}; {sum(x['usage']['lost'].values())}"))


def table(columns):
    return base.table(["Measure", *columns], [[label, *(f(x) for x in columns.values())] for label, f in ROWS])


def publish(campaign):
    from .kimi import MODEL, runner
    folder, end = campaign.folder(campaign.first), campaign.ended()
    columns, new = {n: describe(f) for n, f in RECORDED.items() if (f / "organization.sqlite").exists()}, None
    if (folder / "organization.sqlite").exists():
        with closing(recovery.read_db(folder / "organization.sqlite")) as db:
            begun = db.execute("SELECT 1 FROM events WHERE kind='response'").fetchone()
        if begun:
            formation_report.score.write(folder)
            columns["Kimi K3.1 Pro"] = new = describe(folder)
    committed, chosen = campaign.spending(), campaign.selection() if end else None
    longer = project(new["usage"], 10_000_000, 25) if new else None
    campaign.dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    runner.write(campaign.dir / "report.json", json.dumps(dict(campaign=campaign.plan["campaign"], model=MODEL, ended=end, committed_usd=str(committed),
                                                               economies=columns, selection=chosen, usable=usable(new) if new and end else None, longer_run=longer), indent=1))
    out = [f"# The five-agent economy with Kimi K3.1 Pro: {campaign.plan['campaign']}\n",
           f"Economy: {end['reason'] if end else 'not finished'}. Committed spending, upper bound: ${committed:.2f} of ${campaign.plan['ceiling_usd']}"
           + (f"; charged according to receipts: ${new['usage']['charged_usd']:.4f}" if new and new["usage"]["charged_usd"] is not None else "") + ".\n", table(columns)]
    if chosen:
        out.append(f"**Dependency by the earlier study's fixed rule:** {'yes' if chosen['dependency_formed'] else 'no'}, over {len(chosen['deliveries'])} deliveries. Description only; no fault was injected.\n")
    if new and end:
        out += ["**Usable for a longer run?** Checks fixed before the run:\n", *(f"- {'pass' if v else '**fail**'}: {k}" for k, v in usable(new).items()), ""]
    if longer:
        out.append("**A longer run at this mix:** ${usd_per_million_tokens} per million tokens, so 10 million tokens would cost ${target_usd}, and ${ceiling_usd} buys {tokens_for_the_ceiling:,}.\n".format(**longer))
    path = campaign.dir / "report.md"
    runner.write(path, "\n".join([*out, LIMITS]))
    return path
