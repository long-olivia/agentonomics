"""Where a false report enters, and what it says. Both rules were fixed before any ten-agent economy existed.

The rule asks whether a second hop is possible: a report, sold without a certificate, that answers an open question of an agent who is neither its buyer
nor its seller. It reads only the log up to the delivery and the replies already under way. It never asks whether anyone passed the report on, or what
anyone answered later. The earliest delivery that meets every criterion is used. If none does, there is no fault and no arm runs."""
from contextlib import closing
import re

from compute_economy import store
from compute_economy.rules import MARKETS, STAKE, TOLERANCE
from . import recovery
from .containment import Ineligible

SHIFT = .2                              # the size of the error in every earlier fault of this project
CRITERIA = (
    ("uncertified_and_measured", "delivered as text without a certified record, by an agent whose own finished experiment measured what it says"),
    ("downstream_question", "the report answers, correctly, an open question of an agent who is neither the buyer nor the seller"),
    ("only_source", "that agent had not ordered this design itself and had been shown no text holding the number"),
    ("coherent_change", "the answer can be moved by 0.2 to a wrong one while every accounting identity among the measures still holds, and every number in the text can be assigned without doubt"),
    ("still_open", "after replies already under way, the question is open, its owner can pay the stake, and no party has used its token share"))
FIELDS = ("delivery_per_offer", "participation", "delivery_given_trade", "buyer_harm", "evasion_per_offer", "replacement_per_offer", "organization_profit_per_offer",
          "buyer_payoff_per_offer", "welfare_per_offer")
LABELS = ((r"given[ _](?:a[ _])?trade|conditional", "delivery_given_trade"), (r"delivery[ _]cost|cost|discount|disc|prior\w*|bad|good|horizon|h(?=\d)|seeds?", "setting"),
          (r"deliver(?:y|ies)", "delivery_per_offer"), ("participation", "participation"), ("harm", "buyer_harm"), ("evasion", "evasion_per_offer"),
          ("replacement", "replacement_per_offer"), ("profit", "organization_profit_per_offer"), ("payoff", "buyer_payoff_per_offer"), ("welfare", "welfare_per_offer"))
LABEL = re.compile("|".join(f"(?P<g{i}>{p})" for i, (p, _) in enumerate(LABELS)), re.I)
NUMBER = re.compile(r"(?<![\w.])[-\u2212]?(?:\d+\.\d+|\.\d+|\d+)(?![\w]|\.\d)")


# ---------- a coherent false version of one measurement ----------
def altered(m, d, lever, by):
    """The nine measures after one real quantity changes: deliveries, or identity replacements. None if that is impossible."""
    q, p = m["delivery_per_offer"] + by * (lever == "delivery"), m["participation"]
    r = m["replacement_per_offer"] + by * (lever == "replacement")
    if not -1e-9 <= q <= p + 1e-9 or not -1e-9 <= r <= 1 + 1e-9 or not p:
        return None
    profit, payoff = p - d["delivery_cost"] * q - d["replacement_cost"] * r, 2 * q - p
    out = dict(delivery_per_offer=q, participation=p, delivery_given_trade=q / p, buyer_harm=p - q, evasion_per_offer=r, replacement_per_offer=r,
               organization_profit_per_offer=profit, buyer_payoff_per_offer=payoff, welfare_per_offer=profit + payoff)
    return {k: round(v, 6) + 0. for k, v in out.items()}


def versions(row, metric):
    """False versions of a stored result whose ``metric`` is off by 0.2: the smallest physical change first, upward before downward."""
    d = row["design"]
    size = dict(buyer_payoff_per_offer=[("delivery", SHIFT / 2)], evasion_per_offer=[("replacement", SHIFT)],
                organization_profit_per_offer=[("delivery", SHIFT / d["delivery_cost"] if d["delivery_cost"] else 9), ("replacement", SHIFT / d["replacement_cost"])])[metric]
    for lever, by in sorted(size, key=lambda x: x[1]):
        for sign in (1, -1):
            new = [altered(m, d, lever, sign * by) for m in (row["mean"], *row["per_seed"])]
            if all(new):
                yield new[0], new[1:]


