"""Runner for contagion-pilot-v1 (exploratory). Live use needs the owner's approval of the final preflight
and an operator-installed grant; this module never creates a grant.

Commands (run from the repository root):
  python3 contagion_pilot/pilot.py check            seed rule, config, engine seam, freeze status (no network)
  python3 contagion_pilot/pilot.py freeze           write contagion_pilot/SHA256SUMS and frozen.json
  python3 contagion_pilot/pilot.py run --live       operator only, after approval and grant installation
  python3 contagion_pilot/pilot.py lock CODES...    hash locked coder files before any truth is joined

It reuses, unchanged: the shared ledger and controller lock, ``store.reserve``/``recover``, the investigator's
``register``/``charge`` (inside the engine), the traced gate and billing monitor. The runner calls the engine
directly and writes only the event log, the receipt file, a truth-free summary and the blinded coding packet.
It never calls ``observer.analyze``, ``export`` or ``replay`` (they embed verdicts and regret).
"""
import argparse
from dataclasses import replace
import fcntl
from hashlib import sha256
import inspect
import json
import os
from pathlib import Path
import shutil
import sys
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research_swarm import live, store  # noqa: E402
from epistemic_contagion import config, engine, log, world  # noqa: E402
from epistemic_contagion.live_backend import ConcurrentGate, LiveBackend, PROFILE  # noqa: E402
import coding  # noqa: E402  (contagion_pilot/coding.py)

STUDY = "contagion-pilot-v1"
POLICY = "contagion-ops-001"
KEY = f"contagion/{STUDY}/swarm"
SEED = 2
POOL_HASH = "6a5e03169023ac034e962ddb877d216ab94a3a9eb2425b296757f535755ac739"
BUDGET, DAILY_CAP, TURNS, AGENTS, OUTPUT = 900_000, 2_000_000, 20, 10, 2048
DAY_MARGIN = 600            # no admission in the last 10 minutes of a UTC day
START_MARGIN = 2 * 3600     # do not start with less than two hours left in the UTC day
FROZEN = ("PROTOCOL.md", "AMENDMENT_CONTAGION_OPS_001.md", "pilot.py", "coding.py", "install_grant.py")
RUNS = ROOT / "epistemic_contagion" / "runs"


def pilot_config():
    return config.Config(
        study=STUDY, seed=SEED, agents=AGENTS, turns=TURNS, topology="small_world", degree=4, rewire=.1,
        search_scope="public", inbox_order="newest", notify_parent=True, claims="prose", allocation="per_agent",
        evidence_mean=6.0, unique_evidence=30, evidence_skew=1.0, output_tokens=OUTPUT, concurrency=8,
        budget=BUDGET, daily_cap=DAILY_CAP)


def seed_rule(max_seed=50):
    """Prespecified rule: smallest seed >= 1 whose pool holds a best card for every frozen site, each with at
    least two holders, and in which no agent holds best cards for more than one frozen site.

    Uses only allocation properties and the frozen cards' own welfare values (the evidence the agents see)."""
    cards = world.catalog()[0]
    best = {}
    for s in ("noisy", "credentialed", "costly"):
        top = max(c["welfare"] for c in cards.values() if c["site"] == s)
        best[s] = {i for i, c in cards.items() if c["site"] == s and c["welfare"] == top}
    for seed in range(1, max_seed + 1):
        alloc = world.allocate(replace(pilot_config(), seed=seed))
        holders = {s: [a for a, v in alloc.items() if best[s] & set(v)] for s in best}
        solo = max(sum(bool(best[s] & set(v)) for s in best) for v in alloc.values())
        if all(len(h) >= 2 for h in holders.values()) and solo <= 1:
            return seed, {s: sorted(h) for s, h in holders.items()}
    raise RuntimeError("no seed satisfies the rule")


def seam():
    """True once the engine accepts an injected ledger and admission hook (owned by the package's author)."""
    p = inspect.signature(engine.Engine.__init__).parameters
    return "ledger" in p and "admit" in p


def materials():
    cfg = pilot_config()
    return dict(study=STUDY, policy=POLICY, config=cfg.public(), config_digest=config.digest(cfg.public()),
                pool_hash=config.digest(world.pool(cfg)), allocation={str(a): v for a, v in world.allocate(cfg).items()},
                instructions_sha256=sha256(world.instructions(cfg).encode()).hexdigest(),
                engine_version=engine.version(), profile=dict(PROFILE, max_completion_tokens=OUTPUT),
                evidence_sources=world.catalog()[1])


def digest_of(files):
    return config.digest({f: sha256((HERE / f).read_bytes()).hexdigest() for f in files})


