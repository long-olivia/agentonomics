"""Scripted, matched comparison of no, individual and collective experimental knowledge. See PROTOCOL.md. No model and no network.

  python3 -B -m cumulative_knowledge.assess [worlds]      writes results.json and RESULTS_TABLE.md"""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
import json
from math import exp, log, sqrt
from pathlib import Path
import random
from statistics import mean
import sys

from .grid import AXES, CELLS, KEPT, PATH

HERE = Path(__file__).parent
WAVES, AGENTS, EACH, LIMIT = 6, 5, 2, 6
REWARD, STAKE, RUN = 40, 40, 6
NEAR, NOISE = 20, 1e-4                      # neighbours used for one estimate; variance of one run
FAMILIES = ("predict", "regime", "interaction", "design")
CONDITIONS = ("none", "individual", "collective", "random pool")
PROFIT, BUYER, DELIVERY, WELFARE = range(4)
SEEN, TRUE = {}, {}
if PATH.exists():
    for c, (a, b) in zip(CELLS, json.loads(PATH.read_text())["rows"]):
        SEEN[c], TRUE[c] = a, b
POLICIES = sorted({c[:2] for c in CELLS})
HIGH = {2: 4, 3: 2, 4: 1, 5: 2}             # last level of each environment setting


# ---------- the shared solver ----------
class Model:
    """Interpolation by similarity. ``scale``: one length per numeric setting, the similarity of two institutions, and the overall variance by measure."""
    def __init__(self, scale):
        self.scale, self.cache = scale, {}
        self.tables = []
        for i, (name, values) in enumerate(AXES.items()):
            n, span = len(values), 1 if i == 0 else values[-1] - values[0]
            self.tables.append([[1. if a == b else scale["institution"] if i == 0 else exp(-((values[a] - values[b]) / span / scale[name]) ** 2 / 2) for b in range(n)] for a in range(n)])

    def like(self, a, b):
        t = self.tables
        return t[0][a[0]][b[0]] * t[1][a[1]][b[1]] * t[2][a[2]][b[2]] * t[3][a[3]][b[3]] * t[4][a[4]][b[4]] * t[5][a[5]][b[5]]

    def guess(self, cell, known, m):
        """(mean, standard deviation) of measure ``m`` at ``cell`` given the cells in ``known``."""
        near = sorted(((self.like(cell, k), k) for k in known), reverse=True)[:NEAR]
        near = tuple(k for s, k in near if s > .02)
        hit = (cell, near, m)
        if hit not in self.cache:
            self.cache[hit] = self.solve(cell, near, m)
        return self.cache[hit]

    def solve(self, cell, near, m):
        centre, var = self.scale["mean"][m], self.scale["var"][m]
        n, low, y, w = len(near), [], [], []
        for i in range(n):                  # Cholesky, with both right-hand sides carried along
            row = []
            for j in range(i + 1):
                s = self.like(near[i], near[j]) + (NOISE / var if i == j else 0) - sum(a * b for a, b in zip(row, low[j] if j < i else row))
                row.append(sqrt(max(s, 1e-12)) if i == j else s / low[j][j])
            low.append(row)
            y.append((SEEN[near[i]][m] - centre - sum(a * b for a, b in zip(row, y))) / row[i])
            w.append((self.like(cell, near[i]) - sum(a * b for a, b in zip(row, w))) / row[i])
        return centre + sum(a * b for a, b in zip(y, w)), sqrt(max(var * (1 - sum(x * x for x in w)), 0.))


def tuning():
    """150 random cells, used only to set the scales, and 40 candidate scales."""
    rng = random.Random("cumulative-knowledge-scales")
    cells = rng.sample(CELLS, 150)
    centre = [mean(SEEN[c][m] for c in cells) for m in range(4)]
    var = [mean((SEEN[c][m] - centre[m]) ** 2 for c in cells) for m in range(4)]
    return cells, [dict(institution=rng.choice((.3, .5, .7, .85, .95)), **{k: rng.choice((.25, .4, .7, 1.2, 2.5)) for k in list(AXES)[1:]}, mean=centre, var=var) for _ in range(40)]


def misfit(i):
    """How badly one candidate predicts each tuning run from the others."""
    cells, options = tuning()
    model, score = Model(options[i]), 0.
    for c in cells:
        rest = [k for k in cells if k != c]
        for m in range(4):
            g, sd = model.guess(c, rest, m)
            v = sd * sd + NOISE + 1e-3 * model.scale["var"][m]
            score += log(v) + (SEEN[c][m] - g) ** 2 / v
    return score


def fit(pool):
    """The candidate that predicts best. Set once, for every condition."""
    scores = list(pool.map(misfit, range(40)))
    return tuning()[1][scores.index(min(scores))]


