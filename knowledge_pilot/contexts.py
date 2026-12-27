"""The ten contexts of the smoke test: exact prompts from the failed pilot, and the world each one was asked in. No network.

  python3 -m knowledge_pilot.contexts        writes contexts.json from the failed run (done once, before any smoke call)

The choice is by rule, not by reading: the first seeded draw of ten in which each agent appears twice, seven had been cut off and three had not (the run
had 39 and 21), every day appears at least twice, the largest prompt is included, and at most one is an agent's nearly empty first step. The first wave holds one cut-off context for each agent."""
from collections import Counter
import json
from pathlib import Path
import random
import sqlite3
import tempfile

from continuous_swarm import market_lab
from knowledge_economy import prompts, world
from knowledge_economy.engine import play
from .paid import CFG as FAILED, RUNS

FILE = Path(__file__).with_name("contexts.json")
CUT, CALLS = 7, 10


def build(source=RUNS / FAILED.study):
    db = world.readonly(Path(source) / "organization.sqlite")
    try:
        started = {e["object"]: dict(agent=e["actor"], day=e["body"]["day"], step=e["body"]["step"] + 1, user=e["body"]["user"]) for e in world.events(db, "step_started")}
        replies = {e["object"]: e["body"] for e in world.events(db, "response")}
    finally:
        db.close()
    ids, cut = sorted(started), {k for k, r in replies.items() if r["raw"] is None}
    largest = max(ids, key=lambda k: (len(started[k]["user"].encode()), k))
    for seed in range(10 ** 6):
        pick = random.Random(seed).sample(ids, CALLS)
        agents, days = Counter(started[k]["agent"] for k in pick), Counter(started[k]["day"] for k in pick)
        if largest in pick and set(agents.values()) == {2} and len(agents) == 5 and len(cut & set(pick)) == CUT and len(days) == 4 and min(days.values()) >= 2 \
                and sum(k.endswith(".1") for k in pick) <= 1 and {started[k]["agent"] for k in cut & set(pick)} == set(agents):
            break
    waves = [{}, {}]
    for k in sorted(pick, key=lambda k: (k not in cut, k)):
        waves[started[k]["agent"] in waves[0]][started[k]["agent"]] = k
    return dict(source=FAILED.study, seed=seed, waves=waves, contexts={k: dict(started[k], was_cut_off=k in cut) for k in sorted(pick)},
                replies={k: dict(raw=r["raw"], finish=r["finish"], usage=r["usage"]) for k, r in sorted(replies.items())})


def load():
    return json.loads(FILE.read_text())


class Recorded:
    """Gives back what the failed run received, and keeps a copy of the world as each chosen context saw it."""
    offline, name = True, "recorded"

    def __init__(self, data, world_file, out):
        self.data, self.file, self.out, self.same = data, world_file, out, 0

    def reply(self, index, step, request):
        me = json.loads(request["user"])["you"]
        k = f"{me}.{step}"
        if k in self.data["contexts"]:
            if request["user"] != self.data["contexts"][k]["user"] or request["system"] != prompts.system(FAILED, me):
                raise RuntimeError(f"the replay does not reproduce the prompt of {k}")
            self.same += 1
            old, new = sqlite3.connect(self.file), sqlite3.connect(self.out / f"{k}.sqlite")
            old.backup(new)
            old.close()
            new.close()
        return self.data["replies"][k]


def worlds(out, data=None, runner=market_lab.isolated):
    """Replays the failed run with the real simulator (about half a minute) and leaves one world file for each context in ``out``."""
    data, out = data or load(), Path(out)
    with tempfile.TemporaryDirectory() as d:
        b = Recorded(data, Path(d) / "organization.sqlite", out)
        play(d, FAILED, b, runner=runner)
    if b.same != CALLS:
        raise RuntimeError("the replay did not reach every context")
    return {k: out / f"{k}.sqlite" for k in data["contexts"]}


if __name__ == "__main__":
    if FILE.exists():
        raise SystemExit("contexts.json exists; it is fixed before the first smoke call")
    FILE.write_text(json.dumps(build(), indent=1, sort_keys=True))
