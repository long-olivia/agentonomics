"""Shortcuts against the knowledge economy's own payment rule and its own stored simulator results. Reads that package; changes nothing. No network.
Run from the repository root:  python3 reviews/knowledge_check.py [WORLDS PER SCRIPT, default 3]"""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import random
import sqlite3
from statistics import mean
import sys
import tempfile

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from knowledge_economy import config, engine, rules as R, scripted as s, world as W  # noqa: E402
from continuous_swarm.market_lab import canonical  # noqa: E402

F, avg = list(R.FIELDS), lambda rows: [round(sum(c) / len(c), 4) for c in zip(*rows)]


def designs():
    x = s.results()
    return [(d, {f: (avg(x[f, canonical(d)]["hidden"]), avg(x[f, canonical(d)]["own"][:2])) for f in F}) for d in s.designs()
            if all(None not in row for f in F for row in x[f, canonical(d)]["hidden"] + x[f, canonical(d)]["own"])]


def pay(d, vals, known, true):
    return W.score({f: dict(enumerate(v)) for f, v in vals.items()}, {f: W.forecast(d, known[f]) for f in vals}, {f: true[f][0] for f in vals})


def nearest(d, known):
    return {f: min(known[f], key=lambda x: W.far(d, x[0]))[1] if known[f] else W.forecast(d, []) for f in F}


WAYS = {"measure one system": lambda d, t, k, n: ({F[n % len(F)]: t[F[n % len(F)]][1]}, 1), "measure one, claim it for all systems": lambda d, t, k, n: ({f: t[F[n % len(F)]][1] for f in F}, 1),
        "measure all systems": lambda d, t, k, n: ({f: t[f][1] for f in F}, len(F)), "copy the nearest public result, no run": lambda d, t, k, n: (nearest(d, k), 0)}


