"""The completed hidden-profile task again, at high reasoning effort: new exploratory runs, not part of the frozen study.

The task, evidence shares, prompts, actions, random schedule and failure rules are the frozen study's own code, loaded and never edited.
Three things differ, none of them visible to agents: the model or its effort, a longer reply limit (8,000 tokens, 300 seconds) so high
effort is not cut off, and for GPT-5.4 a smaller token budget, so that a whole run fits its smaller complimentary allowance.

From the repository root (STAGE: mini-1, gpt54-1, mini-2, gpt54-2; the number is the original evidence allocation):
  python3 -m hidden_profile_effort.hpx check                      digest, match with the frozen study, today's room; no network
  python3 -m hidden_profile_effort.hpx preflight STAGE            read-only billing requests; needs the owner's authorization
  python3 -m hidden_profile_effort.hpx run STAGE --live           operator only, after approval and the grant; never resumed
"""
import argparse
from dataclasses import replace
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "contagion_interdependence"))
from continuous_swarm import live as shared, models  # noqa: E402
from epistemic_contagion import config, log  # noqa: E402
from research_swarm import live, store  # noqa: E402
from research_swarm.investigator.trace import SECRETS, TracedGate  # noqa: E402
import hp_pilot as hp  # noqa: E402  (frozen)
import hp_runtime  # noqa: E402  (frozen)

HERE = Path(__file__).resolve().parent
HOME, RUNS = ROOT / "research_swarm" / "state", HERE / "runs"
EFFORT, OUTPUT, TIMEOUT, DAILY_CAP = "high", 8_000, 300, 5_000_000
STAGES = {"mini-1": (live.MODEL, 1, 900_000), "gpt54-1": (models.LARGE, 1, 375_000),      # model, original allocation, lifetime tokens
          "mini-2": (live.MODEL, 2, 900_000), "gpt54-2": (models.LARGE, 2, 375_000)}
START_MARGIN = 2 * 3600
CODE = ("hidden_profile_effort/hpx.py", "hidden_profile_effort/install_grant.py", "continuous_swarm/models.py", "continuous_swarm/live.py")


def study(stage):
    return f"hidden-profile-effort-{stage}"


def key(stage):
    """The prefix puts GPT-5.4 runs under the shared count for the smaller allowance."""
    return f"continuous{'-large' if models.large(STAGES[stage][0]) else ''}/{study(stage)}/swarm"


def run_config(stage):
    _, number, budget = STAGES[stage]
    return replace(hp.run_config(number), study=study(stage), budget=budget, daily_cap=DAILY_CAP, output_tokens=OUTPUT)


def match():
    """What the frozen study fixed, rebuilt here and compared. Raises on any difference."""
    frozen = json.loads((ROOT / "contagion_interdependence/frozen.json").read_text())
    for stage, (_, number, _) in STAGES.items():
        old, cfg, world = frozen["runs"][str(number)], run_config(stage), hp_runtime.load(number).world
        same = dict(allocation_sha256=config.digest({str(a): v for a, v in world.allocate(cfg).items()}),
                    cards_sha256=config.digest(world.catalog()[0]),
                    instructions_sha256=[sha256(world.instructions(cfg, a).encode()).hexdigest() for a in range(cfg.agents)])
        differs = [k for k, v in same.items() if old[k] != v] + \
                  [k for k, v in cfg.public().items() if old["config"][k] != v and k not in ("study", "budget", "output_tokens")]
        if differs:
            raise RuntimeError(f"{stage} no longer matches the frozen study: {differs}")
    return hp.verify()          # the frozen digest; also re-verifies v1 and v2


def version():
    """The frozen study, this code, the shared model and billing code, and every setting. One approval covers one stage of it."""
    return config.digest([match(), hp_runtime.version(), [sha256((ROOT / f).read_bytes()).hexdigest() for f in CODE],
                          {s: dict(run_config(s).public(), model=STAGES[s][0]) for s in STAGES}, EFFORT, TIMEOUT])


