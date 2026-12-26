"""Runner for the two hidden-profile feasibility runs. Live use needs the owner's approval of this frozen digest and
an operator-installed grant for that one run; this module never creates a grant.

Commands (run from the repository root):
  python3 contagion_interdependence/hp_pilot.py check                    freezes, versions, daily budget (no network)
  python3 contagion_interdependence/hp_pilot.py preflight --run 1        read-only billing check; no inference, no writes
  python3 contagion_interdependence/hp_pilot.py freeze                   write SHA256SUMS and frozen.json
  python3 contagion_interdependence/hp_pilot.py run --live --run 1       operator only, after approval and the grant
  python3 contagion_interdependence/hp_pilot.py lock --run 1 CODES...    hash locked coder files before joining truth

Both runs may use one UTC day under a 5M cap: see AMENDMENT_CONTAGION_OPS_004.md. The ledger, daily rule, billing monitor, admission check,
failure policy and coding packet are the existing ones, unchanged.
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (HERE, ROOT / "contagion_pilot_v2", ROOT / "contagion_pilot", ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from research_swarm import live, store  # noqa: E402
from epistemic_contagion import config, log, observer  # noqa: E402
import coding  # noqa: E402  (v1's, unchanged)
import hp_measures  # noqa: E402
import hp_runtime  # noqa: E402
import hp_task  # noqa: E402
import pilot as v1  # noqa: E402
import pilot_v2 as v2  # noqa: E402

POLICY = "contagion-ops-004"
RUN_NUMBERS = (1, 2)
DAILY_CAP = 5_000_000           # these two runs only; live.MAX_DAILY (7M) still binds
BUDGET, TURNS, AGENTS, OUTPUT, SEED = v1.BUDGET, v1.TURNS, v1.AGENTS, v1.OUTPUT, v1.SEED
MAX_CONSECUTIVE, MAX_TRANSIENT = v2.runtime.MAX_CONSECUTIVE, v2.runtime.MAX_TRANSIENT
FROZEN = ("FEASIBILITY_PROTOCOL.md", "AMENDMENT_CONTAGION_OPS_004.md", "verify_profiles.py", "hp_task.py", "hp_runtime.py",
          "hp_measures.py", "hp_pilot.py", "install_grant_hp.py")
RUNS, SECRETS = v1.RUNS, v2.SECRETS
# v1 and v2 as they stand in the shared ledger on 2026-12-26 UTC: arm -> status -> (calls, tokens).
EARLIER_DAY = v2.V1_DAY
EARLIER = {v1.KEY: {"done": (7, 12_621), "uncertain": (1, 6_910)}, v2.KEY: {"done": (181, 416_802)}}
EARLIER_TOKENS = sum(c for a in EARLIER.values() for _, c in a.values())        # 436,333
COST = dict(day=1798156800, amount="0.31288125")        # 2026-12-25, verified by the owner for v2; matters only on EARLIER_DAY
IDENTITY = ("optional top-level list: [{id, message, quote, stated, source}]. One entry when a message gives a result "
            "from its source under the wrong institution code. 'stated' is the code written; source as for transmissions.")


def study(run):
    if run not in RUN_NUMBERS:
        raise ValueError("run must be 1 or 2")
    return f"hidden-profile-{run}"


def key(run):
    return f"contagion/{study(run)}/swarm"


def grant_path(run):
    return Path(study(run)) / "authorization.json"


def run_dir(run):
    return RUNS / f"live-{study(run)}"


def run_config(run):
    """v2's configuration. Its evidence-pool fields are unused: the task assigns four results to each agent."""
    return replace(v1.pilot_config(), study=study(run), budget=BUDGET, daily_cap=DAILY_CAP)


# ---------- freeze ----------

