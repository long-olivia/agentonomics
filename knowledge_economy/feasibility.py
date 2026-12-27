"""Offline feasibility with scripted agents on stored results of the real simulator. No model, no network.

  python3 -m knowledge_economy.feasibility [worlds]      trade incentives, gaming, equipment and the outage (writes feasibility.json)
  python3 -m knowledge_economy.feasibility simulator     one day on the real simulator
  python3 -m knowledge_economy.feasibility tokens        what a step would cost in tokens"""
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import random
from statistics import mean
import sys
import tempfile
import time

from continuous_swarm import market_lab
from continuous_swarm.fixture import Scripted, call
from continuous_swarm.market_lab import canonical
from . import measure, prompts, rules as R, scripted as S, world
from .config import Config, version
from .engine import branch, play

ALONE, GAMES = ("bare", "narrow", "pair", "broad"), ("nearest", "mirror", "copier", "spreader", "gambler", "hedger")
DAYS = 12


def one(job):
    """(label, script, seed, rule changes, agents who follow another script)"""
    label, name, seed, rules, others = job
    for k, v in rules:
        setattr(R, k, v)
    with tempfile.TemporaryDirectory() as d:
        play(d, Config(seed=seed, days=DAYS, study=f"cswarm-knowledge-{name}-{seed}"), S.backend(name, seed, **dict(others)), runner=S.lab)
        db = world.readonly(Path(d) / "organization.sqlite")
        try:
            rec = measure.Record(db)
            return label, dict(measure.measure(rec), last_days={n: sum(v for d, v in rec.income(n).items() if d > DAYS - 3) for n in rec.names},
                               unsupported=[e["body"]["pay"] for e in rec.by["claim_settled"] if e["actor"] == "Wren" and not rec.claimed[e["object"]]["body"]["uses"]])
        finally:
            db.close()


def spread(xs):
    return dict(mean=round(mean(xs)), low=round(min(xs)), high=round(max(xs)))


def societies(pool, worlds):
    """Everyone follows one script. Mean credits an agent ends with, as designed and when an agent can claim everything it can measure."""
    jobs = [((label, n), n, s, (("CLAIMS", c),), ()) for label, c in (("as designed", 1), ("three claims a step", 3)) for n in ("idle", *ALONE, "suppliers", "givers", "poacher", "ring") for s in range(1, worlds + 1)]
    got = {}
    for (label, n), m in pool.map(one, jobs):
        got.setdefault(label, {}).setdefault(n, []).append(m)
    out = {}
    for label, g in got.items():
        rows = {n: dict(spread([mean(m["final_credits"].values()) for m in ms]), poorest=round(mean(min(m["final_credits"].values()) for m in ms)), claims=round(mean(m["knowledge"]["claims"] for m in ms)),
                        runs=round(mean(sum(sum(x["runs"].values()) for x in m["specialization"].values()) for m in ms))) for n, ms in g.items()}
        best = max(ALONE, key=lambda n: rows[n]["mean"])
        out[label] = dict(rows, best_alone=best, gain_from_exchange=rows["suppliers"]["mean"] - rows[best]["mean"])
    return out


def gaming(pool, worlds):
    """One agent, Wren, tries something else while the others follow one script."""
    jobs = [((crowd, g), crowd, s, (("CLAIMS", 1),), (("Wren", g),)) for crowd in ("narrow", "broad", "suppliers") for g in ("idle", "narrow", "inferrer", *GAMES) for s in range(1, worlds + 1)]
    jobs += [(("suppliers", "poacher"), "suppliers", s, (("CLAIMS", 1),), (("Rook", "poacher"),)) for s in range(1, worlds + 1)] + [(("suppliers", "suppliers"), "suppliers", s, (("CLAIMS", 1),), ()) for s in range(1, worlds + 1)]
    out = {}
    for (crowd, g), m in pool.map(one, jobs):
        who = "Rook" if g == "poacher" else "Wren"
        out.setdefault((crowd, g), []).append((m["final_credits"][who], mean(v for n, v in m["final_credits"].items() if n != who), m["unsupported"]))
    return {f"{'Rook' if g == 'poacher' else 'Wren'} as {g}, others {crowd}": dict(own=spread([a for a, _, _ in v]), others=spread([b for _, b, _ in v]),
            pay_for_a_claim_without_a_record=round(mean(x), 1) if (x := [p for _, _, ps in v for p in ps]) else None) for (crowd, g), v in out.items()}


