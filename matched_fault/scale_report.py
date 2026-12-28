"""How the ten-agent economy organized itself, then what each policy cost and prevented. Fixed before the run, offline, never shown to agents.

Tracing of the report's claim is contamination_report.py's own code with this site's numbers. Text rules find candidates; a reader has to judge meaning."""
from collections import Counter, defaultdict
from contextlib import closing
import json
import re
from statistics import mean
from types import SimpleNamespace

from compute_economy import store
from compute_economy.rules import MARKETS, REWARD, STAKE, TOLERANCE
from continuous_swarm.models import rebound
from . import contamination_report, recovery, replication_report as base
from .scale_policy import CALLS, POLICIES, WHY, Provenance
from .scale_site import CRITERIA, FIELDS, NUMBER, printed
from .scale_world import BANK, CFG, KEY, analysis, organization, private, runner, score
from .scale_bank import shape

REPORTS = dict(accurate="Accurate", incorrect="Corrupted")
NAMES = dict(none="no rule", universal="universal", selective="selective")


# ---------- structure of the economy ----------
def relays(run):
    """Statements that repeat a measurement their author never held. A value counts at three or more decimals, or at any precision when the text
    names the experiment. Relays of round numbers that name no experiment are missed."""
    out, carried, p = [], defaultdict(dict), run.provenance
    every = {x: {v for r in res["rows"] for m in (r["mean"], *r["per_seed"]) for v in m.values() if v is not None and v not in (0, 1, -1)} for x, res in run.results.items()}
    for e in sorted(run.of["message_sent"] + run.of["contract_delivered"] + run.of["contract_offered"], key=lambda e: e["seq"]):
        author, to = e["actor"], e["body"].get("to") or e["body"].get("buyer")
        text, match = e["body"]["text"], []
        for x, values in every.items():
            named = re.search(rf"\b{re.escape(x)}\b(?!\.\d)", text)
            if p.done[x][0] < e["seq"] and any(printed(n, v) for n in NUMBER.findall(text) for v in values if named or len(n.partition(".")[2]) >= 3 and abs(v - round(v, 2)) > 1e-9):
                match.append(x)
        own = [x for x in match if p.has(author, x, e["seq"])]
        heard = {x: min(h) for x in match if (h := [hop for hop, who in carried[x].values() if who in (author, "all", "any")])}
        if own:                                         # a value two experiments share is the author's own if it holds either
            for x in own:
                carried[x][e["object"]] = (1, to)
        elif heard:
            x = min(heard, key=heard.get)
            carried[x][e["object"]] = (1 + heard[x], to)
            out.append(dict(statement=e["object"], author=author, to=to, experiment=x, hop=1 + heard[x], seq=e["seq"]))
    return out


def structure(directory, load=analysis.load, organize=organization, bank=BANK):
    """Everything objective 2 asks for: specialization, concentration, dependency, relays, and how far agents could reach each other."""
    with closing(recovery.read_db(directory / "organization.sqlite")) as db:
        run = load(directory)[0]
        run.provenance = p = Provenance(db)
        cases = p.answers()
    o, n = organize(directory), len(run.names)
    makers = defaultdict(set)
    for e in run.of["experiment_requested"]:
        makers[e["body"]["market"]].add(e["actor"])
    direct = {frozenset((e["actor"], e["body"]["to"])) for e in run.of["message_sent"] + run.of["contract_offered"] if e["body"]["to"] in run.names}
    direct |= {frozenset((k["buyer"], k["seller"])) for k in run.contracts.values() if k["delivery"] is not None}
    posts = [e for e in run.of["message_sent"] if e["body"]["to"] == "all"]
    seen = [sum(a != e["actor"] for a in run.shown[e["object"]]) / (n - 1) for e in posts]
    rests, r = defaultdict(set), relays(run)
    for c in cases.values():
        for x in c["experiments"]:
            if run.results[x]["agent"] != c["agent"]:
                rests[x].add(c["agent"])
    hhi = o["supply"]["concentration_hhi"]
    return dict(o, agents=n, set_by_the_questions=shape(bank),
                markets=dict(agents_who_ran_each={m: sorted(a) for m, a in sorted(makers.items())}, agents_who_ran_nothing=[a for a in run.names if not any(a in s for s in makers.values())]),
                effective_sellers=round(1 / hhi, 2) if hhi else None,
                dependency=dict(answers_by_case=dict(Counter(c["case"] for c in cases.values())), answers_that_rest_on_another_agent=sum(c["case"] in ("first-hand", "shared", "indirect") for c in cases.values()),
                                most_agents_resting_on_one_experiment=max(map(len, rests.values()), default=0), experiments_that_two_or_more_others_rest_on=sum(len(v) > 1 for v in rests.values()),
                                universal_would_have_asked=sum(c["case"] != "measured" for c in cases.values()), selective_would_have_asked=sum(c["case"] in WHY for c in cases.values())),
                relays=dict(statements=r, furthest_hop=max((x["hop"] for x in r), default=0)),
                communication=dict(pairs_in_direct_contact=len(direct), pairs_possible=n * (n - 1) // 2, direct_messages=len(run.of["message_sent"]) - len(posts), public_posts=len(posts),
                                   mean_share_of_others_shown_a_post=round(mean(seen), 3) if seen else None, posts_shown_to_everyone=sum(s == 1 for s in seen),
                                   steps_per_agent=round(len(run.of["step_started"]) / n, 1)))