def materials():
    runs = {}
    for r in RUN_NUMBERS:
        cfg, world = run_config(r), hp_task.World(r)
        runs[str(r)] = dict(
            study=study(r), config=cfg.public(), mapping_sha256=hp_task.mapping_digest(r),
            allocation_sha256=config.digest({str(a): v for a, v in world.allocate(cfg).items()}),
            cards_sha256=config.digest(world.catalog()[0]),
            instructions_sha256=[sha256(world.instructions(cfg, a).encode()).hexdigest() for a in range(AGENTS)],
            largest_reservation=largest_reservation(r))
    return dict(policy=POLICY, runs=runs, runtime_version=hp_runtime.version(), v2_protocol=v2.verify(),
                limits=dict(consecutive=MAX_CONSECUTIVE, transient=MAX_TRANSIENT),
                profile=dict(v1.PROFILE, max_completion_tokens=OUTPUT), evidence_sources=hp_task.World(1).catalog()[1],
                coding_sha256=sha256(Path(coding.__file__).read_bytes()).hexdigest())


def hashes(files):
    return {f: sha256((HERE / f).read_bytes()).hexdigest() for f in files}


def freeze():
    (HERE / "frozen.json").write_text(json.dumps(materials(), indent=1, sort_keys=True) + "\n")
    listed = hashes((*FROZEN, "frozen.json"))
    (HERE / "SHA256SUMS").write_text("".join(f"{h}  {f}\n" for f, h in listed.items()))
    return config.digest(listed)


def verify():
    """Frozen digest, or an exception naming what changed. Re-verifies v2's freeze and, through it, v1's."""
    if not (HERE / "SHA256SUMS").exists():
        raise RuntimeError("not frozen")
    listed = dict(reversed(line.split("  ", 1)) for line in (HERE / "SHA256SUMS").read_text().splitlines())
    if set(listed) != {*FROZEN, "frozen.json"}:
        raise RuntimeError("SHA256SUMS does not list exactly the frozen files")
    changed = [f for f, h in hashes(listed).items() if h != listed[f]]
    if changed:
        raise RuntimeError(f"changed since freezing: {', '.join(changed)}")
    if json.loads((HERE / "frozen.json").read_text()) != json.loads(json.dumps(materials(), sort_keys=True)):
        raise RuntimeError("config, instructions, evidence, limits or an earlier freeze changed since freezing")
    return config.digest(listed)


# ---------- daily budget ----------

def largest_reservation(run):
    cfg, world = run_config(run), hp_task.World(run)
    return max(len(world.instructions(cfg, a).encode()) for a in range(AGENTS)) + cfg.context_bytes + 512 + cfg.output_tokens


def need(run, counted, external):
    """Worst case for the daily rule: the whole lifetime budget counted twice (locally and by the provider), every
    open call at its largest reservation, and everything already counted or reported today."""
    return counted + external + 2 * BUDGET + run_config(run).concurrency * largest_reservation(run)


def today(ledger, now):
    return ledger.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE day=?", (store.utc_day(now),)).fetchone()[0]


def reconcile(run, ledger, external, now):
    """Refuse unless the ledger explains today's provider usage and a whole run fits, assuming reporting catches up."""
    counted, own = v2.counted(ledger, now), today(ledger, now)
    if external > own:
        raise RuntimeError(f"provider usage today is {external}, but the ledger holds only {own}: something else used the API")
    worst = need(run, counted, own)
    if worst > DAILY_CAP:
        raise RuntimeError(f"not enough daily allowance for a whole run: {worst} > {DAILY_CAP} "
                           f"({counted} counted by the ledger, {own} assumed reported by the provider)")
    return dict(ledger_today=counted, provider_today=external, worst_case=worst, daily_cap=DAILY_CAP)


def daily_budget():
    """Worst case at each start on 2026-12-26 UTC, with every earlier token already reported by the provider."""
    out = dict(daily_cap=DAILY_CAP, earlier_tokens_today=EARLIER_TOKENS)
    for r, before in ((1, EARLIER_TOKENS), (2, EARLIER_TOKENS + BUDGET)):
        worst = need(r, before, before)
        out[study(r)] = dict(lifetime_cap=BUDGET, ledger_before=before, provider_before=before,
                             largest_reservation=largest_reservation(r), worst_case=worst, room=DAILY_CAP - worst,
                             fits=worst <= DAILY_CAP)
    return dict(out, most_actual_tokens_that_day=EARLIER_TOKENS + 2 * BUDGET)


def acknowledged(now, project):
    """The one historical cost the monitor may accept. No cost on or after 2026-12-26 is ever acknowledged."""
    return dict(COST, project=project) if store.utc_day(now) == EARLIER_DAY else None