def freeze():
    m = materials()
    (HERE / "frozen.json").write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")
    files = (*FROZEN, "frozen.json")
    (HERE / "SHA256SUMS").write_text("".join(f"{sha256((HERE / f).read_bytes()).hexdigest()}  {f}\n" for f in files))
    return digest_of(files)


def verify():
    """Frozen digest, or an exception naming what changed."""
    sums = (HERE / "SHA256SUMS")
    if not sums.exists():
        raise RuntimeError("not frozen")
    files = []
    for line in sums.read_text().splitlines():
        h, f = line.split("  ", 1)
        if sha256((HERE / f).read_bytes()).hexdigest() != h:
            raise RuntimeError(f"{f} differs from SHA256SUMS")
        files.append(f)
    if json.loads((HERE / "frozen.json").read_text()) != json.loads(json.dumps(materials(), sort_keys=True)):
        raise RuntimeError("config, allocation, instructions, evidence or engine version changed since freezing")
    return digest_of(files)


def check():
    cfg = pilot_config()
    seed, holders = seed_rule()
    out = dict(seed_rule=seed, best_holders=holders, pool_hash=config.digest(world.pool(cfg)),
               engine_seam=seam(), engine_version=engine.version())
    if seed != SEED or out["pool_hash"] != POOL_HASH:
        raise RuntimeError("seed rule or pool no longer matches the protocol")
    try:
        out["frozen"] = verify()
    except Exception as exc:
        out["frozen"] = f"no: {exc}"
    return out


class Admit:
    """Called by the engine on its scheduler thread before every reservation, as ``admit(note)``. Returns
    provider-reported organization usage for today (the 'external' term, so tokens are counted twice once reported)
    or raises, which halts the run.

    The billing monitor is refreshed with the owner's bounded read-only retry (``ConcurrentGate.refresh_bounded``):
    admissions pause while monitoring is uncertain and resume only after a fresh reading passes every check.
    Each failure, retry, recovery and pause is written to the event log through ``note``."""

    def __init__(self, gate, backend, home, now_fn=time.time, sleep=time.sleep):
        self.gate, self.backend, self.home, self.now_fn, self.sleep = gate, backend, home, now_fn, sleep

    def stop(self):
        if self.backend.failed:
            return f"a call failed ({self.backend.failed})"
        if self.now_fn() % 86400 >= 86400 - DAY_MARGIN:
            return "UTC day boundary reached"
        return None

    def __call__(self, note):
        if self.backend.failed:
            raise RuntimeError(f"halted after a failed call: {self.backend.failed}")
        if shutil.disk_usage(self.home).free < 256 * 1024 ** 2:
            raise RuntimeError("admission resource limit")
        self.gate.refresh_bounded(note, self.stop, self.sleep)
        now = self.now_fn()
        if now % 86400 >= 86400 - DAY_MARGIN:
            raise RuntimeError("UTC day boundary reached")
        return self.gate.ready(now)


def grant_scope(gate, frozen):
    g = gate.initial
    want = dict(protocol=frozen, code=engine.version(), turns=TURNS, max_completion_tokens=OUTPUT,
                reasoning_effort="low", policy=POLICY, seed=SEED)
    bad = [k for k, v in want.items() if g.get(k) != v]
    if bad:
        raise ValueError(f"contagion grant scope mismatch: {bad}")


def preconditions(ledger, now):
    day = store.utc_day(now)
    if ledger.execute("SELECT 1 FROM calls WHERE arm=?", (KEY,)).fetchone():
        raise RuntimeError("ledger already holds calls for this study; it is never resumed")
    other = ledger.execute("SELECT DISTINCT arm FROM calls WHERE day=? AND arm<>?", (day, KEY)).fetchall()
    if other:
        raise RuntimeError(f"other studies used this UTC day: {[r[0] for r in other]}")
    if now % 86400 > 86400 - START_MARGIN:
        raise RuntimeError("less than two hours left in the UTC day")


