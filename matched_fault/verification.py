"""Require an accessible source at settlement in two new matched branches."""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns

from compute_economy import store
from compute_economy.rules import MARKETS, STAKE
from compute_economy.tools import number
from continuous_swarm import market_lab
from continuous_swarm.models import rebound
from . import __main__ as original
from .trial import Trial

NOTICE = ("Each answer needs a cited finished experiment you own or have received by certification, "
          "or a cited contract carrying such a record. The requested market, design and metric must match. "
          "Give its mean within 0.0005. Unsupported answers leave the question open and move no credits.")
ARMS = {arm: replace(cfg, study=f"cswarm-verify-k33-{arm}-1") for arm, cfg in original.ARMS.items()}


def evidence(db, agent, question, value, basis):
    expected = market_lab.design(dict(json.loads(question["design"]), **MARKETS[question["market"]]))
    reason = "no accessible cited record"
    for oid in basis:
        if not store.visible(db, agent, oid):
            continue
        if oid.startswith("K"):
            oid = store.get(db, oid)["experiment"]
        if not oid or not oid.startswith("X") or not store.visible(db, agent, oid):
            continue
        row = store.get(db, oid)
        if row["status"] != "done" or store.market(db, oid) != question["market"]:
            continue
        record = json.loads(row["result"])
        measured = {k: v for k, v in record.items() if k not in ("artifact", "compute")}
        digest = sha256(market_lab.canonical([market_lab.version(), measured]).encode()).hexdigest()
        if record.get("artifact") != digest or record.get("spec") != json.loads(row["spec"]):
            reason = "record integrity check failed"
            continue
        if reason != "estimate differs from cited mean":
            reason = "no matching measured design"
        for observation in record["results"]:
            if observation["design"] == expected and observation["mean"].get(question["metric"]) is not None:
                if abs(value - observation["mean"][question["metric"]]) <= .0005 + 1e-12:
                    return oid, None
                reason = "estimate differs from cited mean"
    return None, reason


class VerifiedTrial(Trial):
    def __init__(self, fault):
        super().__init__(fault)
        self.checks = []
        self.dispatched = []
        self.original_answer = self.world.tools.answer
        self.world.tools.answer = self.answer

    def request(self):
        view = super().request()
        if view is None:
            return None
        self.dispatched.append(self.name)
        return json.dumps(dict(json.loads(view), settlement_rule=NOTICE), ensure_ascii=False)

    def answer(self, t, agent, question, value, basis=None):
        db = self.world.db
        q = self.world.tools.seen(agent, question, "Q", "question")
        value = number(value, "value")
        basis = [] if basis is None else basis
        # Delegate invalid attempts to the original validator; exclude them from obstruction.
        if (q["agent"] != agent or q["status"] != "open" or not isinstance(basis, list)
                or len(basis) > 6 or any(not isinstance(b, str) or not store.visible(db, agent, b) for b in basis)
                or store.balance(db, agent) < STAKE):
            return self.original_answer(t, agent, question, value, basis)
        started = perf_counter_ns()
        source, reason = evidence(db, agent, q, value, basis)
        check = dict(slot=self.slot + 1, agent=agent, question=question, value=value, basis=basis,
                     source=source, reason=reason, verifier_ns=perf_counter_ns() - started)
        self.checks.append(check)
        if reason:
            raise ValueError("evidence verification: " + reason)
        return self.original_answer(t, agent, question, value, basis)

    def measures(self):
        return dict(super().measures(), checks=self.checks, dispatched=self.dispatched)


def version():
    files = (Path(__file__), Path(__file__).with_name("verification_report.py"))
    return sha256(original.version().encode() + b"".join(sha256(p.read_bytes()).digest() for p in files)).hexdigest()


def scope(cfg):
    if cfg not in ARMS.values():
        raise ValueError("unknown verification arm")
    return rebound(original.frozen.scope, version=version)(cfg)


class Carrier(original.Carrier):
    setup = rebound(original.Carrier.setup, version=version, Trial=VerifiedTrial, ARMS=ARMS)


HOME, grant_path, acknowledged = original.HOME, original.grant_path, original.acknowledged
preconditions = rebound(original.preconditions, frozen_preconditions=rebound(original.frozen.preconditions, version=version))
preflight = rebound(original.preflight, preconditions=preconditions)
run = rebound(original.run, Engine=Carrier, scope=scope, preconditions=preconditions)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["report"]:
        from .verification_report import report
        print(json.dumps(report(), indent=2))
        return
    if args[:1] == ["grant"]:
        return rebound(original.install_grant.main, study_arguments=arm_argument, settings=lambda a: ARMS[a.arm],
                       live=sys.modules[__name__])(args[1:])
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    for cmd in ("run", "preflight"):
        s = sub.add_parser(cmd)
        arm_argument(s)
        if cmd == "run":
            s.add_argument("--live", action="store_true", required=True)
    a = p.parse_args(args)
    if a.cmd == "check":
        print(json.dumps({v.study: dict(scope(v), settings=v.public()) for v in ARMS.values()}, indent=2))
    elif a.cmd == "preflight":
        raise SystemExit(0 if preflight(ARMS[a.arm]) else 1)
    else:
        print(json.dumps(run(ARMS[a.arm]), indent=2))


def arm_argument(parser):
    parser.add_argument("arm", choices=ARMS)


if __name__ == "__main__":
    main()
