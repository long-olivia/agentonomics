"""Live use of the shared ledger, billing monitor and provider boundary. All of them are the existing ones, unchanged.

A live run needs the owner's approval in chat for this exact version and settings, and an operator-installed grant that names
both. This module never creates a grant. A pause (budget, time, end of the UTC day, stop file) can be continued under a valid
grant; after a halt or an uncertain call the existing gate demands a new one."""
import fcntl
import os
import shutil
import sqlite3
import time
from types import SimpleNamespace

from epistemic_contagion.live_backend import PROFILE
from research_swarm import live, store
from research_swarm.investigator.trace import SECRETS
from . import models, prompts
from .config import ROOT, version
from .engine import Engine, Stop
from .models import key

HOME = ROOT / "research_swarm" / "state"
RUNS = ROOT / "continuous_swarm" / "runs"
DAY_MARGIN = 90                 # no new call this long before the end of a UTC day, plus the reply timeout
REFRESH = 15                    # seconds a billing reading is reused; the gate itself refuses one older than 60
POLICY = "current-rule-v1"      # store.reserve: local charges + provider usage + this reservation <= daily cap

COST = dict(day=1798156800, amount="0.31288125")        # 2026-12-25, verified by the owner; the only cost ever accepted


def acknowledged(now, project):
    """The monitor looks at today and yesterday, so December 25 matters only on December 26. Any other cost halts."""
    return dict(COST, project=project) if store.utc_day(now) == "2026-12-26" else None


def grant_path(home, cfg):
    return home / f"continuous-{cfg.study}" / "authorization.json"


class Admit:
    """Before each reservation: a fresh billing reading, disk space and the UTC day. Raises to halt; ``Stop`` pauses."""

    def __init__(self, gate, backend, home, ledger, clock=time.time, sleep=time.sleep):
        self.gate, self.backend, self.home, self.ledger, self.clock, self.sleep = gate, backend, home, ledger, clock, sleep
        self.margin = DAY_MARGIN + gate.timeout

    def stop(self):
        if self.backend.failed:
            return f"a call failed ({self.backend.failed})"
        return "UTC day boundary" if self.clock() % 86400 >= 86400 - self.margin else None

    def __call__(self, note):
        if self.backend.failed:
            raise RuntimeError(f"halted after a failed call: {self.backend.failed}")
        if shutil.disk_usage(self.home).free < 256 * 1024 ** 2:
            raise RuntimeError("less than 256 MB of disk left")
        now = self.clock()
        if now % 86400 >= 86400 - self.margin:
            raise Stop("end of the UTC day")
        if now >= self.gate.initial["expires"] - 30 - self.gate.timeout:
            raise Stop("the grant is about to expire")
        if self.gate.external is None or now - self.gate.checked >= REFRESH or now // 86400 != self.gate.checked // 86400:
            self.gate.refresh_bounded(note, self.stop, self.sleep)
        external = self.gate.ready(self.clock())
        own = today(self.ledger, now)
        if external > own:
            raise RuntimeError(f"the provider reports {external} tokens today but the ledger explains only {own}: "
                               "something else is using the API")
        if self.gate.large is not None and self.gate.large > today(self.ledger, now, LARGE):
            raise RuntimeError("the provider reports more tokens for the smaller allowance than the ledger explains")
        return external

    def room(self):
        """Tokens left today in the smaller allowance, counted twice like the shared cap. None for other models."""
        if not models.large(self.gate.model):
            return None
        return models.LARGE_CAP - today(self.ledger, self.clock(), LARGE) - self.gate.large


LARGE = "continuous-large/%"      # ledger names of studies that use the smaller allowance


def today(ledger, now, like="%"):
    """What the ledger holds for today, open and uncertain reservations and calls that crossed midnight included."""
    day = store.utc_day(now)
    return ledger.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE day=? AND arm LIKE ?", (day, like)).fetchone()[0] + \
        ledger.execute("SELECT coalesce(sum(amount),0) FROM crossing WHERE day=?", (day,)).fetchone()[0]


def scope(cfg):
    return dict(version=version(), config=cfg.digest(), policy=POLICY, max_completion_tokens=cfg.output_tokens,
                reasoning_effort=cfg.effort, reply_timeout=cfg.timeout, balance_verified=True, no_other_api_use=True,
                large_group_allowance=models.LARGE_ALLOWANCE if models.large(cfg.model) else 0)


def preconditions(ledger, cfg, now):
    if ledger.execute("SELECT 1 FROM calls WHERE status='pending'").fetchone():
        raise RuntimeError("the ledger has an open call")
    if now % 86400 > 86400 - 3600:
        raise RuntimeError("less than one hour left in the UTC day")
    row = ledger.execute("SELECT * FROM arms WHERE name=?", (key(cfg),)).fetchone()
    if row and tuple(row) != (key(cfg), cfg.agents, cfg.budget, version()):
        raise RuntimeError("this study is in the ledger with another budget, size or code version")