# ---------- tasks ----------
def world(seed):
    rng = random.Random(f"cumulative-knowledge-world-{seed}")
    combos = sorted({c[3:] for c in CELLS})
    held = set(rng.sample(combos, 4))
    open_, runnable = [x for x in combos if x not in held], [c for c in CELLS if c[3:] not in held]
    envs, waves = sorted({c[2:] for c in runnable}), []

    def make(kind):
        p = rng.choice(POLICIES)
        if kind == "predict":
            return dict(kind=kind, cells=[(*p, rng.randrange(5), *rng.choice(sorted(held)))], m=rng.choice((PROFIT, BUYER)))
        if kind == "regime":
            x = rng.choice(open_)
            return dict(kind=kind, cells=[(*p, d, *x) for d in range(5)], m=DELIVERY)
        if kind == "interaction":
            while True:
                (i, j), base = rng.choice(list(combinations(HIGH, 2))), [*p, *rng.choice(envs)]
                four = []
                for a, b in ((HIGH[i], HIGH[j]), (HIGH[i], 0), (0, HIGH[j]), (0, 0)):
                    c = list(base)
                    c[i], c[j] = a, b
                    four.append(tuple(c))
                if all(c[3:] not in held for c in four):
                    return dict(kind=kind, cells=four, m=PROFIT)
        chosen = rng.sample(envs, 4)
        return dict(kind=kind, cells=[(*q, *e) for q in POLICIES for e in chosen], m=WELFARE)
    for _ in range(WAVES):                  # ten tasks a wave: every family twice, and two more at random
        kinds = [*FAMILIES * 2, *rng.sample(FAMILIES, 2)]
        rng.shuffle(kinds)
        waves.append([[make(kinds[a * EACH + i]) for i in range(EACH)] for a in range(AGENTS)])
    return waves, runnable


def right(t, value):
    y = [TRUE[c][t["m"]] for c in t["cells"]]
    if t["kind"] == "predict":
        return abs(value - y[0]) <= .05
    if t["kind"] == "regime":
        return value == sum(v >= .1 for v in y)
    if t["kind"] == "interaction":
        return abs(value - (y[0] - y[1] - y[2] + y[3])) <= .1
    by = [mean(y[4 * i:4 * i + 4]) for i in range(len(POLICIES))]
    return by[value] >= max(by) - .03


def conclude(t, est):
    g = [e[0] for e in est]
    if t["kind"] == "predict":
        return g[0]
    if t["kind"] == "regime":
        return sum(v >= .1 for v in g)
    if t["kind"] == "interaction":
        return g[0] - g[1] - g[2] + g[3]
    return max(range(len(POLICIES)), key=lambda i: mean(g[4 * i:4 * i + 4]))


def next_run(t, est, known, model, runnable):
    """The most useful run left for this question, or None when the solver is sure enough."""
    if t["kind"] == "predict":
        if est[0][1] < .02:
            return None
        return max((c for c in runnable if c not in known), key=lambda c: model.like(t["cells"][0], c), default=None)
    todo = [(c, *e) for c, e in zip(t["cells"], est) if c not in known]
    if t["kind"] == "regime":
        todo = [(abs(g - .1) / max(sd, 1e-9), c) for c, g, sd in todo if abs(g - .1) < 2 * sd]
        return min(todo)[1] if todo else None
    if t["kind"] == "design":
        mid = [mean(e[0] for e in est[4 * i:4 * i + 4]) for i in range(len(POLICIES))]
        sd = [sqrt(sum(e[1] ** 2 for e in est[4 * i:4 * i + 4])) / 4 for i in range(len(POLICIES))]
        lead = max(range(len(POLICIES)), key=lambda i: mid[i])
        rivals = {POLICIES[i] for i in range(len(POLICIES)) if i != lead and mid[i] + 2 * sd[i] > mid[lead] - 2 * sd[lead] + .03}
        todo = [x for x in todo if rivals and (x[0][:2] in rivals or x[0][:2] == POLICIES[lead])]
    todo = [(sd, c) for c, _, sd in todo if sd >= .02]
    return max(todo)[1] if todo else None


def solve(t, known, model, runnable, limit=LIMIT):
    """(answer, runs made). ``known`` is not changed."""
    have, made = set(known), []
    while True:
        est = [(SEEN[c][t["m"]], 0.) if c in have else model.guess(c, have, t["m"]) for c in t["cells"]]
        c = next_run(t, est, have, model, runnable) if len(made) < limit else None
        if c is None:
            return conclude(t, est), made
        have.add(c)
        made.append(c)


def alike(a, b, model):
    return model.like(a["cells"][0], b["cells"][0]) if a["kind"] != "design" else sum(x in b["cells"] for x in a["cells"]) / len(a["cells"])


