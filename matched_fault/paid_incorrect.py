"""Incorrect K3.3 delivery, using the accurate arm's frozen paid admission rules."""
from hashlib import sha256
from pathlib import Path

from continuous_swarm.models import rebound

from . import paid
from .paid import HOME, acknowledged, grant_path  # operator installer interface

CFG = paid.experiment.ARMS["incorrect"]
POLICY = "paid-k33-incorrect-60c-v1"


def version():
    return sha256((paid.version() + sha256(Path(__file__).read_bytes()).hexdigest()).encode()).hexdigest()


ceiling = rebound(paid.ceiling, CFG=CFG)
scope = rebound(paid.scope, CFG=CFG, POLICY=POLICY, ceiling=ceiling, version=version)


def preconditions(ledger, cfg, now):
    paid.check_day(now)
    scope(cfg)
    rebound(paid.frozen.preconditions, version=version)(ledger, cfg, now)
    if ledger.execute("SELECT 1 FROM calls WHERE arm=?", (paid.key(cfg),)).fetchone():
        raise RuntimeError("the incorrect arm already has a reservation")


class Carrier(paid.experiment.Carrier):
    setup = rebound(paid.experiment.Carrier.setup, version=version)


preflight = rebound(paid.preflight, preconditions=preconditions, room=rebound(paid.room, ceiling=ceiling))
run = rebound(paid.run, Engine=Carrier, scope=scope, preconditions=preconditions)


def main(argv=None):
    # Bind recursive grant/run dispatch and the operator installer's module to this arm.
    cli = rebound(paid.main, CFG=CFG, POLICY=POLICY, ceiling=ceiling, version=version,
                  preflight=preflight, run=run, main=main, __name__=__name__, __doc__=__doc__)
    return cli(argv)


if __name__ == "__main__":
    main()
