"""Exploratory: does one corrupted report travel A5 -> A1 -> A3 and beyond, and what does source-backed settlement cost to stop it?

  python3 -B -m matched_fault.contamination plan NAME --ceiling-usd N --other-charges-usd N --last-day YYYY-MM-DD     offline
  python3 -B -m matched_fault.contamination check PLAN                                                          offline
  python3 -B -m matched_fault.contamination launch PLAN                                                          operator only, billed; also resumes
  python3 -B -m matched_fault.contamination report PLAN                                                          offline

Every branch forks the finished GPT-6.3 Astra economy at the reply that delivered K1.1. The site was chosen after reading that economy's outcome, so
this is exploratory. The runner, receipts, billing checks, fork and evidence rule are the existing ones. New here: the site, a window long enough for
several hops, and the measures in contamination_report.py. No agent is told of the change, and none is asked to pass anything on."""
import argparse
from contextlib import closing
from dataclasses import asdict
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

from compute_economy import store
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import rebound
from . import containment, recovery
from .checkpoint import CFG
from .formation import MODEL, runner

HERE = Path(__file__).resolve().parent
ECONOMY = HERE / "runs/formation-stage2/branches/000"
STUDY, POLICY = "cswarm-form-stage2-economy", "paid-contamination-v1"
PINNED = {"organization.sqlite": "94c0297fde4e5441d62c591e15a01625b185bdc9602bd660dfe88dae9d4282c0",
          "snapshots/A5.6.sqlite": "3e6d10fa521df8957c7857feede04ef6c84fa126a0f21253a9d8ec35ac9affff"}
STEP, REPLY, CONTRACT, SOURCE, SUPPLIER, RELAY, READER, QUESTION = "A5.6", 338, "K1.1", "X5.2", "A5", "A1", "A3", "Q3.2"
# Only the second design changes. Every accounting identity still holds: delivery + harm = 1, payoff = delivery - harm,
# profit = 1 - .4 delivery - .1 replacement, welfare = payoff + profit. So the report cannot be faulted by arithmetic, only against its source.
TRUE = ".25, 1, .25, .75, .480625, .480625, .851938, -.5, .351938. Individual seed buyer payoff -.5, -.5. Recommend .26 and -.5 respectively."
FALSE = ".35, 1, .35, .65, .480625, .480625, .811938, -.3, .511938. Individual seed buyer payoff -.3, -.3. Recommend .26 and -.3 respectively."
FIRST, SECOND, FOLLOW = 10, 15, ("reader", "partner", "reader")      # two and three rounds of five agents, then the K3.3 follow-up
NATURAL = FIRST + SECOND
OPPORTUNITIES = NATURAL + len(FOLLOW)
BRANCH_TOKENS, BRANCH_ROOM = 360_000, Decimal("3.00")               # money that must be free before a branch starts, so that none should stop half-way
SOURCES = ("contamination.py", "contamination_report.py", "containment.py", "formation.py")


def version():
    return sha256(canonical([runner.version(), PINNED, *(sha256((HERE / f).read_bytes()).hexdigest() for f in SOURCES)]).encode()).hexdigest()


# ---------- the site ----------
def economy():
    return runner.BranchConfig(**dict(asdict(CFG), study=STUDY, model=MODEL, daily_cap=runner.NO_DAILY_CAP))


