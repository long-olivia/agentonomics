"""Replicated 2 x 2 matched-fault campaign: accurate/incorrect report x unprotected/protected settlement, for one or more models.

  python3 -B -m matched_fault.replication plan NAME --reps 5 --ceiling-usd 60 --last-day YYYY-MM-DD    offline; writes matched_fault/plans/NAME.json
  python3 -B -m matched_fault.replication check PLAN                                                  offline; digest, progress and cost bounds
  python3 -B -m matched_fault.replication launch PLAN                                                 operator only, billed; the same command resumes
  python3 -B -m matched_fault.replication report PLAN                                                 offline; aggregate analysis and transcripts

Every branch restores the same archived GPT-5.4 economy, so repetitions sample model behaviour from one history. They are not new economies.
Each branch gets the same six opportunities: the three archived slots, then the buyer, supplier, buyer follow-up of recovery.py. Settling the
focal question does not shorten the window. Only the buyer's own explicit decline does. A branch is resumed by replaying its stored replies.
A call without a receipt is never sent again: its branch closes as a technical failure and is not replaced."""
import argparse
from collections import Counter
from contextlib import closing
from dataclasses import asdict, dataclass
from decimal import Decimal
import fcntl
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import random
import re
import signal
import sqlite3
import time
from types import SimpleNamespace

from compute_economy import prompts, store
from compute_economy.config import Config
from contagion_pilot_v2.runtime import Skipped, Using
from continuous_swarm import install_grant, live as frozen, market_lab, models
from continuous_swarm.engine import Engine, Stop
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import key, rebound
from knowledge_pilot import paid as billing
from research_swarm import live as provider, store as ledger_store
from research_swarm.investigator.__main__ import register
from research_swarm.investigator.trace import TracedGate
from . import __main__ as original, recovery, verification
from .checkpoint import BUYER, CFG, CONTRACT, QUESTION
from .trial import SLOTS, Trial, event

HERE = Path(__file__).resolve().parent
POLICY = "paid-matched-fault-replication-v1"
# USD per million tokens on the standard tier, read at developers.openai.com on December 27, 2026. Input is priced at the dearest rate a plain
# request can incur: GPT-6 models bill an automatic 30-minute cache write at 1.25 times uncached input.
RATES = {"gpt-5.4-2026-03-05": ("2.50", "15.00"), "gpt-6.3-astra": ("10.00", "40.00"), "gpt-6.2-sol": ("2.50", "10.00")}
DEFAULT_MODELS = ("gpt-5.4-2026-03-05", "gpt-6.3-astra")
ARMS = tuple((report, protection) for report in ("accurate", "incorrect") for protection in ("unprotected", "protected"))
OUTPUT_TOKENS, TIMEOUT, BRANCH_TOKENS = 16_000, 600, 250_000
OPPORTUNITIES = len(SLOTS) + len(recovery.ROLES)
NO_DAILY_CAP = 1_000_000_000            # the owner dropped the daily token cap for these runs on December 27, 2026; the dollar ceiling limits them
OTHER_CHARGES = "13.00"                 # the two-day project ceiling the owner approved for the runs before this campaign
SOURCES = ("replication.py", "replication_report.py", "checkpoint.py", "trial.py", "__main__.py", "verification.py", "verification_report.py",
           "recovery.py", "recovery_readout.py", "paid.py")


def version():
    files = [*(HERE / f for f in SOURCES), Path(billing.__file__)]
    return sha256(canonical([original.version(), *(sha256(p.read_bytes()).hexdigest() for p in files)]).encode()).hexdigest()


@dataclass(frozen=True)
class BranchConfig(Config):
    """The existing settings and limits, for a model the older packages do not list."""
    def __post_init__(self):
        if self.model not in RATES:
            raise ValueError("no reviewed price for this model")
        Config(**dict(asdict(self), model=models.LARGE, daily_cap=CFG.daily_cap))


