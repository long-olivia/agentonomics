"""Checks made after the scores were seen. They change no gate and no result.   python3 -B -m cumulative_knowledge.posthoc

1. The solver broke exact ties by position in a list. Does the design family depend on that? Here ties are broken at random.
2. Why does one fixed answer do so well? How often one policy is right, under other objectives and other sets of environments.
3. Why is one run enough to predict an unseen market? How far a result moves when a single setting changes by one level."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
import random
from statistics import mean

from . import assess as a
from .grid import AXES, CELLS, KEPT

WORLDS = 100
ENVS = sorted({c[2:] for c in CELLS})


def untied(args):
    seed, scale = args
    rng, choose, finish = random.Random(f"ties-{seed}"), a.next_run, a.conclude

    def jitter(t, est):
        return [(g + 1e-7 * rng.random(), sd * (1 + 1e-6 * rng.random())) for g, sd in est] if t["kind"] == "design" else est
    a.next_run = lambda t, est, *rest: choose(t, jitter(t, est), *rest)
    a.conclude = lambda t, est: finish(t, jitter(t, est))
    try:
        return a.play((seed, scale))
    finally:
        a.next_run, a.conclude = choose, finish


def fixed_policy(m, size, worst, sets=2000):
    """Share of random environment sets for which the best single policy is right, and how many different policies are ever the unique best."""
    rng, wins, tops = random.Random("fixed"), Counter(), Counter()
    for _ in range(sets):
        envs = rng.sample(ENVS, size)
        by = [(min if worst else mean)([a.TRUE[(*p, *e)][m] for e in envs]) for p in a.POLICIES]
        good = [i for i, v in enumerate(by) if v >= max(by) - .03]
        wins.update(good)
        tops.update(good if len(good) == 1 else [])
    best, n = wins.most_common(1)[0]
    p = a.POLICIES[best]
    return dict(policy=f"{AXES['institution'][p[0]]}, prior_bad {AXES['prior_bad'][p[1]]}", right=round(n / sets, 3), policies_ever_uniquely_best=len(tops))


def still(m):
    """Share of one-level changes in each setting that move the measure by at most 0.05."""
    out = {}
    for i, k in enumerate(AXES):
        pairs = [(c, (*c[:i], c[i] + 1, *c[i + 1:])) for c in CELLS if c[i] + 1 < len(AXES[k])]
        out[k] = round(mean(abs(a.TRUE[x][m] - a.TRUE[y][m]) <= .05 for x, y in pairs), 2)
    return out


def main():
    scale = json.loads((a.HERE / "results.json").read_text())["scale"]
    with ProcessPoolExecutor(7) as pool:
        rows = [r for rs in pool.map(untied, [(s, scale) for s in range(WORLDS)]) for r in rs]
    d = a.summarize(rows, WORLDS)["design"]
    out = dict(design_with_random_ties=dict(right_by_wave={c: [w["right"] for w in ws] for c, ws in d["waves"].items()}, runs_by_wave={c: [w["runs"] for w in ws] for c, ws in d["waves"].items()},
                                            constant=d["shortcuts_last_wave"]["constant"], rise=d["rise"], sharing=d["sharing"], depth=d["depth"], gates=d["gates"]),
               one_policy_for_everything={f"{KEPT[m]}, {n} environments, {'worst case' if w else 'mean'}": fixed_policy(m, n, w)
                                          for m in range(4) for n, w in ((1, False), (4, False), (4, True), (8, False))},
               share_of_one_level_changes_that_barely_matter={KEPT[m]: still(m) for m in range(4)},
               no_delivery_at_all=round(mean(a.TRUE[c][a.DELIVERY] < .01 for c in CELLS), 3))
    (a.HERE / "posthoc.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out))


if __name__ == "__main__":
    main()