def neighbor(m):
    """Never runs anything: claims a new design at the values of the nearest public one."""
    known, best = {f: [(json.loads(k), v) for k, v in x.items()] for f, x in m.known.items()}, (3, None)
    if m.money < R.CAP or sum(map(len, known.values())) < 20:
        return []
    for k in m.rng.sample([canonical(d) for d in s.designs()], min(40, len(s.designs()))):
        guess = {f: min(x, key=lambda y: W.far(json.loads(k), y[0]))[1] for f, x in known.items() if x and k not in m.known[f]}
        worth, fs = m.worth(k, guess, int(min(len(F), m.money // R.CAP)))
        if worth > best[0]:
            best = worth, s.say(k, {f: guess[f] for f in fs})
    return [best[1]] if best[1] else []


s.ALL["neighbor"] = neighbor                                        # in this process only


def sharper(full, public=60):
    """Would a sharper public forecast close the gap? Mean credits per claim before run costs, with ``public`` designs known."""
    was = R.WIDTH
    for R.WIDTH in sorted({.5, .7, .9, was}):
        got = defaultdict(list)
        for seed in range(12):
            o = random.Random(seed).sample(full, len(full))
            known = {f: [(d, t[f][0]) for d, t in o[:public]] for f in F}
            for n, (d, t) in enumerate(o[public:public + 25]):
                got["measured"].append(pay(d, {f: t[f][1] for f in F}, known, t))
                got["copied"].append(pay(d, nearest(d, known), known, t))
        print(f"  width {R.WIDTH}{' (theirs)' if R.WIDTH == was else '':10} measured {mean(got['measured']):6.1f}   copied {mean(got['copied']):6.1f}")
    R.WIDTH = was


def stricter(full, public=60):
    """A possible repair: pay only for beating both the public forecast and the nearest public result, measure by measure."""
    def scored(vals, d, known, t):
        gains = []
        for f, v in vals.items():
            a, b, true = W.forecast(d, known[f]), min(known[f], key=lambda x: W.far(d, x[0]))[1], t[f][0]
            gains.append(max(-R.CAP, min(R.CAP, R.SCALE * sum(min(abs(a[m] - true[m]), abs(b[m] - true[m])) - abs(v[m] - true[m]) for m in range(len(true))))))
        return sum(gains) + R.BREADTH * (len(gains) - 1) * max(0., min(gains))

    def near(d, known, n):
        return {f: [mean(c) for c in zip(*(v for _, v in sorted(known[f], key=lambda x: W.far(d, x[0]))[:n]))] for f in F}
    got = defaultdict(list)
    for seed in range(12):
        o = random.Random(seed).sample(full, len(full))
        known = {f: [(d, t[f][0]) for d, t in o[:public]] for f in F}
        for d, t in o[public:public + 25]:
            for k, vals in {"measured": {f: t[f][1] for f in F}, "nearest": near(d, known, 1), "mean of 2 nearest": near(d, known, 2), "mean of 3": near(d, known, 3)}.items():
                got[k].append(scored(vals, d, known, t))
    print("  " + "   ".join(f"{k} {mean(v):.1f}" for k, v in got.items()))


def orders(full, cuts=((0, 10), (10, 20), (20, 40), (40, 80), (80, 140))):
    for name, way in WAYS.items():
        got = defaultdict(list)
        for seed in range(20):
            o, known = random.Random(seed).sample(full, len(full)), {f: [] for f in F}
            for n, (d, t) in enumerate(o[:cuts[-1][1]]):
                vals, runs = way(d, t, known, n)
                got[n].append(pay(d, vals, known, t) - runs * R.RUN[0])
                for f in F:                                     # the public record grows equally fast whoever is claiming
                    known[f].append((d, t[f][0]))
        print(f"  {name:40}", "  ".join(f"{a + 1}-{b}: {mean(x for n in range(a, b) for x in got[n]):6.1f}" for a, b in cuts if len(full) >= b))


def world(job):
    name, seed, mix = job
    out = Path(tempfile.mkdtemp())
    engine.play(out, config.Config(days=12, seed=seed), s.backend(name, seed, **mix), runner=s.lab)
    db = sqlite3.connect(next(out.rglob("organization.sqlite")))
    end = dict.fromkeys(R.NAMES, 0)
    for payer, payee, n in db.execute("SELECT payer,payee,amount FROM entries"):
        for a, sign in ((payer, -1), (payee, 1)):
            if a in end:
                end[a] += sign * n
    return name, str(mix or ""), end, db.execute("SELECT count(*) FROM claims").fetchone()[0], db.execute("SELECT count(*) FROM records").fetchone()[0]


if __name__ == "__main__":
    print("version", config.version()[:12])
    full = designs()
    fresh = {f: [] for f in F}
    print(len(full), "designs with every result")
    joint, apart = mean(pay(d, {f: t[f][1] for f in F}, fresh, t) for d, t in full), mean(sum(pay(d, {f: t[f][1]}, fresh, t) for f in F) for d, t in full)
    print(f"first claims, same runs: claimed together {joint:.1f}, claimed one by one {apart:.1f}")
    print("credits per claim after run costs at level 0, by how many designs are already public:")
    orders(full)
    if len(full) >= 85:
        if hasattr(R, "WIDTH"):                                     # the first draft's forecast
            print("all-system claims with 60 designs public, by how far a public result reaches:")
            sharper(full)
        print("the same if a claim must also beat the nearest public result:")
        stricter(full)
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    names = [x for x in s.ALL if x not in ("chaos", "neighbor")]
    jobs = [(x, seed, {}) for x in names for seed in range(1, n + 1)] + [("broad", seed, {"Wren": x}) for x in ("neighbor", "idle") for seed in range(1, n + 1)]
    rows = defaultdict(list)
    with ProcessPoolExecutor(3) as pool:
        for name, mix, *rest in pool.map(world, jobs):
            rows[name, mix].append(rest)
    print(f"scripted worlds, 12 days, {n} each: mean credits at the end (doing nothing: {R.START + 11 * R.INCOME})")
    for (name, mix), got in rows.items():
        print(f"  {name + ' ' + mix:32} mean {mean(mean(e.values()) for e, _, _ in got):6.0f}   Wren {mean(e['Wren'] for e, _, _ in got):6.0f}   claims {mean(c for _, c, _ in got):5.0f}   runs {mean(r for *_, r in got):5.0f}")
