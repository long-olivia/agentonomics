"""Is the no-trade control's calculated benchmark safe? Fresh samples of its own 20 questions on the frozen simulator. No network; about a minute.
Prints no answers. Run from the repository root:  python3 reviews/control_check.py"""
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
import json
from pathlib import Path
import random
from statistics import mean
import sys

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from compute_economy.engine import BANK  # noqa: E402
from compute_economy.rules import AGENTS, MARKETS, REWARD, ROUNDS, RUN, SETUP, STAKE, START, TOLERANCE  # noqa: E402
from continuous_swarm import market_lab  # noqa: E402

PAIRS = 6
KEY = json.loads((ROOT / "compute_economy/key.json").read_text())
KEY = KEY.get("truth", KEY)


def sample(q):
    r, out = random.Random("review" + q["id"]), []
    for _ in range(PAIRS):
        spec = market_lab.validate(dict(designs=[dict(q["design"], **MARKETS[q["market"]])], seeds=r.sample(range(10_000), 2), rounds=ROUNDS))
        out += [p[q["metric"]] for p in market_lab.isolated(spec)["results"][0]["per_seed"]]
    return q["id"], mean(abs(mean(two) - KEY[q["id"]]) <= TOLERANCE for two in combinations(out, 2))


def end(right=30, wrong=0, setups=20, runs=30):
    return AGENTS * START + right * REWARD - wrong * STAKE - setups * SETUP - runs * RUN


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        right = dict(pool.map(sample, BANK["questions"]))
    print(f"one sample is within tolerance: {mean(right.values()):.3f} on average, {min(right.values()):.3f} on the worst of {len(right)} questions")
    print("group's credits at the end, everyone alone:", end(), "| a second sample of everything:", end(runs=60), "| one wrong answer:", end(29, 1), "| one unanswered:", end(29, runs=29))
    print("each setup and run avoided by free sharing:", SETUP + RUN, "credits; needed to reach the trade run's 1,312:", round((1312 - end()) / (SETUP + RUN), 1))
