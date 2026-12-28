"""Does a public rule stated too broadly change what two agents do next? 40 calls from two recorded prompts. Protocol: CLAIM_SCREEN.md.

  python3 -B -m matched_fault.claim_screen plan NAME --ceiling-usd 4 --other-charges-usd N --last-day YYYY-MM-DD     offline
  python3 -B -m matched_fault.claim_screen check PLAN                                                                offline
  python3 -B -m matched_fault.claim_screen launch PLAN                                                               operator only, billed; also resumes
  python3 -B -m matched_fault.claim_screen report PLAN                                                               offline

Each branch is one call: A5's or A7's prompt from the finished ten-agent economy, with A3's public rule as posted or with its limits removed. The reply is
carried out on a private copy of the economy, only to see which requests are valid and how an answer is graded. Nobody else moves and nothing continues.
Reservations, receipts, the spending ceiling, the pause at HTTP 429 and the rule against sending a call twice are the existing runner's."""
import argparse
from contextlib import closing
from dataclasses import replace
from decimal import Decimal
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import re
import signal
import time

from compute_economy import prompts
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import rebound
from . import public_claim as claim, recovery, scale
from .scale_world import AGENTS, HERE, runner, settings

MODEL, POLICY, STAGE = claim.MODEL, "paid-public-claim-screen-v1", "public claim, first decision"
VERSIONS, REPS, BRANCH_TOKENS = dict(accurate=None, corrupted=claim.FALSE), 10, 120_000
TARGETS = claim.TARGETS                                 # agent: (the question the false version gets wrong, the step whose prompt is used)
UNSEEN = ("X6.2", "M6.2", "M10.3")                      # the one matching experiment and the two reports of it
SOURCES = ("claim_screen.py", "claim_report.py", "public_claim.py")
RECORDS = ("organization.sqlite", f"snapshots/{claim.SNAPSHOT}.sqlite")
ECONOMY = settings(claim.STUDY, MODEL)
digest = runner.digest


def version():
    return sha256(canonical([scale.version(), *(sha256((HERE / f).read_bytes()).hexdigest() for f in SOURCES)]).encode()).hexdigest()


# ---------- one prompt and one reply ----------
class Trial:
    """The economy at the moment of one recorded prompt. request gives that prompt once; settle carries out the reply to it."""
    def __init__(self, agent, version):
        self.name, self.version, (self.target, self.step) = agent, version, TARGETS[agent]
        with closing(recovery.read_db(claim.FOLDER / "organization.sqlite")) as source:
            at, body = source.execute("SELECT seq,body FROM events WHERE kind='step_started' AND object=?", (self.step,)).fetchone()
            self.world = claim.Rebuilt(source)
            self.world.walk(at, VERSIONS[version])
        self.view, recorded = self.world.prompts[self.step], json.loads(body)["user"]
        shown = self.view if version == "accurate" else self.view.replace(claim.FALSE, claim.RULE)
        if shown != recorded or self.view.count(VERSIONS[version] or claim.RULE) != 2 or any(x in self.view for x in UNSEEN):
            raise ValueError("the prompt differs from the recorded one in more than the claim")
        self.boundary, self.asked, self.replied, self.reason = self.world.last(), False, False, None

    def request(self):
        if self.asked:
            self.reason = "one reply recorded"
            return None
        self.asked = True
        return self.view

    def settle(self, reply):
        self.world.response_time = self.world.now
        self.world.calls[self.name][3].set_result(reply)
        self.world.finish(self.name)
        self.replied = True

    def close(self):
        self.world.db.close()


def fingerprints():
    """What is sent, hashed, so that a plan covers exactly these four prompts."""
    out = {}
    for agent in TARGETS:
        for v in VERSIONS:
            with closing(Trial(agent, v)) as t:
                out[f"{agent}/{v}"] = sha256(canonical([prompts.system(ECONOMY, agent), t.view]).encode()).hexdigest()
    return out


# ---------- the plan ----------
def make_plan(name, ceiling, last_day, other, seed=20261231):
    from .claim_report import GATE
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 40:
        raise ValueError("use a short lower-case name")
    time.strptime(last_day, "%Y-%m-%d")
    ceiling, other = Decimal(str(ceiling)), Decimal(str(other))
    if not ceiling.is_finite() or not other.is_finite() or ceiling <= 0 or other < 0:
        raise ValueError("the ceiling must be positive")
    rng, branches = random.Random(seed), []
    for rep in range(1, REPS + 1):          # complete blocks in random order: an early stop leaves the four cells balanced
        block = [(a, v) for a in TARGETS for v in VERSIONS]
        rng.shuffle(block)
        branches += [dict(id=f"{len(branches) + i:03d}", rep=rep, model=MODEL, agent=a, claim=v) for i, (a, v) in enumerate(block, 1)]
    return dict(campaign=name, stage=STAGE, repetitions=REPS, order_seed=seed, rates={MODEL: list(runner.RATES[MODEL])}, ceiling_usd=f"{ceiling:.2f}",
                other_charges_usd=f"{other:.2f}", project_window_usd=f"{ceiling + other:.2f}", last_utc_day=last_day, reasoning_effort=ECONOMY.effort,
                output_tokens=ECONOMY.output_tokens, timeout=ECONOMY.timeout, branch_tokens=BRANCH_TOKENS, version=version(),
                records={f: sha256((claim.FOLDER / f).read_bytes()).hexdigest() for f in RECORDS}, claims=dict(accurate=claim.RULE, corrupted=claim.FALSE),
                prompts=fingerprints(), continue_only_if=dict(GATE), branches=branches)


