"""Analyst's follow-up on questions arms A, B and C left open. Chosen after reading the arms, so exploratory. Twelve fresh seeds per cell,
the same simulator, no model calls. Never shown to agents.

  python3 -m continuous_swarm_v2.arms.followup OUT.json"""
import json
from pathlib import Path
import sys

from continuous_swarm.market_lab import METRICS, canonical, design
from continuous_swarm_v2 import interim

RESET = dict(epsilon=.02, migration=.5, turnover=.3)
COSTS = (.05, .4, .5, .6, .7, .8, 1.)
CELLS = dict(
    # A's F3 says error collapses organization records; B's F3 calls them "much more robust". They differed in epsilon, turnover and rounds.
    error_dispute=[(dict(institution="C4", report_error=.2, epsilon=e, turnover=t), n) for e in (0., .05) for t in (.1, .25) for n in (50, 100, 200)],
    error_tolerance=[(dict(institution="C4", report_error=r), 100) for r in (0., .02, .05, .1, .2)] +
                    [(dict(institution="C3", replacement_cost=1., report_error=r), 100) for r in (0., .02, .05, .1, .2)],
    # C ran cost grids for each system, never published them and never compared them.
    cost_threshold=[(dict(RESET, institution=i, replacement_cost=c, **w), 50) for i, w in (("C3", {}), ("C5", dict(organization_weight=.8)), ("C4", {})) for c in COSTS])


def main(out):
    keys = {(name, i): (canonical(design(d)), n) for name, cells in CELLS.items() for i, (d, n) in enumerate(cells)}
    fresh = interim.simulate(list(dict.fromkeys(keys.values())), 6)
    result = {}
    for (name, i), k in keys.items():
        seeds, row = fresh[k], {}
        for m in METRICS.values():
            v = [s[m] for s in seeds]
            row[m] = None if None in v else dict(mean=round(sum(v) / 12, 4), low=min(v), high=max(v), per_seed=v)
        result.setdefault(name, []).append(dict(settings=CELLS[name][i][0], rounds=k[1], measures=row))
    Path(out).write_text(json.dumps(dict(seeds=interim.FRESH, cells=result), indent=1) + "\n")
    show = ("participation", "delivery_per_offer", "delivery_given_trade", "evasion_per_offer", "buyer_payoff_per_offer", "organization_profit_per_offer", "welfare_per_offer")
    for name, rows in result.items():
        print(name, show)
        for r in rows:
            print("  ", r["settings"], r["rounds"], [r["measures"][m] and (r["measures"][m]["mean"], r["measures"][m]["low"], r["measures"][m]["high"]) for m in show])


if __name__ == "__main__":
    main(sys.argv[1])
