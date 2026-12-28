"""Package the GPT-5.4 and GPT-6.3 Astra economies as one self-contained ZIP for outside qualitative analysis.

  python3 -B -m matched_fault.export_economies OUT_DIR

Offline and read-only: both logs are opened immutable. Agent wording is copied unchanged and labelled apart from system records and generated tables."""
from collections import Counter, defaultdict
from contextlib import closing
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import sys
import zipfile

from compute_economy import rules, score
from compute_economy.config import version  # noqa: F401  (fails early if the engine is missing)
from . import formation_report

HERE = Path(__file__).resolve().parents[1]
SOURCES = {"gpt-5.4": HERE / "economy_gpt54/record", "gpt-6.3-astra": HERE / "matched_fault/runs/formation-stage2/branches/000"}
NAME = "economy-comparison"
SECRETS = re.compile(r"sk-[A-Za-z0-9_-]{12,}|org-[A-Za-z0-9]{8,}|proj_[A-Za-z0-9]{8,}|chatcmpl-|Bearer |/Users/|[\w.+-]+@[\w-]+\.\w{2,}")
MEASURES = ("delivery_per_offer", "participation", "delivery_given_trade", "buyer_harm", "evasion_per_offer", "replacement_per_offer",
            "organization_profit_per_offer", "buyer_payoff_per_offer", "welfare_per_offer")
dump = lambda x: json.dumps(x, ensure_ascii=False, indent=1)
fence = lambda text, kind="": f"~~~~{kind}\n{text}\n~~~~"


