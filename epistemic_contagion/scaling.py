"""Token and compute estimates by population size, anchored to measured mock context sizes."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
import tempfile
import time

from research_swarm.live import MAX_DAILY
from . import agents, engine, log
from .config import following

SIZES = (5, 10, 25, 50, 100)
BYTES_PER_TOKEN = 4
# Completion tokens per call, reasoning included: low, central and the configured cap.
# Low and central are the planning values in communication_calibration/PROTOCOL.md section 7.
COMPLETION = dict(low=120, central=325)


def usable(cap, reserved, other=0, counted=2):
    """Tokens one study can actually spend in a UTC day before admission stops.

    ``counted`` is how often each settled token enters the total: 2 under the current rule once the provider's
    usage report catches up with the local ledger, 1 if every token is counted once. ``other`` is usage by
    everything else, in tokens as counted. The last call still needs room for the open reservations.
    """
    return max(0, int((cap - other - reserved) / counted))


# (label, cap, times each token is counted). The last two need a new policy: see ACCOUNTING_POLICY.md.
CAPS = (("1M cap, current rule", 1_000_000, 2), ("7M MAX_DAILY, current rule", MAX_DAILY, 2),
        ("8M (80% of 10M), counted once", 8_000_000, 1), ("8M, current rule", 8_000_000, 2))


def daily(m, cfg, turns):
    """What fits in one UTC day under each cap, at central and worst-case (ceiling, 3 bytes per token) use."""
    reserved = (m["prompt_bytes_p95"] + 512 + cfg.output_tokens) * min(cfg.concurrency, cfg.agents)
    central = m["prompt_bytes_mean"] / BYTES_PER_TOKEN + COMPLETION["central"]
    worst = m["prompt_bytes_mean"] / 3 + cfg.output_tokens
    out = {}
    for label, cap, counted in CAPS:
        room = usable(cap, reserved, counted=counted)
        out[label] = dict(usable_tokens=room, turns_per_agent=int(room / central / cfg.agents),
                          turns_per_agent_worst=int(room / worst / cfg.agents),
                          days_for_planned_turns=round(cfg.agents * turns * central / room, 2))
    return out


def measure(cfg):
    """Run the mock policy once and read context sizes and event volume from its log."""
    with tempfile.TemporaryDirectory() as d:
        started = time.monotonic()
        engine.Engine(d, cfg, agents.MockBackend(cfg)).run()
        wall = time.monotonic() - started
        db = log.readonly(Path(d) / "events.sqlite")
        try:
            contexts = [e["body"] for e in log.events(db, "context")]
            system = len(next(log.events(db, "run_started"))["body"]["instructions"].encode())
            sizes = sorted(system + len(c["user"].encode()) for c in contexts)
            deliveries = sum(len(e["body"]["recipients"]) for e in log.events(db, "delivered"))
            count = lambda k: db.execute("SELECT count(*) FROM events WHERE kind=?", (k,)).fetchone()[0]
            return dict(
                agents=cfg.agents, calls=len(sizes), prompt_bytes_mean=sum(sizes) / len(sizes),
                prompt_bytes_p95=sizes[int(.95 * (len(sizes) - 1))], prompt_bytes_max=sizes[-1],
                messages=count("message_authored"), deliveries=deliveries, events=db.execute("SELECT count(*) FROM events").fetchone()[0],
                unread_left_final=sum(r[0] for r in db.execute("SELECT count(*) FROM mail WHERE seen=0")),
                experiments=db.execute("SELECT count(*) FROM jobs").fetchone()[0],
                log_bytes=(Path(d) / "events.sqlite").stat().st_size, mock_wall_seconds=round(wall, 2))
        finally:
            db.close()


def project(m, cfg, turns, call_seconds):
    prompt = m["prompt_bytes_mean"] / BYTES_PER_TOKEN
    levels = dict(COMPLETION, ceiling=cfg.output_tokens)
    calls = cfg.agents * turns
    per_call = {k: prompt + v for k, v in levels.items()}
    central = calls * per_call["central"]
    reservation = m["prompt_bytes_p95"] + 512 + cfg.output_tokens
    return dict(agents=cfg.agents, turns_per_agent=turns, calls=calls,
                tokens={k: round(calls * v) for k, v in per_call.items()},
                tokens_per_agent=round(turns * per_call["central"]),
                peak_reserved_tokens=reservation * min(cfg.concurrency, cfg.agents),
                days_at_max_daily_cap=round(central / MAX_DAILY, 2),
                wall_hours_if_call_seconds=round(calls * call_seconds / min(cfg.concurrency, cfg.agents) / 3600, 2),
                followed_edges=sum(map(len, following(cfg).values())))


def report(base, total_tokens=2_000_000, turns=20, call_seconds=8., sizes=SIZES):
    rows, configs = [], [replace(base, agents=n) for n in sizes]
    with ProcessPoolExecutor(max_workers=3) as pool:
        measured = list(pool.map(measure, configs))
    for n, cfg, m in zip(sizes, configs, measured):
        per_call = m["prompt_bytes_mean"] / BYTES_PER_TOKEN + COMPLETION["central"]
        rows.append(dict(measured=m, fixed_per_agent=project(m, cfg, turns, call_seconds),
                         daily_caps=daily(m, cfg, turns),
                         fixed_total=project(m, cfg, int(total_tokens / per_call / n), call_seconds)))
    return dict(assumptions=dict(
        bytes_per_token=BYTES_PER_TOKEN, completion_tokens=dict(COMPLETION, ceiling=base.output_tokens),
        assumed_call_seconds=call_seconds, fixed_per_agent_turns=turns, fixed_total_tokens=total_tokens,
        measured_turns=base.turns, claims=base.claims, allocation=base.allocation, topology=base.topology, degree=base.degree,
        note="Prompt sizes are measured with the mock policy. A live model may write more or less."), rows=rows)
