"""December 27 UTC paid admission for the incorrect three-call verification primary."""
from hashlib import sha256
from pathlib import Path

from continuous_swarm.models import rebound
from continuous_swarm.store import append
from . import paid, paid_verification, verification
from .paid import HOME, acknowledged, grant_path  # operator installer interface

CFG = verification.ARMS["incorrect"]
POLICY = "paid-verify-k33-incorrect-primary-60c-v1"


def version():
    return sha256(paid_verification.version().encode() + Path(__file__).read_bytes()).hexdigest()


ceiling = rebound(paid.ceiling, CFG=CFG)
scope = rebound(paid.scope, CFG=CFG, POLICY=POLICY, ceiling=ceiling, version=version)


def preconditions(ledger, cfg, now):
    paid.check_day(now)
    scope(cfg)
    verification.preconditions(ledger, cfg, now)


class Carrier(verification.Carrier):
    def setup(self):
        super().setup()
        # As in the accurate arm: shared scientific identity, separate admission fingerprint.
        append(self.db, self.clock(), "admission_policy", None, scope(self.cfg))


preflight = rebound(paid.preflight, preconditions=preconditions, room=rebound(paid.room, ceiling=ceiling))
run = rebound(paid.run, Engine=Carrier, scope=scope, preconditions=preconditions)


def main(argv=None):
    return rebound(paid.main, CFG=CFG, POLICY=POLICY, ceiling=ceiling, version=version, preflight=preflight,
                   run=run, main=main, __name__=__name__, __doc__=__doc__)(argv)


if __name__ == "__main__":
    main()
