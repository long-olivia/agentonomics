"""The simulated grid behind the offline task assessment. Uses the unchanged simulator.   python3 -B -m cumulative_knowledge.grid"""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path

from continuous_swarm.market_lab import METRICS, design, simulate, version

PATH = Path(__file__).with_name("grid.json")
AXES = dict(institution=("C2", "C3", "C4", "C5"), prior_bad=(.5, 1.5, 3.), delivery_cost=(.2, .35, .5, .65, .8), report_error=(0., .1, .25), turnover=(.05, .3),
            replacement_cost=(.1, .4, .8))
FIXED, ROUNDS, RUN_SEED, TRUTH_SEEDS = dict(horizon=3, discount=.9, epsilon=.05), 60, 61000, (62000, 62001)
KEPT = ("organization_profit_per_offer", "buyer_payoff_per_offer", "delivery_per_offer", "welfare_per_offer")
NAMES = {v: k for k, v in METRICS.items()}
CELLS = list(product(*(range(len(v)) for v in AXES.values())))


def job(cell):
    d = design(dict(FIXED, **{k: v[i] for (k, v), i in zip(AXES.items(), cell)}))
    rows = [[simulate(d, s, ROUNDS)[0][NAMES[k]] for k in KEPT] for s in (RUN_SEED, *TRUTH_SEEDS)]
    return [[round(x, 6) for x in rows[0]], [round((a + b) / 2, 6) for a, b in zip(*rows[1:])]]


def main():
    with ProcessPoolExecutor(7) as pool:
        rows = list(pool.map(job, CELLS, chunksize=6))
    PATH.write_text(json.dumps(dict(lab=version(), axes=AXES, fixed=FIXED, rounds=ROUNDS, run_seed=RUN_SEED, truth_seeds=TRUTH_SEEDS, measures=KEPT, rows=rows)) + "\n")
    print(len(rows), "cells")


if __name__ == "__main__":
    main()
