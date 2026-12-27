"""Operator-only. Installs the grant for one continuous-swarm study, after the owner approved this version and these settings
in chat, the preflight passed and the dashboard was checked the same day. Prints no credentials; makes no network request.

  python3 -m continuous_swarm.install_grant smoke --approved-version VERSION --approved-config CONFIG \\
      --eligibility-verified --sharing-verified --balance-verified --no-other-api-use [--december-25-cost-verified]
"""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time

from . import live, models
from .__main__ import settings, study_arguments


def main(argv=None, home=None, now=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    study_arguments(p)
    p.add_argument("--approved-version", required=True)
    p.add_argument("--approved-config", required=True)
    for flag in ("eligibility-verified", "sharing-verified", "balance-verified", "no-other-api-use"):
        p.add_argument("--" + flag, action="store_true", required=True)
    p.add_argument("--large-group-allowance-verified", action="store_true",
                   help="GPT-5.4 only: the dashboard shows 1,000,000 complimentary tokens a day for its group (Launch or Grow)")
    p.add_argument("--december-25-cost-verified", action="store_true", help="needed on 2026-12-26 UTC only")
    p.add_argument("--grant-hours", type=float, default=8.)
    a = p.parse_args(argv)
    cfg, home, now = settings(a), Path(home or live.HOME), time.time() if now is None else now
    want = live.scope(cfg)
    if models.large(cfg.model) and not a.large_group_allowance_verified:
        raise SystemExit("this model uses the smaller allowance: check that the dashboard shows 1,000,000 complimentary tokens a day for its "
                         "group, then add --large-group-allowance-verified. With 250,000 a day, do not run it")
    if a.approved_version != want["version"] or a.approved_config != want["config"]:
        raise SystemExit("the approved version or config is not the one on disk; ask the owner again")
    if not 0 < a.grant_hours <= 12:
        raise SystemExit("--grant-hours must be more than 0 and at most 12")
    db = sqlite3.connect(f"{(home / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        live.preconditions(db, cfg, now)
        stop = db.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
    finally:
        db.close()
    if not now > stop:
        raise SystemExit("clock is not after the last halt")
    grant = dict(want, model=cfg.model, organization=os.environ["OPENAI_ORG_ID"], project=os.environ["OPENAI_PROJECT_ID"],
                 study=cfg.study, arm="swarm", agents=cfg.agents, budget=cfg.budget, daily_cap=cfg.daily_cap, eligible=True,
                 sharing_verified=True, unattended=True, issued=now,
                 expires=min(now + a.grant_hours * 3600, (now // 86400 + 1) * 86400 - 1))
    cost = live.acknowledged(now, grant["project"])
    if cost and not a.december_25_cost_verified:
        raise SystemExit(f"on 2026-12-26 UTC, check that the dashboard still shows ${cost['amount']} for December 25 and nothing "
                         "for December 26, then add --december-25-cost-verified")
    if cost:
        grant["acknowledged_cost"] = cost
    path = live.grant_path(home, cfg)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(grant, f)
    os.replace(tmp, path)
    print(f"grant installed for {cfg.study}; expires in {round((grant['expires'] - now) / 60)} min; "
          f"December 25 cost {'included' if cost else 'not needed'}")


if __name__ == "__main__":
    main()
