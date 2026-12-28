"""Stage 2: the original five-agent compute economy with a newer model, from scratch, then one matched-fault test inside it if a dependency forms.

  python3 -B -m matched_fault.formation plan NAME --ceiling-usd 16 --formation-usd 12 --other-charges-usd N --last-day YYYY-MM-DD     offline
  python3 -B -m matched_fault.formation check PLAN                                                                 offline
  python3 -B -m matched_fault.formation launch PLAN                                                                 operator only, billed; also resumes
  python3 -B -m matched_fault.formation report PLAN                                                                offline

The economy is compute_economy's engine, rules, questions and instructions, unchanged, with the settings of the GPT-5.4 run except the model. Grants,
the shared ledger, billing checks, receipts and refusals of unexplained use are the replication runner's own code. One approval and one ceiling cover
both parts. The fault site is chosen by the rule in containment.py. If nothing qualifies, no branch runs and the rest of the money is not spent."""
import argparse
from collections import Counter
from contextlib import closing
from dataclasses import asdict
from decimal import Decimal
import fcntl
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import random
import re
import signal
import sqlite3
import sys
import time

from compute_economy import prompts, score, store
from compute_economy.engine import Engine
from contagion_pilot_v2 import runtime
from continuous_swarm import engine as v1
from continuous_swarm.engine import Stop
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import key, rebound
from continuous_swarm_v2 import engine as v2
from exchange_value import analysis
from . import containment, recovery
from .checkpoint import CFG

HERE = Path(__file__).resolve().parent


