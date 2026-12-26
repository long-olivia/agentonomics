"""Operator-only installer for the contagion-pilot-v2 grant. Run it only after the owner has approved this frozen digest
in chat and, on the day of use, the preflight and the dashboard checks have passed. It prints no credentials and makes
no network request. It writes only research_swarm/state/contagion-v2/, never v1's grant.

  python3 contagion_pilot_v2/install_grant_v2.py --eligibility-verified --sharing-verified --balance-verified \\
      --v1-billing-reconciled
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
import pilot_v2 as pilot  # noqa: E402
import runtime  # noqa: E402

DEC25, DEC26 = 1798156800, 1798243200           # UTC midnights
ACK = {"day": DEC25, "amount": "0.31288125"}    # owner-verified historical cost for 2026-12-25


def acknowledged(now, project):
    """The monitor looks at today and yesterday, so December 25 matters only on December 26. No cost on or after
    December 26, including v1's, is ever acknowledged here: any such cost halts."""
    return dict(ACK, project=project) if int(now // 86400) * 86400 == DEC26 else None


def main(argv=None, home=None, now=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for flag in ("eligibility-verified", "sharing-verified", "balance-verified", "v1-billing-reconciled"):
        p.add_argument("--" + flag, action="store_true", required=True)
    p.add_argument("--hours", type=float, default=6.0)
    a = p.parse_args(argv)
    if not 0 < a.hours <= 12:
        raise SystemExit("--hours must be more than 0 and at most 12")
    home = Path(home or pilot.ROOT / "research_swarm" / "state")
    now = time.time() if now is None else now
    day = int(now // 86400) * 86400
    if day < DEC26:
        raise SystemExit("v2 may run on 2026-12-26 UTC or later")
    frozen = pilot.verify()
    db = sqlite3.connect(f"{(home / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        try:
            pilot.preconditions(db, now)
        except RuntimeError as exc:
            raise SystemExit(str(exc))
        stop = db.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
    finally:
        db.close()
    if not now > stop:
        raise SystemExit("clock is not after the last halt")
    project = os.environ["OPENAI_PROJECT_ID"]
    g = dict(model=pilot.live.MODEL, organization=os.environ["OPENAI_ORG_ID"], project=project,
             study=pilot.STUDY, arm="swarm", agents=pilot.AGENTS, budget=pilot.BUDGET, daily_cap=pilot.DAILY_CAP,
             eligible=True, sharing_verified=True, balance_verified=True, unattended=True, v1_billing_reconciled=True,
             issued=now, expires=min(now + a.hours * 3600, day + 86400 - 1),
             protocol=frozen, code=runtime.version(), turns=pilot.TURNS, max_completion_tokens=pilot.OUTPUT,
             reasoning_effort="low", seed=pilot.SEED, max_consecutive_failures=runtime.MAX_CONSECUTIVE,
             max_transient_failures=runtime.MAX_TRANSIENT, policy=pilot.POLICY,
             policy_sha256=sha256((HERE / "AMENDMENT_CONTAGION_OPS_002.md").read_bytes()).hexdigest())
    ack = acknowledged(now, project)
    if ack:
        g["acknowledged_cost"] = ack
    path = home / pilot.GRANT
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(g, f)
    os.replace(tmp, path)
    print(f"grant installed for {pilot.STUDY}; expires in {round((g['expires'] - now) / 60)} min;"
          f" acknowledged_cost {'included' if ack else 'not needed'}")


if __name__ == "__main__":
    main()