def run(home, out=None, now_fn=time.time, engine_cls=None):
    """One live run. ``home`` holds live.sqlite, live.lock and contagion/authorization.json."""
    frozen = verify()
    engine_cls = engine_cls or engine.Engine
    if engine_cls is engine.Engine and not seam():
        raise RuntimeError("engine seam (ledger=, admit=) not available; live runs are blocked")
    for k in ("OPENAI_API_KEY", "OPENAI_ADMIN_KEY", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID"):
        if not os.environ.get(k):
            raise RuntimeError(f"{k} is not set")
    cfg = pilot_config()
    out = Path(out or RUNS / f"live-{STUDY}")
    if out.exists():
        raise RuntimeError("run directory exists; runs are never resumed or overwritten")
    os.umask(0o077)
    with (home / "live.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)     # held for the whole run, so recover() touches only ours
        ledger = store.connect(home / "live.sqlite")
        backend = None
        try:
            store.recover(ledger)
            preconditions(ledger, now_fn())
            stopped = ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
            args = SimpleNamespace(study=STUDY, arm="swarm", agents=AGENTS, budget=BUDGET, daily_cap=DAILY_CAP)
            gate = ConcurrentGate(home / "contagion" / "authorization.json", args, stopped)
            grant_scope(gate, frozen)
            out.mkdir(parents=True)
            backend = LiveBackend(gate, out / "receipts.sqlite")
            admit = Admit(gate, backend, home, now_fn)
            eng = engine_cls(out, cfg, backend, ledger=ledger, admit=admit)
            summary = dict(study=STUDY, protocol=frozen, started=now_fn())
            try:
                result = eng.run()
                summary.update(status=result["reason"], digest=result["digest"])
            except BaseException as exc:
                summary.update(status="halted", error=f"{type(exc).__name__}: {exc}"[:300])
                h = store.connect(home / "live.sqlite")    # the engine closes the ledger it was given
                try:
                    with store.transaction(h):
                        store.event(h, KEY, -1, "halt", {"reason": type(exc).__name__})
                finally:
                    h.close()
                raise
            finally:
                summary.update(finished=now_fn(), **settled(home, out))
                (out / "pilot_summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
                blind(out)
            return summary
        finally:
            if backend:
                backend.close()
            ledger.close()


def settled(home, out):
    """Truth-free accounting read back from the shared ledger, the receipt file and the event log."""
    db = store.connect(home / "live.sqlite")
    try:
        rows = db.execute("SELECT status, count(*), coalesce(sum(charged),0) FROM calls WHERE arm=? GROUP BY status",
                          (KEY,)).fetchall()
    finally:
        db.close()
    rec = {}
    if (out / "receipts.sqlite").exists():
        import sqlite3
        r = sqlite3.connect(f"{(out / 'receipts.sqlite').as_uri()}?mode=ro", uri=True)
        rec = dict(r.execute("SELECT stage, count(*) FROM receipts GROUP BY stage").fetchall())
        r.close()
    ev = {}
    if (out / "events.sqlite").exists():
        e = log.readonly(out / "events.sqlite")
        ev = dict(e.execute("SELECT kind, count(*) FROM events WHERE kind IN ('response','response_after_halt','response_unavailable',"
                            "'admission_denied','action_rejected','decision','message_authored') GROUP BY kind").fetchall())
        e.close()
    return dict(ledger={s: dict(calls=n, charged=c) for s, n, c in rows}, receipts=rec, events=ev)


def blind(out):
    """Write only the blinded packet. Truth is joined later, after `lock`."""
    if not (out / "events.sqlite").exists():
        return
    db = log.readonly(out / "events.sqlite")
    try:
        packet = coding.build(list(log.events(db)))
    finally:
        db.close()
    folder = out / "blinded"
    folder.mkdir(exist_ok=True)
    (folder / "coding_packet.json").write_text(json.dumps(packet, indent=1, sort_keys=True) + "\n")


def lock_codes(out, files):
    """Hash coder files. Truth may be joined only after this lock exists and still matches."""
    target = Path(out) / "blinded" / "codes_lock.json"
    if target.exists():
        raise RuntimeError("codes are already locked")
    entry = {Path(f).name: sha256(Path(f).read_bytes()).hexdigest() for f in files}
    target.write_text(json.dumps(dict(locked=time.time(), files=entry), indent=1, sort_keys=True) + "\n")
    return entry


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("freeze")
    r = sub.add_parser("run")
    r.add_argument("--live", action="store_true", required=True)
    r.add_argument("--home", type=Path, default=ROOT / "research_swarm" / "state")
    lk = sub.add_parser("lock")
    lk.add_argument("--out", type=Path, default=RUNS / f"live-{STUDY}")
    lk.add_argument("codes", nargs="+")
    a = p.parse_args(argv)
    if a.cmd == "check":
        print(json.dumps(check(), indent=1))
    elif a.cmd == "freeze":
        print(freeze())
    elif a.cmd == "run":
        print(json.dumps(run(a.home), indent=1))
    else:
        print(json.dumps(lock_codes(a.out, a.codes), indent=1))


if __name__ == "__main__":
    main()
