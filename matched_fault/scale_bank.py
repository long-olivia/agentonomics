"""Builds the ten-agent question set, once, with the five-agent set's own generator, screens and truth seeds. Operator only; agents never see this.

  python3 -B -m matched_fault.scale_bank WORKDIR        about three minutes of simulation, no network
  python3 -B -m matched_fault.scale_bank compare        what the two sets hold constant and what they cannot

Everything that sets how hard a question is stays as in compute_economy/build_bank.py. Counts double with the population: 40 questions, 60 dealt, 20 of
them asked twice, and at most 4 similar answers per measure instead of 2. The candidate designs are drawn with other random labels."""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import random
import sys
from types import SimpleNamespace

from compute_economy import build_bank as five
from compute_economy.rules import RUN, SETUP, WAVES
from continuous_swarm.models import rebound

HERE, AGENTS, CANDIDATES, CHOSEN, TWICE, MOST_NEAR = Path(__file__).resolve().parent, 10, 64, 40, 20, 4
fresh = SimpleNamespace(Random=lambda label: random.Random(f"{label}, ten agents"))


def pairs_differ(cards, by):
    return all(by[x]["market"] != by[y]["market"] for x, y in zip(cards[::2], cards[1::2]))


def deal(questions, accept):
    """As in the five-agent set: every question once in waves 1 and 2, then half of them again in wave 3, to another agent. Two markets in each pair,
    all four markets over an agent's six questions."""
    by, rng = {q["id"]: q for q in questions}, fresh.Random("compute-economy-deal-1")
    for _ in range(200_000):
        first = rng.sample(sorted(by), len(by))
        if not pairs_differ(first, by):
            continue
        for _ in range(3000):
            cards = first + rng.sample(sorted(by), TWICE)
            if not pairs_differ(cards[CHOSEN:], by):
                continue
            deals = {f"A{i + 1}": [cards[2 * (w * AGENTS + i):2 * (w * AGENTS + i) + 2] for w in range(WAVES)] for i in range(AGENTS)}
            if all(len({q for w in ws for q in w}) == 2 * WAVES and len({by[q]["market"] for w in ws for q in w}) == 4 for ws in deals.values()) and accept(deals):
                return deals
    raise SystemExit("no deal meets the conditions")


def build(work):
    work.mkdir(parents=True, exist_ok=True)
    if not (work / "screen.json").exists():
        rebound(five.screen, CANDIDATES=CANDIDATES, random=fresh)(work)
    out = work / "out"
    out.mkdir(exist_ok=True)
    rebound(five.pick, CHOSEN=CHOSEN, MOST_NEAR=MOST_NEAR, random=fresh, deal=deal, HERE=out)(work)
    for name in ("bank", "key"):
        (HERE / f"scale_{name}.json").write_text((out / f"{name}.json").read_text())


def shape(bank):
    """The parts of the incentives and of the overlap that the question set fixes before anyone acts."""
    kind = {q["id"]: q["market"] for q in bank["questions"]}
    asks = {a: [q for w in ws for q in w] for a, ws in bank["deals"].items()}
    n, slots = len(asks), [q for qs in asks.values() for q in qs]
    alone = sum(SETUP * len({kind[q] for q in qs}) + RUN * len(qs) for qs in asks.values())
    shared = SETUP * len(set(kind.values())) + RUN * len(set(slots))
    together = [len(set(asks[a]) & set(asks[b])) for a, b in combinations(asks, 2)]
    same_wave = sum(c > 1 for w in range(WAVES) for c in Counter(q for ws in bank["deals"].values() for q in ws[w]).values())
    demand = Counter(kind[q] for q in slots)
    return dict(agents=n, distinct_questions=len(kind), questions_dealt=len(slots), askers_per_question=round(len(slots) / len(kind), 2),
                share_of_an_agents_questions_someone_else_gets=round(sum(slots.count(q) > 1 for q in slots) / len(slots), 3), questions_shared_within_a_wave=same_wave,
                pairs_of_agents=len(together), pairs_that_share_a_question=sum(t > 0 for t in together), chance_a_given_pair_shares_one=round(sum(t > 0 for t in together) / len(together), 3),
                credits_if_all_work_alone=alone, credits_if_all_is_shared=shared, largest_saving=round(1 - shared / alone, 3), largest_saving_credits_per_agent=round((alone - shared) / n, 1),
                questions_per_market=dict(sorted(demand.items())), agents_without_a_market_if_each_is_set_up_once=max(0, n - len(demand)),
                setup_credits_per_question_served_if_shared=round(SETUP * len(demand) / len(slots), 2), checks=bank["checks"])


def main():
    if sys.argv[1:] == ["compare"]:
        a, b = (shape(json.loads(p.read_text())) for p in (Path(five.HERE) / "bank.json", HERE / "scale_bank.json"))
        return print(json.dumps({k: [a[k], b[k]] for k in a}, indent=1))
    build(Path(sys.argv[1]))


if __name__ == "__main__":
    main()
