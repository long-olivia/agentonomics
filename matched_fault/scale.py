"""Ten agents, in two separately approved stages with a review between them.

  1. one new GPT-6.3 Astra economy. It ends with a report of its structure and of every delivery where a false report could enter. No fault, no arm.
  2. three verification policies under a true and a false report, forked from one delivery inside that economy. Needs its own plan, ceiling and approval.

  python3 -B -m matched_fault.scale plan-economy NAME --ceiling-usd N --other-charges-usd N --last-day YYYY-MM-DD              offline
  python3 -B -m matched_fault.scale plan-faults NAME --economy PLAN --ceiling-usd N --other-charges-usd N --last-day ...      offline, after stage 1
  python3 -B -m matched_fault.scale check PLAN                                                                              offline
  python3 -B -m matched_fault.scale launch PLAN                                                                             operator only, billed; also resumes
  python3 -B -m matched_fault.scale report PLAN                                                                             offline

Stage 1's plan fixes the hashes of the verification policies and the site rule, the arms and their order. Stage 2 is refused if any of them changed after
that. Runner, receipts, billing checks, fork and universal rule are the existing ones. New here: ten agents (scale_world.py, scale_bank.py), the site rule,
the selective rule and an uncut window (scale_policy.py), and the measures (scale_report.py)."""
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

from compute_economy import store
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import rebound
from . import contamination, formation, recovery, scale_policy as policy, scale_site as site_rule
from .scale_world import AGENTS, CFG, HERE, Economy, Fork, runner, score, settings

MODEL, POLICY, ARM_TOKENS = "gpt-6.3-astra", "paid-economy-scale-v1", 1_500_000
ROOM = Decimal("9.50")                  # money that must be free before an arm starts, so that none should stop half-way
SOURCES = ("scale.py", "scale_world.py", "scale_site.py", "scale_policy.py", "scale_report.py", "scale_bank.py", "scale_bank.json", "scale_key.json")
FROZEN = ("scale_policy.py", "scale_site.py", "verification.py", "containment.py")          # what an approval of the first stage also fixes for the second
EVIDENCE = ("branches/000/organization.sqlite", "branches/000/outcome.json", "selection.json")
ECONOMY, FAULTS = "economy only", "fault campaign"
ARMS = tuple((r, p) for r in ("accurate", "incorrect") for p in policy.POLICIES)


def version():
    return sha256(canonical([contamination.version(), *(sha256((HERE / f).read_bytes()).hexdigest() for f in SOURCES)]).encode()).hexdigest()


def frozen():
    """What the second stage will do, fixed before the first one runs."""
    return dict(files={f: sha256((HERE / f).read_bytes()).hexdigest() for f in FROZEN}, criteria=[list(c) for c in site_rule.CRITERIA], rules=dict(policy.NOTICES), branch_tokens=ARM_TOKENS,
                window=dict(before_new_questions=policy.BEFORE, most_calls=policy.CALLS, most_opportunities=policy.SLOTS))


# ---------- the plans ----------
def common(name, stage, ceiling, last_day, other):
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 40:
        raise ValueError("use a short lower-case name")
    time.strptime(last_day, "%Y-%m-%d")
    ceiling, other = Decimal(str(ceiling)), Decimal(str(other))
    if not ceiling.is_finite() or not other.is_finite() or ceiling <= 0 or other < 0:
        raise ValueError("the ceiling must be positive")
    return dict(campaign=name, stage=stage, agents=AGENTS, rates={MODEL: list(runner.RATES[MODEL])}, ceiling_usd=f"{ceiling:.2f}", other_charges_usd=f"{other:.2f}",
                project_window_usd=f"{ceiling + other:.2f}", last_utc_day=last_day, reasoning_effort=CFG.effort, output_tokens=CFG.output_tokens, timeout=CFG.timeout,
                branch_tokens=ARM_TOKENS, version=version())


def plan_economy(name, ceiling, last_day, other, seed=20261230):
    """One branch, the economy. The arms are listed so that their order is fixed now; nothing in this plan can run them."""
    p, order = common(name, ECONOMY, ceiling, last_day, other), list(ARMS)
    random.Random(seed).shuffle(order)
    return dict(p, formation_usd=p["ceiling_usd"], formation_tokens=settings("cswarm-x", MODEL).budget, order_seed=seed, branches=[dict(id="000", kind="formation", model=MODEL)],
                later=dict(frozen(), status="not part of this plan; needs a review, a plan and an approval of its own",
                           arms=[dict(id=f"{i:03d}", kind="containment", rep=1, model=MODEL, report=r, protection=q) for i, (r, q) in enumerate(order, 1)]))