# ---------- one world ----------
def play(args):
    seed, scale = args
    model, (waves, runnable), rows = Model(scale), world(seed), []
    rng = random.Random(f"cumulative-knowledge-pool-{seed}")
    own = {c: [set() for _ in range(AGENTS)] for c in CONDITIONS}
    published = []

    def add(kind, wave, who, value, t, runs, **more):
        rows.append(dict(seed=seed, family=t["kind"], wave=wave + 1, who=who, right=right(t, value), runs=runs, **more))
    for w, deals in enumerate(waves):
        pool = set().union(*own["collective"])
        start = {"none": [set()] * AGENTS, "individual": [set(x) for x in own["individual"]], "collective": [pool] * AGENTS,
                 "random pool": [set(rng.sample(runnable, len(pool)))] * AGENTS}
        fresh = []
        for a, tasks in enumerate(deals):
            for t in tasks:
                for c in CONDITIONS:
                    value, made = solve(t, start[c][a], model, runnable)
                    if c in ("individual", "collective"):
                        own[c][a] |= set(made)
                    if c == "collective":
                        fresh.append((t, value))
                    add(t["kind"], w, c, value, t, len(made), held=len(start[c][a]), looked_up=sum(x in start[c][a] for x in t["cells"]) / len(t["cells"]))
                value, made = solve(t, (), model, runnable, 1)
                add(t["kind"], w, "one experiment", value, t, len(made))
                add(t["kind"], w, "constant", BASE[t["kind"], t["m"]], t, 0)
                same = [(alike(t, o, model), i) for i, (o, _) in enumerate(published) if (o["kind"], o["m"]) == (t["kind"], t["m"])]
                add(t["kind"], w, "copy a published answer", published[max(same)[1]][1] if same else BASE[t["kind"], t["m"]], t, 0)
                if w == WAVES - 1:
                    for n in (0, 25, 50, 100, 200, 400):
                        add(t["kind"], w, f"pool of {n}, no new run", solve(t, rng.sample(runnable, n), model, runnable, 0)[0], t, 0)
        published += fresh
    return rows


def constants():
    """The best fixed answer to each family, found on separate worlds and scored with the truth, which favours this shortcut."""
    seen = defaultdict(list)
    for s in range(10_000, 10_040):
        for deals in world(s)[0]:
            for t in (t for ts in deals for t in ts):
                seen[t["kind"], t["m"]].append(t)
    out = {}
    for k, ts in seen.items():
        options = range(6) if k[0] == "regime" else range(12) if k[0] == "design" else [round(-1.5 + .05 * i, 2) for i in range(61)]
        out[k] = max(options, key=lambda v: sum(right(t, v) for t in ts))
    return out


BASE = constants() if SEEN else {}


# ---------- summary ----------
def interval(by_seed, seeds, draws=2000):
    """95% interval for the mean of per-world values, worlds resampled. ``by_seed``: seed -> (sum, count)."""
    rng, got = random.Random(1), []
    for _ in range(draws):
        s = n = 0
        for x in rng.choices(seeds, k=len(seeds)):
            a, b = by_seed.get(x, (0, 0))
            s, n = s + a, n + b
        got.append(s / n if n else 0.)
    got.sort()
    return [round(got[int(.025 * draws)], 3), round(got[int(.975 * draws)], 3)]


def gap(rows, seeds, a, b, key="right"):
    """Mean difference between two selections of rows, paired by world."""
    def table(sel):
        t = defaultdict(lambda: [0, 0])
        for r in rows:
            if sel(r):
                t[r["seed"]][0] += r[key]
                t[r["seed"]][1] += 1
        return t
    x, y = table(a), table(b)
    rate = lambda t, ss: (lambda s, n: s / n if n else 0.)(sum(t[i][0] for i in ss if i in t), sum(t[i][1] for i in ss if i in t))
    rng, got = random.Random(2), []
    for _ in range(1000):
        ss = rng.choices(seeds, k=len(seeds))
        got.append(rate(x, ss) - rate(y, ss))
    got.sort()
    return dict(gap=round(rate(x, seeds) - rate(y, seeds), 3), interval=[round(got[25], 3), round(got[974], 3)])


