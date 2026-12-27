"""Real simulator results for offline tests: the same random designs under every record system, each with four ordinary seeds and the eight hidden ones that
settle claims. No network.   python3 -m knowledge_economy.pool   (about 15 minutes; continues where it stopped)"""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import random

from continuous_swarm import market_lab
from continuous_swarm.market_lab import canonical
from . import rules as R

PATH, DESIGNS, OWN = Path(__file__).with_name("pool.jsonl"), 160, (11, 12, 13, 14)


def designs(n=DESIGNS):
    r, out = random.Random(2027), []
    while len(out) < n:
        d = {k: r.choice(v) for k, v in R.FREE.items()}
        if d not in out:
            out.append(d)
    return out


def specs(field, design):
    base = dict(designs=[R.setting(field, design)], rounds=R.ROUNDS)
    own = market_lab.validate(dict(base, seeds=list(OWN)))
    return [own, market_lab.replication(own, 0), market_lab.replication(own, 1)]


def measure(job):
    field, d = job
    rows = [[[p[m] for m in R.MEASURES] for p in market_lab.isolated(s)["results"][0]["per_seed"]] for s in specs(field, d)]
    return canonical(dict(field=field, design=d, own=rows[0], hidden=rows[1] + rows[2]))


def load():
    rows = [json.loads(line) for line in PATH.read_text().split("\n")[:-1]] if PATH.exists() else []
    return {(x["field"], canonical(x["design"])): x for x in rows}


def main():
    have = load()
    jobs = [(f, d) for d in designs() for f in R.FIELDS if (f, canonical(d)) not in have]
    with ThreadPoolExecutor(7) as pool, PATH.open("a") as out:
        for i, line in enumerate(pool.map(measure, jobs), 1):
            out.write(line + "\n")
            out.flush()
            if i % 100 == 0:
                print(i, "of", len(jobs), flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