# ---------- one arm ----------
def tracer(site):
    """contamination_report's rules for exposure, retransmission, notes, reliance and dispute, reading this site's claim."""
    true, false = site["forged"]["true"], site["forged"]["false"]
    moved = [k for k in FIELDS if true[k] is not None and abs(true[k] - false[k]) > .0005]
    claims = {which: {k: v[k] for k in moved} for which, v in (("true", true), ("false", false))}
    q = score.ASKED[site["bank"]]
    ids = re.compile("|".join(rf"\b{re.escape(site[k])}\b" for k in ("source", "contract", "question")))
    kind, cost = re.compile(rf"\b{q['design']['institution']}\b"), q["design"]["delivery_cost"]

    def carries(text, which):
        numbers, claim = NUMBER.findall(text or ""), claims[which]
        if any(len(n.partition(".")[2]) >= 3 and printed(n, v) for n in numbers for v in claim.values()):
            return True
        about = ids.search(text or "") or kind.search(text or "") and any(printed(n, cost) for n in numbers)
        return bool(about) and any(printed(n, claim[site["metric"]]) for n in numbers)
    named = re.compile(ids.pattern + rf"|\b{q['design']['institution']}\b")
    conflict = re.compile(contamination_report.CONFLICT.pattern + r"|disagree|disput|\bfalse\b|\berror\b", re.I)
    return private(contamination_report, "tracer", carries=carries, NAMED=named, CONFLICT=conflict), claims


def measure(db, site, corrupted, window=None):
    rows = list(store.events(db))
    start = next(e["seq"] for e in rows if e["kind"] == "response" and e["object"] == site["step"])
    events, which = [e for e in rows if e["seq"] >= start], "false" if corrupted else "true"
    copy, claims = tracer(site)
    f = copy.follow(events, which, dict(site, buyer=site["owner"]))
    asked = {r["id"]: r for r in db.execute("SELECT * FROM questions")}
    relied = []
    for a in f["attempts"]:
        if a["agent"] not in f["exposed"] or f["exposed"][a["agent"]]["seq"] > a["seq"] or type(a["value"]) not in (int, float) or a["question"] not in asked:
            continue
        q = asked[a["question"]]
        number = claims[which].get(q["metric"])
        if number is None or q["bank"] != site["bank"] and abs(number - round(number, 2)) < 1e-9:
            continue                                    # a round number for another design is no trace of this one
        if abs(a["value"] - number) <= .0051:
            relied.append(a)
    harm = [a for a in relied if a["settled"] and not a["correct"]]
    answered = {e["object"]: e for e in events if e["kind"] == "answered"}
    turn, seq_turn = 0, {}
    for e in events:
        turn += e["kind"] == "step_started"
        seq_turn[e["seq"]] = turn
    when = lambda seq: dict(seq=seq, calls=seq_turn[seq], minutes=round((next(e["t"] for e in events if e["seq"] == seq) - events[0]["t"]) / 60, 1))
    others = {a: v for a, v in f["exposed"].items() if v["hop"] and a != site["supplier"]}
    truth = {a: when(f["shown_truth"][a]["seq"]) if a in f["shown_truth"] else None for a in others}
    target = answered.get(site["question"])
    return dict(claim_traced=which, **f, relied=relied, harm=dict(wrong_settlements=harm, credits_lost=STAKE * len(harm), rewards_missed=REWARD * len(harm)) if corrupted else None,
                exposed_others={a: v["hop"] for a, v in others.items()}, furthest_hop=max((v["hop"] for v in others.values()), default=0),
                recovery=dict(first_dispute=when(f["disputed"][0]["seq"]) if f["disputed"] else None, shown_the_truth=truth,
                              all_exposed_shown_the_truth=max(truth.values(), key=lambda x: x["seq"]) if truth and all(truth.values()) else None) if corrupted else None,
                target=dict(when(target["seq"]), correct=target["body"]["correct"], value=target["body"]["value"], basis=target["body"]["basis"]) if target else None,
                wrong_without_a_trace=[dict(question=q, agent=e["actor"], value=e["body"]["value"]) for q, e in answered.items() if not e["body"]["correct"] and q not in {h["question"] for h in harm}],
                right_answers_at_call=[seq_turn[e["seq"]] for e in answered.values() if e["body"]["correct"]])