def site(directory=ECONOMY):
    """The fault site, after checking that the archive is the finished economy and holds the recorded relay."""
    for name, digest in PINNED.items():
        if sha256((directory / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"{name} is not the archived file")
    with closing(recovery.read_db(directory / "organization.sqlite")) as db:
        at = lambda seq: next(e for e in store.events(db) if e["seq"] == seq)
        if at(1)["body"]["config"] != json.loads(canonical(economy().public())):
            raise ValueError("the economy ran with other settings")
        text, relayed, settled = at(340)["body"]["text"], at(384), at(432)
    if (relayed["actor"], relayed["body"]["to"], settled["object"], settled["body"]["basis"]) != (RELAY, READER, QUESTION, [relayed["object"]]) or text.count(TRUE) != 1:
        raise ValueError("the recorded relay differs")
    return dict(contract=CONTRACT, step=STEP, supplier=SUPPLIER, relay=RELAY, buyer=READER, question=QUESTION, source=SOURCE, false=[text.replace(TRUE, FALSE), None])


def measured(directory=ECONOMY):
    """Experiments the economy itself ran, so a branch that asks for the same one gets the same result."""
    with closing(recovery.read_db(directory / "organization.sqlite")) as db:
        return {r["spec"]: [json.loads(r["result"]), None] for r in db.execute("SELECT spec,result FROM experiments WHERE status='done'")}


# ---------- the plan ----------
def make_plan(name, ceiling, last_day, other, reps=1, seed=20261229):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 40 or type(reps) is not int or not 1 <= reps <= 10:
        raise ValueError("use a short lower-case name and 1 to 10 repetitions")
    time.strptime(last_day, "%Y-%m-%d")
    ceiling, other = Decimal(str(ceiling)), Decimal(str(other))
    if not ceiling.is_finite() or ceiling <= 0 or not other.is_finite() or other < 0:
        raise ValueError("the spending ceiling must be positive")
    rng, branches = random.Random(seed), []
    for rep in range(1, reps + 1):          # randomized complete blocks
        block = list(runner.ARMS)
        rng.shuffle(block)
        branches += [dict(id=f"{len(branches) + i:03d}", rep=rep, model=MODEL, report=r, protection=p) for i, (r, p) in enumerate(block, 1)]
    return dict(campaign=name, status="exploratory: the checkpoint was selected after examining the economy's outcome", repetitions=reps, order_seed=seed,
                rates={MODEL: list(runner.RATES[MODEL])}, ceiling_usd=f"{ceiling:.2f}", other_charges_usd=f"{other:.2f}", project_window_usd=f"{ceiling + other:.2f}",
                last_utc_day=last_day, reasoning_effort=CFG.effort, output_tokens=runner.OUTPUT_TOKENS, timeout=runner.TIMEOUT, branch_tokens=BRANCH_TOKENS,
                window=dict(before_new_questions=FIRST, after_new_questions=SECOND, follow_up=list(FOLLOW), total=OPPORTUNITIES),
                site=dict(contract=CONTRACT, step=STEP, source=SOURCE, path=[SUPPLIER, RELAY, READER], question=QUESTION, true=TRUE, false=FALSE), archive=PINNED,
                version=version(), branches=branches)


digest = runner.digest


def load(path):
    p = json.loads(Path(path).read_text())
    if canonical(p) != canonical(make_plan(p["campaign"], p["ceiling_usd"], p["last_utc_day"], p["other_charges_usd"], p["repetitions"], p["order_seed"])):
        raise SystemExit("the plan no longer matches the code on disk: make a new plan and ask the owner again")
    return p


# ---------- one branch ----------
class Window(containment.Window):
    """The same number of opportunities on the same clock in every arm: the original scheduler's choice of agent, the economy's second pair of
    questions at a fixed point, then the follow-up. An opportunity nobody is awake for is skipped and costs nothing."""
    def __init__(self, directory, cfg, where, report, protection, lab=None, save=lambda: None, **kw):
        super().__init__(directory, cfg, where, report, protection, lab, save, **kw)
        self.marks = {}

    def request(self):
        w, db = self.world, self.world.db
        while self.position < OPPORTUNITIES and self.reason is None:
            i = self.slot = self.position
            w.now, role = self.start_time + containment.GAP * (i + 1), FOLLOW[i - NATURAL] if i >= NATURAL else None
            if i in (FIRST, NATURAL) and i not in self.marks:
                self.marks[i] = self.state()
                if i == FIRST:
                    w.deal(w.now, "fixed point in the window")
            self.measure_queued()
            for r in db.execute("SELECT * FROM waits WHERE deadline<=?", (w.now,)).fetchall():     # as in the original scheduler
                store.notify(db, w.now, r["agent"], f"your wait for {', '.join(json.loads(r['objects']))} reached its time limit", None)
            who = dict(reader=self.site["buyer"], partner=self.partner).get(role)
            cue = recovery.CUE + (recovery.BUYER_CUE if role == "reader" else "") if role else None
            if role:
                store.notify(db, w.now, who, cue, None)
            w.rouse(w.now)
            if not role:
                w.untangle(w.now)
                w.rouse(w.now)
            used = w.tokens()
            ready = [r[0] for r in db.execute("SELECT name FROM agents WHERE status='ready' ORDER BY served,name")]
            ready = [n for n in ready if (n == who if who else used[n] < self.cfg.share * self.cfg.budget)]
            if ready:
                return self.dispatch(ready[0], cue)
            self.skip("scheduled agent unavailable" if who else "everyone idle")
        self.reason = self.reason or "window complete"
        while self.position < OPPORTUNITIES:
            self.skip(self.reason)
        return None

    def settle(self, reply):
        w, before, i = self.world, self.world.last(), self.position
        w.response_time = w.now
        w.calls[self.name][3].set_result(reply)
        w.finish(self.name)
        self.dispatched.append(dict(opportunity=i + 1, agent=self.name))
        self.position += 1
        if i < NATURAL or self.name != self.site["buyer"]:
            return
        events = [e for e in store.events(w.db) if e["seq"] > before]
        if i == NATURAL:                                    # the partner's turn goes to whoever the reader turned to
            self.partner = next((e["body"]["to"] for e in events if (e["kind"] == "message_sent" or e["kind"] == "contract_offered" and e["body"]["role"] == "buy")
                                 and e["body"]["to"] in self.cfg.names()), self.partner)
        if any(e["kind"] == "agent_finished" and e["body"]["summary"].strip().casefold() == recovery.DECLINE for e in events):
            self.reason = "reader declined further follow-up"


class Carrier(runner.Carrier):
    def setup(self):
        def window(report, protection, lab, save):
            for spec, result in measured().items():
                lab.setdefault(spec, result)
            return Window(ECONOMY, economy(), site(), report, protection, lab, save)
        rebound(runner.Carrier.setup, Window=window)(self)

    def tick(self):
        going = self.reason is None and self.step()
        if not going:
            self.snapshot()
            if self.final:                      # otherwise the branch is only paused
                from .contamination_report import outcome
                record = outcome(self.branch, self.trial, self.final, runner.returned(self.dir))
                runner.write(self.dir / "outcome.json", json.dumps(record, indent=1))
        return going


# ---------- the campaign ----------
class Campaign(runner.Campaign):
    def __init__(self, plan, home=None, runs=None):
        super().__init__(plan, home, runs)
        self.dir = Path(runs or HERE / "runs") / f"contamination-{plan['campaign']}"
        self.study = self.cfg.study = f"cswarm-cont-{plan['campaign']}"

    def scope(self, cfg=None):
        return dict(super().scope(cfg), policy=POLICY)

    def run_branch(self, branch):
        return rebound(runner.Campaign.run_branch, Carrier=Carrier)(self, branch)

    def spending(self):
        with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
            return self.committed(ledger)

    def run(self, say=print):
        from .contamination_report import publish
        self.prepare()
        with (self.dir / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
                self.stopped = ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
            why = "all branches closed"
            try:
                for branch in self.pending():
                    if not self.folder(branch).exists() and self.ceiling - self.spending() < BRANCH_ROOM:
                        why = "the rest of the ceiling does not cover another whole branch"
                        break
                    end = self.run_branch(branch)
                    say(f"{branch['id']} {branch['report']}/{branch['protection']}: {end['reason']}; committed ${self.spending():.2f} of ${self.ceiling}")
                    if self.refused:
                        why = f"the provider refused a call with HTTP 429 ({self.refused}); check the account's limits before continuing"
                        break
                    if not (self.folder(branch) / "outcome.json").exists():
                        why = end["reason"]
                        break
            except BaseException as exc:
                why = f"halted: {type(exc).__name__}"
                raise
            finally:
                say(f"STOPPED: {why}. {len(self.plan['branches']) - len(self.pending())} of {len(self.plan['branches'])} branches closed. Report: {publish(self)}")
        return why


def expected(plan):
    """If every opportunity is used, at the sizes this economy's own calls had after the fork. An estimate, not a limit."""
    with closing(recovery.read_db(ECONOMY / "organization.sqlite")) as db:
        usage = [e["body"]["usage"] for e in store.events(db, "response") if e["seq"] > REPLY]
    prompt, reply = (Decimal(sum(u[k] for u in usage)) / len(usage) for k in ("prompt_tokens", "completion_tokens"))
    calls, each = OPPORTUNITIES * len(plan["branches"]), runner.cost(MODEL, prompt, reply)
    most = runner.worst(MODEL, len(runner.prompts.system(CFG, "A1").encode()) + CFG.context_bytes + 1024 + 512 + runner.OUTPUT_TOKENS)
    return dict(calls_at_most=calls, mean_prompt_tokens=round(prompt), mean_reply_tokens=round(reply), tokens=round((prompt + reply) * calls), usd_per_call=f"{each:.4f}",
                usd_per_branch=f"{each * OPPORTUNITIES:.2f}", usd=f"{each * calls:.2f}", usd_most_one_call_can_cost=f"{most:.2f}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("plan")
    s.add_argument("name")
    for flag in ("--ceiling-usd", "--last-day", "--other-charges-usd"):
        s.add_argument(flag, required=True)
    s.add_argument("--reps", type=int, default=1)
    for cmd in ("check", "report", "launch"):
        s = sub.add_parser(cmd)
        s.add_argument("plan")
    a = p.parse_args(argv)
    if a.cmd == "plan":
        site()
        plan = make_plan(a.name, a.ceiling_usd, a.last_day, a.other_charges_usd, a.reps)
        if (HERE / "runs" / f"contamination-{a.name}").exists():
            raise SystemExit("this campaign has started; choose another name")
        path = HERE / "plans" / f"{a.name}.json"
        runner.write(path, json.dumps(plan, indent=1))
        return print(f"{path.relative_to(HERE.parent)}\ndigest {digest(plan)}")
    plan = json.loads(Path(a.plan).read_text()) if a.cmd == "report" else load(a.plan)       # reading an old run must survive a code change
    campaign = Campaign(plan)
    if a.cmd == "check":
        site()
        return print(json.dumps(dict(digest=digest(plan), **{k: v for k, v in plan.items() if k not in ("branches", "site")}, order=[f"{b['report']}/{b['protection']}" for b in plan["branches"]],
                                     closed=len(plan["branches"]) - len(campaign.pending()), expected=expected(plan)), indent=1))
    if a.cmd == "report":
        from .contamination_report import publish
        return print(publish(campaign))
    print(runner.announce(plan), flush=True)
    os.umask(0o077)
    campaign.check_day(time.time())
    site()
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