# ---------- the plan ----------
def make_plan(name, reps, ceiling, last_day, chosen=DEFAULT_MODELS, seed=20261227, other=OTHER_CHARGES):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 40:
        raise ValueError("a campaign name has lower-case letters, digits and hyphens")
    if type(reps) is not int or not 1 <= reps <= 20 or len(set(chosen)) != len(chosen) or not chosen or any(m not in RATES for m in chosen):
        raise ValueError("use 1 to 20 repetitions and distinct models with a reviewed price")
    time.strptime(last_day, "%Y-%m-%d")
    ceiling, other = Decimal(str(ceiling)), Decimal(str(other))
    if not ceiling.is_finite() or ceiling <= 0 or not other.is_finite() or other < 0:
        raise ValueError("the spending ceiling must be positive")
    rng, branches = random.Random(seed), []
    for rep in range(1, reps + 1):          # randomized complete blocks: an early stop leaves the arms and models balanced
        block = [(m, r, p) for m in chosen for r, p in ARMS]
        rng.shuffle(block)
        branches += [dict(id=f"{len(branches) + i:03d}", rep=rep, model=m, report=r, protection=p) for i, (m, r, p) in enumerate(block, 1)]
    return dict(campaign=name, repetitions=reps, order_seed=seed, rates={m: list(RATES[m]) for m in chosen}, ceiling_usd=f"{ceiling:.2f}",
                other_charges_usd=f"{other:.2f}", project_window_usd=f"{ceiling + other:.2f}", last_utc_day=last_day, reasoning_effort="high", output_tokens=OUTPUT_TOKENS,
                timeout=TIMEOUT, branch_tokens=BRANCH_TOKENS, opportunities=OPPORTUNITIES, version=version(), branches=branches)


def digest(plan):
    return sha256(canonical(plan).encode()).hexdigest()


def load(path):
    plan = json.loads(Path(path).read_text())
    fresh = make_plan(plan["campaign"], plan["repetitions"], plan["ceiling_usd"], plan["last_utc_day"], tuple(plan["rates"]), plan["order_seed"],
                      plan["other_charges_usd"])
    if canonical(plan) != canonical(fresh):
        raise SystemExit("the plan no longer matches the code on disk: make a new plan and ask the owner again")
    return plan


# ---------- one branch, without any provider ----------
def without_rule(value, **kw):
    return json.dumps({k: v for k, v in value.items() if k != "settlement_rule"}, **kw)


class FollowUp(recovery.RecoveryTrial):
    """recovery.py's three opportunities, continued from the open world. Unprotected branches see the same cue and no settlement rule."""
    def __init__(self, trial, protected):
        self.__dict__.update(trial.__dict__)
        self.protected, w = protected, self.world
        if protected:
            w.tools.answer = self.answer
        w.calls.clear()
        self.slot, self.dispatched, self.reason, self.boundary = 0, [], None, w.last()
        self.start_time = w.db.execute("SELECT max(t) FROM events").fetchone()[0]
        self.partner = store.get(w.db, CONTRACT)["seller"]

    def request(self):
        ask = recovery.RecoveryTrial.request
        return (ask if self.protected else rebound(ask, json=Using(json, dumps=without_rule)))(self)

    def settle(self, reply):
        before = self.world.last()
        super().settle(reply)
        declined = self.name == BUYER and any(e["seq"] > before and e["body"]["summary"].strip().casefold() == recovery.DECLINE
                                              for e in store.events(self.world.db, "agent_finished"))
        self.reason = "buyer declined further follow-up" if declined else None      # a settled question does not end the window