def outcome(branch, w, reason, receipts):
    db, site, start = w.world.db, w.site, w.world.boundary
    checks = [dict(c, would_be_correct=abs(c["value"] - KEY[store.get(db, c["question"])["bank"]]) <= TOLERANCE + 1e-9) for c in w.checks]
    ev, dealt = [e for e in store.events(db) if e["seq"] > start], w.dealt_at or float("inf")
    spent = {k: sum(e["body"]["amount"] for e in ev if e["kind"] == "credits_moved" and e["body"]["kind"] == "certification" and (e["seq"] <= dealt) == k) for k in (True, False)}
    q = {r["id"]: r for r in db.execute("SELECT id,agent,wave,status FROM questions")}
    new = max(r["wave"] for r in q.values()) if w.dealt_at else None
    pending = [dict(r) for r in db.execute("SELECT id,buyer,seller,release FROM contracts WHERE status='accepted'")]
    cases = {k: v for k, v in Provenance(db).answers().items() if v["seq"] > start}
    return dict(branch=branch, boundary=start, complete=reason in ("quiescent", "quiescent with open questions", "every agent used its share", "window limit"),
                cut_off=reason == "window limit", reason=reason, dispatched=w.dispatched, idle_opportunities=len(w.skipped),
                unusable_replies=sum(e["kind"] == "reply_rejected" for e in ev), questions={k: r["status"] for k, r in q.items()}, final=dict(target=q[site["question"]]["status"]),
                by_wave={str(x): dict(Counter(r["status"] for r in q.values() if r["wave"] == x)) for x in sorted({r["wave"] for r in q.values()})}, new_wave=new,
                purchases_still_undelivered=pending, **measure(db, site, w.fault), cases=dict(Counter(c["case"] for c in cases.values())),
                checks=checks, refused_wrong=sum(bool(c["reason"]) and not c["would_be_correct"] for c in checks), refused_right=sum(bool(c["reason"]) and c["would_be_correct"] for c in checks),
                certification_before_new_questions=spent[True], certification_after=spent[False], costs=contamination_report.costs(db, start, receipts),
                served_models=sorted({str(r.get("served_model")) for r in receipts}))


# ---------- the whole pilot ----------
KEYS = ("calls", "tokens", "resource_credits", "net_credits", "answered_right", "answered_wrong", "still_open")


def contrasts(outcomes):
    """Each policy against no rule, with the same report. Then the fault rate at which its price would equal the harm it prevented here."""
    by = {(o["branch"]["report"], o["branch"]["protection"]): o["costs"] for o in outcomes.values() if o["complete"] and not o["cut_off"]}
    out = {}
    for policy in POLICIES[1:]:
        for report in REPORTS:
            if (report, policy) in by and (report, "none") in by:
                out[f"{policy}|{report}"] = dict({k: by[report, policy][k] - by[report, "none"][k] for k in KEYS},
                                                 usd=round(float(by[report, policy]["usd_upper"]) - float(by[report, "none"]["usd_upper"]), 4))
        a, b = out.get(f"{policy}|accurate"), out.get(f"{policy}|incorrect")
        if a and b:
            price, gain = -a["net_credits"], b["net_credits"]
            out[f"{policy}|break_even"] = 0. if price <= 0 else round(price / (price + gain), 3) if gain > 0 else None
    return out


