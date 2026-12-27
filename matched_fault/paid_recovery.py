"""December 27 UTC paid admission for the matched recovery continuations. One arm per command; operator launches only.

The schedule, prompts, metrics, leftover token budget and single-use rule are those of recovery.py, unchanged."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import time

from continuous_swarm import install_grant
from continuous_swarm.models import rebound
from continuous_swarm.store import append
from . import paid, recovery, verification
from .recovery_readout import __file__ as READOUT

POLICY = "paid-verify-k33-recovery-60c-v1"


class Paid:
    """One arm's endpoint under the existing paid rules. Also the interface the operator installer expects."""
    HOME, grant_path, acknowledged = paid.HOME, staticmethod(paid.grant_path), staticmethod(paid.acknowledged)

    def __init__(self, endpoint):
        self.endpoint, self.cfg = endpoint, endpoint.cfg
        self.ceiling = rebound(paid.ceiling, CFG=self.cfg, SLOTS=recovery.ROLES)
        # Hashing the readout fixes the analysis before either arm runs.
        self.version = recovery.digest([endpoint.version, paid.version(), *(
            sha256(Path(f).read_bytes()).hexdigest() for f in (__file__, READOUT))])

    def scope(self, cfg):
        frozen = self.endpoint.scope(cfg)
        if self.ceiling() > paid.CAP:
            raise ValueError("maximum recovery cost exceeds the approved cap")
        return dict(frozen, version=self.version, policy=POLICY, recovery_version=self.endpoint.version,
                    utc_day=paid.DAY.isoformat(), additional_usd=str(paid.CAP), maximum_usd=str(self.ceiling()),
                    project_window_usd=str(paid.PROJECT_LIMIT))

    def preconditions(self, ledger, cfg, now):
        paid.check_day(now)
        self.scope(cfg)
        self.endpoint.preconditions(ledger, cfg, now)

    def engine(self):
        scope = self.scope

        class Carrier(recovery.carrier(self.endpoint)):
            def setup(self):
                super().setup()
                # Keep recovery.py's scientific identity in the ledger; record the paid admission separately.
                append(self.db, self.clock(), "admission_policy", None, scope(self.cfg))
        return Carrier

    def preflight(self):
        say = lambda s: print(s.replace("no cost beyond the verified December 25 amount", "two-day project ceiling and run headroom"))
        return rebound(paid.preflight, preconditions=self.preconditions, room=rebound(paid.room, ceiling=self.ceiling))(
            self.cfg, home=self.HOME, say=say)

    def grant(self, version):
        rebound(install_grant.main, live=self, settings=lambda a: self.cfg, study_arguments=lambda p: None)([
            "--approved-version", version, "--approved-config", self.cfg.digest(), "--eligibility-verified", "--sharing-verified",
            "--balance-verified", "--large-group-allowance-verified", "--no-other-api-use"])

    def run(self, **kw):
        return rebound(paid.run, Engine=self.engine(), scope=self.scope, preconditions=self.preconditions)(
            self.cfg, home=self.HOME, **kw)


def load(arm):
    with closing(recovery.read_db(paid.HOME / "live.sqlite")) as ledger:
        return Paid(recovery.Endpoint(arm, ledger))


def main(argv=None, load=load):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    for cmd in ("check", "launch"):
        s = sub.add_parser(cmd)
        s.add_argument("arm", choices=verification.ARMS)
    s.add_argument("--approved-version", required=True)
    s.add_argument("--verified-operator-checks", action="store_true", required=True,
                   help="attest eligibility, data sharing, balance, large-group allowance and exclusive API use")
    a = p.parse_args(argv)
    arm = load(a.arm)
    if a.cmd == "check":
        print(json.dumps(dict(study=arm.cfg.study, config=arm.cfg.digest(), version=arm.version, policy=POLICY, utc_day=paid.DAY.isoformat(),
                              token_limit=arm.cfg.budget, call_limit=len(recovery.ROLES), maximum_usd=str(arm.ceiling())), indent=2))
        return
    if a.approved_version != arm.version:
        raise SystemExit("approved version differs; no live action taken")
    paid.check_day(time.time())
    if not arm.preflight():
        raise SystemExit(1)
    arm.grant(a.approved_version)
    print(json.dumps(arm.run(), indent=2))


if __name__ == "__main__":
    main()