def plan_faults(name, economy, ceiling, last_day, other, runs=None):
    """``economy`` is the first stage's plan. It must have ended with a site, and the policies and site rule must be the ones it fixed."""
    first = Campaign(economy, runs=runs)
    if economy.get("stage") != ECONOMY or not first.ended() or not (first.dir / "selection.json").exists():
        raise SystemExit("the economy has not finished; there is nothing to fork")
    if any(economy["later"][k] != v for k, v in json.loads(json.dumps(frozen())).items()):
        raise SystemExit("a verification policy or the site rule changed after the economy's plan was made")
    if not first.site():
        raise SystemExit("no delivery qualifies, so there is no fault campaign to plan")
    return dict(common(name, FAULTS, ceiling, last_day, other), economy=dict(plan=economy, files={f: sha256((first.dir / f).read_bytes()).hexdigest() for f in EVIDENCE}),
                branches=economy["later"]["arms"])


digest = runner.digest


def remake(p, runs=None):
    if p.get("stage") == ECONOMY:
        return plan_economy(p["campaign"], p["ceiling_usd"], p["last_utc_day"], p["other_charges_usd"], p["order_seed"])
    return plan_faults(p["campaign"], p["economy"]["plan"], p["ceiling_usd"], p["last_utc_day"], p["other_charges_usd"], runs)


def load(path, runs=None):
    p = json.loads(Path(path).read_text())
    if canonical(p) != canonical(remake(p, runs)):
        raise SystemExit("the plan no longer matches the code or records on disk: make a new plan and ask the owner again")
    return p


# ---------- one arm, on the existing reservation, receipt and resume path ----------
class Carrier(runner.Carrier):
    def setup(self):
        c = self.campaign

        def window(report, protection, lab, save):
            for spec, result in c.measured().items():
                lab.setdefault(spec, result)
            return policy.Window(c.folder(c.first), c.economy, c.site(), report, protection, Fork, lab, save)
        rebound(runner.Carrier.setup, Window=window, CFG=c.economy)(self)

    def tick(self):
        going = self.reason is None and self.step()
        if not going:
            self.snapshot()
            if self.final:                      # otherwise the arm is only paused
                from .scale_report import outcome
                runner.write(self.dir / "outcome.json", json.dumps(outcome(self.branch, self.trial, self.final, runner.returned(self.dir)), indent=1))
        return going