def run(cfg, home=HOME, out=None, clock=time.time):
    for k in SECRETS:
        if not os.environ.get(k):
            raise RuntimeError(f"{k} is not set")
    out = out or RUNS / cfg.study
    os.umask(0o077)
    with (home / "live.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)        # one live study at a time, for the whole run
        ledger = store.connect(home / "live.sqlite")
        backend = None
        try:
            store.recover(ledger)
            preconditions(ledger, cfg, clock())
            known = ledger.execute("SELECT 1 FROM calls WHERE arm=?", (key(cfg),)).fetchone() is not None
            if known != (out / "organization.sqlite").exists():
                raise RuntimeError("the ledger and the run directory disagree about whether this study has started")
            stopped = ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
            gate = models.Gate(grant_path(home, cfg), SimpleNamespace(
                study=cfg.study, arm="swarm", agents=cfg.agents, budget=cfg.budget, daily_cap=cfg.daily_cap), stopped, cfg.model, cfg.timeout)
            bad = [k for k, v in scope(cfg).items() if type(gate.initial.get(k)) is not type(v) or gate.initial[k] != v]
            if gate.initial.get("acknowledged_cost") != acknowledged(gate.initial["issued"], gate.initial["project"]):
                bad.append("acknowledged_cost")
            if bad:
                raise ValueError(f"the grant covers something else: {bad}")
            out.mkdir(parents=True, exist_ok=True)
            backend = models.Backend(gate, out / "receipts.sqlite", dict(PROFILE, model=cfg.model, reasoning_effort=cfg.effort))
            admit = Admit(gate, backend, home, ledger, clock)
            try:
                return Engine(out, cfg, backend, ledger=ledger, admit=admit, clock=clock).run()
            except BaseException as exc:
                with store.transaction(ledger):
                    store.event(ledger, key(cfg), -1, "halt", {"reason": type(exc).__name__})
                raise
        finally:
            if backend:
                backend.close()
            ledger.close()


def room(ledger, cfg, now):
    """Worst case under the current rule: the provider already reports everything the ledger holds today, the rest of the lifetime
    budget counts twice, and every open call is as large as it can be."""
    day, own = store.utc_day(now), today(ledger, now)
    late = ledger.execute("""SELECT coalesce(sum(charged),0) FROM calls WHERE day=date(?,'-1 day')
                             AND status IN ('pending','uncertain','overrun')""", (day,)).fetchone()[0]
    held = ledger.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE day=? AND status<>'done'", (day,)).fetchone()[0]
    largest = max(len(prompts.system(cfg, n).encode()) for n in cfg.names()) + cfg.context_bytes + 512 + cfg.output_tokens
    left = cfg.budget - ledger.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE arm=?", (key(cfg),)).fetchone()[0]
    before = own + late + own
    fits = max(0, (cfg.daily_cap - before - cfg.concurrency * largest) // 2)
    group = {}
    if models.large(cfg.model):
        mine = today(ledger, now, LARGE)
        group = dict(large_group=dict(ledger_today=mine, worst_case=2 * mine + 2 * left + cfg.concurrency * largest, daily_limit=models.LARGE_CAP,
                                      complimentary_allowance=models.LARGE_ALLOWANCE))
        fits = min(fits, max(0, (models.LARGE_CAP - 2 * mine - cfg.concurrency * largest) // 2))
    return dict(group, ledger_today=own, of_which_unresolved=held, unresolved_yesterday=late, provider_assumed=own, lifetime_left=left,
                largest_reservation=largest, worst_case=before + 2 * left + cfg.concurrency * largest, daily_cap=cfg.daily_cap,
                usable_today=min(left, fits), whole_budget_fits_today=fits >= left)


def preflight(cfg, home=HOME, clock=time.time, say=print):
    """Read-only. Makes billing-monitor requests, so it needs the owner's authorization. No inference and no writes."""
    results, now = [], clock()

    def test(name, fn):
        try:
            value = fn()
            results.append(True)
            say(f"PASS {name}" + (f": {value}" if value is not None else ""))
        except Exception as exc:
            results.append(False)
            say(f"FAIL {name}: {type(exc).__name__}: {str(exc)[:200]}")

    def credentials():
        if not all(os.environ.get(k) for k in SECRETS):
            raise RuntimeError("a credential is not set")

    def allowance():
        r = room(ledger, cfg, now)
        if not r["usable_today"]:
            raise RuntimeError(f"nothing fits under today's cap: {r}")
        return r
    ledger = sqlite3.connect(f"{(home / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        test("credentials present", credentials)
        test("no open call; at least an hour left in the UTC day", lambda: preconditions(ledger, cfg, now))
        test("today's room under the current accounting rule", allowance)

        def billing():
            external = live.monitor(os.environ["OPENAI_ORG_ID"], now, acknowledged(now, os.environ["OPENAI_PROJECT_ID"]))
            if external > today(ledger, now):
                raise RuntimeError(f"the provider reports {external} tokens, more than the ledger explains")
            if models.large(cfg.model):
                group = models.large_usage(os.environ["OPENAI_ORG_ID"], now)
                if group > today(ledger, now, LARGE):
                    raise RuntimeError(f"the provider reports {group} tokens in the smaller allowance, more than the ledger explains")
                return dict(all_models=external, smaller_allowance=group)
            return external
        if results[0]:
            test("billing monitor: no cost beyond the verified December 25 amount; provider tokens today", billing)
    finally:
        ledger.close()
    good = len(results) == 4 and all(results)
    say("RESULT: " + ("ALL CHECKS PASS" if good else "STOP: a check failed"))
    return good