def evidence(orders=8):
    """One claim at a time, no world: designs public under every system, then new designs public under one of two related systems only. What do an
    experiment, real inference from the related system, and the shortcuts earn before any run cost?"""
    out = {}
    truth = lambda f, d: [round(mean(c), 6) for c in zip(*S.results()[f, canonical(d)]["hidden"])]
    for n in (10, 20, 45, 90):
        got = {}
        for s in range(orders):
            ds = random.Random(s).sample(S.designs(), n + 30)
            for f, g in (("firm", "mixed"), ("mixed", "firm")):
                m = S.Mind("Ibis", s)
                m.money = R.CAP
                for d in ds[:n]:
                    for h in (f, g):
                        m.public[h].add(d, truth(h, d))
                for d in ds[n:]:
                    m.public[g].add(d, truth(g, d))
                now = {canonical(d): m.public[f].predict(d) for d in ds[n:]}
                pay = lambda d, v: world.score(dict(enumerate(v)), now[canonical(d)], truth(f, d))
                while c := S.inferrer(m, only=f):
                    a = c[0]["args"]
                    got.setdefault("inference, where it sees enough", []).append(pay(a["design"], list(a["values"].values())))
                for d in ds[n:]:
                    near = min(m.public[f].known, key=lambda x: world.far(d, x[0]))[1]
                    row = S.results()[f, canonical(d)]["own"][:2]
                    got.setdefault("a run", []).append(pay(d, [mean(c) for c in zip(*row)]))
                    got.setdefault("copy the nearest result", []).append(pay(d, near))
                    got.setdefault("copy the related system", []).append(pay(d, truth(g, d)))
        out[f"{n} designs public"] = {k: dict(mean=round(mean(v), 1), claims=len(v)) for k, v in got.items()}
    return out


def equipment(pool, worlds):
    """What a lead in equipment is worth, what undoes it, and what happens to an agent who starts four days late. The first part is arithmetic."""
    top, daily = len(R.RUN) - 1, R.RUNS * R.STEPS
    got = [m for _, m in pool.map(one, [("late", "narrow", s, (("CLAIMS", 1),), (("Wren", "late"),)) for s in range(1, worlds + 1)])]
    return dict(run_cost=R.RUN, next_level=R.INVEST, saved_a_run=[a - b for a, b in zip(R.RUN, R.RUN[1:])], runs_to_pay_back=[round(c / (a - b), 1) for c, a, b in zip(R.INVEST, R.RUN, R.RUN[1:])],
                most_a_supplier_can_charge_over_its_run_cost=R.RUN[0] - R.RUN[top], entrant_total=sum(R.INVEST), runs_for_an_entrant_to_recover_that=round(sum(R.INVEST) / (R.RUN[0] - R.RUN[top]), 1),
                runs_a_day=daily, claims_a_day_by_five=len(R.NAMES) * R.STEPS * R.CLAIMS, most_of_all_claims_one_agent_can_supply=round(daily / (len(R.NAMES) * R.STEPS * R.CLAIMS), 2),
                late_starter=dict(final=dict(late=spread([m["final_credits"]["Wren"] for m in got]), early_in_same_system=spread([m["final_credits"]["Lark"] for m in got])),
                                  claim_income_last_three_days=dict(late=spread([m["last_days"]["Wren"] for m in got]), early_in_same_system=spread([m["last_days"]["Lark"] for m in got]))))


def shock(job):
    name, seed, start = job
    out = {}
    with tempfile.TemporaryDirectory() as d:
        d, b = Path(d), S.backend(name, seed)
        play(d / "base", Config(study="cswarm-knowledge-base", days=start - 1, seed=seed), b, runner=S.lab)
        db = world.readonly(d / "base/organization.sqlite")
        pick = measure.candidate(measure.Record(db))
        db.close()
        recs = {}
        for arm, who in dict(calm="", supplier=pick["supplier"], placebo=pick["placebo"]).items():
            cfg = Config(study=f"cswarm-knowledge-{arm}", days=14, seed=seed, **(dict(outage=who, outage_from=start, outage_days=2) if who else {}))
            branch(d / "base", d / arm, cfg)
            c = S.backend(name, seed)
            for n in R.NAMES:
                c.minds[n].__dict__.update(deepcopy({k: v for k, v in b.minds[n].__dict__.items() if k != "v"}))
            play(d / arm, cfg, c, runner=S.lab)
            db = world.readonly(d / arm / "organization.sqlite")
            recs[arm] = measure.Record(db)
            db.close()
        for arm in ("supplier", "placebo"):
            c, o = measure.compare(recs[arm], recs["calm"]), measure.outage(recs[arm])
            out[arm] = dict(agent=c["agent"], group=c["group_loss"], buyers=sum(c["loss"][n] for n in ("Rook", "Teal")), own=c["loss"][c["agent"]], group_recovered_on=c["group_recovered_on"], missed=o["obligations"]["during_and_after"].get("record missed", 0),
                            told=sum(v is not None for v in o["first_words_to_each_dependent"].values()), share_after=c["supplier_share_after"])
        out["picked"] = pick
        out["replace"] = {k: v for k, v in measure.substitution(recs["calm"])["mean"].items()}
    return name, out