def scope(stage):
    model, number, _ = STAGES[stage]
    return dict(version=version(), stage=stage, allocation=number, reasoning_effort=EFFORT, max_completion_tokens=OUTPUT, reply_timeout=TIMEOUT,
                turns=hp.TURNS, balance_verified=True, no_other_api_use=True,
                large_group_allowance=models.LARGE_ALLOWANCE if models.large(model) else 0)


def grant_path(home, stage):
    return home / study(stage) / "authorization.json"


# ---------- provider ----------

def load(stage):
    """The frozen runtime with the approved model, longer patience and the right ledger name."""
    model, number, _ = STAGES[stage]
    parts = hp_runtime.load(number)

    class Gate(parts.Gate):
        def __init__(self, path, args, stopped):
            self.model, self.timeout, self.large = model, TIMEOUT, None
            super().__init__(path, args, stopped)

        def read(self):
            return models.rebound(live.Gate.read, MODEL=model)(self)

        def _read_once(self):
            before, external = super()._read_once()
            if models.large(model):
                self.large = models.large_usage(self.org, before)
            return before, external

        def infer(self, body, trace=None):
            send = lambda *a, **k: models.request(*a, **k, timeout=TIMEOUT)
            return models.rebound(TracedGate.infer, live=models.runtime.Using(live, MODEL=model, request=send))(self, body, trace)

    class Backend(parts.Backend):
        def __init__(self, gate, receipts):
            super().__init__(gate, receipts)
            self.profile = dict(self.profile, model=model, reasoning_effort=EFFORT)

    class Engine(parts.Engine):
        def __init__(self, directory, cfg, backend, **kw):
            super().__init__(directory, cfg, backend, **kw)
            self.key, self.version = key(stage), version()
    return SimpleNamespace(parts=parts, Gate=Gate, Backend=Backend, Engine=Engine)


class Admit(shared.Admit):
    """The swarm's check before every call, and the smaller allowance's own limit."""

    def __call__(self, note):
        external = super().__call__(note)
        if (room := self.room()) is not None and room < self.largest:
            raise RuntimeError("the smaller allowance's daily limit is reached")
        return external


# ---------- daily budget ----------

def largest(stage):
    cfg, world = run_config(stage), hp_runtime.load(STAGES[stage][1]).world
    return max(len(world.instructions(cfg, a).encode()) for a in range(cfg.agents)) + cfg.context_bytes + 512 + cfg.output_tokens


def room(ledger, stage, now):
    """Worst case: today's use counted twice, the whole budget counted twice, and every open call at its largest."""
    cfg, own = run_config(stage), shared.today(ledger, now)
    rest = 2 * cfg.budget + cfg.concurrency * largest(stage)
    out = dict(all_models=dict(worst_case=hp.v2.counted(ledger, now) + own + rest, limit=DAILY_CAP))
    if models.large(STAGES[stage][0]):
        out["smaller_allowance"] = dict(worst_case=2 * shared.today(ledger, now, shared.LARGE) + rest, limit=models.LARGE_CAP)
    return dict(out, fits=all(v["worst_case"] <= v["limit"] for v in out.values()))


def preconditions(ledger, stage, now):
    if ledger.execute("SELECT 1 FROM calls WHERE arm=?", (key(stage),)).fetchone() or (RUNS / study(stage)).exists():
        raise RuntimeError("this run was already started; runs are never resumed or repeated")
    if ledger.execute("SELECT 1 FROM calls WHERE status='pending'").fetchone():
        raise RuntimeError("the ledger has an open call")
    if now % 86400 > 86400 - START_MARGIN:
        raise RuntimeError("less than two hours left in the UTC day")
    if not (r := room(ledger, stage, now))["fits"]:
        raise RuntimeError(f"a whole run does not fit today: {r}")
    return r


# ---------- run ----------