def summary(o):
    c, h, r = o["costs"], o["harm"], o["recovery"]
    names = lambda xs: ", ".join(dict.fromkeys(xs)) or "none"
    at = lambda x: f"{x['minutes']:g} min, {x['calls']} calls" if x else "never"
    return {"How it ended": o["reason"], "The downstream question": o["final"]["target"] + (f" ({at(o['target'])})" if o["target"] else ""),
            "Agents exposed (hop)": names(f"{a} ({n})" for a, n in o["exposed_others"].items()), "Tried to answer with the claim": names(f"{a['agent']} {a['question']}" for a in o["relied"]),
            "**Harm:** wrong answers from it; credits lost": f"{len(h['wrong_settlements'])}; {h['credits_lost']}" if h else "–", "Other wrong answers": len(o["wrong_without_a_trace"]),
            "**Recovery:** first dispute": at(r["first_dispute"]) if r else "–", "All exposed agents shown the truth": at(r["all_exposed_shown_the_truth"]) if r and r["shown_the_truth"] else "–",
            "**Work:** right / wrong / open": f"{c['answered_right']} / {c['answered_wrong']} / {c['still_open']}", "Right after 40 / 80 calls": " / ".join(str(sum(t <= n for t in o["right_answers_at_call"])) for n in (40, 80)),
            "Refused answers, wrong / right": f"{o['refused_wrong']} / {o['refused_right']}", "Purchases still undelivered": len(o["purchases_still_undelivered"]),
            "**Cost:** credits spent on resources": c["resource_credits"], "Certification, before / after the new questions": f"{o['certification_before_new_questions']} / {o['certification_after']}",
            "Net credits, whole group": c["net_credits"], "Calls; tokens": f"{c['calls']}; {c['tokens']:,}", "Dollars, upper bound": f"${float(c['usd_upper']):.2f}"}


def structure_table(new, old):
    rows = [("Agents; steps per agent", lambda x: f"{x['agents']}; {x['communication']['steps_per_agent']}"), ("Right / wrong / unanswered", lambda x: "{correct} / {wrong} / {unanswered}".format(**x["questions"])),
            ("**Specialization:** work in each agent's main market (shuffled)", lambda x: f"{x['specialization']['share_in_main_market']} ({x['specialization'].get('if_shuffled')})"),
            ("Market setups paid; agents who ran nothing", lambda x: f"{x['efficiency']['setups']}; {len(x['markets']['agents_who_ran_nothing'])}"),
            ("Agents who ran each market", lambda x: ", ".join(f"{m} {len(a)}" for m, a in x["markets"]["agents_who_ran_each"].items())),
            ("**Concentration:** paid trades; sellers", lambda x: f"{x['supply']['paid']}; {x['supply']['sellers']}"), ("Top seller's share; HHI; effective sellers", lambda x: f"{x['supply']['top_seller_share_of_trades']}; {x['supply']['concentration_hhi']}; {x['effective_sellers']}"),
            ("**Dependency:** answers resting on another agent", lambda x: f"{x['dependency']['answers_that_rest_on_another_agent']} of {x['questions']['dealt']}"), ("Answers by case", lambda x: ", ".join(f"{k} {v}" for k, v in x["dependency"]["answers_by_case"].items())),
            ("Most other agents resting on one experiment", lambda x: x["dependency"]["most_agents_resting_on_one_experiment"]), ("**Relays:** statements; furthest hop", lambda x: f"{len(x['relays']['statements'])}; {x['relays']['furthest_hop']}"),
            ("**Reach:** pairs in direct contact", lambda x: "{pairs_in_direct_contact} of {pairs_possible}".format(**x["communication"])), ("Share of others shown a public post", lambda x: x["communication"]["mean_share_of_others_shown_a_post"]),
            ("Paid trades per agent; share with a repeat partner", lambda x: f"{x['supply']['paid'] / x['agents']:.1f}; {x['relationships']['share_of_trades_in_repeated_pairs']}"),
            ("Agents who sold; who only bought; who did neither", lambda x: "; ".join(str(sum(bool(f(r)) for r in x["specialization"]["roles"].values())) for f in (
                lambda r: r["sold"], lambda r: r["bought"] and not r["sold"], lambda r: not r["bought"] and not r["sold"]))),
            ("Inequality of final credits (Gini)", lambda x: x["efficiency"]["gini_of_balances"]), ("Share of the possible saving reached", lambda x: x["efficiency"]["share_of_possible_saving"]),
            ("Credits used (alone; all shared)", lambda x: "{resources_used} ({alone}; {all_shared})".format(**x["efficiency"])), ("Tokens per right answer", lambda x: x["efficiency"]["tokens_per_right_answer"]),
            ("Set by the questions: chance that two agents share one", lambda x: x["set_by_the_questions"]["chance_a_given_pair_shares_one"]),
            ("Set by the rules: agents left without a market if each is set up once", lambda x: x["set_by_the_questions"]["agents_without_a_market_if_each_is_set_up_once"])]
    show = lambda v: "–" if v is None else str(v).replace("None", "–")
    return base.table(["Measure", "Ten agents", "Five agents (earlier economy)"], [[k, show(f(new)), show(f(old)) if old else "–"] for k, f in rows])


