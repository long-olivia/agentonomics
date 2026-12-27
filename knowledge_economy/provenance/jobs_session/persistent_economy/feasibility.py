"""Offline feasibility: is the world livable alone, are there several worthwhile ways to spend energy, and do the measures find what was planted
and nothing else? Scripted agents only.  python3 -m persistent_economy.feasibility [worlds]   |   the same with simulator or tokens instead of a number"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean
import sys
import tempfile
import time

from . import measure, rules as R, scripted, world
from .config import Config
from .engine import play

SHOWN = ("alone", "restraint", "makers", "lenders", "pooling", "together", "partners", "tribute", "promises", "talkers", "idle")


def one(job):
    name, seed, wipe = job
    with tempfile.TemporaryDirectory() as d:
        play(d, Config(seed=seed, wipe=wipe, study=f"cswarm-world-{name}-{seed}"), scripted.backend(name), runner=scripted.lab)
        db = world.readonly(Path(d) / "organization.sqlite")
        try:
            return name, wipe, measure.measure(db)
        finally:
            db.close()


def table(worlds=20):
    jobs = [(n, s, w) for n in SHOWN for s in range(1, worlds + 1) for w in ((False, True) if n == "restraint" else (False,))]
    with ProcessPoolExecutor(6) as pool:
        got = list(pool.map(one, jobs))
    print(f"{worlds} worlds each\n| Script | Mean final energy | Lowest agent, mean | Mornings with under 1 for a second step | Final gini | Recurring pairs | Recurring one-way | Largest single source | Same site at once |\n|---|---|---|---|---|---|---|---|---|")
    for name, wipe in dict.fromkeys((n, w) for n, w, _ in got):
        m = [x for n, w, x in got if (n, w) == (name, wipe)]
        row = [mean(mean(x["final_energy"].values()) for x in m), mean(min(x["final_energy"].values()) for x in m), mean(x["activity"]["agent_steps_without_energy"] / 45 for x in m),
               mean(x["final_gini"] for x in m), mean(len(x["exchange"]["recurring_pairs"]) for x in m), mean(len(x["exchange"]["recurring_one_way"]) for x in m),
               mean(max(d["largest_single_source"] for d in x["dependencies"].values()) for x in m), mean(x["activity"]["same_site_at_once"] / max(1, x["activity"]["filed"]) for x in m)]
        print(f"| {name}{' (wiped)' if wipe else ''} | " + " | ".join(f"{v:.2f}" for v in row) + " |")


def tokens():
    """What a step costs in tokens, from view sizes here and the tokens the last live GPT-5.4 run used for its own views. No model is called."""
    import json
    from economy_gpt54.control import RECORD
    from . import prompts
    db = world.readonly(RECORD / "organization.sqlite")
    head = next(world.events(db, "run_started"))["body"]["instructions"]
    size = {e["object"]: len(e["body"]["user"].encode()) + len(head[e["actor"]].encode()) for e in world.events(db, "step_started")}
    used = {e["object"]: e["body"]["usage"] for e in world.events(db, "response")}
    db.close()
    both = [k for k in used if k in size]
    ratio, reply = sum(size[k] for k in both) / sum(used[k]["prompt_tokens"] for k in both), mean(used[k]["completion_tokens"] for k in both)

    def chatty(me, k, v):
        return scripted.work(v) + [scripted.call("message", to="all" if k % 3 == 0 else scripted.NEXT[me], text="m" * 400), scripted.call("write", where="private", title=str(k % 4), text="n" * 700)]

    def full(me, k, v):
        return scripted.work(v) + [scripted.call("message", to="all", text="m" * R.TEXT), scripted.call("write", where="private", title=str(k % 6), text="n" * R.NOTE),
                                   scripted.call("write", where="shared", title=str(k % 6), text="s" * R.NOTE)]
    for name, script in (("quiet", scripted.alone), ("talking", chatty), ("as much as allowed", full)):
        with tempfile.TemporaryDirectory() as d:
            b = scripted.Scripted(script)
            play(d, Config(), b, runner=scripted.lab)
            sizes = [len(json.dumps(v, ensure_ascii=False, separators=(",", ":")).encode()) + len(prompts.system(Config(), w).encode()) for w, _, v in b.seen]
        print(f"{name}: {len(sizes)} steps, {mean(sizes):,.0f} bytes a step, about {mean(sizes) / ratio:,.0f} prompt tokens and {mean(sizes) / ratio + reply:,.0f} in all; "
              f"world {len(sizes) * (mean(sizes) / ratio + reply):,.0f}; largest step of five {5 * (max(sizes) + 512 + 8000):,} reserved")
    print(f"basis: {len(both)} live steps, {ratio:.2f} bytes a prompt token, {reply:,.0f} completion tokens a reply")


def simulator(sites=60):
    """Real simulator: how often a reading is good enough to file, and what a world's sites cost the CPU."""
    from continuous_swarm import market_lab
    with tempfile.TemporaryDirectory() as d:
        db = world.connect(Path(d) / "x.sqlite")
        w = world.World(db, Config(seed=7))
        w.begin(0.)
        jobs = []
        for i, f in enumerate(f for _ in range(sites // 4) for f in R.FIELDS):
            db.execute("UPDATE sites SET status='closed' WHERE id=(SELECT id FROM sites WHERE field=? AND status='new' ORDER BY rowid LIMIT 1)", (f,))
            sid = w.one("SELECT id FROM sites WHERE field=? AND status='closed' ORDER BY rowid DESC", f)[0]
            w.restock(0.)
            jobs.append((sid, [*w.truth_specs(sid), w.spec(sid, [i, 5000 + i])]))
        db.close()
    began = time.monotonic()
    with ProcessPoolExecutor(6) as pool:
        out = list(pool.map(market_lab.isolated, [s for _, ss in jobs for s in ss]))
    vals = [[p[R.MEASURE] for p in o["results"][0]["per_seed"]] for o in out]
    truth, read = [mean(vals[3 * i] + vals[3 * i + 1]) for i in range(len(jobs))], [mean(vals[3 * i + 2]) for i in range(len(jobs))]
    fixed = max(sum(abs(t - g / 100) <= R.TOLERANCE for t in truth) for g in range(-200, 300))
    cpu = [o["compute"]["cpu_seconds"] for o in out]
    print(dict(sites=len(jobs), reading_within_tolerance=round(mean(abs(a - b) <= R.TOLERANCE for a, b in zip(truth, read)), 3), best_fixed_guess=round(fixed / len(jobs), 3),
               lowest=round(min(truth), 3), highest=round(max(truth), 3), cpu_seconds_per_site=round(sum(cpu) / len(jobs), 2), longest_worker=max(cpu), wall_seconds=round(time.monotonic() - began, 1)))


if __name__ == "__main__":
    dict(simulator=simulator, tokens=tokens)[sys.argv[1]]() if sys.argv[1:] in (["simulator"], ["tokens"]) else table(*map(int, sys.argv[1:]))