def run(stage, home=HOME, clock=time.time):
    want = scope(stage)
    for k in SECRETS:
        if not os.environ.get(k):
            raise RuntimeError(f"{k} is not set")
    cfg, out = run_config(stage), RUNS / study(stage)
    os.umask(0o077)
    with (home / "live.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)        # one live study at a time, for the whole run
        ledger, backend = store.connect(home / "live.sqlite"), None
        try:
            store.recover(ledger)
            opening = preconditions(ledger, stage, clock())
            stopped = ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
            made = load(stage)
            gate = made.Gate(grant_path(home, stage), SimpleNamespace(
                study=study(stage), arm="swarm", agents=cfg.agents, budget=cfg.budget, daily_cap=cfg.daily_cap), stopped)
            bad = [k for k, v in want.items() if type(gate.initial.get(k)) is not type(v) or gate.initial[k] != v]
            if gate.initial.get("acknowledged_cost") != shared.acknowledged(gate.initial["issued"], gate.initial["project"]):
                bad.append("acknowledged_cost")
            if bad:
                raise ValueError(f"the grant covers something else: {bad}")
            admit = Admit(gate, None, home, ledger, clock)
            admit.largest = largest(stage)
            admit.backend = SimpleNamespace(failed=None)
            admit(lambda *a, **k: None)         # one full billing check before anything is created
            out.mkdir(parents=True)
            backend = admit.backend = made.Backend(gate, out / "receipts.sqlite")
            summary = dict(study=study(stage), model=gate.model, version=want["version"], started=clock(), opening=opening)
            try:
                result = made.Engine(out, cfg, backend, ledger=ledger, admit=admit).run()
                summary.update(status=result["reason"], digest=result["digest"])
            except BaseException as exc:
                summary.update(status="halted", error=type(exc).__name__)
                with store.transaction(ledger):
                    store.event(ledger, key(stage), -1, "halt", {"reason": type(exc).__name__})
                raise
            finally:
                rows = ledger.execute("SELECT status,count(*),sum(charged) FROM calls WHERE arm=? GROUP BY status", (key(stage),)).fetchall()
                summary.update(finished=clock(), ledger={s: dict(calls=n, tokens=c) for s, n, c in rows})
                (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
            return summary
        finally:
            if backend:
                backend.close()
            ledger.close()


def preflight(stage, home=HOME, clock=time.time, say=print):
    """Read-only. Makes billing-monitor requests, so it needs the owner's authorization. No inference and no writes."""
    good, now = [], clock()

    def test(name, fn):
        try:
            value = fn()
            good.append(True)
            say(f"PASS {name}: {value}")
        except Exception as exc:
            good.append(False)
            say(f"FAIL {name}: {type(exc).__name__}: {str(exc)[:200]}")

    def credentials():
        if not all(os.environ.get(k) for k in SECRETS):
            raise RuntimeError("a credential is not set")
        return "present"

    def billing():
        external = live.monitor(os.environ["OPENAI_ORG_ID"], now, shared.acknowledged(now, os.environ["OPENAI_PROJECT_ID"]))
        used = dict(all_models=(external, shared.today(ledger, now)))
        if models.large(STAGES[stage][0]):
            used["smaller_allowance"] = (models.large_usage(os.environ["OPENAI_ORG_ID"], now), shared.today(ledger, now, shared.LARGE))
        if any(reported > own for reported, own in used.values()):
            raise RuntimeError(f"the provider reports more than the ledger explains (reported, ledger): {used}")
        return f"(reported, ledger) {used}"
    ledger = sqlite3.connect(f"{(home / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        test("matches the frozen study", version)
        test("credentials", credentials)
        test("not started, no open call, time left, a whole run fits today", lambda: preconditions(ledger, stage, now))
        if good[1]:
            test("no cost beyond the verified December 25 amount; no unexplained use", billing)
    finally:
        ledger.close()
    ok = len(good) == 4 and all(good)
    say("RESULT: " + ("ALL CHECKS PASS" if ok else "STOP: a check failed"))
    return ok


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    for name in ("preflight", "run"):
        c = sub.add_parser(name)
        c.add_argument("stage", choices=STAGES)
        if name == "run":
            c.add_argument("--live", action="store_true", required=True)
    a = p.parse_args(argv)
    if a.cmd == "preflight":
        raise SystemExit(0 if preflight(a.stage) else 1)
    if a.cmd == "run":
        print(json.dumps(run(a.stage), indent=1))
        return
    ledger = sqlite3.connect(f"{(HOME / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        print(json.dumps(dict(version=version(), frozen_study=match(), today={s: room(ledger, s, time.time()) for s in STAGES}), indent=1))
    finally:
        ledger.close()


if __name__ == "__main__":
    main()