# ---------- either stage ----------
class Campaign(formation.Campaign):
    """Stage 1 owns the economy. Stage 2 only reads it, from the first stage's folder, and has its own ledger scope, ceiling and grant."""
    def __init__(self, plan, home=None, runs=None):
        self.forming, runs = plan["stage"] == ECONOMY, Path(runs or HERE / "runs")
        super().__init__(plan if self.forming else dict(plan, formation_usd="0", formation_tokens=0), home, runs)
        self.plan, self.dir = plan, runs / f"scale-{plan['campaign']}"
        self.study = self.cfg.study = f"cswarm-scale-{plan['campaign']}"
        self.cfg.agents = AGENTS
        self.cfg.budget = plan["formation_tokens"] if self.forming else plan["branch_tokens"] * len(plan["branches"])
        self.source = self if self.forming else Campaign(plan["economy"]["plan"], home, runs)
        self.first = plan["branches"][0] if self.forming else self.source.first
        self.economy = self.source.config(self.first)

    def config(self, branch):
        if branch["kind"] == "formation":
            return settings(f"{self.study}-economy", branch["model"])
        return replace(settings(f"{self.study}-{branch['id']}", branch["model"]), budget=self.plan["branch_tokens"], concurrency=1, share=1.)

    def folder(self, branch):
        return super().folder(branch) if self.forming or branch["kind"] != "formation" else self.source.folder(branch)

    def scope(self, cfg=None):
        return dict(super().scope(cfg), policy=POLICY, stage=self.plan["stage"])

    def selection(self):
        """Made once, from the finished economy, by the first stage. The second can only read it."""
        path = self.source.dir / "selection.json"
        if not path.exists():
            if not self.forming:
                raise RuntimeError("the first stage left no selection")
            end = self.ended()
            found = site_rule.choose(self.folder(self.first), self.economy, score, Fork) if end["reason"] in formation.ENDED else dict(
                site=None, deliveries=[], why=f"the economy did not end normally: {end['reason']}")
            runner.write(path, json.dumps(found, indent=1))
        return json.loads(path.read_text())

    def pending(self):
        """The first stage never has anything left once its economy has ended, whatever the site rule finds."""
        return ([] if self.ended() else [self.first]) if self.forming else runner.Campaign.pending(self)

    def run_branch(self, branch):
        return rebound(runner.Campaign.run_branch, Carrier=Economy if self.forming else Carrier)(self, branch)

    def spending(self):
        with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
            return self.committed(ledger)

    def run(self, say=print):
        from .scale_report import publish
        self.prepare()
        with (self.dir / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with closing(recovery.read_db(self.HOME / "live.sqlite")) as ledger:
                self.stopped = ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
            why = "the economy has ended; review its report before planning any fault" if self.forming else "all planned work is done"
            try:
                while todo := self.pending():
                    branch, first = todo[0], self.forming
                    if not first and not self.folder(branch).exists() and self.ceiling - self.spending() < ROOM:
                        why = "the rest of the ceiling does not cover another whole arm"
                        break
                    end = self.form() if first else self.run_branch(branch)
                    say(f"{branch['id']} {'economy' if first else branch['report'] + '/' + branch['protection']}: {end['reason']}; committed ${self.spending():.2f} of ${self.ceiling}")
                    if first and self.ended():
                        s = self.selection()
                        n = sum(all(d["criteria"][k] for k, _ in site_rule.CRITERIA) for d in s["deliveries"])
                        say(f"Qualifying deliveries: {n} of {len(s['deliveries'])}." + (" The rule takes the earliest: {contract}, {supplier} to {buyer}, downstream {owner} {question}.".format(**s["site"]) if s["site"] else "")
                            + " No fault was injected.")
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
                say(f"STOPPED: {why}. Report: {publish(self)}")
        return why


def expected():
    """From the recorded Astra calls: Stage 2's economy, doubled, and the relay study's price per call. Estimates, not limits.

    Calls per arm, for ten agents: 12 to finish the first questions and 64 for the next ones (6 and 32 in the five-agent economy), and one last look by each
    agent. The universal rule is given 30% more and the selective rule 15% more; both are guesses."""
    with closing(recovery.read_db(contamination.ECONOMY / "organization.sqlite")) as db:
        five = [e["body"]["usage"] for e in store.events(db, "response")]
    relay = [r["response"]["usage"] for d in sorted((HERE / "runs/contamination-relay1/branches").glob("0*")) for r in runner.returned(d)]
    usd = lambda us: sum(runner.cost(MODEL, u["prompt_tokens"], u["completion_tokens"]) for u in us)
    economy, each = 2 * usd(five), usd(relay) / len(relay)
    calls = dict(none=86, selective=99, universal=112)
    arms = {p: each * n for p, n in calls.items()}
    most = runner.worst(MODEL, 6000 + CFG.context_bytes + 512 + CFG.output_tokens)
    return dict(economy_usd=f"{economy:.2f}", usd_per_call=f"{each:.4f}", calls_per_arm=calls, usd_per_arm={p: f"{v:.2f}" for p, v in arms.items()}, six_arms_usd=f"{2 * sum(arms.values()):.2f}",
                total_usd=f"{economy + 2 * sum(arms.values()):.2f}", if_no_delivery_qualifies_usd=f"{economy:.2f}", arm_at_the_call_limit_usd=f"{each * policy.CALLS:.2f}", usd_most_one_call_can_cost=f"{most:.2f}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for cmd in ("plan-economy", "plan-faults"):
        s = sub.add_parser(cmd)
        s.add_argument("name")
        for flag in ("--ceiling-usd", "--last-day", "--other-charges-usd", *(["--economy"] if cmd == "plan-faults" else [])):
            s.add_argument(flag, required=True)
    for cmd in ("check", "report", "launch"):
        s = sub.add_parser(cmd)
        s.add_argument("plan")
    a = p.parse_args(argv)
    if a.cmd.startswith("plan-"):
        rest = a.ceiling_usd, a.last_day, a.other_charges_usd
        plan = plan_economy(a.name, *rest) if a.cmd == "plan-economy" else plan_faults(a.name, json.loads(Path(a.economy).read_text()), *rest)
        if (HERE / "runs" / f"scale-{a.name}").exists():
            raise SystemExit("this campaign has started; choose another name")
        path = HERE / "plans" / f"{a.name}.json"
        runner.write(path, json.dumps(plan, indent=1))
        return print(f"{path.relative_to(HERE.parent)}\ndigest {digest(plan)}")
    plan = json.loads(Path(a.plan).read_text()) if a.cmd == "report" else load(a.plan)       # reading an old run must survive a code change
    campaign = Campaign(plan)
    if a.cmd == "check":
        return print(json.dumps(dict(digest=digest(plan), **{k: v for k, v in plan.items() if k not in ("branches", "later", "economy")}, runs=[b["kind"] if campaign.forming else f"{b['report']}/{b['protection']}" for b in plan["branches"]],
                                     fixed_for_later=plan["later"]["files"] if campaign.forming else None, economy=campaign.ended() or "not finished",
                                     expected={k: v for k, v in expected().items() if not campaign.forming or k in ("economy_usd", "usd_per_call", "usd_most_one_call_can_cost")}), indent=1))
    if a.cmd == "report":
        from .scale_report import publish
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
        print("Stopping after the calls in progress. Pressing Ctrl-C again abandons them; while an economy is forming, that ends it for good.", flush=True)
    signal.signal(signal.SIGINT, pause)
    campaign.run()


if __name__ == "__main__":
    main()