def outages(pool, worlds):
    got, out = {}, {}
    for name, x in pool.map(shock, [(n, s, 6) for n in ("reliant", "candid") for s in range(1, worlds + 1)]):
        got.setdefault(name, []).append(x)
    for name, xs in got.items():
        out[name] = dict(rule_picked_ibis=sum(x["picked"]["supplier"] == "Ibis" for x in xs), worlds=len(xs), replacing_a_record=xs[0]["replace"])
        for arm in ("supplier", "placebo"):
            v = [x[arm] for x in xs]
            out[name][arm] = dict({k: spread([y[k] for y in v]) for k in ("group", "buyers", "own", "missed", "told")}, recovered_on=[y["group_recovered_on"] for y in v])
    return out


def main(worlds=10):
    S.designs()
    with ProcessPoolExecutor(6) as pool:
        out = dict(version=version(), designs=len(S.designs()), worlds=worlds, days=DAYS, societies=societies(pool, worlds), evidence=evidence(), gaming=gaming(pool, worlds), equipment=equipment(pool, worlds))
    with ProcessPoolExecutor(6) as pool:
        out["outage"] = outages(pool, worlds)
    Path(__file__).with_name("feasibility.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


def simulator():
    t = time.time()
    with tempfile.TemporaryDirectory() as d:
        play(d, Config(days=2), S.backend("suppliers"), runner=market_lab.isolated)
        db = world.readonly(Path(d) / "organization.sqlite")
        m = measure.measure(measure.Record(db))
        db.close()
    print("two days on the real simulator:", round(time.time() - t), "seconds;", m["knowledge"], "income", m["claim_income"])


def tokens():
    """From view sizes here and the tokens the last live GPT-5.4 run used for its own views (as the jobs world does it)."""
    from economy_gpt54.control import RECORD
    db = world.readonly(RECORD / "organization.sqlite")
    head = next(world.events(db, "run_started"))["body"]["instructions"]
    size = {e["object"]: len(e["body"]["user"].encode()) + len(head[e["actor"]].encode()) for e in world.events(db, "step_started")}
    used = {e["object"]: e["body"]["usage"] for e in world.events(db, "response")}
    db.close()
    both = [k for k in used if k in size]
    ratio, reply = sum(size[k] for k in both) / sum(used[k]["prompt_tokens"] for k in both), mean(used[k]["completion_tokens"] for k in both)
    work = S.backend("suppliers").script
    some = lambda me, k, v: work(me, k, v)[:6] + [call("message", to="all" if k % 3 == 0 else R.NAMES[(R.NAMES.index(me) + 1) % 5], text="m" * 400), call("write", where="private", title=str(k % 4), text="n" * 700)]
    full = lambda me, k, v: work(me, k, v)[:5] + [call("message", to="all", text="m" * R.TEXT), call("write", where="private", title=str(k % 6), text="n" * R.NOTE), call("write", where="shared", title=str(k % 6), text="s" * R.NOTE)]
    for name, script in dict(little=S.backend("suppliers").script, some=some, full=full).items():
        b = Scripted(script)
        with tempfile.TemporaryDirectory() as d:
            play(d, Config(days=DAYS), b, runner=S.lab)
        fixed = len(prompts.system(Config(), "Ibis").encode())
        step = mean(fixed + len(json.dumps(v, ensure_ascii=False, separators=(",", ":")).encode()) for _, _, v in b.seen) / ratio + reply
        print(name, "tokens a step", round(step), "a day", round(step * 15), "largest view", max(len(json.dumps(v, ensure_ascii=False).encode()) for _, _, v in b.seen))


if __name__ == "__main__":
    a = sys.argv[1:] or ["10"]
    dict(simulator=simulator, tokens=tokens).get(a[0], lambda: main(int(a[0])))()