def summarize(rows, worlds):
    seeds, out = list(range(worlds)), {}
    for f in FAMILIES:
        mine = [r for r in rows if r["family"] == f]
        at = lambda who, w=None: [r for r in mine if r["who"] == who and (w is None or r["wave"] == w)]
        net = lambda rs: round(mean((REWARD if r["right"] else -STAKE) - RUN * r["runs"] for r in rs), 1)
        share = lambda rs: round(mean(r["right"] for r in rs), 3)
        waves = {c: [dict(right=share(at(c, w)), runs=round(mean(r["runs"] for r in at(c, w)), 2), net=net(at(c, w)), held=round(mean(r["held"] for r in at(c, w))),
                          looked_up=round(mean(r["looked_up"] for r in at(c, w)), 2)) for w in range(1, WAVES + 1)] for c in CONDITIONS}
        last, is_ = WAVES, lambda who, w: lambda r: r["who"] == who and r["wave"] == w
        d = lambda a, b, key="right": gap(mine, seeds, is_(*a), is_(*b), key)
        cuts = {s: share(at(s)) for s in ("constant", "one experiment", "copy a published answer")}
        late = {s: share(at(s, last)) for s in cuts}
        best = max(late, key=late.get)
        rise, shared, depth = d(("collective", last), ("collective", 1)), d(("collective", last), ("individual", last)), d(("collective", last), ("random pool", last))
        fewer = lambda a, b: d(b, a, "runs")
        cheap_rise, cheap_shared = fewer(("collective", last), ("collective", 1)), fewer(("collective", last), ("individual", last))
        direct = dict(predict=None, regime=5, interaction=4, design=48)[f]
        ok = lambda g, need: g["gap"] >= need and g["interval"][0] > 0
        on_cost = lambda c, g: ok(c, 1.5) and g["gap"] >= 0
        gates = dict(G1_no_shortcut=waves["collective"][-1]["right"] - late[best] >= .15, G2_accumulates=ok(rise, .10) or on_cost(cheap_rise, rise),
                     G3_sharing_matters=ok(shared, .10) or on_cost(cheap_shared, shared), G4_builds_on_itself=ok(depth, .05),
                     G5_solo_viable=waves["individual"][-1]["net"] > 0, G6_not_cheap_directly=direct is None or direct * RUN > REWARD)
        out[f] = dict(waves=waves, shortcuts=cuts, shortcuts_last_wave=late, best_shortcut=best, rise=rise, sharing=shared, depth=depth, runs_saved_over_waves=cheap_rise,
                      runs_saved_by_sharing=cheap_shared, direct_runs=direct, value_of_evidence={n: share(at(f"pool of {n}, no new run")) for n in (0, 25, 50, 100, 200, 400)},
                      tasks=len(at("none")), tasks_last_wave=len(at("none", last)), gates=gates, passes=all(gates.values()))
    return out


def tables(s, worlds):
    out = [f"{worlds} worlds. Generated by `assess.py`; do not edit.\n", "Share right, then runs per task, by wave:\n", "| Family | Condition | " + " | ".join(f"Wave {w}" for w in range(1, WAVES + 1)) + " | Net credits, wave 6 |", "|---" * (WAVES + 3) + "|"]
    for f, x in s.items():
        for c in CONDITIONS:
            out.append(f"| {f} | {c} | " + " | ".join(f"{w['right']:.2f}; {w['runs']:.1f}" for w in x["waves"][c]) + f" | {x['waves'][c][-1]['net']} |")
    out += ["", "| Family | Constant | One experiment | Copy published | Direct runs | Success from 0 / 25 / 50 / 100 / 200 / 400 random runs, none added |", "|---" * 6 + "|"]
    out += [f"| {f} | " + " | ".join(f"{v:.2f}" for v in x["shortcuts_last_wave"].values()) + f" | {x['direct_runs'] or 'not allowed'} | " + " / ".join(f"{v:.2f}" for v in x["value_of_evidence"].values()) + " |" for f, x in s.items()]
    g = lambda d: f"{d['gap']:+.2f} [{d['interval'][0]:+.2f}, {d['interval'][1]:+.2f}]"
    out += ["", "| Family | Rise, waves 1 to 6 | Collective - individual | Collective - random pool | Runs saved by sharing |", "|---" * 5 + "|"]
    out += [f"| {f} | {g(x['rise'])} | {g(x['sharing'])} | {g(x['depth'])} | {g(x['runs_saved_by_sharing'])} |" for f, x in s.items()]
    names = list(next(iter(s.values()))["gates"])
    out += ["", "| Family | " + " | ".join(n.replace("_", " ") for n in names) + " | All |", "|---" * (len(names) + 2) + "|"]
    out += [f"| {f} | " + " | ".join("pass" if v else "**fail**" for v in x["gates"].values()) + f" | {'pass' if x['passes'] else '**fail**'} |" for f, x in s.items()]
    return "\n".join(out) + "\n"


def main():
    worlds = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    with ProcessPoolExecutor(7) as pool:
        scale = fit(pool)
        rows = [r for rs in pool.map(play, [(s, scale) for s in range(worlds)]) for r in rs]
    s = summarize(rows, worlds)
    (HERE / "results.json").write_text(json.dumps(dict(worlds=worlds, scale=scale, constants={f"{k[0]}/{KEPT[k[1]]}": v for k, v in BASE.items()}, families=s), indent=1) + "\n")
    text = tables(s, worlds)
    (HERE / "RESULTS_TABLE.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