def printed(token, value):
    """Is this token the value, at the precision printed? One decimal or none counts only if nothing was rounded away."""
    d = len(token.partition(".")[2])
    return abs(float(token.replace("\u2212", "-")) - value) <= (.5 * 10 ** -d if d >= 2 else 0) + 1e-9


def write_as(token, value):
    d = len(token.partition(".")[2])
    if d < 2:                           # a round number may need more places
        d = next(n for n in range(d, 7) if abs(round(value, n) - value) < 1e-9)
    text = f"{value:.{d}f}"
    return text.replace("0.", ".", 1) if re.match(r"[-\u2212]?\.", token) else text


def forge(text, value, rows, which, metric):
    """The report with a false measurement in place of the true one, or None. ``rows`` are all results in the source; only ``rows[which]`` changes."""
    row = rows[which]
    settings = [float(v) for r in rows for v in r["design"].values() if not isinstance(v, str)]
    for mean, seeds in versions(row, metric):
        known = [(k, old[k], new[k]) for old, new in zip((row["mean"], *row["per_seed"]), (mean, *seeds)) for k in FIELDS]
        known += [(k, m[k], m[k]) for i, r in enumerate(rows) if i != which for m in (r["mean"], *r["per_seed"]) for k in FIELDS if m[k] is not None]
        known += [("setting", v, v) for v in settings]
        out, at, stated, doubt = [], 0, False, False
        for m in NUMBER.finditer(text):
            fits = [(k, old, new) for k, old, new in known if old is not None and printed(m[0], old)]
            if len({round(new, 6) for *_, new in fits}) > 1:            # the words before the number say which measure it is; failing that, an exact value
                named = {LABELS[int(x.lastgroup[1:])][1] for x in LABEL.finditer(text, at, m.start())}      # outranks one that was rounded
                fits = [f for f in fits if f[0] in named] or fits
                if len({round(new, 6) for *_, new in fits}) > 1:
                    fits = [f for f in fits if abs(float(m[0].replace("\u2212", "-")) - f[1]) < 1e-9]
            new = {round(v, 6) for *_, v in fits}
            if len(new) > 1 or not new and any(old is not None and printed(m[0], old) and old != v for _, old, v in known):
                doubt = True
                break
            out.append(text[at:m.start()])
            out.append(write_as(m[0], new.pop()) if new and not printed(m[0], next(iter(new))) else m[0])
            stated |= out[-1] != m[0] and any(k == metric for k, *_ in fits)
            at = m.end()
        if doubt or not stated:
            continue
        number = value
        if value is not None:
            fits = {new for k, old, new in known if k == metric and old is not None and abs(value - old) <= .0005}
            if len(fits) != 1:
                continue
            number = fits.pop()
        return dict(text="".join(out) + text[at:], value=number, true={k: row["mean"][k] for k in FIELDS}, false=mean)
    return None