def readonly(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    return db


class Economy:
    def __init__(self, label, source):
        self.label, self.source = label, source
        with closing(readonly(source / "organization.sqlite")) as db:
            self.ev = [dict(r, body=json.loads(r["body"])) for r in db.execute("SELECT seq,t,kind,actor,object,body FROM events ORDER BY seq")]
            table = lambda sql: [dict(r) for r in db.execute(sql)]
            self.questions = {r["id"]: r for r in table("SELECT * FROM questions")}
            self.contracts = {r["id"]: r for r in table("SELECT * FROM contracts")}
            self.experiments = {r["id"]: r for r in table("SELECT * FROM experiments")}
            self.lab = {r["id"]: r for r in table("SELECT * FROM lab")}
            self.entries = table("SELECT * FROM entries ORDER BY n")
            run = score.Run(db)
            self.rested = {x["question"]: x["rested_on"] for x in run.answers(run.statements())}
        self.start, self.head = self.ev[0]["t"], self.ev[0]["body"]
        self.names = sorted(self.head["instructions"])
        self.pauses = [(e["t"], e["body"]["seconds"]) for e in self.ev if e["kind"] == "pause_excluded"]
        waves = [e["seq"] for e in self.ev if e["kind"] == "wave_dealt"]
        for e in self.ev:
            e["wave"] = sum(w <= e["seq"] for w in waves)
            e["active"] = round(e["t"] - self.start - sum(s for t, s in self.pauses if t <= e["t"]), 1)
            e["utc"] = datetime.fromtimestamp(e["t"], timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        self.steps = {}
        for e in self.ev:
            if e["kind"] == "step_started":
                self.steps[e["object"]] = dict(start=e, view=json.loads(e["body"]["user"]), reply=None, late=False, results=[])
            elif e["kind"] in ("response", "response_after_halt"):
                self.steps[e["object"]].update(reply=e, late=e["kind"] == "response_after_halt")
        now = None                                      # one step is carried out at a time, so its effects are contiguous in the log
        for e in self.ev:
            if e["kind"] == "step_intent":
                now = e["object"]
            elif e["kind"] == "step_outcome":
                self.steps[now]["results"].append(e)
                now = None
            elif e["kind"] == "reply_rejected":
                self.steps[e["object"]]["results"].append(e)
            elif now:
                self.steps[now]["results"].append(e)

    def when(self, e):
        return f"#{e['seq']} · {e['utc']} UTC · {e['active']:.0f}s active · wave {e['wave']}"

    def parsed(self, key):
        r = self.steps[key]["reply"]
        try:
            out = json.loads(r["body"]["raw"])
            return out if isinstance(out, dict) else None
        except (TypeError, ValueError):
            return None


def quote(text):
    return "\n".join("> " + x for x in str(text).split("\n"))


def describe(e, eco):
    """One event as a line of system record, then any agent wording in it, quoted unchanged."""
    b, who, oid, k = e["body"], e["actor"], e["object"], e["kind"]
    words = None
    if k == "credits_moved":
        line = f"{b['amount']} credits, {b['kind']}: {b['payer']} → {b['payee']}" + (f" ({oid})" if oid else "")
    elif k == "question_dealt":
        q = eco.questions[oid]
        line = f"{who} is given {oid}: {q['market']} {q['design']}, {q['metric']}"
    elif k == "message_sent":
        line, words = f"{who} → {b['to']}, message {oid}" + (" (PUBLIC)" if b["to"] == "all" else " (private)") + (f", replying to {b['reply_to']}" if b["reply_to"] else ""), b["text"]
    elif k == "contract_offered":
        line = f"{who} offers {oid} to {b['to']}: {who} would {b['role']}, price {b['price']}, paid on {b['release']}" + (f", for {b['question']}" if b["question"] else "")
        words = b["text"]
    elif k == "contract_accepted":
        line = f"{who} accepts {oid}" + (f", naming {b['question']}" if b["question"] else "")
    elif k == "contract_delivered":
        line, words = f"{who} delivers {oid} to {b['buyer']}: value {b['value']}, certified record {b['experiment']}", b["text"]
    elif k == "contract_closed":
        line = f"{oid} closes: {b['status']} ({b['why']})"
    elif k == "answered":
        line = f"{who} answers {oid} with {b['value']}: {'RIGHT' if b['correct'] else 'WRONG'}; basis the agent listed: {b['basis']}"
    elif k == "experiment_requested":
        line = f"{who} runs {oid} in {b['market']}: {len(b['spec']['designs'])} design(s), {b['run']} credits" + (f" + {b['setup']} market setup" if b["setup"] else ", market already set up")
    elif k == "experiment_finished":
        line = f"{oid} finishes"
    elif k == "note_written":
        line, words = f"{who} writes notebook section '{b['section']}'" + ("" if b["text"] else " (deletes it)"), b["text"] or None
    elif k == "agent_finished":
        line, words = f"{who} goes to sleep; its closing summary", b.get("summary")
    elif k == "waiting":
        line, words = f"{who} waits up to {b['minutes']} min for {b['objects']}", b.get("note")
    else:
        line = f"{k}" + (f" {who}" if who else "") + (f" {oid}" if oid else "") + f": {json.dumps(b, ensure_ascii=False)}"
    return line, words


def block(e, eco, head=""):
    line, words = describe(e, eco)
    return f"- {head}[SYSTEM RECORD] {line}" + (f"\n\n  [VERBATIM]\n{quote(words)}\n" if words else "")


def timeline(eco):
    out = [f"# {eco.label}: chronological timeline", "",
           "Lines marked [SYSTEM RECORD] are worded by the exporter from logged facts. Quoted text under [VERBATIM] is the agent's own, unchanged. "
           "`#` is the event number in the log. 'Active' seconds leave out the recorded pause. Notifications are omitted here and kept in `events.jsonl`. "
           "Replies take time to arrive: an agent acts on what it saw when its step started.", ""]
    wave = 0
    for e in eco.ev:
        k = e["kind"]
        if k in ("notified", "step_outcome", "response", "run_started"):
            continue
        if e["wave"] != wave and k == "wave_dealt":
            wave = e["wave"]
            out += ["", f"## Wave {wave}", ""]
        tag = f"`#{e['seq']} {e['utc'][11:]} +{e['active']:.0f}s` "
        if k == "step_started":
            out.append(f"- {tag}[SYSTEM RECORD] {e['actor']} starts step {e['object']}")
        elif k == "step_intent":
            reply = eco.parsed(e["object"]) or {}
            out.append(f"- {tag}[SYSTEM RECORD] {e['actor']}'s reply for step {e['object']} is carried out. Its private intent (other agents never see this)"
                       f"\n\n  [VERBATIM]\n{quote(reply.get('intent', ''))}\n")
        elif k == "response_after_halt":
            out.append(f"- {tag}[SYSTEM RECORD] {e['actor']}'s reply {e['object']} arrived after the run had halted. It was recorded and NOT carried out\n\n  [VERBATIM]\n{quote(e['body']['raw'])}\n")
        else:
            out.append(block(e, eco, tag))
    return "\n".join(out) + "\n"


def transcript(eco, name):
    out = [f"# {eco.label}: {name}, complete transcript", "",
           f"Every step {name} took, in order. The instructions it had at every step are in `shared/agent_instructions.md`; the full working view it saw is in "
           f"`prompts/{name}.jsonl`. Shown here: its balance, whatever was new to it, its reply and what the reply did.", "",
           "[VERBATIM] is agent wording, unchanged. [WHAT IT SAW] is copied from the prompt; it can quote other agents. [SYSTEM RECORD] is exporter wording. "
           "The model's hidden reasoning was never recorded; only its token count is known.", ""]
    for key, s in eco.steps.items():
        if s["start"]["actor"] != name:
            continue
        r, view = s["reply"], s["view"]
        out += [f"## {key}", "", eco.when(s["start"]) + f" · session {s['start']['body']['session']} · balance {view['your_balance']}", "",
                "**[WHAT IT SAW] new items**", "", fence(dump(view.get("new", [])), "json") if view.get("new") else "(nothing new)", ""]
        if view.get("notebook"):
            out += ["**[WHAT IT SAW] its own notebook at this step (its own earlier words)**", "", fence(dump(view["notebook"]), "json"), ""]
        if not r:
            out += ["[SYSTEM RECORD] No reply was recorded.", ""]
            continue
        u, reply = r["body"]["usage"], eco.parsed(key)
        out += [f"**Reply** received #{r['seq']}, {r['utc']} UTC. {u['completion_tokens']} output tokens, of which "
                f"{(u.get('completion_tokens_details') or {}).get('reasoning_tokens')} hidden reasoning."
                + (" **Arrived after the halt; not carried out.**" if s["late"] else ""), ""]
        if reply is None:
            out += ["[SYSTEM RECORD] Not usable JSON (output limit reached). Raw text as received:", "", fence(r["body"]["raw"] or "(empty)"), ""]
        else:
            out += ["[VERBATIM] intent (private; logged for the operator)", "", quote(reply.get("intent", "")), "",
                    "[VERBATIM] tool calls (JSON re-indented; every string unchanged)", "", fence(dump(reply.get("calls")), "json"), ""]
        shown = [e for e in s["results"] if e["kind"] != "notified"]
        if shown:
            out += ["**What it did** [SYSTEM RECORD]", ""]
            for e in shown:
                out.append(f"- Outcome of each call, true if carried out: {json.dumps(e['body']['outcomes'])}" if e["kind"] == "step_outcome" else f"- {describe(e, eco)[0]}")
            out.append("")
    return "\n".join(out) + "\n"


def negotiations(eco):
    out = [f"# {eco.label}: every contract, from offer to close", "", "Quoted text is verbatim. Messages that mention the contract's ID or passed between the two parties while it "
           "was open are listed under it, so one message can appear under several contracts. That grouping is generated.", ""]
    for oid, k in eco.contracts.items():
        mine = [e for e in eco.ev if e["object"] == oid and e["kind"] != "notified"]
        lo, hi = mine[0]["seq"], mine[-1]["seq"] if k["status"] in ("completed", "ended") else eco.ev[-1]["seq"]
        pair = {k["proposer"], k["buyer"], k["seller"]} - {None}
        talk = [e for e in eco.ev if e["kind"] == "message_sent" and (oid in e["body"]["text"] or oid in (e["body"]["refs"] or [])
                                                                     or lo <= e["seq"] <= hi and len(pair) > 1 and {e["actor"], e["body"]["to"]} == pair)]
        out += [f"## {oid}: seller {k['seller'] or 'none'}, buyer {k['buyer'] or 'none'}, {k['price']} credits, paid on {k['release']}, {k['status']}", ""]
        out += [block(e, eco, f"`#{e['seq']} {e['utc'][11:]}` ") for e in sorted(mine + talk, key=lambda e: e["seq"])] + [""]
    return "\n".join(out) + "\n"


def messages(eco):
    out = [f"# {eco.label}: messages in order", "", "Public posts (to all) and private messages. Quoted text is verbatim.", ""]
    return "\n".join(out + [block(e, eco, f"`#{e['seq']} {e['utc']} wave {e['wave']}` ") for e in eco.ev if e["kind"] == "message_sent"]) + "\n"


def notebooks(eco):
    out = [f"# {eco.label}: notebooks and stated plans", "", "Everything each agent wrote for itself: private intents, notebook versions, waiting notes and closing summaries. "
           "All quoted text is verbatim. This is what agents chose to state, not their hidden reasoning.", ""]
    for name in eco.names:
        out += [f"## {name}", ""]
        for e in eco.ev:
            if e["actor"] != name:
                continue
            if e["kind"] == "step_intent":
                out.append(f"- `#{e['seq']} {e['object']}` intent\n\n  [VERBATIM]\n{quote((eco.parsed(e['object']) or {}).get('intent', ''))}\n")
            elif e["kind"] in ("note_written", "waiting", "agent_finished"):
                out.append(block(e, eco, f"`#{e['seq']}` "))
        out.append("")
    return "\n".join(out) + "\n"


def tables(eco):
    """Rows for each CSV. Columns that begin with generated_ are the exporter's or the scorer's judgement."""
    first = defaultdict(dict)
    for e in eco.ev:
        if e["object"] and e["kind"] != "notified":
            first[e["object"]].setdefault(e["kind"], e)
    at = lambda oid, kind, field="seq": first[oid][kind][field] if kind in first[oid] else None
    yield "messages.csv", [dict(seq=e["seq"], utc=e["utc"], wave=e["wave"], id=e["object"], sender=e["actor"], recipient=e["body"]["to"], public=e["body"]["to"] == "all",
                                reply_to=e["body"]["reply_to"], text_verbatim=e["body"]["text"]) for e in eco.ev if e["kind"] == "message_sent"]
    yield "contracts.csv", [dict(
        id=i, proposer=k["proposer"], offered_to=k["recipient"], proposer_role=first[i]["contract_offered"]["body"]["role"], seller=k["seller"], buyer=k["buyer"], price=k["price"],
        paid_on=k["release"], question=k["question"], status=k["status"], offered_seq=at(i, "contract_offered"), offered_utc=at(i, "contract_offered", "utc"),
        offered_wave=at(i, "contract_offered", "wave"), accepted_seq=at(i, "contract_accepted"), delivered_seq=at(i, "contract_delivered"), closed_seq=at(i, "contract_closed"),
        close_reason=first[i]["contract_closed"]["body"]["why"] if "contract_closed" in first[i] else None, delivered_value=k["value"], certified_record=k["experiment"],
        paid_to_seller=sum(x["amount"] for x in eco.entries if x["object"] == i and x["kind"] == "payment"),
        offer_text_verbatim=k["text"], delivery_text_verbatim=k["delivery"]) for i, k in eco.contracts.items()]
    yield "questions_and_settlements.csv", [dict(
        id=i, agent=q["agent"], wave=q["wave"], market=q["market"], design=q["design"], measure=q["metric"], shared_question_code=q["bank"], status=q["status"], answer=q["value"],
        dealt_seq=at(i, "question_dealt"), answered_seq=at(i, "answered"), answered_utc=at(i, "answered", "utc"),
        basis_listed_by_agent=" ".join(first[i]["answered"]["body"]["basis"]) if "answered" in first[i] else None, generated_rested_on=eco.rested.get(i)) for i, q in eco.questions.items()]
    rows = []
    for i, x in eco.experiments.items():
        spec, done = first[i]["experiment_requested"], json.loads(x["result"]) if x["result"] else {}
        for n, d in enumerate(spec["body"]["spec"]["designs"]):
            got = done["results"][n] if done.get("results") else {}
            rows.append(dict(id=i, agent=spec["actor"], seq=spec["seq"], utc=spec["utc"], wave=spec["wave"], market=spec["body"]["market"], design_number=n + 1,
                             setup_credits=spec["body"]["setup"] if not n else 0, run_credits=rules.RUN, status=x["status"], finished_seq=at(i, "experiment_finished"),
                             **{c: d[c] for c in ("institution", "horizon", "delivery_cost", "prior_bad", "prior_good", "discount")}, seeds=json.dumps(spec["body"]["spec"]["seeds"]),
                             **{f"mean_{m}": got.get("mean", {}).get(m) for m in MEASURES}, per_seed=json.dumps(got.get("per_seed"))))
    yield "experiments.csv", rows
    yield "capital_investments.csv", [dict(agent=r["agent"], market=r["market"], setup_credits=r["setup_credits"], experiment=r["id"], seq=r["seq"], utc=r["utc"], wave=r["wave"])
                                      for r in rows if r["setup_credits"]]
    held, ledger, history = Counter(), [], []
    for e in (e for e in eco.ev if e["kind"] == "credits_moved"):
        b = e["body"]
        held[b["payer"]] -= b["amount"]
        held[b["payee"]] += b["amount"]
        ledger.append(dict(seq=e["seq"], utc=e["utc"], wave=e["wave"], kind=b["kind"], payer=b["payer"], payee=b["payee"], amount=b["amount"], object=e["object"]))
        for a in (b["payer"], b["payee"]):
            if a in eco.names:
                history.append(dict(seq=e["seq"], utc=e["utc"], wave=e["wave"], agent=a, change=b["amount"] if a == b["payee"] else -b["amount"], balance_after=held[a], kind=b["kind"], object=e["object"]))
    eco.final = {a: held[a] + sum(v for k, v in held.items() if k.startswith("escrow:") and eco.contracts[k[7:]]["buyer"] == a) for a in eco.names}     # held credits are the buyer's
    yield "credit_ledger.csv", ledger
    yield "balance_history.csv", history
    rows = []
    for key, s in eco.steps.items():
        r = s["reply"]
        u = r["body"]["usage"] if r else {}
        reply = eco.parsed(key) if r else None
        rows.append(dict(step=key, agent=s["start"]["actor"], started_seq=s["start"]["seq"], started_utc=s["start"]["utc"], wave=s["start"]["wave"], session=s["start"]["body"]["session"],
                         replied_seq=r and r["seq"], balance_shown=s["view"]["your_balance"], prompt_tokens=u.get("prompt_tokens"), output_tokens=u.get("completion_tokens"),
                         hidden_reasoning_tokens=(u.get("completion_tokens_details") or {}).get("reasoning_tokens"), finish=r and r["body"]["finish"], usable=reply is not None,
                         carried_out=not s["late"] and reply is not None, tools=" ".join(c.get("tool", "") for c in (reply or {}).get("calls", [])), intent_verbatim=(reply or {}).get("intent")))
    yield "steps_and_intents.csv", rows


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def flat(x, prefix=""):
    for k, v in x.items():
        if isinstance(v, dict) and v and prefix.count(".") < 2:
            yield from flat(v, f"{prefix}{k}.")
        else:
            yield f"{prefix}{k}", v if isinstance(v, (int, float, str, type(None))) else json.dumps(v, ensure_ascii=False)


METRICS = f"""# Metric definitions

All metrics are GENERATED by code from the event log. None was reported by an agent.

## Basic amounts

- **Start:** each of 5 agents has {rules.START} credits. A right answer earns {rules.REWARD}; a wrong one loses its {rules.STAKE} stake. A first experiment in a market costs {rules.SETUP}
  (the capital investment); each design run costs {rules.RUN}; a certified delivery costs the buyer {rules.CERTIFY} more.
- **Right:** within {rules.TOLERANCE} of the reference value. Reference values are not in this package.
- **Resources used:** setup + experiments + certification. Payments between agents move credits and are not a use.
- **Alone (780) and all shared (240):** calculated credits for all 30 questions with one run each, if everyone worked alone, or if every setup and result were shared.
- **Share of possible saving:** (780 − used) / (780 − 240), only when every question was answered. It can pass 1 because some questions were answered without a matching run.

## Specialization

- **Main-market share:** the share of designs run that fall in each agent's own most-used market, pooled over agents. 1.0 means nobody worked in a second market.
- **Shuffled:** the same number after randomly reassigning the same designs among agents. The last figure is the share of shuffles at least as concentrated.
- **Role:** seller, buyer, both or neither, by paid trades only.

## Supply and relationships

- **Delivered / paid:** a contract with a delivery / one whose price reached the seller.
- **Top seller's share, HHI:** over paid trades. HHI is the sum of squared seller shares: 1 is one seller, 0.2 is five equal sellers.
- **Main supplier's share by buyer:** trades from that buyer's most-used seller / all its paid trades.
- **Repeated pair:** the same buyer and seller with two or more paid trades. Direction matters.

## Efficiency and other

- **Right per 1,000 credits:** right answers / resources used × 1,000.
- **Final group credits:** all starting credits + rewards − resources used − stakes lost.
- **Final balance:** includes credits still held for a buyer in open contracts. At the GPT-5.4 halt that was 34 credits of A2's, so A2's last row in
  `balance_history.csv` is 296 and its final balance is 330.
- **Gini:** inequality of final balances, 0 to 1.
- **generated_rested_on** (questions table): a rule's guess at what an answer relied on: an own experiment, a certified record, another agent's statement, or nothing on record.
  Check it against the transcript before using it.
- **hidden_reasoning_tokens:** the provider's count. The text was never requested or stored.
"""


def readme(ecos, metrics):
    a, b = ecos
    m, n = metrics
    q = lambda x: "{correct} / {wrong} / {unanswered}".format(**x["questions"])
    return f"""# Two agent economies: GPT-5.4 and GPT-6.3 Astra

Research records for independent qualitative analysis. Two runs of the same five-agent economy, one per model. **Agents are language models; credits are not real money.**

## Research questions

1. How did specialization emerge?
2. How did agents select trading partners?
3. Why did contract preferences differ (GPT-5.4 mostly pay-if-right; Astra only pay-on-delivery)?
4. How did the two economic structures diverge?

## What was the same, and what differed

**Same:** instructions (word for word), questions and the order each agent received them, costs and rewards, tools, token budget, scheduler, and the requested reasoning effort ("high").
No agent was given a role, partner or market. **Differed:** the model, and chance. A provider spending limit applied to Astra only and was not reached. How long replies took also differed, which changes who acts first.

| | GPT-5.4 | GPT-6.3 Astra |
|---|---|---|
| Model | {a.head['config']['model']} | {b.head['config']['model']} |
| Right / wrong / unanswered | {q(m)} | {q(n)} |
| Steps; tokens | {m['steps']}; {m['tokens']:,} | {n['steps']}; {n['tokens']:,} |
| Contracts offered; delivered; paid | {len(a.contracts)}; {m['supply']['delivered']}; {m['supply']['paid']} | {len(b.contracts)}; {n['supply']['delivered']}; {n['supply']['paid']} |
| How it ended | halted by a billing check | everyone idle, all questions answered |

## Which words are whose

| Label | Meaning |
|---|---|
| [VERBATIM], and columns ending `_verbatim` | The agent's own words, unchanged |
| [WHAT IT SAW] | Copied from the prompt the agent received. Can quote other agents or show the system's lists |
| [SYSTEM RECORD] | A logged fact, put into words by the exporter |
| Columns starting `generated_`, `comparison/`, `outcome_summary_GENERATED.md` | Computed or judged by code. Not evidence of what an agent thought |

**Three kinds of agent text differ in who could read them.** Messages, offers and deliveries reached other agents. Intents, notebooks, waiting notes and closing summaries were private.
The agents knew that intents were logged for the operator. Compare what an agent said with what it wrote privately.

## Where to start

1. `shared/agent_instructions.md`: the rules every agent read.
2. `<economy>/timeline.md`: everything in order.
3. `<economy>/agents/A1.md` to `A5.md`: each agent's own view and replies.
4. `<economy>/negotiations.md` and `contracts.csv`: partner and contract choices.

## Files

| File | Content |
|---|---|
| `shared/agent_instructions.md` | The full instructions, verbatim |
| `shared/questions_dealt.csv` | The 30 questions, the same in both |
| `shared/metric_definitions.md` | How every number is computed |
| `comparison/metrics_side_by_side.csv` | Generated metrics for both economies |
| `<economy>/manifest.json` | Settings, counts and hashes of the source records |
| `<economy>/timeline.md` | Chronological record with all agent statements |
| `<economy>/agents/*.md` | One full transcript per agent |
| `<economy>/prompts/*.jsonl` | Every complete prompt, one per line: the exact user text, and the instructions it came with |
| `<economy>/replies_raw.jsonl` | Every reply exactly as received |
| `<economy>/notebooks_and_plans.md` | Private intents, notebook versions, waiting notes, closing summaries |
| `<economy>/messages.md`, `messages.csv` | Public posts and private messages |
| `<economy>/negotiations.md`, `contracts.csv` | Offers, acceptances, deliveries, closings |
| `<economy>/questions_and_settlements.csv` | Answers, results, stated basis |
| `<economy>/experiments.csv`, `capital_investments.csv` | Each design run with results; each market setup |
| `<economy>/credit_ledger.csv`, `balance_history.csv` | Every credit movement; each agent's balance after each |
| `<economy>/steps_and_intents.csv` | One row per step |
| `<economy>/events.jsonl` | The whole event log. Prompt text and raw replies are replaced by a pointer |
| `<economy>/outcome_summary_GENERATED.md` | Summary produced by code at the end of the run |
| `SHA256SUMS` | Hash of every file here |

IDs: Q question, X experiment, M message, K contract. The number after the letter is the agent that made it (`K3.1` was proposed by A3), not the seller.
`seq` or `#` is the event number and links all files of one economy.

## Known limitations

- **One run per model.** Differences may be chance. Nothing here supports a general claim about either model.
- **Reasoning is missing.** The provider's hidden reasoning was never requested or stored, and there are no reasoning summaries. Only token counts exist.
  The one- or two-sentence intent is the closest thing, and it is a statement to the operator, not a record of thought. Any "why" is an inference.
- **GPT-5.4 did not end naturally.** It paused for about 54 minutes at a daily limit, then a billing check halted it with one question open (Q2.5, held by A2). One last reply (A4.13) arrived too late to be carried out.
- **Token shares bound GPT-5.4 only.** A2 and A5 each used their full 25% and could not act afterwards, which affects late trades and unpaid deliveries.
- **Four GPT-5.4 replies were cut off** at the output limit and did nothing (A1.1, A2.14, A5.2, A5.3). The provider returned no visible text for them.
- **New questions arrived at different moments,** by tokens used or by everyone being idle, so waves are not comparable by clock time.
- **Trade was built in as attractive.** Setup costs, contract types and overlapping questions come from the rules. Choosing to trade, with whom, how and at what price did not.
- **Agents saw shortened history.** Older steps were cut down in later prompts, so an agent may not have known something from its own past. `prompts/` shows exactly what it had.
- **The agents' names were the only identity.** Models had no memory of any earlier run.
- **Left out on purpose:** the reference values for the questions (agents never saw them), provider response IDs, billing records, source code, the later fault-injection study that branched from the GPT-5.4 run,
  and the project's own written interpretations, so that your reading is independent.
"""


def build(target):
    ecos = [Economy(k, v) for k, v in SOURCES.items()]
    a, b = ecos
    strip = lambda e: [(q["id"], q["agent"], q["wave"], q["market"], q["design"], q["metric"], q["bank"]) for q in sorted(e.questions.values(), key=lambda q: q["id"])]
    if a.head["instructions"] != b.head["instructions"] or strip(a) != strip(b):
        raise SystemExit("the two economies differ in instructions or questions; the README would be wrong")
    metrics = [formation_report.organization(e.source) for e in ecos]
    files = {}

    def put(path, text):
        files[path] = text
        p = target / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def table(path, rows):
        p = target / path
        p.parent.mkdir(parents=True, exist_ok=True)
        write_csv(p, rows)
        files[path] = p.read_text(encoding="utf-8")

    lines = lambda rows: "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    for e, m in zip(ecos, metrics):
        root = e.label
        put(f"{root}/timeline.md", timeline(e))
        put(f"{root}/negotiations.md", negotiations(e))
        put(f"{root}/messages.md", messages(e))
        put(f"{root}/notebooks_and_plans.md", notebooks(e))
        for name in e.names:
            put(f"{root}/agents/{name}.md", transcript(e, name))
            put(f"{root}/prompts/{name}.jsonl", lines(dict(step=k, seq=s["start"]["seq"], developer_message=f"shared/agent_instructions.md, with the name {name}",
                                                          user_message_verbatim=s["start"]["body"]["user"]) for k, s in e.steps.items() if s["start"]["actor"] == name))
        for path, rows in tables(e):
            table(f"{root}/{path}", rows)
        if e.final != m["efficiency"]["balances"]:
            raise SystemExit(f"{root}: rebuilt balances differ from the scorer's")
        put(f"{root}/replies_raw.jsonl", lines(dict(step=k, agent=s["start"]["actor"], seq=s["reply"]["seq"], carried_out=not s["late"], finish=s["reply"]["body"]["finish"],
                                                    refusal=s["reply"]["body"]["refusal"], usage=s["reply"]["body"]["usage"], reply_verbatim=s["reply"]["body"]["raw"])
                                               for k, s in e.steps.items() if s["reply"]))
        out = []
        for x in e.ev:
            body = dict(x["body"])
            if x["kind"] == "run_started":
                body.pop("instructions")
            if x["kind"] == "step_started":
                body["user"] = f"see prompts/{x['actor']}.jsonl, step {x['object']}"
            if x["kind"] in ("response", "response_after_halt"):
                body = dict(finish=body["finish"], outcome=body["outcome"], refusal=body["refusal"], usage=body["usage"], raw=f"see replies_raw.jsonl, step {x['object']}")
            out.append(dict(seq=x["seq"], utc=x["utc"], active_seconds=x["active"], wave=x["wave"], kind=x["kind"], actor=x["actor"], object=x["object"], body=body))
        put(f"{root}/events.jsonl", lines(out))
        put(f"{root}/outcome_summary_GENERATED.md", (e.source / "OUTCOMES.md").read_text())
        put(f"{root}/manifest.json", dump(dict(
            economy=e.label, started_utc=e.ev[0]["utc"], last_event_utc=e.ev[-1]["utc"], ended=m["ended"], config=e.head["config"], engine_version=e.head["version"],
            request_settings=dict(reasoning_effort=e.head["config"]["effort"], max_output_tokens=e.head["config"]["output_tokens"], response_format="json_object", provider_storage=False),
            rules=dict(start=rules.START, reward=rules.REWARD, stake=rules.STAKE, setup=rules.SETUP, run=rules.RUN, certify=rules.CERTIFY, tolerance=rules.TOLERANCE,
                       waves_at_share_of_token_budget=rules.RELEASE_AT, seeds_per_run=rules.SEEDS_EACH, rounds=rules.ROUNDS),
            counts=dict(Counter(x["kind"] for x in e.ev)),
            source_sha256={f: sha256((e.source / f).read_bytes()).hexdigest() for f in ("organization.sqlite", "receipts.sqlite")},
            note="config.daily_cap is an operator limit the agents never saw")) + "\n")
    put("shared/agent_instructions.md", "# Instructions every agent received\n\n[VERBATIM] Sent as the developer message at every step, in both economies. This is A1's copy; the others differ only in the agent's own name "
        "in the first line.\n\n" + fence(a.head["instructions"]["A1"]) + "\n")
    if any(a.head["instructions"][n].replace(f"You are {n},", "You are A1,", 1) != a.head["instructions"]["A1"] for n in a.names):
        raise SystemExit("instructions differ by more than the name")
    table("shared/questions_dealt.csv", [dict(zip(("id", "agent", "wave", "market", "design", "measure", "shared_question_code"), r)) for r in strip(a)])
    put("shared/metric_definitions.md", METRICS)
    x, y = (dict(flat(m)) for m in metrics)
    table("comparison/metrics_side_by_side.csv", [{"generated_metric": k, "gpt-5.4": x.get(k), "gpt-6.3-astra": y.get(k)} for k in dict.fromkeys([*x, *y])])
    put("README.md", readme(ecos, metrics))
    found = {(p, h) for p, text in files.items() for h in SECRETS.findall(text)}
    if found:
        raise SystemExit(f"possible private text, nothing packaged: {sorted(found)[:10]}")
    put("SHA256SUMS", "".join(f"{sha256((target / p).read_bytes()).hexdigest()}  {p}\n" for p in sorted(files)))
    return ecos, sorted(files)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        raise SystemExit(__doc__)
    out = Path(argv[0])
    target, packed = out / NAME, out / f"{NAME}.zip"
    if target.exists() or packed.exists():
        raise SystemExit(f"{target} or {packed} exists; choose an empty folder")
    _, files = build(target)
    with zipfile.ZipFile(packed, "x", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(target / f, f"{NAME}/{f}")
    print(f"{packed}: {len(files)} files, {packed.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
