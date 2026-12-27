"""The two frozen mini studies under accounting policy count-once-v2. Run from the repository root. STUDY is trade or mini.

  python3 -m billing_amendment plan               hashes, today's room and the paused run's migration check; no network, no writes
  python3 -m billing_amendment preflight STUDY    read-only billing requests; needs the owner's authorization
  python3 -m billing_amendment grant STUDY ...    operator only: the frozen installer's flags, plus
                                                  --approved-policy HASH --mini-allowance-verified 10000000
  python3 -m billing_amendment run STUDY --live   operator only, after approval and the grant
  python3 -m billing_amendment pair --live        operator only: trade, then mini, each once

Every other check is the frozen code, called with one function replaced: the daily reservation rule."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from types import SimpleNamespace

from compute_economy import __main__ as economy, install_grant as economy_grant, live as economy_live
from continuous_swarm import models, store as organization
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import rebound
from continuous_swarm_v2 import __main__ as swarm, install_grant as swarm_grant, live as swarm_live, mini  # noqa: F401  (mini adds its study)
from research_swarm import store
from . import policy

RECORDS = Path(__file__).resolve().parent / "records"
STUDIES = dict(trade=SimpleNamespace(cfg=economy.STUDIES["trade"], live=economy_live, grant=economy_grant),
               mini=SimpleNamespace(cfg=swarm.STUDIES["mini"], live=swarm_live, grant=swarm_grant))


# ---------- the frozen code, seeing this policy ----------
def scope_of(frozen):
    def scope(cfg):
        if models.large(cfg.model):
            raise policy.Refused("this policy covers GPT-5.4 mini only")
        return dict(frozen.scope(cfg), policy=policy.NAME, policy_sha256=policy.digest(), mini_allowance=policy.ALLOWANCE)
    return scope


def room_of(frozen):
    def room(ledger, cfg, now):
        """Worst case: the provider already reports held calls too, the lifetime budget is used up and every open call is as large as it can be."""
        settled, held = policy.books(ledger, now)
        old = frozen.room(ledger, cfg, now)
        left, open_, cap = old["lifetime_left"], cfg.concurrency * old["largest_reservation"], policy.limit(cfg.daily_cap)
        fits = max(0, cap - settled - 2 * held - open_)
        return dict(settled_today=settled, held=held, lifetime_left=left, open_calls_at_largest=open_, worst_case=settled + 2 * held + left + open_,
                    daily_cap=cap, usable_today=min(left, fits), whole_budget_fits_today=fits >= left)
    return room


def governed(base):
    class Engine(base):
        start = rebound(base.start, ledger_store=SimpleNamespace(reserve=policy.reserve))

        def run(self):
            transition(self)
            return super().run()
    return Engine


# ---------- the paused run ----------
def inspect(db, cfg, frozen, ledger):
    """Refuse unless the stored run has exactly this scientific version and config and its three records agree. Reads only."""
    head = json.loads(db.execute("SELECT body FROM events WHERE kind='run_started'").fetchone()[0])
    if head["config"] != json.loads(canonical(cfg.public())) or head["version"] != frozen.version():
        raise policy.Refused("the stored run has another scientific config or version")
    last = organization.verify(db)
    logged = sum(json.loads(r[0])["usage"]["total_tokens"] for r in db.execute("SELECT body FROM events WHERE kind IN ('response','response_after_halt')"))
    row = ledger.execute("SELECT agents,budget,fingerprint FROM arms WHERE name=?", (models.key(cfg),)).fetchone()
    if row is None or tuple(row) != (cfg.agents, cfg.budget, frozen.version()):
        raise policy.Refused("the ledger holds this study with another size, budget or version")
    done, spent = (ledger.execute(f"SELECT coalesce(sum(charged),0) FROM calls WHERE arm=?{q}", (models.key(cfg),)).fetchone()[0] for q in (" AND status='done'", ""))
    if done != logged:
        raise policy.Refused(f"the log holds {logged} tokens and the ledger {done}")
    return dict(study=cfg.study, version=frozen.version(), config=cfg.digest(), log_head=last, events=db.execute("SELECT count(*) FROM events").fetchone()[0],
                lifetime_budget=cfg.budget, lifetime_spent=spent, lifetime_left=cfg.budget - spent)


def copy(db, path):
    out = sqlite3.connect(path)
    try:
        db.backup(out)
        if out.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("the backup is damaged")
    finally:
        out.close()


def transition(engine):
    """Under the study lock, before anything is written to the run: check it, back it up, and note the policy as a new ledger event."""
    now, cfg, frozen = engine.clock(), engine.cfg, engine.frozen
    note = {"from": frozen.POLICY, "to": policy.NAME, "policy_sha256": policy.digest(), "study": cfg.study, "config": cfg.digest(), "version": frozen.version()}
    if engine.db.execute("SELECT 1 FROM events WHERE kind='run_started'").fetchone():
        note["continued"] = inspect(engine.db, cfg, frozen, engine.ledger)
        folder = RECORDS / f"{cfg.study}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime(now))}"
        folder.mkdir(parents=True, mode=0o700)
        copy(engine.db, folder / "organization.sqlite")
        copy(engine.ledger, folder / "live.sqlite")
        receipts = organization.readonly(engine.dir / "receipts.sqlite")
        copy(receipts, folder / "receipts.sqlite")
        receipts.close()
        (folder / "transition.json").write_text(json.dumps(note, indent=1, sort_keys=True) + "\n")
    with store.transaction(engine.ledger):
        store.event(engine.ledger, engine.key, -1, "accounting_policy", note)


# ---------- commands ----------
def preflight(name, home=None, clock=time.time, say=print):
    s = STUDIES[name]
    home = home or s.live.HOME
    good = rebound(s.live.preflight, room=room_of(s.live))(s.cfg, home, clock, say)
    if good:
        ledger = sqlite3.connect(f"{(home / 'live.sqlite').as_uri()}?mode=ro", uri=True)
        try:
            say(f"PASS provider and ledger agree: {policy.reconcile(ledger, clock(), policy.usage(os.environ['OPENAI_ORG_ID'], clock()))}")
        except Exception as exc:
            good = False
            say(f"FAIL provider and ledger agree: {type(exc).__name__}: {str(exc)[:200]}")
        finally:
            ledger.close()
    say("RESULT under " + policy.NAME + ": " + ("ALL CHECKS PASS" if good else "STOP: a check failed"))
    return good


def grant(name, argv, home=None, now=None):
    p = argparse.ArgumentParser(prog="billing_amendment grant " + name)
    p.add_argument("--approved-policy", required=True)
    p.add_argument("--mini-allowance-verified", type=int, required=True, help="complimentary mini tokens a day shown in the dashboard")
    a, rest = p.parse_known_args(argv)
    if a.approved_policy != policy.digest():
        raise SystemExit("the approved policy is not the one on disk; ask the owner again")
    if a.mini_allowance_verified != policy.ALLOWANCE:
        raise SystemExit(f"this policy needs a complimentary mini allowance of exactly {policy.ALLOWANCE:,} a day")
    s = STUDIES[name]
    seen = SimpleNamespace(**{**vars(s.live), "scope": scope_of(s.live)})
    return rebound(s.grant.main, live=seen)([name, *rest], home, now)


def run(name, home=None, out=None, clock=time.time):
    s = STUDIES[name]
    home = home or s.live.HOME
    if not preflight(name, home, clock, lambda line: print(line, file=sys.stderr)):
        raise RuntimeError("a preflight check failed; nothing was started")
    engine = governed(s.live.Engine)
    engine.frozen = SimpleNamespace(version=s.live.version, POLICY=s.live.POLICY)
    return rebound(s.live.run, Engine=engine, scope=scope_of(s.live))(s.cfg, home, out, clock)


def plan(home=None, now=None):
    now, out = time.time() if now is None else now, dict(policy=policy.NAME, policy_sha256=policy.digest())
    for name, s in STUDIES.items():
        ledger = sqlite3.connect(f"{((home or s.live.HOME) / 'live.sqlite').as_uri()}?mode=ro", uri=True)
        try:
            out[name] = dict(study=s.cfg.study, version=s.live.version(), config=s.cfg.digest(), today=room_of(s.live)(ledger, s.cfg, now))
            path = s.live.RUNS / s.cfg.study / "organization.sqlite"
            if path.exists():
                db = organization.readonly(path)
                out[name]["migration"] = dict(inspect(db, s.cfg, s.live, ledger), result="can continue: same version, config, records and lifetime budget")
                db.close()
        finally:
            ledger.close()
    mine = out["trade"]["today"]
    out["both_today_worst_case"] = mine["worst_case"] + out["mini"]["today"]["lifetime_left"]
    out["both_fit_today"] = out["both_today_worst_case"] <= mine["daily_cap"]
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["plan"]:
        return print(json.dumps(plan(), indent=1))
    if argv == ["pair", "--live"]:
        from . import pair
        raise SystemExit(pair.Pair().live())
    if len(argv) >= 2 and argv[1] in STUDIES:
        if argv[0] == "preflight" and len(argv) == 2:
            raise SystemExit(0 if preflight(argv[1]) else 1)
        if argv[0] == "grant":
            return grant(argv[1], argv[2:])
        if argv[0] == "run" and argv[2:] == ["--live"]:
            s = STUDIES[argv[1]]
            begun = (s.live.RUNS / s.cfg.study / "organization.sqlite").exists
            try:
                print(json.dumps(run(argv[1]), indent=1))
            finally:
                if begun():
                    if argv[1] == "trade":
                        from compute_economy.score import write
                    else:
                        from continuous_swarm.report import write
                    print(write(s.live.RUNS / s.cfg.study))
            return
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