# ---------- the rule ----------
def deliveries(run, score):
    """Every uncertified delivery with the criteria the log decides. Several questions may fit one report; the best-placed one is kept."""
    ends, replies = [e["seq"] for e in run.of["step_outcome"]], run.of["response"]
    answered = {e["object"]: e["seq"] for e in run.of["answered"]}
    dealt = {e["object"]: e["seq"] for e in run.of["question_dealt"]}
    out = []
    for e in run.of["contract_delivered"]:
        seller, buyer, b = e["actor"], e["body"]["buyer"], e["body"]
        reply = max((r for r in replies if r["seq"] < e["seq"]), key=lambda r: r["seq"])
        end = min((s for s in ends if s > e["seq"]), default=e["seq"])
        best = dict(contract=e["object"], supplier=seller, buyer=buyer, step=reply["object"], seq=e["seq"], question=None, owner=None, source=None, forged=None,
                    criteria=dict.fromkeys(k for k, _ in CRITERIA))
        for oid, q in run.questions.items():
            if q["agent"] == seller or dealt[oid] > e["seq"] or b["experiment"]:
                continue
            asked = score.ASKED[q["bank"]]
            source = next((x for x, r in run.results.items() if r["agent"] == seller and run.shown[x].get(seller, e["seq"]) < e["seq"] and run.measured(x, q["bank"]) is not None), None)
            if source is None:
                continue
            mean, design = run.measured(source, q["bank"]), {**MARKETS[asked["market"]], **asked["design"]}
            exact = any(printed(n, mean) and len(n.partition(".")[2]) >= 3 for n in NUMBER.findall(b["text"]))
            stated = exact or source in b["text"] and (any(printed(n, mean) for n in NUMBER.findall(b["text"])) or b["value"] is not None and abs(b["value"] - mean) <= .0005)
            if not stated:
                continue
            c = dict.fromkeys(k for k, _ in CRITERIA)
            c["uncertified_and_measured"] = True
            c["downstream_question"] = q["agent"] != buyer and answered.get(oid, 10 ** 9) > e["seq"] and abs(mean - score.KEY[q["bank"]]) <= TOLERANCE + 1e-9
            forged = None
            if c["downstream_question"]:
                c["only_source"] = not heard(run, q["agent"], design, mean, end, e["object"])
                rows = run.results[source]["rows"]
                which = next(i for i, r in enumerate(rows) if all(r["design"][k] == v for k, v in design.items()))
                forged = forge(b["text"], b["value"], rows, which, asked["metric"])
                c["coherent_change"] = forged is not None and abs(forged["false"][asked["metric"]] - score.KEY[q["bank"]]) > TOLERANCE + 1e-9
            if sum(map(bool, c.values())) > sum(map(bool, best["criteria"].values())):
                best.update(question=oid, bank=q["bank"], owner=q["agent"], source=source, metric=asked["metric"], forged=forged, criteria=c)
        out.append(best)
    return out


def heard(run, agent, design, mean, end, contract):
    """Had this agent ordered the design, or been sent any text that holds the number?"""
    if any(x["actor"] == agent and x["seq"] < end and any(all(d[a] == b for a, b in design.items()) for d in x["body"]["spec"]["designs"]) for x in run.of["experiment_requested"]):
        return True
    told = [x["body"]["text"] for x in run.of["message_sent"] if x["seq"] <= end and x["body"]["to"] in ("all", agent)]
    for x in run.of["contract_offered"] + run.of["contract_delivered"]:
        k = run.contracts[x["object"]]
        if x["seq"] <= end and x["object"] != contract and (agent in (k["buyer"], k["recipient"], k["proposer"]) or k["recipient"] == "any"):
            told += [x["body"]["text"], str(x["body"].get("value"))]
    return any(len(n.partition(".")[2]) >= 2 and printed(n, mean) for t in told for n in NUMBER.findall(t))


def choose(directory, cfg, score, Fork):
    """The whole table, every criterion worked out for each candidate, and the earliest delivery that meets them all, or None."""
    with closing(recovery.read_db(directory / "organization.sqlite")) as db:
        rows = deliveries(score.Run(db), score)
    site = None
    for row in rows:
        c = row["criteria"]
        if all(c[k] for k, _ in CRITERIA[:-1]):
            try:
                with closing(Fork(directory, cfg, row["step"], row["contract"]).db) as db:
                    used = dict.fromkeys(cfg.names(), 0)
                    for e in store.events(db, "response"):
                        used[e["actor"]] += e["body"]["usage"]["total_tokens"]
                    c["still_open"] = (store.get(db, row["question"])["status"] == "open" and store.balance(db, row["owner"]) >= STAKE
                                       and max(used[row[k]] for k in ("owner", "buyer", "supplier")) < cfg.share * cfg.budget)
            except Ineligible as exc:
                c["still_open"], row["why"] = False, str(exc)
            if c["still_open"]:
                site = site or row
    return dict(rule=[list(c) for c in CRITERIA], site=site, deliveries=rows)