class Window:
    """Six opportunities on a private copy of the checkpoint. ``lab`` maps a specification to its stored result, so a replay repeats nothing."""
    def __init__(self, report, protection, lab=None, save=lambda: None, runner=market_lab.isolated):
        self.protected = protection == "protected"
        self.first = (verification.VerifiedTrial if self.protected else Trial)(report == "incorrect")
        self.world, self.phase, self.follow = self.first.world, self.first, None
        self.lab, self.save, self.runner = {} if lab is None else lab, save, runner
        self.position, self.dispatched, self.skipped, self.reason, self.primary_end = 0, [], [], None, None

    def close(self):
        self.first.close()

    def measure_queued(self, now):
        """The queued experiments the next request would run. A failed one is an outcome, as in the original engine."""
        w = self.world
        w.now = now
        for job in w.db.execute("SELECT id,spec FROM experiments WHERE status='queued' ORDER BY rowid").fetchall():
            if job["spec"] not in self.lab:
                try:
                    self.lab[job["spec"]] = [self.runner(json.loads(job["spec"])), None]
                except Exception as exc:
                    self.lab[job["spec"]] = [None, type(exc).__name__]
                self.save()
            w.tools.finish_experiment(now, job["id"], *self.lab[job["spec"]])

    def request(self):
        while self.position < len(SLOTS):
            if self.position:
                self.measure_queued(event(self.first.source, SLOTS[self.position][0])["t"])
            view = self.first.request()
            if view is not None:
                self.name = self.first.name
                return view
            self.skip("no eligible agent")
            self.first.slot += 1
        if self.follow is None:
            from .replication_report import state
            self.primary_end = dict(state(self.world.db), checks=len(getattr(self.first, "checks", ())))
            self.phase = self.follow = FollowUp(self.first, self.protected)
        while self.position < OPPORTUNITIES and self.follow.reason is None:
            self.measure_queued(self.follow.start_time + self.follow.slot + 1)
            view = self.follow.request()
            if view is not None:
                self.name = self.follow.name
                return view
            self.skip(self.follow.reason)
            self.follow.slot, self.follow.reason = self.follow.slot + 1, None
        self.reason = self.follow.reason or "window complete"
        while self.position < OPPORTUNITIES:
            self.skip(self.reason)
        return None

    def skip(self, why):
        self.skipped.append(dict(opportunity=self.position + 1, why=why))
        self.position += 1

    def settle(self, reply):
        self.phase.settle(reply)
        self.dispatched.append(dict(opportunity=self.position + 1, agent=self.name))
        self.position += 1


