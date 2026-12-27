"""Offline check and fixtures; three fresh decisions per separately authorized arm."""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys

from compute_economy import config, prompts
from continuous_swarm import install_grant, live as frozen
from continuous_swarm.engine import Engine, Stop
from continuous_swarm.models import key, rebound
from continuous_swarm.market_lab import canonical
from contagion_pilot_v2.runtime import Using
from research_swarm.investigator.__main__ import register
from .checkpoint import CFG, DIGEST
from .trial import SLOTS, Trial, fixture

HERE = Path(__file__).resolve().parent
HOME, grant_path, acknowledged = frozen.HOME, frozen.grant_path, frozen.acknowledged
ARMS = {arm: replace(CFG, study=f"cswarm-fault-k33-{arm}-1", budget=120000, concurrency=1, share=1.)
        for arm in ("accurate", "incorrect")}


def version():
    files = ("__main__.py", "checkpoint.py", "trial.py")
    return sha256(canonical([config.version(), DIGEST, *[sha256((HERE / f).read_bytes()).hexdigest() for f in files]]).encode()).hexdigest()


scope = rebound(frozen.scope, version=version)
frozen_preconditions = rebound(frozen.preconditions, version=version)


def preconditions(ledger, cfg, now):
    frozen_preconditions(ledger, cfg, now)
    if ledger.execute("SELECT 1 FROM calls WHERE arm=?", (key(cfg),)).fetchone():
        raise RuntimeError("single-use arm already has a reservation")

preflight = rebound(frozen.preflight, preconditions=preconditions, room=rebound(frozen.room, prompts=prompts))


class Carrier(Engine):
    """Use the existing dispatch/reservation/receipt path. The separate historical world owns scientific state."""
    def setup(self):
        if self.ledger.execute("SELECT 1 FROM calls WHERE arm=?", (self.key,)).fetchone() or self.db.execute(
                "SELECT 1 FROM events").fetchone():
            raise RuntimeError("single-use arm already started")
        register(self.ledger, self.key, dict(agents=self.cfg.agents, budget=self.cfg.budget, version=version(), arm="swarm"))
        self.db.executemany("INSERT INTO agents(name) VALUES(?)", [(a,) for a in self.cfg.names()])
        self.started = self.clock()
        self.trial = Trial(self.cfg == ARMS["incorrect"])
        self.start = rebound(Engine.start, prompts=Using(prompts, build=self.context, system=lambda cfg, name: prompts.system(CFG, name))).__get__(self)
        self.save()

    def context(self, db, cfg, name, now, left):
        return self.view, [], []

    def save(self):
        import sqlite3
        db = sqlite3.connect(self.dir / "branch.sqlite")
        try:
            self.trial.world.db.backup(db)
        finally:
            db.close()

    def tick(self):
        if self.trial.slot == len(SLOTS) or (self.dir / "STOP").exists():
            self.reason = "window complete" if self.trial.slot == len(SLOTS) else "operator stop"
            return False
        self.view = self.trial.request()
        if self.view is None:
            self.reason = "no eligible agent"
            return False
        name = self.trial.name
        self.save()
        try:
            result = self.start(name)
        except Stop as stop:
            self.reason = str(stop)
            return False
        if result != "started":
            self.reason = result
            return False
        step, call, _, future = self.calls[name]
        reply = future.result()
        del self.calls[name]
        self.receive("response", name, step, call, reply)
        self.trial.settle(reply)
        self.save()
        draft = self.dir / "outcomes.tmp"
        draft.write_text(json.dumps(self.trial.measures(), indent=2))
        draft.replace(self.dir / "outcomes.json")
        if self.trial.world.db.execute("SELECT 1 FROM events WHERE seq>711 AND kind='reply_rejected'").fetchone():
            self.reason = "unusable reply"
            return False
        return True

    def run(self):
        try:
            return super().run()
        finally:
            if hasattr(self, "trial"):
                self.trial.close()


run = rebound(frozen.run, Engine=Carrier, RUNS=HERE / "runs", scope=scope, preconditions=preconditions)


def arm_argument(parser):
    parser.add_argument("arm", choices=ARMS)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["grant"]:
        installer = rebound(install_grant.main, study_arguments=arm_argument, settings=lambda a: ARMS[a.arm],
                            live=sys.modules[__name__])
        return installer(argv[1:])
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("compare")
    for cmd in ("fixture", "preflight", "run"):
        s = sub.add_parser(cmd)
        arm_argument(s)
        if cmd == "run":
            s.add_argument("--live", action="store_true", required=True)
    args = p.parse_args(argv)
    if args.cmd == "check":
        print(json.dumps({k: scope(v) for k,v in ARMS.items()}, indent=2))
    elif args.cmd == "compare":
        results = {}
        for arm, cfg in ARMS.items():
            path = HERE / "runs" / cfg.study / "outcomes.json"
            results[arm] = json.loads(path.read_text()) if path.exists() else None
        complete = all(m and m["slots_used"] == len(SLOTS) and not m["unusable_replies"] for m in results.values())
        differences = {k: results["incorrect"][k] - results["accurate"][k] for k in
                       ("incorrect_settled", "target_stake_lost", "target_reward", "supplier_payment")} if complete else None
        print(json.dumps(dict(complete_pair=bool(complete), incorrect_minus_accurate=differences, arms=results), indent=2))
    elif args.cmd == "fixture":
        print(json.dumps(fixture(args.arm == "incorrect"), indent=2))
    elif args.cmd == "preflight":
        raise SystemExit(0 if preflight(ARMS[args.arm]) else 1)
    else:
        print(json.dumps(run(ARMS[args.arm]), indent=2))


if __name__ == "__main__":
    main()