def preconditions(run, ledger, now):
    day = store.utc_day(now)
    if ledger.execute("SELECT 1 FROM calls WHERE arm=?", (key(run),)).fetchone():
        raise RuntimeError("ledger already holds calls for this run; it is never resumed")
    held = {}
    for arm, status, n, tokens in ledger.execute(
            "SELECT arm, status, count(*), sum(charged) FROM calls WHERE day=? GROUP BY arm, status", (day,)):
        held.setdefault(arm, {})[status] = (n, tokens)
    if day == EARLIER_DAY and {a: held.pop(a, None) for a in EARLIER} != EARLIER:
        raise RuntimeError("v1's or v2's ledger rows differ from the record this policy covers")
    other = sorted(a for a in held if not (run == 2 and a == key(1)))
    if other:
        raise RuntimeError(f"another study used this UTC day: {other}")
    if ledger.execute("SELECT 1 FROM calls WHERE status='pending'").fetchone():
        raise RuntimeError("the ledger has an open call")
    if run == 2 and not ledger.execute("SELECT 1 FROM calls WHERE arm=?", (key(1),)).fetchone():
        raise RuntimeError("run 2 follows run 1, whatever run 1's outcome")
    if run == 2 and not finished(1):
        raise RuntimeError("run 1 has no recorded end")
    if now % 86400 > 86400 - v1.START_MARGIN:
        raise RuntimeError("less than two hours left in the UTC day")


def finished(run):
    path = run_dir(run) / "pilot_summary.json"
    return path.exists() and "finished" in json.loads(path.read_text())


def grant_scope(run, gate, frozen):
    want = dict(protocol=frozen, code=hp_runtime.version(), run=run, turns=TURNS, max_completion_tokens=OUTPUT,
                reasoning_effort="low", policy=POLICY, seed=SEED, balance_verified=True, no_other_api_use=True,
                max_consecutive_failures=MAX_CONSECUTIVE, max_transient_failures=MAX_TRANSIENT)
    bad = [k for k, v in want.items() if type(gate.initial.get(k)) is not type(v) or gate.initial[k] != v]
    if gate.initial.get("acknowledged_cost") != acknowledged(gate.initial["issued"], gate.initial["project"]):
        bad.append("acknowledged_cost")
    if bad:
        raise ValueError(f"hidden-profile grant scope mismatch: {bad}")


# ---------- run ----------