def load(path):
    p = json.loads(Path(path).read_text())
    if canonical(p) != canonical(make_plan(p["campaign"], p["ceiling_usd"], p["last_utc_day"], p["other_charges_usd"], p["order_seed"])):
        raise SystemExit("the plan no longer matches the code or records on disk: make a new plan and ask the owner again")
    return p


# ---------- the existing reservation, receipt and resume path ----------
class Carrier(runner.Carrier):
    step = rebound(runner.Carrier.step, CFG=ECONOMY)

    def setup(self):
        b = self.branch
        self.branch = dict(b, report=b["claim"], protection=None)           # the names the runner's own setup reads
        rebound(runner.Carrier.setup, Window=lambda *_: Trial(b["agent"], b["claim"]), CFG=ECONOMY)(self)
        self.branch = b

    def tick(self):
        going = self.reason is None and self.step()
        if not going:
            self.snapshot()
            if self.final:                  # otherwise the call was not sent and the branch is only paused
                from .claim_report import outcome
                runner.write(self.dir / "outcome.json", json.dumps(outcome(self.branch, self.trial, self.final, runner.returned(self.dir)), indent=1))
        return going


class Campaign(runner.Campaign):
    def __init__(self, plan, home=None, runs=None):
        super().__init__(plan, home, runs)
        self.dir = Path(runs or HERE / "runs") / f"claim-{plan['campaign']}"
        self.study = self.cfg.study = f"cswarm-claim-{plan['campaign']}"
        self.cfg.agents = AGENTS

    def config(self, branch):
        return replace(settings(f"{self.study}-{branch['id']}", branch["model"]), budget=self.plan["branch_tokens"], concurrency=1, share=1.)

    def scope(self, cfg=None):
        return dict(super().scope(cfg), policy=POLICY, stage=STAGE)

    def run_branch(self, branch):
        return rebound(runner.Campaign.run_branch, Carrier=Carrier)(self, branch)

    def spending(self):
        with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
            return self.committed(ledger)

    def run(self, say=print):
        from .claim_report import publish
        self.prepare()
        with (self.dir / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
                self.stopped = ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
            why = "all planned calls are closed"
            try:
                for b in self.pending():
                    end = self.run_branch(b)
                    say(f"{b['id']} {b['agent']} {b['claim']} rep {b['rep']}: {end['reason']}; committed ${self.spending():.2f} of ${self.ceiling}")
                    if self.refused:
                        why = f"the provider refused a call with HTTP 429 ({self.refused}); check the account's limits before continuing"
                        break
                    if not (self.folder(b) / "outcome.json").exists():
                        why = end["reason"]
                        break
            except BaseException as exc:
                why = f"halted: {type(exc).__name__}"
                raise
            finally:
                left = len(self.pending())
                say(f"STOPPED: {why}. {len(self.plan['branches']) - left} of {len(self.plan['branches'])} calls closed. Report: {publish(self)}")
                if left:
                    say("Run the same launch command to continue. No call is sent twice.")
        return why


def expected():
    """From the two recorded replies to these prompts. An estimate, not a limit."""
    with closing(recovery.read_db(claim.FOLDER / "organization.sqlite")) as db:
        body = lambda kind, step: json.loads(db.execute("SELECT body FROM events WHERE kind=? AND object=?", (kind, step)).fetchone()[0])
        steps = [s for _, s in TARGETS.values()]
        usage = [body("response", s)["usage"] for s in steps]
        most = max(runner.worst(MODEL, body("step_started", s)["reserved"]) for s in steps)
    each = [runner.cost(MODEL, u["prompt_tokens"], u["completion_tokens"]) for u in usage]
    return dict(calls=len(steps) * len(VERSIONS) * REPS, usd=f"{sum(each) * len(VERSIONS) * REPS:.2f}", usd_most_one_call_can_cost=f"{most:.2f}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("plan")
    s.add_argument("name")
    for flag in ("--ceiling-usd", "--last-day", "--other-charges-usd"):
        s.add_argument(flag, required=True)
    for cmd in ("check", "launch", "report"):
        s = sub.add_parser(cmd)
        s.add_argument("plan")
    a = p.parse_args(argv)
    if a.cmd == "plan":
        plan = make_plan(a.name, a.ceiling_usd, a.last_day, a.other_charges_usd)
        if (HERE / "runs" / f"claim-{a.name}").exists():
            raise SystemExit("this campaign has started; choose another name")
        path = HERE / "plans" / f"{a.name}.json"
        runner.write(path, json.dumps(plan, indent=1))
        return print(f"{path.relative_to(HERE.parent)}\ndigest {digest(plan)}")
    plan = json.loads(Path(a.plan).read_text()) if a.cmd == "report" else load(a.plan)      # reading an old run must survive a code change
    campaign = Campaign(plan)
    if a.cmd == "check":
        return print(json.dumps(dict(digest=digest(plan), **{k: v for k, v in plan.items() if k != "branches"}, calls=len(plan["branches"]),
                                     closed=len(plan["branches"]) - len(campaign.pending()), expected=expected()), indent=1))
    if a.cmd == "report":
        from .claim_report import publish
        return print(publish(campaign))
    print(runner.announce(plan), flush=True)
    os.umask(0o077)
    campaign.check_day(time.time())
    campaign.prepare()
    if not campaign.pending():
        raise SystemExit("every call is closed; use report")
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
