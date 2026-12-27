"""The same four-day pilot, paid. The owner asked on December 27, 2026 UTC to drop the free-token cap and the stop on any charge for this run.

The world is the frozen one, unchanged. Only the billing rules differ (policy ``owner-paid-10usd-v1``):
- GPT-5.4's free daily allowance no longer pauses the run, and charges no longer stop it.
- Instead, the study may use at most 1,100,000 tokens in all, and it halts once the project's charges for today and yesterday pass $10.
Kept: the stop on API use the ledger cannot explain, the shared daily cap (each token now counted once), grants, locks, and no retries.

  python3 -m knowledge_pilot.paid check                      no network
  python3 -m knowledge_pilot.paid preflight                  read-only billing requests
  python3 -m knowledge_pilot.paid grant --charges-accepted [FLAGS]      operator only
  python3 -m knowledge_pilot.paid run --live                 operator only. The same command continues after a pause"""
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from urllib.parse import urlencode

from contagion_pilot_v2.runtime import Using
from continuous_swarm import install_grant, live as v1, models
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import key, rebound
from knowledge_economy import config as frozen, live as economy
from knowledge_economy.__main__ import STUDIES
from research_swarm import live as provider

POLICY, DOLLARS, TOKENS = "owner-paid-10usd-v1", Decimal(10), 1_100_000
CFG = replace(STUDIES["pilot"], study="cswarm-knowledge-pilot-paid-1", budget=TOKENS)
HOME, grant_path, acknowledged, preconditions = v1.HOME, v1.grant_path, v1.acknowledged, economy.preconditions
RUNS = Path(__file__).resolve().parent / "runs"


def version():
    """The frozen world's version and this file."""
    return sha256(canonical([frozen.version(), sha256(Path(__file__).read_bytes()).hexdigest()]).encode()).hexdigest()


scope = rebound(v1.scope, version=version, POLICY=POLICY)            # a grant for the free run does not cover this one, nor the reverse


def buckets(path, org, since, days, **params):
    page = provider.request(f"organization/{path}?" + urlencode(dict(params, start_time=since, bucket_width="1d", limit=days)), os.environ["OPENAI_ADMIN_KEY"], org)
    if page["has_more"] is not False or sorted(b["start_time"] for b in page["data"]) != [since + 86400 * i for i in range(days)]:
        raise ValueError("incomplete monitoring window")
    return [row for b in page["data"] for row in b["results"]]


def spent(org, now):
    """This project's charges for today and yesterday. Raises above the ceiling."""
    total = Decimal(0)
    for row in buckets("costs", org, int(now // 86400) * 86400 - 86400, 2, group_by="project_id"):
        value, project = Decimal(str(row["amount"]["value"])), row.get("project_id")
        if row["amount"]["currency"].lower() != "usd" or not value.is_finite() or value < 0:
            raise RuntimeError("invalid billing amount")
        if project == os.environ["OPENAI_PROJECT_ID"]:
            total += value
        elif value and not (isinstance(project, str) and project.startswith("proj_")):
            raise RuntimeError("unattributed cost observed")
    if total > DOLLARS:
        raise RuntimeError(f"charges of ${total:.2f} for today and yesterday are above the ${DOLLARS} ceiling")
    return total


def tokens_today(org, now):
    return sum(provider.integer(r["input_tokens"]) + provider.integer(r["output_tokens"]) for r in buckets("usage/completions", org, int(now // 86400) * 86400, 1))


def monitor(org, now, acknowledged_cost=None):
    """Tokens the provider reports today, once charges are known to be under the ceiling."""
    spent(org, now)
    return tokens_today(org, now)


class Gate(models.Gate):
    cost = Decimal(0)

    def _read_once(self):
        now = time.time()
        self.cost = spent(self.org, now)
        external = tokens_today(self.org, now)
        self.large = models.large_usage(self.org, now)
        return now, external


class Admit(v1.Admit):
    shown = 0.

    def __call__(self, note):
        super().__call__(note)                      # raises on any use the ledger cannot explain
        now = self.clock()
        if now - self.shown >= 45:
            self.shown = now
            used = self.ledger.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE arm=?", (key(CFG),)).fetchone()[0]
            print(f"{time.strftime('%H:%M:%S', time.gmtime(now))} UTC  this run {used:,} of at most {TOKENS:,} tokens; charges reported for today and yesterday ${self.gate.cost:.2f}", flush=True)
        return 0                                    # all of it is in the ledger already: count each token once

    def room(self):
        return None


def room(ledger, cfg, now):
    own = v1.today(ledger, now)
    left = cfg.budget - ledger.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE arm=?", (key(cfg),)).fetchone()[0]
    return dict(tokens_left_for_this_run=left, all_models_today=own, usable_today=max(0, min(left, cfg.daily_cap - own)), dollar_ceiling=str(DOLLARS))


preflight = rebound(v1.preflight, preconditions=preconditions, room=room, live=Using(provider, monitor=monitor))
run = rebound(v1.run, RUNS=RUNS, Engine=economy.Engine, Admit=Admit, scope=scope, preconditions=preconditions, models=Using(models, Gate=Gate))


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
    if argv == ["check"]:
        db = sqlite3.connect(f"{(HOME / 'live.sqlite').as_uri()}?mode=ro", uri=True)
        try:
            return print(json.dumps(dict(version=version(), config=CFG.digest(), frozen_world=frozen.version(), study=CFG.study, policy=POLICY, today=room(db, CFG, time.time())), indent=1))
        finally:
            db.close()
    if argv == ["preflight"]:
        say = lambda s: print(s.replace("no cost beyond the verified December 25 amount", f"charges for today and yesterday are at most ${DOLLARS}"))
        raise SystemExit(0 if preflight(CFG, say=say) else 1)
    from . import readout
    try:
        print(json.dumps(run(CFG), indent=1))
    finally:
        if (RUNS / CFG.study / "organization.sqlite").exists():
            r = readout.read(RUNS / CFG.study)
            r["free_measurement"].pop("each")
            print(json.dumps({k: r[k] for k in ("criteria", "free_measurement")}, indent=1))


if __name__ == "__main__":
    main()
