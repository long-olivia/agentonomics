"""Tokens, pauses and time for the pilot's own four days, from scripted views and the last live GPT-5.4 run. No network.
  python3 -m knowledge_pilot.estimate"""
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, quantiles
import tempfile

from continuous_swarm.fixture import Scripted, call
from economy_gpt54.control import RECORD
from knowledge_economy import rules as R, scripted as S, world
from knowledge_economy.__main__ import STUDIES
from knowledge_economy.engine import play
from knowledge_economy.live import DAY

CFG = STUDIES["pilot"]


def past():
    db = world.readonly(RECORD / "organization.sqlite")
    head = next(world.events(db, "run_started"))["body"]["instructions"]
    start = {e["object"]: e for e in world.events(db, "step_started")}
    got = {e["object"]: e for e in world.events(db, "response")}
    lost = [e["body"] for e in world.events(db, "response_unavailable")]
    db.close()
    size = lambda k: len(start[k]["body"]["user"].encode()) + len(head[start[k]["actor"]].encode())
    use = lambda k: got[k]["body"]["usage"]
    both = [k for k in got if k in start]
    return dict(ratio=sum(map(size, both)) / sum(use(k)["prompt_tokens"] for k in both), out=[use(k)["completion_tokens"] for k in both],
                seconds=[got[k]["t"] - start[k]["t"] for k in both], calls=len(start), lost=lost)


if __name__ == "__main__":
    p = past()
    high = quantiles(p["out"], n=10)[-1]
    print(f"last run: {p['calls']} calls, lost {len(p['lost'])}; reply tokens mean {mean(p['out']):.0f}, 90th percentile {high:.0f}, most {max(p['out'])}; seconds median {median(p['seconds']):.0f}, 90th percentile {quantiles(p['seconds'], n=10)[-1]:.0f}, most {max(p['seconds']):.0f}")
    work = S.backend("suppliers", CFG.seed).script
    full = lambda me, k, v: work(me, k, v)[:5] + [call("message", to="all", text="m" * R.TEXT), call("write", where="private", title=str(k % 6), text="n" * R.NOTE), call("write", where="shared", title=str(k % 6), text="s" * R.NOTE)]
    for name, script, out in (("quiet", work, mean(p["out"])), ("talkative", full, mean(p["out"])), ("talkative, long replies", full, high)):
        with tempfile.TemporaryDirectory() as d:
            play(d, CFG, Scripted(script), runner=S.lab)
            db = world.readonly(Path(d) / "organization.sqlite")
            head = next(world.events(db, "run_started"))["body"]["instructions"]
            steps = defaultdict(list)
            for e in world.events(db, "step_started"):
                steps[e["body"]["day"], e["body"]["step"]].append((len(e["body"]["user"].encode()) + len(head[e["actor"]].encode()), e["body"]["reserved"]))
            db.close()
        total = today = 0
        utc = 1
        for _, calls in sorted(steps.items()):
            if today + sum(r for _, r in calls) > DAY:
                utc, today = utc + 1, 0
            used = sum(s / p["ratio"] + out for s, _ in calls)
            total, today = total + used, today + used
        print(f"{name}: {sum(map(len, steps.values()))} calls, about {total:,.0f} tokens, {utc} UTC day(s); largest step holds {max(sum(r for _, r in c) for c in steps.values()):,}")
