"""Operator-only installer for the contagion-pilot-v1 grant. Claude never runs this.

Run it only after the owner has approved the final preflight in chat and has verified, in the provider dashboard on
the day of use, that complimentary-token eligibility and data sharing apply to this project. It prints no credentials.

  python3 contagion_pilot/install_grant.py --eligibility-verified --sharing-verified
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
import pilot  # noqa: E402

DEC25, DEC26 = 1798156800, 1798243200        # UTC midnights
ACK = {"day": DEC25, "amount": "0.31288125"}  # owner-verified historical cost for 2026-12-25


def main(argv=None, home=None, now=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--eligibility-verified", action="store_true", required=True)
    p.add_argument("--sharing-verified", action="store_true", required=True)
    p.add_argument("--hours", type=float, default=6.0)
    a = p.parse_args(argv)
    home = Path(home or pilot.ROOT / "research_swarm" / "state")
    now = time.time() if now is None else now
    frozen = pilot.verify()
    if not pilot.seam():
        raise SystemExit("engine seam not available; no grant is useful yet")
    amendment = (HERE / "AMENDMENT_CONTAGION_OPS_001.md").read_bytes()
    db = sqlite3.connect(f"{(home / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        stop = db.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
        if db.execute("SELECT count(*) FROM calls WHERE arm=?", (pilot.KEY,)).fetchone()[0]:
            raise SystemExit("the ledger already holds calls for this study")
    finally:
        db.close()
    day = now // 86400 * 86400
    if day < DEC26:
        raise SystemExit("the protocol targets 2026-12-26 UTC or later")
    if now % 86400 > 86400 - pilot.START_MARGIN:
        raise SystemExit("less than two hours left in the UTC day")
    if not now > stop:
        raise SystemExit("clock is not after the last halt")
    project = os.environ["OPENAI_PROJECT_ID"]
    g = dict(model=pilot.live.MODEL, organization=os.environ["OPENAI_ORG_ID"], project=project,
             study=pilot.STUDY, arm="swarm", agents=pilot.AGENTS, budget=pilot.BUDGET, daily_cap=pilot.DAILY_CAP,
             eligible=True, sharing_verified=True, unattended=True, issued=now,
             expires=min(now + a.hours * 3600, day + 86400 - 1),
             protocol=frozen, code=pilot.engine.version(), turns=pilot.TURNS, max_completion_tokens=pilot.OUTPUT,
             reasoning_effort="low", seed=pilot.SEED, policy=pilot.POLICY, policy_sha256=sha256(amendment).hexdigest())
    if day == DEC26:          # the monitor's two-day window still includes 2026-12-25
        g["acknowledged_cost"] = dict(ACK, project=project)
    d = home / "contagion"
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    fd, tmp = tempfile.mkstemp(dir=d)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(g, f)
    os.replace(tmp, d / "authorization.json")
    print(f"grant installed for {pilot.STUDY}; expires in {round((g['expires'] - now) / 60)} min;"
          f" acknowledged_cost {'included' if 'acknowledged_cost' in g else 'not needed'}")


if __name__ == "__main__":
    main()