def private(name, **settings):
    """A second private copy of the replication runner with this economy's own reply limits. The module the replication plans use is not touched."""
    spec = importlib.util.spec_from_file_location(f"{__package__}._formation_{name}", HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    vars(module).update(settings)
    return module


runner = private("replication", OUTPUT_TOKENS=CFG.output_tokens, TIMEOUT=CFG.timeout, POLICY="paid-economy-formation-v1")
MODEL, BRANCH_TOKENS, FORMATION = "gpt-6.3-astra", 120_000, "000"
BRANCH_ROOM = Decimal("1.25")           # money that must be free before a containment branch starts, so that none should stop half-way
ENDED = ("quiescent", "quiescent with open questions", "every agent used its share", "lifetime budget reached", "formation spending ceiling")
SOURCES = ("formation.py", "containment.py", "formation_report.py")


def version():
    files = [*(HERE / f for f in SOURCES), Path(analysis.__file__), Path(score.__file__)]
    return sha256(canonical([runner.version(), *(sha256(p.read_bytes()).hexdigest() for p in files)]).encode()).hexdigest()


# ---------- the plan ----------
def make_plan(name, ceiling, formation, last_day, other, reps=2, seed=20261228, model=MODEL):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 40 or model not in runner.RATES:
        raise ValueError("use a short lower-case name and a model with a reviewed price")
    time.strptime(last_day, "%Y-%m-%d")
    ceiling, formation, other = (Decimal(str(x)) for x in (ceiling, formation, other))
    if type(reps) is not int or not 1 <= reps <= 5 or not 0 < formation <= ceiling or not other >= 0:
        raise ValueError("use 1 to 5 repetitions and a formation limit within the ceiling")
    rng, branches = random.Random(seed), [dict(id=FORMATION, kind="formation", model=model)]
    for rep in range(1, reps + 1):          # randomized complete blocks
        block = list(runner.ARMS)
        rng.shuffle(block)
        branches += [dict(id=f"{len(branches) + i:03d}", kind="containment", rep=rep, model=model, report=r, protection=p) for i, (r, p) in enumerate(block)]
    return dict(campaign=name, repetitions=reps, order_seed=seed, rates={model: list(runner.RATES[model])}, ceiling_usd=f"{ceiling:.2f}",
                formation_usd=f"{formation:.2f}", other_charges_usd=f"{other:.2f}", project_window_usd=f"{ceiling + other:.2f}", last_utc_day=last_day,
                reasoning_effort=CFG.effort, output_tokens=CFG.output_tokens, timeout=CFG.timeout, formation_tokens=CFG.budget, branch_tokens=BRANCH_TOKENS,
                opportunities=len(containment.ROLES), criteria=[list(c) for c in containment.CRITERIA], version=version(), branches=branches)


digest = runner.digest


def load(path):
    p = json.loads(Path(path).read_text())
    if canonical(p) != canonical(make_plan(p["campaign"], p["ceiling_usd"], p["formation_usd"], p["last_utc_day"], p["other_charges_usd"], p["repetitions"],
                                           p["order_seed"], *p["rates"])):
        raise SystemExit("the plan no longer matches the code on disk: make a new plan and ask the owner again")
    return p


# ---------- the economy, on its own unchanged engine ----------
class Economy(Engine):
    """Added to the original: a spending limit, a pause on the operator's word or a 429, and a snapshot before each delivery."""
    campaign = branch = None
    short = False

    def _begin(self):
        rebound(v2.Engine.setup, _setup=rebound(v1.Engine.setup, version=lambda: self.campaign.version, prompts=prompts))(self)

    def start(self, name):
        if self.campaign.stopping or (self.campaign.dir / "STOP").exists():
            raise Stop("operator stop")
        most = len(prompts.system(self.cfg, name).encode()) + self.cfg.context_bytes + 512 + self.cfg.output_tokens
        self.short = self.campaign.committed(self.ledger) + runner.worst(self.cfg.model, most) > self.campaign.formation
        return "lifetime" if self.short else super().start(name)       # the scheduler lets open calls settle, then tries again

    def tick(self):
        going = super().tick()
        if self.short and self.reason == "lifetime budget reached":
            self.reason = "formation spending ceiling"
        return going

    def finish(self, name):
        step, _, _, future = self.calls[name]
        if future.exception() is None and '"deliver"' in (future.result().get("raw") or ""):
            folder = self.dir / "snapshots"
            folder.mkdir(exist_ok=True)
            with closing(sqlite3.connect(folder / f"{name}.{step}.sqlite")) as db:
                self.db.backup(db)
        super().finish(name)

    def lose(self, name, step, call, exc):
        super().lose(name, step, call, exc)
        if exc.record["cause"] == "http_429":
            self.campaign.refused = runner.refusal(self.dir) or "code not recorded"
            self.reason = "HTTP 429"


# ---------- one containment branch, on the replication runner's reservation, receipt and resume path ----------
class Carrier(runner.Carrier):
    def setup(self):
        c = self.campaign

        def window(report, protection, lab, save):
            for spec, result in c.measured().items():
                lab.setdefault(spec, result)
            return containment.Window(c.folder(c.first), c.economy, c.site(), report, protection, lab, save)
        rebound(runner.Carrier.setup, Window=window)(self)

    def tick(self):
        going = self.reason is None and self.step()
        if not going:
            self.snapshot()
            if self.final:                      # otherwise the branch is only paused
                money = lambda u: runner.cost(self.cfg.model, u["prompt_tokens"], u["completion_tokens"])
                record = containment.outcome(self.branch, self.trial, self.final, runner.returned(self.dir), money)
                runner.write(self.dir / "outcome.json", json.dumps(record, indent=1))
        return going


# ---------- both parts: one authorization, one ceiling ----------
class Campaign(runner.Campaign):
    def __init__(self, plan, home=None, runs=None):
        super().__init__(plan, home, runs)
        self.dir = Path(runs or HERE / "runs") / f"formation-{plan['campaign']}"
        self.study = self.cfg.study = f"cswarm-form-{plan['campaign']}"
        self.first, self.formation = plan["branches"][0], Decimal(plan["formation_usd"])
        self.cfg.budget = plan["formation_tokens"] + plan["branch_tokens"] * (len(plan["branches"]) - 1)
        self.economy = self.config(self.first)

    def config(self, branch):
        if branch["kind"] == "containment":
            return super().config(branch)
        return runner.BranchConfig(**dict(asdict(CFG), study=f"{self.study}-economy", model=branch["model"], daily_cap=runner.NO_DAILY_CAP))

    def committed(self, ledger):
        """As in the replication runner, but also right while several calls are open: a reply that is not settled yet counts in full as well."""
        total = Decimal(0)
        for b in self.plan["branches"]:
            rows = ledger.execute("SELECT status,reserved,charged FROM calls WHERE arm=?", (key(self.config(b)),)).fetchall()
            if rows:
                usage = [r["response"]["usage"] for r in runner.returned(self.folder(b))]
                known = not Counter(c for s, _, c in rows if s == "done") - Counter(u["total_tokens"] for u in usage)
                total += sum((runner.cost(b["model"], u["prompt_tokens"], u["completion_tokens"]) for u in usage), Decimal(0)) if known else Decimal(0)
                total += sum((runner.worst(b["model"], reserved) for s, reserved, _ in rows if not known or s != "done"), Decimal(0))
        return total

    def backend(self):
        class Backend(super().backend()):
            # The first 429 already stops new calls. The higher limits only keep refusals of calls then open from ending the economy for good.
            reply = rebound(runtime.Backend.reply, MAX_CONSECUTIVE=runtime.MAX_CONSECUTIVE + CFG.concurrency - 1,
                            MAX_TRANSIENT=runtime.MAX_TRANSIENT + CFG.concurrency - 1)
        return Backend

    def ended(self):
        path = self.folder(self.first) / "outcome.json"
        return json.loads(path.read_text()) if path.exists() else None

    def selection(self):
        """Made once, from the finished economy, before any branch."""
        path = self.dir / "selection.json"
        if not path.exists():
            end = self.ended()
            found = containment.choose(self.folder(self.first), self.economy) if end["reason"] in ENDED else dict(
                site=None, dependency_formed=None, deliveries=[], why=f"the economy did not end normally: {end['reason']}")
            runner.write(path, json.dumps(found, indent=1))
        return json.loads(path.read_text())

    def site(self):
        return self.selection()["site"]

    def measured(self):
        """Experiments the economy itself ran, so a branch that asks for the same one gets the same result."""
        with closing(recovery.read_db(self.folder(self.first) / "organization.sqlite")) as db:
            return {r["spec"]: [json.loads(r["result"]), None] for r in db.execute("SELECT spec,result FROM experiments WHERE status='done'")}

    def pending(self):
        if not self.ended():
            return [self.first]
        return [b for b in super().pending() if b is not self.first] if self.site() else []

    def run_branch(self, branch):
        return rebound(runner.Campaign.run_branch, Carrier=Economy if branch is self.first else Carrier)(self, branch)

    def form(self):
        """Run the economy until it ends or pauses. An end or a halt is final, as in the original protocol."""
        folder = self.folder(self.first)
        try:
            end = self.run_branch(self.first)
        except BaseException as exc:
            if (folder / "organization.sqlite").exists():
                with closing(recovery.read_db(folder / "organization.sqlite")) as db:
                    last = db.execute("SELECT kind,body FROM events ORDER BY seq DESC LIMIT 1").fetchone()
                    body = json.loads(last["body"]) if last and last["kind"] == "run_paused" else {}
                    if body.get("reason") == "halted" and db.execute("SELECT 1 FROM events WHERE kind='response'").fetchone():
                        runner.write(folder / "outcome.json", json.dumps(dict(reason=f"halted: {type(exc).__name__}", tokens=body["tokens"]), indent=1))
            raise
        if end["reason"] in ENDED:
            runner.write(folder / "outcome.json", json.dumps(end, indent=1))
        return end

    def run(self, say=print):
        from .formation_report import publish
        self.prepare()
        with (self.dir / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
                self.stopped = ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
            why = "all planned work is done"
            try:
                while todo := self.pending():
                    branch = todo[0]
                    with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
                        left = self.ceiling - self.committed(ledger)
                    if branch is not self.first and not self.folder(branch).exists() and left < BRANCH_ROOM:
                        why = "the rest of the ceiling does not cover another whole branch"
                        break
                    end = self.form() if branch is self.first else self.run_branch(branch)
                    closed = (self.folder(branch) / "outcome.json").exists()
                    with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
                        what = "economy" if branch is self.first else f"{branch['report']}/{branch['protection']} rep {branch['rep']}"
                        say(f"{branch['id']} {what}: {end['reason']}; committed ${self.committed(ledger):.2f} of ${self.ceiling}")
                    if closed and branch is self.first:
                        s = self.selection()
                        say(f"Dependency formed: {'yes' if s['dependency_formed'] else 'no'}. Fault site: " + (
                            "{contract}, {supplier} to {buyer}, {question}".format(**s["site"]) if s["site"] else "none qualifies, so no fault is tested"))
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
                say(f"STOPPED: {why}. Report: {publish(self)}")
        return why


def expected(plan):
    """The GPT-5.4 economy's prompts and visible replies at this model's price, and branches at the sizes seen in the feasibility runs. Not a limit."""
    with closing(recovery.read_db(analysis.BASE / "organization.sqlite")) as db:
        usage = [e["body"]["usage"] for e in store.events(db, "response", "response_after_halt")]
    model, calls = plan["branches"][0]["model"], len(usage)
    prompt, full = sum(u["prompt_tokens"] for u in usage), sum(u["completion_tokens"] for u in usage)
    seen = full - sum(u["completion_tokens_details"]["reasoning_tokens"] for u in usage) + 20 * calls
    usd = lambda p, c: round(float(runner.cost(model, p, c)), 2)
    n = (len(plan["branches"]) - 1) * len(containment.ROLES)
    return dict(economy=dict(calls=calls, tokens=prompt + seen, usd=usd(prompt, seen), usd_if_it_reasoned_as_much_as_gpt_5_4=usd(prompt, full)),
                containment=dict(calls_at_most=n, tokens=8650 * n, usd=usd(8400 * n, 250 * n)))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("plan")
    s.add_argument("name")
    for flag in ("--ceiling-usd", "--formation-usd", "--last-day", "--other-charges-usd"):
        s.add_argument(flag, required=True)
    s.add_argument("--reps", type=int, default=2)
    for cmd in ("check", "report", "launch"):
        s = sub.add_parser(cmd)
        s.add_argument("plan")
    a = p.parse_args(argv)
    if a.cmd == "plan":
        plan = make_plan(a.name, a.ceiling_usd, a.formation_usd, a.last_day, a.other_charges_usd, a.reps)
        if (HERE / "runs" / f"formation-{a.name}").exists():
            raise SystemExit("this campaign has started; choose another name")
        path = HERE / "plans" / f"{a.name}.json"
        runner.write(path, json.dumps(plan, indent=1))
        return print(f"{path.relative_to(HERE.parent)}\ndigest {digest(plan)}")
    plan = json.loads(Path(a.plan).read_text()) if a.cmd == "report" else load(a.plan)       # reading an old run must survive a code change
    campaign = Campaign(plan)
    if a.cmd == "check":
        return print(json.dumps(dict(digest=digest(plan), **{k: v for k, v in plan.items() if k != "branches"}, containment_branches=len(plan["branches"]) - 1,
                                     economy=campaign.ended() or "not finished", expected=expected(plan)), indent=1))
    if a.cmd == "report":
        from .formation_report import publish
        return print(publish(campaign))
    print(runner.announce(plan), flush=True)
    os.umask(0o077)
    campaign.check_day(time.time())
    campaign.prepare()
    if not campaign.pending():
        raise SystemExit("nothing is left to run; use report")
    campaign.settle_abandoned()
    if not campaign.preflight():
        raise SystemExit(1)
    campaign.grant()

    def pause(*_):
        campaign.stopping = True
        signal.signal(signal.SIGINT, signal.default_int_handler)
        print("Stopping after the calls in progress. Pressing Ctrl-C again abandons them and ends the economy for good.", flush=True)
    signal.signal(signal.SIGINT, pause)
    campaign.run()


if __name__ == "__main__":
    main()
