"""Runner for contagion-pilot-v2 (exploratory). Live use needs the owner's approval of this frozen digest and an
operator-installed grant; this module never creates a grant.

Commands (run from the repository root):
  python3 contagion_pilot_v2/pilot_v2.py check         config, seed rule, v1 and v2 freezes (no network)
  python3 contagion_pilot_v2/pilot_v2.py preflight     read-only billing check; no inference, no grant, no writes
  python3 contagion_pilot_v2/pilot_v2.py freeze        write SHA256SUMS and frozen.json
  python3 contagion_pilot_v2/pilot_v2.py run --live    operator only, after approval and grant installation
  python3 contagion_pilot_v2/pilot_v2.py lock CODES... hash locked coder files before any truth is joined

Everything not listed as a deviation in PROTOCOL.md comes unchanged from v1: its configuration, seed, admission check,
coding packet, ledger rules and billing monitor. The runner never imports the exporter, replay or fixtures.
"""
import argparse
from dataclasses import replace
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (HERE, ROOT / "contagion_pilot", ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from research_swarm import live, store  # noqa: E402
from epistemic_contagion import config, log, observer, world  # noqa: E402
import coding  # noqa: E402  (v1's, unchanged)
import pilot as v1  # noqa: E402
import runtime  # noqa: E402

STUDY = "contagion-pilot-v2"
POLICY = "contagion-ops-002"
KEY = f"contagion/{STUDY}/swarm"
GRANT = Path("contagion-v2") / "authorization.json"         # v1's grant file is never touched
SEED, BUDGET, DAILY_CAP, TURNS, AGENTS, OUTPUT = v1.SEED, v1.BUDGET, v1.DAILY_CAP, v1.TURNS, v1.AGENTS, v1.OUTPUT
FROZEN = ("PROTOCOL.md", "AMENDMENT_CONTAGION_OPS_002.md", "runtime.py", "pilot_v2.py", "install_grant_v2.py")
RUNS = v1.RUNS
SECRETS = ("OPENAI_API_KEY", "OPENAI_ADMIN_KEY", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID")

# The aborted v1 run, exactly as it stands in the shared ledger: id, agent, day, reserved, charged, status.
V1_DAY = "2026-12-26"
V1_ROWS = ((234, 5, V1_DAY, 6451, 1412, "done"), (235, 1, V1_DAY, 6713, 2441, "done"),
           (236, 2, V1_DAY, 6969, 1507, "done"), (237, 7, V1_DAY, 5992, 2319, "done"),
           (238, 6, V1_DAY, 6988, 1821, "done"), (239, 9, V1_DAY, 6931, 1592, "done"),
           (240, 0, V1_DAY, 6946, 1529, "done"), (241, 5, V1_DAY, 6910, 6910, "uncertain"))
V1_SETTLED = sum(r[4] for r in V1_ROWS if r[5] == "done")           # 12,621
V1_COUNTED = sum(r[4] for r in V1_ROWS)                             # 19,531, with the uncertain call in full


def pilot_config():
    return replace(v1.pilot_config(), study=STUDY, budget=BUDGET, daily_cap=DAILY_CAP)


def materials():
    cfg = pilot_config()
    return dict(study=STUDY, policy=POLICY, config=cfg.public(), config_digest=config.digest(cfg.public()),
                pool_hash=config.digest(world.pool(cfg)), allocation={str(a): v for a, v in world.allocate(cfg).items()},
                instructions_sha256=sha256(runtime.instructions(cfg).encode()).hexdigest(),
                limits=dict(consecutive=runtime.MAX_CONSECUTIVE, transient=runtime.MAX_TRANSIENT),
                engine_version=runtime.v1.version(), runtime_version=runtime.version(),
                v1_protocol=v1.verify(), v1_ledger=[list(r) for r in V1_ROWS],
                coding_sha256=sha256(Path(coding.__file__).read_bytes()).hexdigest(),
                profile=dict(v1.PROFILE, max_completion_tokens=OUTPUT), evidence_sources=world.catalog()[1])


def digest_of(files):
    return config.digest({f: sha256((HERE / f).read_bytes()).hexdigest() for f in files})


def freeze():
    (HERE / "frozen.json").write_text(json.dumps(materials(), indent=1, sort_keys=True) + "\n")
    files = (*FROZEN, "frozen.json")
    (HERE / "SHA256SUMS").write_text("".join(f"{sha256((HERE / f).read_bytes()).hexdigest()}  {f}\n" for f in files))
    return digest_of(files)


def verify():
    """Frozen digest, or an exception naming what changed. Also re-verifies v1's freeze."""
    sums = HERE / "SHA256SUMS"
    if not sums.exists():
        raise RuntimeError("not frozen")
    listed = dict(reversed(line.split("  ", 1)) for line in sums.read_text().splitlines())
    if set(listed) != {*FROZEN, "frozen.json"}:
        raise RuntimeError("SHA256SUMS does not list exactly the frozen files")
    for f, h in listed.items():
        if sha256((HERE / f).read_bytes()).hexdigest() != h:
            raise RuntimeError(f"{f} differs from SHA256SUMS")
    if json.loads((HERE / "frozen.json").read_text()) != json.loads(json.dumps(materials(), sort_keys=True)):
        raise RuntimeError("config, instructions, limits, evidence, v1 or a code version changed since freezing")
    return digest_of((*FROZEN, "frozen.json"))


def check():
    seed, holders = v1.seed_rule()
    pool = config.digest(world.pool(pilot_config()))
    if seed != SEED or pool != v1.POOL_HASH:
        raise RuntimeError("seed rule or pool no longer matches the protocol")
    out = dict(seed_rule=seed, best_holders=holders, pool_hash=pool, engine_version=runtime.v1.version(),
               runtime_version=runtime.version())
    for name, fn in (("v1_frozen", v1.verify), ("frozen", verify)):
        try:
            out[name] = fn()
        except Exception as exc:
            out[name] = f"no: {exc}"
    return out


# ---------- admission preconditions (amendment contagion-ops-002) ----------

def preconditions(ledger, now):
    """v1's rules, with one exception: the same UTC day may already hold the aborted v1 run, exactly as it ended."""
    day = store.utc_day(now)
    if ledger.execute("SELECT 1 FROM calls WHERE arm=?", (KEY,)).fetchone():
        raise RuntimeError("ledger already holds calls for this study; it is never resumed")
    rows = tuple(tuple(r) for r in ledger.execute(
        "SELECT id,agent,day,reserved,charged,status FROM calls WHERE arm=? ORDER BY id", (v1.KEY,)))
    if rows != V1_ROWS:
        raise RuntimeError("v1's ledger rows differ from the record this amendment covers")
    other = [r[0] for r in ledger.execute("SELECT DISTINCT arm FROM calls WHERE day=? AND arm NOT IN (?,?)", (day, KEY, v1.KEY))]
    if other:
        raise RuntimeError(f"other studies used this UTC day: {other}")
    if now % 86400 > 86400 - v1.START_MARGIN:
        raise RuntimeError("less than two hours left in the UTC day")


def largest_reservation(cfg):
    return len(runtime.instructions(cfg).encode()) + cfg.context_bytes + 512 + cfg.output_tokens


def counted(ledger, now):
    """What store.reserve already counts against today's cap before v2 sends anything."""
    day = store.utc_day(now)
    total = ledger.execute("""SELECT coalesce(sum(charged),0) FROM calls WHERE day=? OR
        (day=date(?,'-1 day') AND status IN ('pending','uncertain','overrun'))""", (day, day)).fetchone()[0]
    return total + ledger.execute("SELECT coalesce(sum(amount),0) FROM crossing WHERE day=?", (day,)).fetchone()[0]


def reconcile(ledger, external, now):
    """Refuse to start unless provider usage today is explained by v1 alone and the whole budget fits under the cap."""
    if store.utc_day(now) == V1_DAY and not V1_SETTLED <= external <= V1_COUNTED:
        raise RuntimeError(f"provider usage today is {external}, not between v1's settled {V1_SETTLED} and its counted "
                           f"{V1_COUNTED}: either v1 is not fully reported yet or something else used the API")
    cfg = pilot_config()
    # Worst case for the cap: the whole lifetime budget counted twice, plus every open call at its largest.
    need = counted(ledger, now) + external + 2 * BUDGET + cfg.concurrency * largest_reservation(cfg)
    if need > DAILY_CAP:
        raise RuntimeError(f"not enough daily allowance for the lifetime budget: {need} > {DAILY_CAP}")
    return dict(ledger_today=counted(ledger, now), provider_today=external, worst_case=need, daily_cap=DAILY_CAP)


def grant_scope(gate, frozen):
    want = dict(protocol=frozen, code=runtime.version(), turns=TURNS, max_completion_tokens=OUTPUT,
                reasoning_effort="low", policy=POLICY, seed=SEED, v1_billing_reconciled=True,
                max_consecutive_failures=runtime.MAX_CONSECUTIVE, max_transient_failures=runtime.MAX_TRANSIENT)
    bad = [k for k, v in want.items() if type(gate.initial.get(k)) is not type(v) or gate.initial[k] != v]
    if bad:
        raise ValueError(f"contagion v2 grant scope mismatch: {bad}")


# ---------- run ----------

def run(home, out=None, now_fn=time.time):
    """One live run. Everything before the run directory exists only refuses; it uses up nothing."""
    frozen = verify()
    for k in SECRETS:
        if not os.environ.get(k):
            raise RuntimeError(f"{k} is not set")
    cfg = pilot_config()
    out = Path(out or RUNS / f"live-{STUDY}")
    if out.exists():
        raise RuntimeError("run directory exists; runs are never resumed or overwritten")
    os.umask(0o077)
    with (home / "live.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)     # held for the whole run
        ledger = store.connect(home / "live.sqlite")
        backend = None
        try:
            store.recover(ledger)
            preconditions(ledger, now_fn())
            stopped = ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
            args = SimpleNamespace(study=STUDY, arm="swarm", agents=AGENTS, budget=BUDGET, daily_cap=DAILY_CAP)
            gate = runtime.Gate(home / GRANT, args, stopped)
            grant_scope(gate, frozen)
            gate.refresh()
            opening = reconcile(ledger, gate.ready(now_fn()), now_fn())
            out.mkdir(parents=True)
            backend = runtime.Backend(gate, out / "receipts.sqlite")
            eng = runtime.Engine(out, cfg, backend, ledger=ledger, admit=v1.Admit(gate, backend, home, now_fn))
            summary = dict(study=STUDY, protocol=frozen, started=now_fn(), opening=opening)
            try:
                result = eng.run()
                summary.update(status=result["reason"], digest=result["digest"])
            except BaseException as exc:
                summary.update(status="halted", error=f"{type(exc).__name__}: {exc}"[:300])
                h = store.connect(home / "live.sqlite")
                try:
                    with store.transaction(h):
                        store.event(h, KEY, -1, "halt", {"reason": type(exc).__name__})
                finally:
                    h.close()
                raise
            finally:
                summary.update(finished=now_fn())
                report(home, out, summary)
            return summary
        finally:
            if backend:
                backend.close()
            ledger.close()


def write(path, value):
    path.write_text(json.dumps(value, indent=1, sort_keys=True) + "\n")


def report(home, out, summary):
    """Truth-free summary, the full exposure list and the blinded packet. Truth is joined later, after ``lock``."""
    db = store.connect(home / "live.sqlite")
    try:
        rows = db.execute("SELECT status, count(*), coalesce(sum(charged),0) FROM calls WHERE arm=? GROUP BY status", (KEY,)).fetchall()
    finally:
        db.close()
    summary.update(ledger={s: dict(calls=n, charged=c) for s, n, c in rows})
    write(out / "pilot_summary.json", summary)      # kept even if a later step fails
    if not (out / "events.sqlite").exists():
        return
    db = log.readonly(out / "events.sqlite")
    try:
        events = list(log.events(db))
    finally:
        db.close()
    kinds = {}
    for e in events:
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    shown = runtime.exposure(events)
    summary.update(events=kinds, failures=runtime.failures(events), exposure=shown["totals"], completion=observer.completion(events))
    write(out / "pilot_summary.json", summary)
    write(out / "exposure.json", shown)
    (out / "blinded").mkdir(exist_ok=True)
    write(out / "blinded" / "coding_packet.json", coding.build(runtime.answered(events)))


# ---------- preflight ----------

def preflight(home, now_fn=time.time, say=print):
    """Everything ``run`` checks before its first call, without a grant. Prints totals and PASS or FAIL, no credentials."""
    good = []

    def test(name, fn):
        try:
            value = fn()
            good.append(True)
            say(f"PASS {name}" + (f": {value}" if value not in (None, True) else ""))
            return value
        except Exception as exc:
            good.append(False)
            say(f"FAIL {name}: {type(exc).__name__}: {str(exc)[:200]}")

    def need(ok, why):
        if not ok:
            raise RuntimeError(why)
    now = now_fn()
    from install_grant_v2 import acknowledged
    test("frozen digest", verify)
    test("credentials present", lambda: need(all(os.environ.get(k) for k in SECRETS), "a credential is not set"))
    test("no v2 run directory", lambda: need(not (RUNS / f"live-{STUDY}").exists(), "it exists"))
    import sqlite3
    ledger = sqlite3.connect(f"{(home / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        test("ledger: v1 as recorded, no other study today, two hours left in the UTC day", lambda: preconditions(ledger, now))
        if good[1]:
            ack = acknowledged(now, os.environ["OPENAI_PROJECT_ID"])
            external = test("billing monitor: no unacknowledged cost; provider tokens today",
                            lambda: live.monitor(os.environ["OPENAI_ORG_ID"], now, *([ack] if ack else [])))
            if good[-1]:
                test("v1 usage reconciled and allowance sufficient", lambda: reconcile(ledger, external, now))
    finally:
        ledger.close()
    say("RESULT: " + ("ALL AUTOMATED CHECKS PASS" if len(good) == 6 and all(good) else "STOP: a check failed"))
    return len(good) == 6 and all(good)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("freeze")
    sub.add_parser("preflight")
    r = sub.add_parser("run")
    r.add_argument("--live", action="store_true", required=True)
    lk = sub.add_parser("lock")
    lk.add_argument("--out", type=Path, default=RUNS / f"live-{STUDY}")
    lk.add_argument("codes", nargs="+")
    a = p.parse_args(argv)
    home = ROOT / "research_swarm" / "state"
    if a.cmd == "check":
        print(json.dumps(check(), indent=1))
    elif a.cmd == "freeze":
        print(freeze())
    elif a.cmd == "preflight":
        raise SystemExit(0 if preflight(home) else 1)
    elif a.cmd == "run":
        print(json.dumps(run(home), indent=1))
    else:
        print(json.dumps(v1.lock_codes(a.out, a.codes), indent=1))


if __name__ == "__main__":
    main()
