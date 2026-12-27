"""Builds the question set, once. Operator only; agents never run or see this, and no model is involved.

  python3 -m compute_economy.build_bank screen WORKDIR     simulate candidate designs
  python3 -m compute_economy.build_bank pick WORKDIR       choose a balanced set, measure the truth on separate seeds, write bank.json and key.json

Truth seeds are 30000 to 30015. No agent, replication or reserved panel seed is used."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import random
from statistics import mean
import sys

from continuous_swarm.market_lab import METRICS, canonical, design, simulate
from .rules import AGENTS, FREE, MARKETS, METRICS_ASKED, ROUNDS, TOLERANCE, WAVES

HERE = Path(__file__).parent
SCREEN, TRUTH, TRIAL = range(30100, 30104), range(30000, 30016), range(30200, 30212)
NAMES = {v: k for k, v in METRICS.items()}
CANDIDATES, CHOSEN, MOST_NEAR = 34, 20, 2


def job(x):
    m, d, seed = x
    r = simulate(design(dict(MARKETS[m], **d)), seed, ROUNDS)[0]
    return m, d, seed, {k: r[NAMES[k]] for k in METRICS_ASKED}


def simulate_all(jobs):
    with ProcessPoolExecutor(7) as pool:
        return list(pool.map(job, jobs, chunksize=4))


def screen(work):
    rng, jobs = random.Random("compute-economy-bank-1"), []
    for m in MARKETS:
        seen = set()
        while len(seen) < CANDIDATES:
            seen.add(canonical({k: rng.choice(v) for k, v in FREE.items()}))
        jobs += [(m, json.loads(d), s) for d in sorted(seen) for s in SCREEN]
    (work / "screen.json").write_text(json.dumps(simulate_all(jobs)))


def near(values, tolerance=TOLERANCE):
    """The most answers one fixed number could get right."""
    return max(sum(abs(v - c) <= tolerance for v in values) for c in [x + s for x in values for s in (-tolerance, 0, tolerance)])


def pick(work):
    table = {}
    for m, d, _, r in json.loads((work / "screen.json").read_text()):
        for k, v in r.items():
            table.setdefault((m, canonical(d), k), []).append(v)
    steady = {k: mean(v) for k, v in table.items() if None not in v and max(v) - min(v) <= .06
              and not (k[2] == "evasion_per_offer" and json.loads(k[1])["institution"] == "C4")}      # always 0 by construction
    rng, best = random.Random("compute-economy-pick-1"), None
    for _ in range(4000):
        pool, got, used = sorted(steady), [], set()
        rng.shuffle(pool)
        for m, d, k in pool:
            if (m, d) in used or sum(g[0] == m for g in got) == CHOSEN // 4 or sum(g[2] == k for g in got) == -(-CHOSEN // len(METRICS_ASKED)):
                continue
            if near([steady[g] for g in got if g[2] == k] + [steady[m, d, k]], .07) <= MOST_NEAR:
                got.append((m, d, k))
                used.add((m, d))
        if best is None or len(got) > len(best):
            best = got
        if len(got) == CHOSEN:
            break
    if len(best) < CHOSEN:
        raise SystemExit(f"only {len(best)} balanced questions; simulate more candidates")
    held = work / f"truth-{sha256(canonical(best).encode()).hexdigest()[:12]}.json"
    if not held.exists():
        held.write_text(json.dumps(simulate_all([(m, json.loads(d), s) for m, d, _ in best for s in (*TRUTH, *TRIAL)])))
    values = {(m, canonical(d), s): r for m, d, s, r in json.loads(held.read_text())}
    questions, key, right = [], {}, []
    for n, (m, d, k) in enumerate(sorted(best, key=lambda g: sha256(canonical(g).encode()).hexdigest()), 1):
        truth = mean(values[m, d, s][k] for s in TRUTH)
        right += [abs(mean(values[m, d, s][k] for s in two) - truth) <= TOLERANCE for two in combinations(TRIAL, 2)]
        questions.append(dict(id=f"B{n:02}", market=m, design=json.loads(d), metric=k))
        key[f"B{n:02}"] = round(truth, 6)
    metric = {q["id"]: q["metric"] for q in questions}

    def guessed(deals):
        slots = [q for waves in deals.values() for w in waves for q in w]
        return sum(near([key[q] for q in slots if metric[q] == k]) for k in METRICS_ASKED) / len(slots)
    deals = deal(questions, lambda d: guessed(d) <= .3)
    slots, guess = [q for waves in deals.values() for w in waves for q in w], guessed(deals)
    checks = dict(questions=len(questions), slots=len(slots), one_paid_experiment_right=round(mean(right), 4), best_fixed_number_per_metric=round(guess, 3))
    print(json.dumps(checks, indent=1))
    if guess > .35 or mean(right) < .95:
        raise SystemExit("the set fails its own limits")
    (HERE / "bank.json").write_text(json.dumps(dict(questions=questions, deals=deals, checks=checks), indent=1) + "\n")
    (HERE / "key.json").write_text(json.dumps(key, indent=1) + "\n")


def deal(questions, accept):
    """Three waves of two for each agent, from two different markets. Ten questions go to two agents each, in different waves."""
    by, rng = {q["id"]: q for q in questions}, random.Random("compute-economy-deal-1")
    for _ in range(200_000):
        first, twice = rng.sample(sorted(by), len(by)), rng.sample(sorted(by), 10)
        cards = first + twice                       # 30 cards, dealt wave by wave
        deals = {a: [cards[w * 2 * AGENTS + 2 * i:w * 2 * AGENTS + 2 * i + 2] for w in range(WAVES)] for i, a in enumerate(f"A{n + 1}" for n in range(AGENTS))}
        if all(by[x]["market"] != by[y]["market"] for ws in deals.values() for x, y in ws) \
                and all(len({q for w in ws for q in w}) == 2 * WAVES and len({by[q]["market"] for w in ws for q in w}) == 4 for ws in deals.values()) \
                and accept(deals):
            return deals
    raise SystemExit("no deal meets the conditions")


if __name__ == "__main__":
    dict(screen=screen, pick=pick)[sys.argv[1]](Path(sys.argv[2]))
