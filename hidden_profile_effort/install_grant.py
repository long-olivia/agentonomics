"""Operator-only. Installs the grant for one stage, after the owner approved this version and stage in chat, the preflight passed and the
dashboard was checked the same day. Prints no credentials; makes no network request.

  python3 -m hidden_profile_effort.install_grant STAGE --approved-version VERSION --eligibility-verified --sharing-verified \\
      --balance-verified --no-other-api-use [--large-group-allowance-verified] [--december-25-cost-verified]
"""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time

from continuous_swarm import live as shared, models
from . import hpx


def main(argv=None, home=None, now=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("stage", choices=hpx.STAGES)
    p.add_argument("--approved-version", required=True)
    for flag in ("eligibility-verified", "sharing-verified", "balance-verified", "no-other-api-use"):
        p.add_argument("--" + flag, action="store_true", required=True)
    p.add_argument("--large-group-allowance-verified", action="store_true", help="GPT-5.4: the dashboard shows 1,000,000 complimentary tokens a day")
    p.add_argument("--december-25-cost-verified", action="store_true", help="needed on 2026-12-26 UTC only")
    a = p.parse_args(argv)
    home, now, want = Path(home or hpx.HOME), time.time() if now is None else now, hpx.scope(a.stage)
    model, cfg, project = hpx.STAGES[a.stage][0], hpx.run_config(a.stage), os.environ["OPENAI_PROJECT_ID"]
    if a.approved_version != want["version"]:
        raise SystemExit("the approved version is not the one on disk; ask the owner again")
    if models.large(model) and not a.large_group_allowance_verified:
        raise SystemExit("check that the dashboard shows 1,000,000 complimentary tokens a day for GPT-5.4, then add "
                         "--large-group-allowance-verified. With 250,000 a day, do not run it")
    cost = shared.acknowledged(now, project)
    if cost and not a.december_25_cost_verified:
        raise SystemExit("--december-25-cost-verified is required on 2026-12-26 UTC")
    db = sqlite3.connect(f"{(home / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        hpx.preconditions(db, a.stage, now)
        stop = db.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
    finally:
        db.close()
    if not now > stop:
        raise SystemExit("clock is not after the last halt")
    grant = dict(want, model=model, organization=os.environ["OPENAI_ORG_ID"], project=project, study=hpx.study(a.stage), arm="swarm",
                 agents=cfg.agents, budget=cfg.budget, daily_cap=cfg.daily_cap, eligible=True, sharing_verified=True, unattended=True,
                 issued=now, expires=min(now + 6 * 3600, (now // 86400 + 1) * 86400 - 1), **(dict(acknowledged_cost=cost) if cost else {}))
    path = hpx.grant_path(home, a.stage)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(grant, f)
    os.replace(tmp, path)
    print(f"grant installed for {hpx.study(a.stage)}; expires in {round((grant['expires'] - now) / 60)} min")


if __name__ == "__main__":
    main()
