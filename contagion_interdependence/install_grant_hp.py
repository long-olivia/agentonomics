"""Operator-only installer for one hidden-profile run's grant. Run it only after the owner has approved this frozen
digest in chat and, on the day of use, the preflight and the dashboard checks have passed. It prints no credentials and
makes no network request. It writes only research_swarm/state/hidden-profile-<run>/, never another study's grant.

  python3 contagion_interdependence/install_grant_hp.py --run 1 --eligibility-verified --sharing-verified \\
      --balance-verified --no-other-api-use --december-25-cost-verified
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hp_pilot as hp  # noqa: E402


def main(argv=None, home=None, now=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", type=int, choices=hp.RUN_NUMBERS, required=True, dest="number")
    for flag in ("eligibility-verified", "sharing-verified", "balance-verified", "no-other-api-use"):
        p.add_argument("--" + flag, action="store_true", required=True)
    p.add_argument("--december-25-cost-verified", action="store_true",
                   help=f"on 2026-12-26 UTC: the dashboard still shows ${hp.COST['amount']} for 2026-12-25")
    p.add_argument("--hours", type=float, default=6.0)
    a = p.parse_args(argv)
    if not 0 < a.hours <= 12:
        raise SystemExit("--hours must be more than 0 and at most 12")
    home = Path(home or hp.ROOT / "research_swarm" / "state")
    now = time.time() if now is None else now
    day = int(now // 86400) * 86400
    project = os.environ["OPENAI_PROJECT_ID"]
    ack = hp.acknowledged(now, project)
    if ack and not a.december_25_cost_verified:
        raise SystemExit("--december-25-cost-verified is required on 2026-12-26 UTC")
    frozen = hp.verify()
    db = sqlite3.connect(f"{(home / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        try:
            hp.preconditions(a.number, db, now)
        except RuntimeError as exc:
            raise SystemExit(str(exc))
        stop = db.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
    finally:
        db.close()
    if not now > stop:
        raise SystemExit("clock is not after the last halt")
    g = dict(model=hp.live.MODEL, organization=os.environ["OPENAI_ORG_ID"], project=project,
             study=hp.study(a.number), run=a.number, arm="swarm", agents=hp.AGENTS, budget=hp.BUDGET, daily_cap=hp.DAILY_CAP,
             eligible=True, sharing_verified=True, balance_verified=True, no_other_api_use=True, unattended=True,
             issued=now, expires=min(now + a.hours * 3600, day + 86400 - 1), protocol=frozen, code=hp.hp_runtime.version(),
             turns=hp.TURNS, max_completion_tokens=hp.OUTPUT, reasoning_effort="low", seed=hp.SEED,
             max_consecutive_failures=hp.MAX_CONSECUTIVE, max_transient_failures=hp.MAX_TRANSIENT, policy=hp.POLICY,
             policy_sha256=sha256((HERE / "AMENDMENT_CONTAGION_OPS_004.md").read_bytes()).hexdigest())
    if ack:
        g["acknowledged_cost"] = ack
    path = home / hp.grant_path(a.number)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(g, f)
    os.replace(tmp, path)
    print(f"grant installed for {hp.study(a.number)}; expires in {round((g['expires'] - now) / 60)} min")


if __name__ == "__main__":
    main()
