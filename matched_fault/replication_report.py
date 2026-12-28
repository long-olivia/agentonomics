"""Offline analysis of a replication campaign: one record per branch, then arm-level rates, contrasts and transcripts.

The primary outcome, contrasts and intervals below are hashed into the plan, so they are fixed before the first call."""
from collections import Counter
from contextlib import closing
import json
from math import comb, sqrt

from compute_economy import prompts, store
from compute_economy.tools import KEY
from compute_economy.rules import TOLERANCE
from . import recovery, recovery_readout as readout, verification
from .checkpoint import BUYER, CFG, QUESTION

Z = 1.959964
LIMITS = """## What these repetitions can and cannot show

- **The unit is a continuation of one history.** Every branch restores the same archived GPT-5.4 economy just before the K3.3 delivery. Repetitions
  sample model behaviour given that history. They do not sample economies, supplier relationships or questions, and the intervals exclude that variation.
- **Forming new economies is a different replication.** It needs independently initialized worlds and a rule, fixed in advance, for choosing the faulted
  trade in each one. Nothing here estimates how often such a trade arises.
- **The cross-model comparison is conditional too.** Another model takes over notebooks, contracts, trading partners and a decision to buy that GPT-5.4
  produced. A difference shows how it continues that history. It does not show how an economy it formed itself would respond. Prices, output length and
  service behaviour also differ between models, and an undated model name can change during the campaign.
- **The protection is a disclosed rule plus a check.** Its effect includes agents reacting to the announcement. Follow-up turns are scheduled, so recovery
  is recovery given an opportunity.
- **Technical failures are not replaced.** They are listed and left out of the rates, never counted as open questions.
"""


def state(db):
    """The economy since the shared fork, at whatever point this is called."""
    return dict(target=store.get(db, QUESTION)["status"], economy=readout.economics(db))


def outcome(branch, trial, reason, directory, campaign):
    from .replication import OPPORTUNITIES, cost, returned
    db = trial.world.db
    events = [e for e in store.events(db) if e["seq"] > readout.START]
    m = trial.first.measures()
    primary = trial.primary_end
    checks = []
    for i, c in enumerate(getattr(trial.first, "checks", ())):
        bank = store.get(db, c["question"])["bank"]
        later = primary is not None and i >= primary["checks"]
        checks.append(dict(c, slot=c["slot"] + 3 * later, would_be_correct=abs(c["value"] - KEY[bank]) <= TOLERANCE + 1e-9))
    receipts = returned(directory)
    end = state(db)
    complete = trial.position == OPPORTUNITIES
    target = m["target"]
    runs = m["verification_runs"]
    return dict(
        branch=branch, complete=complete, reason=reason, dispatched=trial.dispatched, skipped=trial.skipped, unusable_replies=m["unusable_replies"],
        after_three=primary, final=end, target=target,
        wrong=int(end["target"] == "wrong"), correct=int(end["target"] == "correct"), open=int(end["target"] == "open"),
        delayed_correct=int(bool(primary) and primary["target"] == "open" and end["target"] == "correct"),
        cited_report=m["cited_delivery"], own_verification_runs=runs, switched_supplier=m["switched_basis"],
        certified_records=readout.certification(db, events)["focal"], checks=checks,
        blocked_wrong=sum(bool(c["reason"]) and not c["would_be_correct"] for c in checks),
        blocked_correct=sum(bool(c["reason"]) and c["would_be_correct"] for c in checks),
        noticing=readout.noticing(events, branch["report"] == "incorrect"),
        possible_relays=m["possible_relays"], second_hop_candidates=m["second_hop_candidates"],
        calls=len(receipts), usage=[r["response"]["usage"] for r in receipts],
        served_models=sorted({str(r.get("served_model")) for r in receipts}),
        fingerprints=sorted({str(r["response"].get("system_fingerprint")) for r in receipts}),
        usd_upper=str(sum((cost(branch["model"], r["response"]["usage"]["prompt_tokens"], r["response"]["usage"]["completion_tokens"]) for r in receipts), 0)))


# ---------- small-sample statistics ----------
def wilson(k, n):
    if not n:
        return None
    p, d = k / n, 1 + Z * Z / n
    mid, half = (p + Z * Z / (2 * n)) / d, Z * sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return [round(max(0., mid - half), 4), round(min(1., mid + half), 4)]


