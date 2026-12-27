"""Offline check: is the simulator's design space wide enough for open-ended work? Samples random designs, then asks how well public results on n
designs predict a new one. Work is left while a simple forecast still misses. No network, no agents.

  python3 -m persistent_economy.richness
"""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import random
import statistics as st

from compute_economy.rules import MARKETS
from continuous_swarm import market_lab

PER_MARKET, SIZES, NEAR, MISS = 160, (10, 20, 40, 80, 140), 3, .05
MEASURES = ("evasion_per_offer", "buyer_payoff_per_offer", "organization_profit_per_offer", "participation", "welfare_per_offer")


def draw(r):
    u = lambda a, b: round(r.uniform(a, b), 3)
    return dict(institution=r.choice(["C2", "C3", "C4", "C5"]), horizon=r.randint(1, 4), delivery_cost=u(0, 1), prior_bad=u(.5, 5), prior_good=u(.5, 5), discount=u(0, .99))


def far(a, b):
    return (3 * (a["institution"] != b["institution"]) + abs(a["horizon"] - b["horizon"]) / 3 + abs(a["delivery_cost"] - b["delivery_cost"])
            + abs(a["prior_bad"] - b["prior_bad"]) / 4.5 + abs(a["prior_good"] - b["prior_good"]) / 4.5 + abs(a["discount"] - b["discount"]))


def main():
    r, jobs = random.Random(7), []
    for m in MARKETS:
        for _ in range(PER_MARKET):
            jobs.append((m, [draw(r) for _ in range(1)]))
    run = lambda j: market_lab.isolated(market_lab.validate(dict(designs=[dict(d, **MARKETS[j[0]]) for d in j[1]], seeds=[11, 12, 13, 14], rounds=60)))
    with ThreadPoolExecutor(6) as pool:
        done = list(pool.map(run, jobs))
    data = {m: [] for m in MARKETS}
    for (m, ds), out in zip(jobs, done):
        data[m] += [(d, x["mean"]) for d, x in zip(ds, out["results"])]
    table = {}
    for k in MEASURES:
        values = [v[k] for m in data for _, v in data[m]]
        row = dict(distinct=len({round(v, 2) for v in values}), sd=round(st.pstdev(values), 3), exactly_0_or_1=round(sum(abs(v) in (0, 1) for v in values) / len(values), 2))
        for n in SIZES:
            miss = []
            for m, rows in data.items():
                known, new = rows[:n], rows[SIZES[-1]:]
                for d, v in new:
                    near = sorted(known, key=lambda x: far(d, x[0]))[:NEAR]
                    miss.append(abs(v[k] - st.mean(x[1][k] for x in near)))
            row[f"missed_with_{n}"] = round(sum(e > MISS for e in miss) / len(miss), 2)
            row[f"error_with_{n}"] = round(st.mean(miss), 3)
        table[k] = row
    Path(__file__).with_name("richness.json").write_text(json.dumps(dict(per_market=PER_MARKET, neighbours=NEAR, tolerance=MISS, measures=table), indent=1) + "\n")
    return table


if __name__ == "__main__":
    for k, v in main().items():
        print(k, v)