def run(number, home, out=None, now_fn=time.time):
    """One live run. Everything before the run directory exists only refuses; it uses up nothing."""
    frozen = verify()
    for k in SECRETS:
        if not os.environ.get(k):
            raise RuntimeError(f"{k} is not set")
    cfg = run_config(number)
    out = Path(out or run_dir(number))
    if out.exists():
        raise RuntimeError("run directory exists; runs are never resumed or overwritten")
    os.umask(0o077)
    with (home / "live.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)     # held for the whole run
        ledger = store.connect(home / "live.sqlite")
        backend = None
        try:
            store.recover(ledger)
            preconditions(number, ledger, now_fn())
            stopped = ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
            args = SimpleNamespace(study=study(number), arm="swarm", agents=AGENTS, budget=BUDGET, daily_cap=DAILY_CAP)
            parts = hp_runtime.load(number)
            gate = parts.Gate(home / grant_path(number), args, stopped)
            grant_scope(number, gate, frozen)
            gate.refresh()
            opening = reconcile(number, ledger, gate.ready(now_fn()), now_fn())
            out.mkdir(parents=True)
            backend = parts.Backend(gate, out / "receipts.sqlite")
            eng = parts.Engine(out, cfg, backend, ledger=ledger, admit=v1.Admit(gate, backend, home, now_fn))
            summary = dict(study=study(number), run=number, protocol=frozen, started=now_fn(), opening=opening)
            try:
                result = eng.run()
                summary.update(status=result["reason"], digest=result["digest"])
            except BaseException as exc:
                summary.update(status="halted", error=f"{type(exc).__name__}: {exc}"[:300])
                h = store.connect(home / "live.sqlite")
                try:
                    with store.transaction(h):
                        store.event(h, key(number), -1, "halt", {"reason": type(exc).__name__})
                finally:
                    h.close()
                raise
            finally:
                summary.update(finished=now_fn())
                report(number, home, out, summary)
            return summary
        finally:
            if backend:
                backend.close()
            ledger.close()


def report(number, home, out, summary):
    """Truth-free summary, uncoded stage counts, exposure list and blinded packet. Truth is joined later, after ``lock``."""
    write = v2.write
    db = store.connect(home / "live.sqlite")
    try:
        rows = db.execute("SELECT status, count(*), coalesce(sum(charged),0) FROM calls WHERE arm=? GROUP BY status",
                          (key(number),)).fetchall()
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
    shown = v2.runtime.exposure(events)
    summary.update(events=kinds, failures=v2.runtime.failures(events), exposure=shown["totals"], completion=observer.completion(events))
    write(out / "pilot_summary.json", summary)
    write(out / "exposure.json", shown)
    (out / "blinded").mkdir(exist_ok=True)
    packet = coding.build(v2.runtime.answered(events))
    packet["rubric"] = dict(packet["rubric"], identity_errors=IDENTITY)
    write(out / "blinded" / "coding_packet.json", packet)
    write(out / "feasibility.json", hp_measures.measures(events))
    try:
        summary["provenance"] = dict(verified=True, grants=len(hp_runtime.provenance(events)))
    except Exception as exc:
        summary["provenance"] = dict(verified=False, error=f"{type(exc).__name__}: {exc}"[:200])
    write(out / "pilot_summary.json", summary)


# ---------- preflight ----------

def preflight(number, home, now_fn=time.time, say=print):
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

    def must(ok, why):
        if not ok:
            raise RuntimeError(why)
    now = now_fn()
    say(f"hidden-profile run {number}, UTC day {store.utc_day(now)}")
    test("frozen digest", verify)
    test("credentials present", lambda: must(all(os.environ.get(k) for k in SECRETS), "a credential is not set"))
    test("no directory for this run", lambda: must(not run_dir(number).exists(), "it exists"))
    ledger = sqlite3.connect(f"{(home / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        test("ledger: only recorded studies today, no open call, runs in order, two hours left in the UTC day",
             lambda: preconditions(number, ledger, now))
        if good[1]:
            ack = acknowledged(now, os.environ["OPENAI_PROJECT_ID"])
            external = test("billing monitor: no unacknowledged cost; provider tokens today",
                            lambda: live.monitor(os.environ["OPENAI_ORG_ID"], now, *([ack] if ack else [])))
            if good[-1]:
                test("provider usage explained by the ledger; a whole run fits today's cap", lambda: reconcile(number, ledger, external, now))
    finally:
        ledger.close()
    ok = len(good) == 6 and all(good)
    say("RESULT: " + ("ALL AUTOMATED CHECKS PASS" if ok else "STOP: a check failed"))
    return ok


def check():
    out = dict(runtime_version=hp_runtime.version(), daily_budget=daily_budget())
    for name, fn in (("v1_frozen", v1.verify), ("v2_frozen", v2.verify), ("frozen", verify)):
        try:
            out[name] = fn()
        except Exception as exc:
            out[name] = f"no: {exc}"
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("freeze")
    for name in ("preflight", "run", "lock"):
        c = sub.add_parser(name)
        c.add_argument("--run", type=int, choices=RUN_NUMBERS, required=True, dest="number")
        if name == "run":
            c.add_argument("--live", action="store_true", required=True)
        if name == "lock":
            c.add_argument("codes", nargs="+")
    a = p.parse_args(argv)
    home = ROOT / "research_swarm" / "state"
    if a.cmd == "check":
        print(json.dumps(check(), indent=1))
    elif a.cmd == "freeze":
        print(freeze())
    elif a.cmd == "preflight":
        raise SystemExit(0 if preflight(a.number, home) else 1)
    elif a.cmd == "run":
        print(json.dumps(run(a.number, home), indent=1))
    else:
        print(json.dumps(v1.lock_codes(run_dir(a.number), a.codes), indent=1))


if __name__ == "__main__":
    main()
