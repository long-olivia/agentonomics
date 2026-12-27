"""What exchange was worth, and what it cost in inference, from two finished logs. No network and no live path: the control itself is
economy_gpt54/control.py. Fixed before the control runs; its SHA-256 is in README.md.

  python3 -m exchange_value.analysis trades         the trade run's contracts, one by one
  python3 -m exchange_value.analysis compare        trade against control, once the control exists

Inference tokens and credits are different things and are never added. One run per arm describes; it does not test."""
from collections import Counter
import sys

from compute_economy import score, store
from compute_economy.engine import BANK
from compute_economy.rules import CERTIFY, REWARD, RUN, SETUP, START
from economy_gpt54.control import OUT as CONTROL, RECORD as BASE

TALK = {"pay", "offer", "accept", "deliver", "end_contract", "message"}
WORK = {"run_experiment", "answer"}


def load(directory):
    db = store.v1.readonly(directory / "organization.sqlite")
    try:
        return score.Run(db), score.summarize(db)
    finally:
        db.close()


def alone():
    """Credits the 30 questions cost if everyone works alone, or shares everything, with one sample each."""
    kind = {q["id"]: q["market"] for q in BANK["questions"]}
    mine = [[b for w in d for b in w] for d in BANK["deals"].values()]
    asked = {b for d in mine for b in d}
    return (sum(SETUP * len({kind[b] for b in d}) + RUN * len(d) for d in mine), SETUP * len({kind[b] for b in asked}) + RUN * len(asked))


def curve(run):
    """After every reply or credit event: tokens so far, right answers, wrong answers, resources used."""
    out, now = [], Counter()
    for e in run.ev:
        b = e["body"]
        if e["kind"] in ("response", "response_after_halt"):
            now["tokens"] += b["usage"]["total_tokens"]
        elif e["kind"] == "answered":
            now["right" if b["correct"] else "wrong"] += 1
        elif e["kind"] == "credits_moved" and "used" in (b["payer"], b["payee"]):
            now["used"] += b["amount"] if b["payee"] == "used" else -b["amount"]
        else:
            continue
        out.append(dict(tokens=now["tokens"], right=now["right"], wrong=now["wrong"], used=now["used"]))
    return out


def at_tokens(c, n):
    return max((p for p in c if p["tokens"] <= n), key=lambda p: (p["tokens"], p["right"], p["used"]), default=None)


def profile(directory):
    run, s = load(directory)
    t, c, dealt, spent, kinds, cost = s["together"], curve(run), Counter(), Counter(), Counter(), {}
    for e in run.ev:
        b, who = e["body"], e["actor"]
        if e["kind"] == "question_dealt":
            dealt[who] += 1
        elif e["kind"] == "answered":
            dealt[who] -= 1
        elif e["kind"] in ("response", "response_after_halt"):
            cost[e["object"]] = b["usage"]["total_tokens"]
            spent["while it had a question open" if dealt[who] else "with none open"] += cost[e["object"]]
        elif e["kind"] == "step_outcome":
            used = {o[0] for o in b["outcomes"] if o[1]}
            kinds["both" if used & TALK and used & WORK else "trade or messages" if used & TALK else "experiments or answers" if used & WORK else "other"] += cost[e["object"]]
    q = t["questions"]
    stuck = {k["question"] for k in run.contracts.values() if k["status"] == "delivered"}
    return dict(ended=s["ended"]["reason"] if isinstance(s["ended"], dict) else s["ended"], questions=q, resources=t["resources_used"], stakes_lost=t["stakes_lost"],
                welfare=START * len(run.names) + REWARD * q["correct"] - t["resources_used"]["total"] - t["stakes_lost"],
                tokens=t["tokens"], steps=t["steps"], capped=[e["actor"] for e in run.of["share_used"]], rejected=len(run.of["reply_rejected"]),
                tokens_by_time=dict(spent), tokens_by_step=dict(kinds), waves=[w["why"] for w in s["waves"]],
                unanswered_with_an_answer_delivered=len(stuck), curve=c, setups=s["specialization"]["setups"])


