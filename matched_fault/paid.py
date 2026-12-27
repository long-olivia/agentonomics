"""One paid execution of the accurate arm on 2026-12-27 UTC. Operator commands only."""
import argparse
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

from continuous_swarm import install_grant, live as frozen, models
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import key, rebound
from contagion_pilot_v2.runtime import Using
from knowledge_pilot import paid as earlier
from research_swarm import live as provider
from . import __main__ as experiment
from .trial import SLOTS

CFG = experiment.ARMS["accurate"]
DAY = date(2026, 12, 27)
POLICY = "paid-k33-accurate-60c-v2"
CAP = Decimal("0.60")
PROJECT_LIMIT = Decimal("13.00")  # absolute two-UTC-day ceiling, as in the paid smoke test
INPUT, OUTPUT = Decimal("2.50"), Decimal("15.00")  # standard USD per million tokens
HOME, grant_path = frozen.HOME, frozen.grant_path


def ceiling():
    # Bound all tokens at uncached input price, then add the premium for every possible output token.
    return (CFG.budget * INPUT + len(SLOTS) * CFG.output_tokens * (OUTPUT - INPUT)) / 1_000_000


def version():
    files = [Path(__file__), Path(earlier.__file__)]
    parts = [experiment.version(), *(sha256(p.read_bytes()).hexdigest() for p in files)]
    return sha256(canonical(parts).encode()).hexdigest()


def scope(cfg):
    if cfg != CFG or ceiling() > CAP:
        raise ValueError("paid scope or maximum cost exceeds approval")
    return dict(rebound(frozen.scope, version=version, POLICY=POLICY)(cfg),
                utc_day=DAY.isoformat(), additional_usd=str(CAP), project_window_usd=str(PROJECT_LIMIT))


def acknowledged(now, project):
    return None


def check_day(now):
    if time.strftime("%Y-%m-%d", time.gmtime(now)) != DAY.isoformat():
        raise RuntimeError("paid window is closed")


def preconditions(ledger, cfg, now):
    check_day(now)
    scope(cfg)
    rebound(frozen.preconditions, version=version)(ledger, cfg, now)
    if ledger.execute("SELECT 1 FROM calls WHERE arm=?", (key(cfg),)).fetchone():
        raise RuntimeError("the accurate arm already has a reservation")


spent = rebound(earlier.spent, DOLLARS=PROJECT_LIMIT)


def monitor(org, now, acknowledged_cost=None):
    check_day(now)
    if spent(org, now) + CAP > PROJECT_LIMIT:
        raise RuntimeError("insufficient headroom under the two-day project ceiling")
    return earlier.tokens_today(org, now)


class Gate(models.Gate):
    started_paid_calls = False

    def _read_once(self):
        now = time.time()
        check_day(now)
        if self.started_paid_calls:
            spent(self.org, now)
            external = earlier.tokens_today(self.org, now)
        else:
            external = monitor(self.org, now)
        self.large = models.large_usage(self.org, now)
        return now, external

    def infer(self, body, trace=None):
        if (body["service_tier"] != "default" or body["model"] != CFG.model
                or body["max_completion_tokens"] != CFG.output_tokens):
            raise ValueError("unexpected paid request settings")
        check_day(time.time())
        self.started_paid_calls = True
        return super().infer(body, trace)


class Admit(frozen.Admit):
    def __call__(self, note):
        super().__call__(note)  # Reject unaccounted organization and model-group usage first.
        return 0  # The shared ledger already counts that usage; reserve against the original daily cap once.

    def room(self):
        return None  # paid inference; the shared ledger still enforces the original daily and lifetime limits


class Carrier(experiment.Carrier):
    setup = rebound(experiment.Carrier.setup, version=version)


def room(ledger, cfg, now):
    check_day(now)
    own = frozen.today(ledger, now)
    return dict(usable_today=max(0, min(cfg.budget, cfg.daily_cap - own)), maximum_additional_usd=str(ceiling()))


preflight = rebound(frozen.preflight, preconditions=preconditions, room=room,
                    acknowledged=acknowledged, live=Using(provider, monitor=monitor))
run = rebound(frozen.run, RUNS=experiment.HERE / "runs", Engine=Carrier, Admit=Admit, scope=scope,
              models=Using(models, Gate=Gate), preconditions=preconditions, acknowledged=acknowledged)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["grant"]:
        if "--accept-60-cent-cap" not in argv:
            raise SystemExit("paid grant requires --accept-60-cent-cap")
        args = [a for a in argv[1:] if a != "--accept-60-cent-cap"]
        installer = rebound(install_grant.main, live=sys.modules[__name__], settings=lambda a: CFG, study_arguments=lambda p: None)
        return installer(args)
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    for cmd in ("check", "preflight", "run"):
        parser = sub.add_parser(cmd)
        if cmd == "run":
            parser.add_argument("--live", required=True, action="store_true")
    launch = sub.add_parser("launch", help="operator: check, install the scoped grant, then run once")
    launch.add_argument("--approved-version", required=True)
    launch.add_argument("--verified-operator-checks", action="store_true", required=True,
                        help="attest eligibility, data sharing, balance, large-group allowance and exclusive API use")
    args = p.parse_args(argv)
    cmd = args.cmd
    if cmd == "check":
        print(json.dumps(dict(study=CFG.study, config=CFG.digest(), version=version(), policy=POLICY,
                              utc_day=DAY.isoformat(), maximum_usd=str(ceiling())), indent=2))
    elif cmd in ("preflight", "launch"):
        if cmd == "launch" and args.approved_version != version():
            raise SystemExit("approved version differs; no live action taken")
        say = lambda s: print(s.replace("no cost beyond the verified December 25 amount", "two-day project ceiling and run headroom"))
        check_day(time.time())
        if not preflight(CFG, say=say):
            raise SystemExit(1)
        if cmd == "launch":
            main(["grant", "--accept-60-cent-cap", "--approved-version", args.approved_version,
                  "--approved-config", CFG.digest(), "--eligibility-verified", "--sharing-verified",
                  "--balance-verified", "--large-group-allowance-verified", "--no-other-api-use"])
            main(["run", "--live"])
    else:
        print(json.dumps(run(CFG), indent=2))


if __name__ == "__main__":
    main()