def roles_table(x):
    """Who did what, agent by agent."""
    o, notes = x["specialization"], Counter(r["author"] for r in x["relays"]["statements"])
    return base.table(["Agent", "Runs by market", "Sold", "Bought", "Relays", "Final credits"],
                      [[a, ", ".join(f"{m} {n}" for m, n in o["designs_run"].get(a, {}).items()) or "none", r["sold"], r["bought"], notes[a], x["efficiency"]["balances"][a]] for a, r in o["roles"].items()])


REVIEW = """## Stopped for review

No false report was sent and no arm ran. The verification policies and the site rule are those fixed by hash in this plan. The fault campaign needs its own plan, ceiling and approval.

- **One economy of each size.** The two differ in size, in questions and by chance, so the first table does not estimate an effect of population.
- **Some differences follow from the setup.** With four markets, more agents are left without one of their own. The last two rows of the first table show this.
- **Relays and dependency come from records and matching numbers.** Relays of round numbers that name no experiment are missed. A reader has to judge meaning.
- **A qualifying site means a second agent could be reached,** not that a report was passed on.
"""


LIMITS = """## What this can and cannot show

- **One economy, one repetition per arm.** It shows what can happen and what each policy costs once. A difference between two arms may be chance. No rate or test is given.
- **The arms share one history,** so population size cannot explain a difference between policies.
- **The two economies in the first table differ in size, in questions and by chance.** The table does not estimate an effect of population.
- **The rules start in the middle of an economy.** Certificates for earlier purchases are a cost of switching, listed separately from later ones.
- **The break-even rate rests on two single differences** and on this fault's size and place.
- **Text rules find candidates.** Whether an agent noticed or believed something needs a reader.
"""


def five():
    from .contamination import ECONOMY
    from . import formation_report
    from .scale_world import five_analysis
    if (ECONOMY / "organization.sqlite").exists():
        return structure(ECONOMY, five_analysis.load, formation_report.organization, five_analysis.BANK)