def deals(directory):
    """Every delivered contract: what it cost to make, what the buyer would have paid alone, and who else could have made it."""
    run, _ = load(directory)
    when = {(e["kind"], e["object"]): e["seq"] for e in run.ev if e["object"]}
    begun = {e["object"]: e for e in run.of["experiment_requested"]}

    def ready(who, market, seq):
        return any(e["actor"] == who and e["body"]["market"] == market and e["seq"] < seq for e in begun.values())
    basis = {e["object"]: set(e["body"]["basis"]) for e in run.of["answered"]}
    out = []
    for oid, k in run.contracts.items():
        if ("contract_delivered", oid) not in when:
            continue
        taken, given = when["contract_accepted", oid], when["contract_delivered", oid]
        if k["experiment"]:
            source, market = k["experiment"], begun[k["experiment"]]["body"]["market"]
        else:
            bank = run.questions[k["question"]]["bank"]
            market = score.ASKED[bank]["market"]
            made = [x for x, r in run.results.items() if r["agent"] == k["seller"] and begun[x]["seq"] < given and run.measured(x, bank) is not None]
            source = min(made, key=lambda x: begun[x]["seq"], default=None)
        used = any(oid in b or k["experiment"] in b for b in ([basis.get(k["question"], set())] if k["question"] else basis.values()))
        paid = k["price"] + (CERTIFY if k["release"] == "certified" else 0)
        cost = RUN if source and begun[source]["seq"] > taken else 0
        instead = RUN + (0 if ready(k["buyer"], market, taken) else SETUP)
        out.append(dict(id=oid, seq=taken, seller=k["seller"], buyer=k["buyer"], market=market, release=k["release"], price=k["price"], paid=k["status"] == "completed",
                        source=source, to_order=cost > 0, seller_gain=k["price"] - cost, used=used, buyer_gain=(instead if used else 0) - paid,
                        others_set_up=[n for n in run.names if n not in (k["seller"], k["buyer"]) and ready(n, market, taken)]))
    return sorted(out, key=lambda d: d["seq"])


def trades(directory=BASE):
    rows = deals(directory)
    out = ["| Contract | Seller to buyer | Market | Paid on | Price | Paid | Source | Seller's gain | Answer rested on it | Buyer's gain | Others already set up |", "|---" * 11 + "|"]
    out += [f"| {d['id']} | {d['seller']} to {d['buyer']} | {d['market']} | {d['release']} | {d['price']} | {'yes' if d['paid'] else 'no'} | {d['source']}, "
            f"{'made to order' if d['to_order'] else 'already begun'} | {d['seller_gain']} | {'yes' if d['used'] else 'no'} | {d['buyer_gain']} | {', '.join(d['others_set_up']) or 'none'} |" for d in rows]
    done = [d for d in rows if d["paid"]]
    out += ["", f"Paid: {len(done)} contracts, {sum(d['price'] for d in done)} credits. Gain to sellers {sum(d['seller_gain'] for d in done)}, to buyers {sum(d['buyer_gain'] for d in done)}. "
                "Gains are against buying the same number alone at that moment; setup the seller paid is not charged to any one sale."]
    return "\n".join(out)


def value(trade, control):
    """The predeclared comparison. Credits split exactly into answers, resources and stakes; tokens stay separate."""
    a, b = trade, control
    gain, more = a["welfare"] - b["welfare"], a["tokens"] - b["tokens"]
    n = min(a["tokens"], b["tokens"])
    pa, pb = at_tokens(a["curve"], n), at_tokens(b["curve"], n)
    net = lambda p: REWARD * (p["right"] - p["wrong"]) - p["used"]
    return dict(gain=gain, from_answers=REWARD * (a["questions"]["correct"] - b["questions"]["correct"]), from_resources=b["resources"]["total"] - a["resources"]["total"],
                from_stakes=b["stakes_lost"] - a["stakes_lost"], gain_if_delivered_answers_had_been_used=gain + REWARD * (a["unanswered_with_an_answer_delivered"] - b["unanswered_with_an_answer_delivered"]),
                extra_tokens=more, credits_per_1000_extra_tokens=round(1000 * gain / more, 3) if more > 0 else None,
                same_tokens=dict(tokens=n, trade=pa, control=pb, gain=net(pa) - net(pb)))


def compare(base=BASE, control=CONTROL):
    a, (solo, pooled) = profile(base), alone()
    out = [f"Reference, one sample per question: {solo} credits alone, {pooled} if everything were shared.", ""]
    if not (control / "organization.sqlite").exists():
        return "\n".join(out + ["The control has not run. Trade run only:", *(f"- {k}: {v}" for k, v in a.items() if k != "curve")])
    b = profile(control)
    v = value(a, b)
    out += ["| | Trade | No trade |", "|---|---|---|", *(f"| {k} | {a[k]} | {b[k]} |" for k in a if k != "curve"), "", *(f"- {k}: {x}" for k, x in v.items())]
    return "\n".join(out)


if __name__ == "__main__":
    if sys.argv[1:] not in (["trades"], ["compare"]):
        raise SystemExit(__doc__)
    print(globals()[sys.argv[1]]())
