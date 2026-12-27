"""The ten-call smoke test, paid, so that it can run today. Asked for and approved by the owner in chat on December 27, 2026 UTC.

Same study, prompts, limits, early stop and verdict as ``v2``. Only the billing rules differ (policy ``owner-paid-smoke-13usd-v1``): the free-token limit
does not pause it, and it halts once the project's charges for today and yesterday pass $13. About $8.00 of that is the two earlier runs; ten calls at
their largest add $3.86. Kept: the study's 420,000 tokens, the stop on use the ledger cannot explain, grants, locks and no retries. It cannot run the pilot.

  python3 -m knowledge_pilot.smoke_now check | preflight | grant --charges-accepted [FLAGS] | run --live"""
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
import time

from contagion_pilot_v2.runtime import Using
from continuous_swarm import install_grant, live as v1, models
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import rebound
from research_swarm import live as provider
from . import paid, v2

POLICY, DOLLARS, CFG = "owner-paid-smoke-13usd-v1", Decimal(13), v2.STUDIES["smoke"]
HOME, grant_path, acknowledged, preconditions = v2.HOME, v2.grant_path, v2.acknowledged, v2.preconditions


def version():
    return sha256(canonical([v2.version(), sha256(Path(__file__).read_bytes()).hexdigest()]).encode()).hexdigest()


scope = rebound(v1.scope, version=version, POLICY=POLICY)
spent = rebound(paid.spent, DOLLARS=DOLLARS)
monitor = rebound(paid.monitor, spent=spent)
room = rebound(paid.room, DOLLARS=DOLLARS)


class Gate(paid.Gate):
    _read_once = rebound(paid.Gate._read_once, spent=spent)


class Admit(v1.Admit):
    def __call__(self, note):
        super().__call__(note)                      # raises on any use the ledger cannot explain
        print(f"{time.strftime('%H:%M:%S', time.gmtime(self.clock()))} UTC  sending five calls; charges reported for today and yesterday ${self.gate.cost:.2f}", flush=True)
        return 0                                    # all of it is in the ledger already: count each token once

    def room(self):
        return None


preflight = rebound(v1.preflight, preconditions=preconditions, room=room, live=Using(provider, monitor=monitor))
run = rebound(v1.run, RUNS=v2.RUNS, Engine=v2.Smoke, Admit=Admit, scope=scope, preconditions=preconditions, models=Using(models, Gate=Gate))


def grant(argv, **kw):
    if "--charges-accepted" not in argv:
        raise SystemExit("this run is billed: add --charges-accepted")
    return rebound(install_grant.main, live=sys.modules[__name__], settings=lambda a: CFG, study_arguments=lambda p: None)([a for a in argv if a != "--charges-accepted"], **kw)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["grant"]:
        return grant(argv[1:])
    if argv not in (["check"], ["preflight"], ["run", "--live"]):
        raise SystemExit(__doc__)
    if argv == ["preflight"]:
        say = lambda s: print(s.replace("no cost beyond the verified December 25 amount", f"charges for today and yesterday are at most ${DOLLARS}"))
        raise SystemExit(0 if preflight(CFG, say=say) else 1)
    if argv == ["run", "--live"]:
        return print(json.dumps(run(CFG), indent=1))
    db = sqlite3.connect(f"{(HOME / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        print(json.dumps(dict(version=version(), config=CFG.digest(), policy=POLICY, today=room(db, CFG, time.time())), indent=1))
    finally:
        db.close()


if __name__ == "__main__":
    main()