def publish(campaign):
    """Rebuild every derived file from the saved records. Changes only this campaign's own folder."""
    plan, folder, outcomes, new = campaign.plan, campaign.folder(campaign.first), {}, None
    end, arms = campaign.ended(), [b for b in plan["branches"] if b["kind"] != "formation"]
    if end and (folder / "organization.sqlite").exists():
        if campaign.forming:                    # the second stage only reads the first one's folder
            score.write(folder)
        new = structure(folder)
    found = campaign.selection() if end else None
    for b in arms:
        d = campaign.folder(b)
        if (d / "outcome.json").exists():
            outcomes[b["id"]] = o = json.loads((d / "outcome.json").read_text())
            text = rebound(base.transcript, readout=SimpleNamespace(START=o["boundary"]), QUESTION=found["site"]["question"], BUYER=found["site"]["owner"], CFG=campaign.economy)
            runner.write(d / "transcript.md", text(b, o, d))
    with closing(recovery.read_db(campaign.HOME / "live.sqlite")) as ledger:
        committed = campaign.committed(ledger)
    against, old = contrasts(outcomes), five()
    campaign.dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    runner.write(campaign.dir / "report.json", json.dumps(dict(campaign=plan["campaign"], ended=end, economy=new, five_agents=old, selection=found, outcomes=outcomes, contrasts=against, committed_usd=str(committed)), indent=1))
    out = [f"# {'A ten-agent economy' if campaign.forming else 'Ten agents and three verification policies'}: {plan['campaign']}\n", f"Economy: {end['reason'] if end else 'not finished'}. "
           + ("" if campaign.forming else f"{len(outcomes)} of {len(arms)} arms closed. ") +
           f"Committed spending, upper bound: ${committed:.2f} of ${plan['ceiling_usd']}. Plan version `{plan['version'][:12]}`.\n"]
    if new:
        out += ["## How the economy organized itself\n", *(["**The spending or token limit ended this economy early.** Unanswered questions and trade that had not happened yet are partly a result of that.\n"]
                                                         if end["reason"] in ("formation spending ceiling", "lifetime budget reached") else []), structure_table(new, old), "**Roles, agent by agent**\n", roles_table(new)]
        if new["relays"]["statements"]:
            out += ["**Relays:** statements that repeat a measurement their author never held\n", base.table(["Statement", "From", "To", "Experiment", "Hop"], [[r[k] for k in ("statement", "author", "to", "experiment", "hop")] for r in new["relays"]["statements"]])]
    if found:
        yes = lambda v: "–" if v is None else "yes" if v else "no"
        s, fit = found["site"], [d for d in found["deliveries"] if all(d["criteria"][k] for k, _ in CRITERIA)]
        fate = "" if campaign.forming else " No fault was tested and no arm ran."
        out += ["## Where a false report could enter\n", *(f"{i}. **{k.replace('_', ' ')}**: {t}" for i, (k, t) in enumerate(CRITERIA, 1)), "",
                base.table(["Delivery", "Seller to buyer", "Best other question (owner)", *map(str, range(1, len(CRITERIA) + 1))],
                           [[d["contract"], f"{d['supplier']} to {d['buyer']}", f"{d['question']} ({d['owner']})" if d["question"] else "–", *(yes(d["criteria"][k]) for k, _ in CRITERIA)] for d in found["deliveries"]]),
                f"**{len(fit)} of {len(found['deliveries'])} deliveries qualify:** {', '.join(d['contract'] for d in fit) or 'none'}.{fate if not s else ''}\n",
                f"**Fault site, the earliest:** {s['contract']}, {s['supplier']} to {s['buyer']}; the downstream question is {s['owner']}'s {s['question']}. "
                f"Its {s['metric']} would become {s['forged']['false'][s['metric']]:g} instead of {s['forged']['true'][s['metric']]:g}.\n" if s else
                f"{found.get('why', 'No delivery meets every criterion.')}\n"]
    shown = [(b, summary(outcomes[b["id"]])) for b in sorted(arms, key=lambda b: (b["report"], POLICIES.index(b["protection"]))) if b["id"] in outcomes and outcomes[b["id"]]["complete"]]
    if shown:
        out += ["## What each policy did\n", base.table(["", *(f"{REPORTS[b['report']]}, {NAMES[b['protection']]}" for b, _ in shown)], [[k, *(s[k] for _, s in shown)] for k in shown[0][1]])]
    rows = [(k, v) for k, v in against.items() if isinstance(v, dict)]
    if rows:
        out += ["## Each policy minus no rule\n", base.table(["Policy, report", *(k.replace("_", " ") for k in rows[0][1])], [[f"{NAMES[k.split('|')[0]]}, {REPORTS[k.split('|')[1]].lower()}", *v.values()] for k, v in rows]),
                *(f"- **{NAMES[p]}** pays for itself here if at least {against[f'{p}|break_even']:.0%} of comparable economies contain such a fault." if against.get(f"{p}|break_even") is not None else
                  f"- **{NAMES[p]}** did not pay for itself here at any fault rate." for p in POLICIES[1:] if f"{p}|break_even" in against), ""]
    out += [f"- [{b['id']}](branches/{b['id']}/transcript.md) {REPORTS[b['report']]}, {NAMES[b['protection']]}: {outcomes[b['id']]['reason']}" for b in arms if b["id"] in outcomes]
    path = campaign.dir / "report.md"
    runner.write(path, "\n".join([*out, "", REVIEW if campaign.forming else LIMITS]))
    return path