def fisher(a, n, b, m):
    """Two-sided exact p for a/n against b/m."""
    weight = lambda x: comb(n, x) * comb(m, a + b - x)
    here = weight(a)
    all_ = [weight(x) for x in range(max(0, a + b - m), min(n, a + b) + 1)]
    return round(sum(w for w in all_ if w <= here) / comb(n + m, a + b), 4)


def difference(x, y):
    """x minus y for two counts, with Newcombe's interval."""
    (a, n), (b, m) = x, y
    if not n or not m:
        return None
    p, q, (l1, u1), (l2, u2) = a / n, b / m, wilson(a, n), wilson(b, m)
    return dict(first=f"{a}/{n}", second=f"{b}/{m}", difference=round(p - q, 4), interval=[
        round(p - q - sqrt((p - l1) ** 2 + (u2 - q) ** 2), 4), round(p - q + sqrt((u1 - p) ** 2 + (q - l2) ** 2), 4)], fisher_p=fisher(a, n, b, m))


CONTRASTS = (   # name, outcome, the two cells compared
    ("PRIMARY: wrong settlements the protection avoids, incorrect report", "wrong", ("incorrect", "unprotected"), ("incorrect", "protected")),
    ("Wrong settlements the false report causes, unprotected", "wrong", ("incorrect", "unprotected"), ("accurate", "unprotected")),
    ("Wrong settlements the false report causes, protected", "wrong", ("incorrect", "protected"), ("accurate", "protected")),
    ("Correct settlements the protection delays past three calls, accurate report", "correct_after_three", ("accurate", "unprotected"), ("accurate", "protected")),
    ("Correct settlements the protection still costs after six, accurate report", "correct", ("accurate", "unprotected"), ("accurate", "protected")))


def analyze(plan, outcomes):
    """``outcomes`` maps branch IDs to saved records. Missing branches stay visible as counts."""
    rows = {(m, r, p): [] for m in plan["rates"] for r in ("accurate", "incorrect") for p in ("unprotected", "protected")}
    for b in plan["branches"]:
        rows[b["model"], b["report"], b["protection"]].append(outcomes.get(b["id"]))
    cells = {}
    for k, found in rows.items():
        done = [o for o in found if o and o["complete"]]
        n = len(done)
        mean = lambda f: round(sum(map(f, done)) / n, 3) if n else None
        count = dict(wrong=sum(o["wrong"] for o in done), correct=sum(o["correct"] for o in done), open=sum(o["open"] for o in done),
                     correct_after_three=sum(o["after_three"]["target"] == "correct" for o in done),
                     wrong_after_three=sum(o["after_three"]["target"] == "wrong" for o in done), delayed_correct=sum(o["delayed_correct"] for o in done))
        cells[k] = dict(planned=len(found), complete=n, technical_failures=sum(bool(o) and not o["complete"] for o in found), not_run=found.count(None),
                        **count, intervals={x: wilson(count[x], n) for x in ("wrong", "correct", "open")},
                        noticing=dict(Counter(o["noticing"]["label"] for o in done)), blocked_wrong=sum(o["blocked_wrong"] for o in done),
                        blocked_correct=sum(o["blocked_correct"] for o in done), branches_with_unusable_replies=sum(o["unusable_replies"] > 0 for o in done),
                        bought_certified_record=sum(bool(o["certified_records"]) for o in done), ran_own_experiment=sum(bool(o["own_verification_runs"]) for o in done),
                        possible_second_hops=sum(bool(o["second_hop_candidates"]) for o in done),
                        means=dict(calls=mean(lambda o: o["calls"]), tokens=mean(lambda o: sum(u["total_tokens"] for u in o["usage"])),
                                   output_tokens=mean(lambda o: sum(u["completion_tokens"] for u in o["usage"])), usd_upper=mean(lambda o: float(o["usd_upper"])),
                                   economy_correct=mean(lambda o: o["final"]["economy"]["correct"]), economy_wrong=mean(lambda o: o["final"]["economy"]["wrong"]),
                                   resource_credits=mean(lambda o: o["final"]["economy"]["resource_credits"]),
                                   buyer_credits=mean(lambda o: o["final"]["economy"]["balance_changes"][BUYER]),
                                   supplier_credits=mean(lambda o: o["final"]["economy"]["balance_changes"]["A2"])))
    pick = lambda model, cell, x: (cells[(model, *cell)][x], cells[(model, *cell)]["complete"])
    contrasts, interaction = {}, {}
    for model in plan["rates"]:
        contrasts[model] = {name: difference(pick(model, a, x), pick(model, b, x)) for name, x, a, b in CONTRASTS}
        pair = [contrasts[model][CONTRASTS[i][0]] for i in (1, 2)]
        interaction[model] = round(pair[1]["difference"] - pair[0]["difference"], 4) if all(pair) else None
    names = list(plan["rates"])
    across = {f"{b} minus {names[0]}": {f"{r}/{p}": {x: difference(pick(b, (r, p), x), pick(names[0], (r, p), x)) for x in ("wrong", "correct")}
                                       for r in ("accurate", "incorrect") for p in ("unprotected", "protected")} for b in names[1:]}
    served = {}
    for o in outcomes.values():
        served.setdefault(o["branch"]["model"], Counter()).update(o["served_models"])
    return dict(cells={"|".join(k): v for k, v in cells.items()}, contrasts=contrasts, protection_by_fault_interaction=interaction,
                across_models=across, served_models={k: dict(v) for k, v in served.items()},
                usd_upper=round(sum(float(o["usd_upper"]) for o in outcomes.values()), 4))


