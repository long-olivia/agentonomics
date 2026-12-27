"""Independent checks of the frozen knowledge economy, on seeds its author did not use. Reads that package; changes nothing. No network; about a minute.
Run from the repository root:  python3 reviews/final_check.py [WORLDS, default 10]"""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from statistics import mean, stdev
import sys
import tempfile

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from knowledge_economy import config, engine, measure, rules as R, scripted as s, world as W  # noqa: E402
from continuous_swarm.market_lab import canonical  # noqa: E402

RELATED = (("firm", "mixed"), ("mixed", "firm"))


def probe(m, f):
    """Claim the public forecast itself. It cannot win or lose, the stake comes back, and hidden runs publish the true values."""
    k = m.fresh(f)
    return [s.say(f, k, m.public[f].predict(json.loads(k)))] if k and m.money >= R.CAP else []


def prober(m):
    """No runs at all: gets results published for nothing, then carries them over to the related system."""
    best = (3, None)
    for f, g in RELATED:
        for d, u in m.public[g].known:
            if m.public[f].true(d) is None and (f, canonical(d)) not in m.said:
                best = max(best, (m.worth(f, canonical(d), u), (f, canonical(d), u)), key=lambda x: x[0])
    if best[1] and m.money >= R.CAP:
        m.said.add(best[1][:2])
        return [s.say(*best[1])]
    return probe(m, "firm")


def spoiler(m):
    """Publishes results for nothing, in the system most others work in, and never tries to earn."""
    return probe(m, "worker")


s.ALL.update(prober=prober, spoiler=spoiler)                         # in this process only


def one(job):
    name, seed, others = job
    with tempfile.TemporaryDirectory() as d:
        engine.play(d, config.Config(seed=seed, days=12, study="cswarm-knowledge-review"), s.backend(name, seed, **dict(others)), runner=s.lab)
        db = W.readonly(Path(d) / "organization.sqlite")
        try:
            rec = measure.Record(db)
            pay = [e["body"]["pay"] for e in rec.by["claim_settled"] if e["actor"] == "Wren"]
            return name, others, seed, measure.final(rec), len(rec.by["run_started_by"]), pay
        finally:
            db.close()


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    seeds = range(1001, 1001 + n)
    print("version", config.version()[:12], "| seeds", seeds.start, "to", seeds.stop - 1)
    same = [(x, seed, ()) for x in ("idle", "narrow", "pair", "broad", "suppliers", "prober") for seed in seeds]
    lone = [(x, seed, (("Wren", y),)) for x in ("narrow", "suppliers") for y in ("mirror", "nearest", "prober", "spoiler") for seed in seeds]
    got = defaultdict(list)
    with ProcessPoolExecutor(4) as pool:
        for name, others, seed, end, runs, pay in pool.map(one, same + lone, chunksize=4):
            got[name, others].append((end, runs, pay))
    print("everyone alike: mean credits, spread between worlds, runs")
    avg = {}
    for (name, others), v in got.items():
        if not others:
            avg[name] = [mean(e.values()) for e, _, _ in v]
            print(f"  {name:10} {mean(avg[name]):5.0f}  sd {stdev(avg[name]):4.0f}  runs {mean(r for _, r, _ in v):4.0f}")
    gap = [a - b for a, b in zip(avg["suppliers"], avg["narrow"])]
    print(f"  suppliers less narrow: {mean(gap):.0f}, sd {stdev(gap):.0f}, positive in {sum(g > 0 for g in gap)} of {n} worlds")
    print("Wren alone does something else: Wren, the other four, Wren's pay per claim")
    for (name, others), v in got.items():
        if others:
            print(f"  others {name:10} Wren {others[0][1]:8} {mean(e['Wren'] for e, _, _ in v):5.0f}   {mean(mean(c for a, c in e.items() if a != 'Wren') for e, _, _ in v):5.0f}   {mean(p for _, _, x in v for p in x):5.1f}")