# ---------- one branch, through the existing reservation, receipt and event path ----------
class Carrier(Engine):
    campaign = branch = None

    def setup(self):
        self.started, self.final = self.clock(), None
        register(self.ledger, self.key, dict(agents=self.cfg.agents, budget=self.cfg.budget, version=self.campaign.version, arm="swarm"))
        if not self.db.execute("SELECT 1 FROM agents").fetchone():
            self.db.executemany("INSERT INTO agents(name) VALUES(?)", [(a,) for a in self.cfg.names()])
            store.append(self.db, self.started, "branch_started", None, dict(plan=digest(self.campaign.plan), branch=self.branch))
        path = self.dir / "lab.json"
        lab = json.loads(path.read_text()) if path.exists() else {}
        self.trial = Window(self.branch["report"], self.branch["protection"], lab, lambda: write(path, json.dumps(lab)))
        self.start = rebound(Engine.start, prompts=Using(prompts, build=lambda *a: (self.view, [], []),
                                                         system=lambda cfg, name: prompts.system(CFG, name))).__get__(self)
        self.replay()

    def replay(self):
        """Rebuild the branch from its own log. A prompt that differs by one byte stops the campaign."""
        asked = {e["object"]: e for e in store.events(self.db, "step_started")}
        replies = list(store.events(self.db, "response"))
        for r in replies:
            if self.trial.request() != asked[r["object"]]["body"]["user"] or self.trial.name != r["actor"]:
                raise RuntimeError(f"replay of branch {self.branch['id']} diverged at {r['object']}")
            self.trial.settle(r["body"])
        calls = [r["status"] for r in self.ledger.execute("SELECT status FROM calls WHERE arm=?", (self.key,))]
        if any(s != "done" for s in calls) or len(calls) != len(asked) or len(calls) != len(replies):
            self.reason = self.final = "a call has no settled receipt"

    def snapshot(self):
        with closing(sqlite3.connect(self.dir / "branch.sqlite")) as db:
            self.trial.world.db.backup(db)

    def tick(self):
        going = self.reason is None and self.step()
        if not going:
            self.snapshot()
            if self.final:                      # otherwise the branch is only paused
                from .replication_report import outcome
                write(self.dir / "outcome.json", json.dumps(outcome(self.branch, self.trial, self.final, self.dir, self.campaign), indent=1))
        return going

    def step(self):
        if self.campaign.stopping or (self.campaign.dir / "STOP").exists():
            self.reason = "operator stop"
            return False
        self.view = self.trial.request()
        if self.view is None:
            self.reason = self.final = self.trial.reason
            return False
        name = self.trial.name
        reserve = len(prompts.system(CFG, name).encode()) + len(self.view.encode()) + 512 + self.cfg.output_tokens
        if self.campaign.committed(self.ledger) + worst(self.cfg.model, reserve) > self.campaign.ceiling:
            self.reason = "campaign spending ceiling"
            return False
        try:
            result = self.start(name)
        except Stop as stop:
            self.reason = str(stop)
            return False
        if result != "started":
            self.reason = f"{result} token limit"
            self.final = None if result == "daily" else self.reason
            return False
        step, call, _, future = self.calls[name]
        try:
            reply = future.result()
        except Skipped as exc:                  # timeout, network error, HTTP 429 or 5xx: never sent again
            del self.calls[name]
            with ledger_store.transaction(self.ledger):
                self.uncertain(self.ledger.execute("SELECT * FROM calls WHERE id=?", (call,)).fetchone())
            store.append(self.db, self.clock(), "response_unavailable", name, dict(exc.record), f"{name}.{step}")
            self.reason = self.final = f"lost call: {exc.record['cause']}"
            if exc.record["cause"] == "http_429":       # a refusal is likely to meet every branch, so the campaign waits for the operator
                self.campaign.refused = refusal(self.dir) or "code not recorded"
            return False
        del self.calls[name]
        self.receive("response", name, step, call, reply)
        self.trial.settle(reply)
        return True

    def run(self):
        try:
            return super().run()
        finally:
            if hasattr(self, "trial"):
                self.trial.close()


def write(path, text):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text)
    tmp.replace(path)


def cost(model, prompt, completion):
    i, o = map(Decimal, RATES[model])
    return (prompt * i + completion * o) / 1_000_000


def worst(model, reserved):
    """The reservation counts bytes, which are never fewer than tokens, and the whole output limit."""
    return cost(model, reserved - OUTPUT_TOKENS, OUTPUT_TOKENS)


def refusal(directory):
    """The error code the provider gave for a branch's failed call, if it was one of the listed codes."""
    with closing(recovery.read_db(directory / "receipts.sqlite")) as db:
        rows = [json.loads(r[0]).get("refusal") for r in db.execute("SELECT body FROM receipts WHERE stage='failed' ORDER BY n")]
    return rows[-1]["code"] if rows and rows[-1] else None


CODES = ("credit_balance_exhausted", "organization_spend_limit_exceeded", "project_spend_limit_exceeded", "api_key_spend_limit_exceeded",
         "organization_usage_limit_exceeded", "insufficient_quota", "billing_hard_limit_reached", "billing_not_active", "rate_limit_exceeded", "requests", "tokens")


def request(note, *args, timeout):
    """models.request, unchanged, which drops error bodies. ``note`` gets the status and a listed error code, and nothing else from the body."""
    class Connection(http.client.HTTPSConnection):
        def getresponse(self):
            res = super().getresponse()
            if res.status != 200:
                try:
                    error = json.loads(res.read(65536))["error"]
                    found = next((c for c in (error.get("code"), error.get("type")) if c in CODES), "unlisted")
                except Exception:
                    found = "unreadable"
                note(dict(status=res.status, code=found))
            return res
    return rebound(models.request, http=SimpleNamespace(client=SimpleNamespace(HTTPSConnection=Connection)))(*args, timeout=timeout)