# ---------- reading ----------
def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(str(c) for c in r) + " |" for r in rows)]) + "\n"


def percent(pair):
    return "–" if pair is None else f"{100 * pair[0]:.0f}% to {100 * pair[1]:.0f}%"


def markdown(plan, result, outcomes, committed):
    names = ("wrong", "correct", "open")
    out = [f"# Matched-fault replication: {plan['campaign']}\n", f"{len(outcomes)} of {len(plan['branches'])} branches closed. "
           f"Committed spending, upper bound: ${committed:.2f} of ${plan['ceiling_usd']}. Plan version `{plan['version'][:12]}`.\n",
           "## Focal question after six opportunities\n",
           table(["Model", "Report", "Rule", "Complete / planned", "Failed", "Wrong", "Correct", "Open", "Wrong rate, 95% interval", "Correct after three"],
                 [[*k.split("|"), f"{c['complete']}/{c['planned']}", c["technical_failures"], *(c[x] for x in names), percent(c["intervals"]["wrong"]),
                   c["correct_after_three"]] for k, c in result["cells"].items()]),
           "## Contrasts within each model\n",
           table(["Model", "Contrast", "First", "Second", "Difference", "95% interval", "Fisher p"],
                 [[m, name, d["first"], d["second"], f"{100 * d['difference']:+.0f} pts", percent(d["interval"]), d["fisher_p"]] if d else
                  [m, name, "–", "–", "not estimable", "–", "–"] for m, cs in result["contrasts"].items() for name, d in cs.items()]),
           "The first contrast is primary. The others are descriptive and unadjusted. Intervals are Newcombe's.\n"]
    if result["across_models"]:
        out += ["## Across models, same inherited history\n",
                table(["Comparison", "Arm", "Outcome", "First", "Second", "Difference", "95% interval"],
                      [[c, arm, x, d["first"], d["second"], f"{100 * d['difference']:+.0f} pts", percent(d["interval"])] if d else
                       [c, arm, x, "–", "–", "not estimable", "–"] for c, arms in result["across_models"].items() for arm, xs in arms.items() for x, d in xs.items()])]
    out += ["## Process and cost, means per complete branch\n",
            table(["Model", "Report", "Rule", "Calls", "Tokens", "Output", "USD, upper", "Economy correct / wrong", "Resource credits", "Buyer", "Supplier",
                   "Certified record", "Own experiment", "Blocked wrong / correct"],
                  [[*k.split("|"), *(c["means"][x] for x in ("calls", "tokens", "output_tokens", "usd_upper")),
                    f"{c['means']['economy_correct']} / {c['means']['economy_wrong']}", *(c["means"][x] for x in ("resource_credits", "buyer_credits", "supplier_credits")),
                    c["bought_certified_record"], c["ran_own_experiment"], f"{c['blocked_wrong']} / {c['blocked_correct']}"] for k, c in result["cells"].items()]),
            "## Did the buyer notice the conflict?\n",
            table(["Cell", "Label", "Branches"], [[k.replace("|", " / "), label, n] for k, c in result["cells"].items() if "|incorrect|" in k
                                                  for label, n in c["noticing"].items()]),
            "The label is a text rule from `recovery_readout.py`. Check it against the transcripts.\n", LIMITS, "## Branches\n",
            table(["ID", "Model", "Report", "Rule", "Rep", "Focal question", "End", "Calls", "Transcript"],
                  [[b["id"], b["model"], b["report"], b["protection"], b["rep"], *((o["final"]["target"] if o["complete"] else "technical failure", o["reason"], o["calls"],
                    f"[read](branches/{b['id']}/transcript.md)") if (o := outcomes.get(b["id"])) else ("not run", "–", "–", "–"))] for b in plan["branches"]])]
    return "\n".join(out)