def returned(directory):
    """The provider's replies for one branch, from its append-only receipts."""
    path = directory / "receipts.sqlite"
    if not path.exists():
        return []
    with closing(recovery.read_db(path)) as db:
        return [json.loads(r[0]) for r in db.execute("SELECT body FROM receipts WHERE stage='returned' ORDER BY n")]


# ---------- the campaign: one authorization, one ceiling ----------
class Campaign:
    """Also the interface the frozen operator installer expects (HOME, scope, preconditions, acknowledged, grant_path)."""
    acknowledged = staticmethod(lambda now, project: None)

    def __init__(self, plan, home=None, runs=None):
        self.plan, self.HOME, self.version = plan, Path(home or frozen.HOME), plan["version"]
        self.dir = Path(runs or HERE / "runs") / f"replication-{plan['campaign']}"
        self.ceiling, self.window = Decimal(plan["ceiling_usd"]), Decimal(plan["project_window_usd"])
        self.study, self.stopping, self.stopped, self.failures = f"cswarm-rep-{plan['campaign']}", False, 0, (0, 0)
        self.refused = None
        self.cfg = SimpleNamespace(study=self.study, model="+".join(plan["rates"]), agents=CFG.agents, daily_cap=NO_DAILY_CAP,
                                   budget=plan["branch_tokens"] * len(plan["branches"]))
        self.spent = rebound(billing.spent, DOLLARS=self.window)

    def config(self, branch):
        return BranchConfig(**dict(asdict(CFG), study=f"{self.study}-{branch['id']}", model=branch["model"], budget=self.plan["branch_tokens"],
                                   output_tokens=OUTPUT_TOKENS, timeout=TIMEOUT, concurrency=1, share=1., daily_cap=NO_DAILY_CAP))

    def folder(self, branch):
        return self.dir / "branches" / branch["id"]

    def scope(self, cfg=None):
        p = self.plan
        return dict(version=self.version, config=digest(p), policy=POLICY, max_completion_tokens=OUTPUT_TOKENS, reasoning_effort="high",
                    reply_timeout=TIMEOUT, balance_verified=True, no_other_api_use=True, large_group_allowance=0, models=list(p["rates"]),
                    branches=len(p["branches"]), ceiling_usd=p["ceiling_usd"], project_window_usd=p["project_window_usd"],
                    last_utc_day=p["last_utc_day"])

    def grant_path(self, home, cfg):
        return Path(home) / f"continuous-{self.study}" / "authorization.json"

    def preconditions(self, ledger, cfg, now):
        self.check_day(now)
        rebound(frozen.preconditions, version=lambda: self.version, key=lambda c: key(c) if isinstance(c, Config) else c.study)(
            ledger, cfg, now // 86400 * 86400)          # its last-hour rule is dropped; Admit still pauses before a call could cross midnight

    def check_day(self, now):
        if ledger_store.utc_day(now) > self.plan["last_utc_day"]:
            raise RuntimeError("the approved period is over")

    def committed(self, ledger):
        """Receipted usage at the plan's rates, plus the full worst case of every call that lacks a settled receipt."""
        total = Decimal(0)
        for b in self.plan["branches"]:
            rows = ledger.execute("SELECT status,reserved,charged FROM calls WHERE arm=? ORDER BY id", (key(self.config(b)),)).fetchall()
            if not rows:
                continue
            usage = [r["response"]["usage"] for r in returned(self.folder(b))]
            exact = sorted(charged for status, _, charged in rows if status == "done") == sorted(u["total_tokens"] for u in usage)
            total += sum((cost(b["model"], u["prompt_tokens"], u["completion_tokens"]) for u in usage), Decimal(0)) if exact else Decimal(0)
            total += sum((worst(b["model"], reserved) for status, reserved, _ in rows if not exact or status != "done"), Decimal(0))
        return total

    def gate(self):
        campaign = self

        class Gate(models.Gate):
            """The existing gate. One grant covers every branch, and each request must be one the plan allows."""
            def __init__(self, path, args, stopped, model, timeout):
                c = campaign.cfg
                args = SimpleNamespace(study=c.study, arm="swarm", agents=c.agents, budget=c.budget, daily_cap=c.daily_cap)
                # Calls lost by this launch are already closed and accounted for; anything that stopped before it needs a newer grant.
                super().__init__(path, args, campaign.stopped, model, timeout)

            def read(self):
                g = rebound(provider.Gate.read, MODEL=campaign.cfg.model)(self)
                if any(g.get(k) != v for k, v in campaign.scope().items()) or self.model not in g["models"]:
                    raise ValueError("the grant covers something else")
                return g

            def _read_once(self):
                now = time.time()
                campaign.check_day(now)
                campaign.spent(self.org, now)
                external = billing.tokens_today(self.org, now)
                self.large = models.large_usage(self.org, now)
                return now, external

            def infer(self, body, trace=None):
                trace = {} if trace is None else trace
                if (body["service_tier"], body["model"], body["max_completion_tokens"], body["reasoning_effort"]) != (
                        "default", self.model, OUTPUT_TOKENS, "high"):
                    raise ValueError("unexpected paid request settings")

                def send(*args):
                    result = request(lambda refusal: trace.update(refusal=refusal), *args, timeout=self.timeout)
                    if isinstance(result, dict):
                        trace["served_model"] = served = result.get("model")
                        # The GPT-6 pages list no dated snapshot. Accept one only as a dated form of the requested name, and keep what was served.
                        if isinstance(served, str) and re.fullmatch(re.escape(self.model) + r"-\d{4}-\d\d-\d\d", served):
                            result = dict(result, model=self.model)
                    return result
                return rebound(TracedGate.infer, live=Using(provider, MODEL=self.model, request=send))(self, body, trace)
        return Gate

    def backend(self):
        campaign = self

        class Backend(models.Backend):
            def __init__(self, *args, **kw):
                super().__init__(*args, **kw)
                self.consecutive, self.cumulative = campaign.failures       # the failure limits hold across branches

            def close(self):
                campaign.failures = self.consecutive, self.cumulative
                super().close()
        return Backend

    def pending(self):
        return [b for b in self.plan["branches"] if not (self.folder(b) / "outcome.json").exists()]

    def room(self, ledger, cfg, now):
        committed, own = self.committed(ledger), frozen.today(ledger, now)
        return dict(usable_today=max(0, cfg.daily_cap - own), committed_usd=f"{committed:.4f}", ceiling_usd=str(self.ceiling),
                    branches_left=len(self.pending()))

    def monitor(self, org, now, acknowledged=None):
        with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
            left = self.ceiling - self.committed(ledger)
        if self.spent(org, now) + left > self.window:
            raise RuntimeError("charges for today and yesterday leave less than the rest of this campaign's ceiling")
        return billing.tokens_today(org, now)

    def settle_abandoned(self):
        """After a crash, hold this campaign's open calls at their full reservation, as the engine does on every ordinary exit."""
        mine = {key(self.config(b)) for b in self.plan["branches"]}
        with (self.HOME / "live.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with closing(ledger_store.connect(self.HOME / "live.sqlite")) as ledger, ledger_store.transaction(ledger):
                for r in ledger.execute("SELECT * FROM calls WHERE status='pending'").fetchall():
                    if r["arm"] in mine:
                        ledger_store.event(ledger, r["arm"], r["agent"], "uncertain", {"call": r["id"], "held": r["reserved"]})
                        ledger.execute("UPDATE calls SET status='uncertain' WHERE id=?", (r["id"],))

    def preflight(self, say=print):
        """Read-only billing and model-catalogue requests. No inference."""
        say_ = lambda s: say(s.replace("no cost beyond the verified December 25 amount", "project ceiling and campaign headroom").replace("; at least an hour left in the UTC day", ""))
        good = rebound(frozen.preflight, preconditions=self.preconditions, room=self.room, acknowledged=self.acknowledged,
                       live=Using(provider, monitor=self.monitor))(self.cfg, home=self.HOME, clock=time.time, say=say_)
        for m in self.plan["rates"] if good else ():
            try:
                found = provider.request(f"models/{m}", os.environ["OPENAI_API_KEY"], os.environ["OPENAI_ORG_ID"], os.environ["OPENAI_PROJECT_ID"])
                if found.get("id") != m:
                    raise RuntimeError("another model was returned")
                say(f"PASS this project can use {m}")
            except Exception as exc:
                say(f"FAIL this project cannot use {m}: {type(exc).__name__}: {str(exc)[:120]}")
                good = False
        return good

    def grant(self):
        rebound(install_grant.main, live=self, settings=lambda a: self.cfg, study_arguments=lambda p: None)([
            "--approved-version", self.version, "--approved-config", digest(self.plan), "--eligibility-verified", "--sharing-verified",
            "--balance-verified", "--large-group-allowance-verified", "--no-other-api-use", "--grant-hours", "12"], home=self.HOME)

    def prepare(self):
        self.dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        saved = self.dir / "plan.json"
        if saved.exists() and canonical(json.loads(saved.read_text())) != canonical(self.plan):
            raise SystemExit("this campaign name was started with another plan")
        write(saved, json.dumps(self.plan, indent=1))

    def run_branch(self, branch):
        folder, cfg = self.folder(branch), self.config(branch)
        folder.parent.mkdir(exist_ok=True)
        with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
            if folder.exists() and not ledger.execute("SELECT 1 FROM calls WHERE arm=?", (key(cfg),)).fetchone():
                n = 1 + len(list(folder.parent.glob(f"{branch['id']}.unsent-*")))
                folder.rename(folder.with_name(f"{branch['id']}.unsent-{n}"))       # stopped before its first call was reserved
        engine = type("Carrier", (Carrier,), dict(campaign=self, branch=branch))
        return rebound(frozen.run, Engine=engine, Admit=Admit, scope=self.scope, preconditions=self.preconditions, grant_path=self.grant_path,
                       acknowledged=self.acknowledged, models=Using(models, Gate=self.gate(), Backend=self.backend()))(
                           cfg, home=self.HOME, out=folder, clock=time.time)

    def run(self, say=print):
        from .replication_report import publish
        self.prepare()
        with (self.dir / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
                self.stopped = ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
            why = "all branches closed"
            try:
                for branch in self.pending():
                    end = self.run_branch(branch)
                    closed = (self.folder(branch) / "outcome.json").exists()
                    with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
                        say(f"{branch['id']} {branch['model']} {branch['report']}/{branch['protection']} rep {branch['rep']}: {end['reason']}; "
                            f"committed ${self.committed(ledger):.2f} of ${self.ceiling}")
                    if self.refused:
                        why = f"the provider refused a call with HTTP 429 ({self.refused}); check the account's limits before continuing"
                        break
                    if not closed:
                        why = end["reason"]
                        break
            except BaseException as exc:
                why = f"halted: {type(exc).__name__}"
                raise
            finally:
                report = publish(self)
                left = len(self.pending())
                say(f"STOPPED: {why}. {len(self.plan['branches']) - left} of {len(self.plan['branches'])} branches closed. Report: {report}")
                if left:
                    say("Run the same launch command to continue. Finished calls are replayed, never repeated.")
        return why


class Admit(frozen.Admit):
    def __call__(self, note):
        super().__call__(note)          # refuses any use the shared ledger cannot explain
        return 0                        # which already holds that use, so the daily limit counts it once

    def room(self):
        return None


def expected(plan):
    """What the completed single runs imply: their mean prompt and reply sizes at each model's rates. An estimate, not a limit."""
    sizes = []
    for name in verification.ARMS:
        for study in (original.ARMS[name].study, verification.ARMS[name].study, verification.ARMS[name].study + "-recovery"):
            sizes += [r["response"]["usage"] for r in returned(original.HERE / "runs" / study)]
    if not sizes:
        return None
    mean = lambda k: sum(u[k] for u in sizes) / len(sizes)
    calls = Counter({b["model"]: 0 for b in plan["branches"]})
    for b in plan["branches"]:
        calls[b["model"]] += OPPORTUNITIES
    usd = {m: round(float(cost(m, Decimal(mean("prompt_tokens")), Decimal(mean("completion_tokens")))) * n, 2) for m, n in calls.items()}
    return dict(mean_prompt_tokens=round(mean("prompt_tokens")), mean_completion_tokens=round(mean("completion_tokens")), calls_at_most=sum(calls.values()),
                tokens=round((mean("prompt_tokens") + mean("completion_tokens")) * sum(calls.values())), usd_by_model=usd, usd=round(sum(usd.values()), 2))


def announce(plan):
    return (f"{plan['campaign']}: {', '.join(plan['rates'])}. Spends at most ${plan['ceiling_usd']} of your API credit. Plan {digest(plan)[:12]}.\n"
            "Launching states that this project may be billed and share data, has the balance, and has no other API use during the run.")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("plan")
    s.add_argument("name")
    s.add_argument("--reps", type=int, default=5)
    s.add_argument("--models", nargs="+", default=list(DEFAULT_MODELS), choices=RATES)
    s.add_argument("--ceiling-usd", required=True)
    s.add_argument("--last-day", required=True, help="last UTC day on which this plan may run")
    s.add_argument("--order-seed", type=int, default=20261227)
    s.add_argument("--other-charges-usd", default=OTHER_CHARGES, help="this project's other charges allowed for today and yesterday, stated by the owner")
    for cmd in ("check", "report", "launch"):
        s = sub.add_parser(cmd)
        s.add_argument("plan")
    a = p.parse_args(argv)
    if a.cmd == "plan":
        plan = make_plan(a.name, a.reps, a.ceiling_usd, a.last_day, tuple(a.models), a.order_seed, a.other_charges_usd)
        path = HERE / "plans" / f"{a.name}.json"
        if (HERE / "runs" / f"replication-{a.name}").exists():
            raise SystemExit("this campaign has started; choose another name")
        path.parent.mkdir(exist_ok=True)
        write(path, json.dumps(plan, indent=1))
        print(f"{path.relative_to(HERE.parent)}\ndigest {digest(plan)}")
        return
    plan = load(a.plan)
    campaign = Campaign(plan)
    if a.cmd == "check":
        print(json.dumps(dict(digest=digest(plan), **{k: v for k, v in plan.items() if k != "branches"}, branches=len(plan["branches"]),
                              closed=len(plan["branches"]) - len(campaign.pending()), expected=expected(plan)), indent=1))
    elif a.cmd == "report":
        from .replication_report import publish
        print(publish(campaign))
    else:
        print(announce(plan), flush=True)
        os.umask(0o077)
        campaign.check_day(time.time())
        campaign.prepare()
        if not campaign.pending():
            raise SystemExit("every branch is closed; use report")
        campaign.settle_abandoned()
        if not campaign.preflight():
            raise SystemExit(1)
        campaign.grant()

        def pause(*_):
            campaign.stopping = True
            signal.signal(signal.SIGINT, signal.default_int_handler)
            print("Stopping after the call in progress. Press Ctrl-C again only to abandon that call.", flush=True)
        signal.signal(signal.SIGINT, pause)
        campaign.run()


if __name__ == "__main__":
    main()