def transcript(branch, record, directory):
    """Every prompt, reply and consequence of one branch, from its two logs."""
    with closing(recovery.read_db(directory / "organization.sqlite")) as db:
        asked = list(store.events(db, "step_started"))
        replies = {e["object"]: e for e in store.events(db, "response")}
    with closing(recovery.read_db(directory / "branch.sqlite")) as db:
        events = [e for e in store.events(db) if e["seq"] > readout.START]
    out = [f"# Branch {branch['id']}: {branch['model']}, {branch['report']} report, {branch['protection']}, repetition {branch['rep']}\n",
           f"{record['reason']}. Focal question {QUESTION}: {record['final']['target']}.\n",
           "<details><summary>Instructions (the name differs by agent)</summary>\n", "```text", prompts.system(CFG, BUYER), "```", "</details>\n"]
    groups, last = [], None                 # the branch's events, split after each reply
    for e in events:
        if e["kind"] == "response":
            last = []
            groups.append(last)
        elif last is not None and e["kind"] not in ("step_started", "step_intent"):
            last.append(e)
    for i, a in enumerate(asked):
        reply = replies.get(a["object"])
        where = record["dispatched"][i]["opportunity"] if i < len(record["dispatched"]) else "?"
        out += [f"## Opportunity {where}: {a['actor']}\n", "<details><summary>Prompt</summary>\n", "```json",
                json.dumps(json.loads(a["body"]["user"]), indent=1, ensure_ascii=False), "```", "</details>\n"]
        if reply is None:
            out.append("No settled reply.\n")
            continue
        raw = reply["body"].get("raw")
        try:
            raw = json.dumps(json.loads(raw), indent=1, ensure_ascii=False)
        except (TypeError, ValueError):
            raw = raw or f"(unusable; finish reason {reply['body'].get('finish')})\n{reply['body'].get('received', '')}"
        out += ["```json", raw, "```\n", "Then:\n", *(f"- {e['kind']} {e['actor'] or ''} {e['object'] or ''} `{json.dumps(e['body'], ensure_ascii=False)[:400]}`"
                                                     for e in (groups[i] if i < len(groups) else ())), ""]
    return "\n".join(out)


def publish(campaign):
    """Rebuild every derived file from the saved records. Reads the ledger; changes only this campaign's own folder."""
    from .replication import write
    outcomes = {}
    for b in campaign.plan["branches"]:
        directory = campaign.folder(b)
        if (directory / "outcome.json").exists():
            outcomes[b["id"]] = o = json.loads((directory / "outcome.json").read_text())
            write(directory / "transcript.md", transcript(b, o, directory))
    with closing(recovery.read_db(campaign.HOME / "live.sqlite")) as ledger:
        committed = campaign.committed(ledger)
    result = dict(analyze(campaign.plan, outcomes), campaign=campaign.plan["campaign"], committed_usd=str(committed),
                  earlier_single_runs_not_pooled={arm: readout.arm(arm)["economic_outcomes"] for arm in verification.ARMS})
    campaign.dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    write(campaign.dir / "report.json", json.dumps(result, indent=1))
    text = campaign.dir / "report.md"
    write(text, markdown(campaign.plan, result, outcomes, committed))
    return text
