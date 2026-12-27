"""An economy of compute credits. Run from the repository root. STUDY is trade (the pilot) or solo (its control, credits cannot be transferred).

  python3 -m compute_economy check STUDY            version, settings and today's room; no network
  python3 -m compute_economy score DIRECTORY        outcomes of a finished or paused run; no network
  python3 -m compute_economy preflight STUDY        read-only billing requests; needs the owner's authorization
  python3 -m compute_economy run STUDY --live       operator only, after approval and the day's grant. Same command to continue
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
import time

from continuous_swarm import __main__ as v1
from continuous_swarm.models import MINI, rebound
from .config import Config, version

PILOT = Config(study="cswarm-econ-trade-1", trade=True, model=MINI, effort="high", budget=1_200_000, share=.25, output_tokens=8_000, timeout=300, hours=2.)
STUDIES = dict(trade=PILOT, solo=replace(PILOT, study="cswarm-econ-solo-1", trade=False))
study_arguments, settings = rebound(v1.study_arguments, STUDIES=STUDIES), rebound(v1.settings, STUDIES=STUDIES)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("score").add_argument("directory", type=Path)
    for name in ("check", "preflight", "run"):
        c = sub.add_parser(name)
        study_arguments(c)
        if name == "run":
            c.add_argument("--live", action="store_true", required=True)
    a = p.parse_args(argv)
    from . import live
    if a.cmd == "score":
        from . import score
        print(score.write(a.directory))
        return
    cfg = settings(a)
    if a.cmd == "preflight":
        raise SystemExit(0 if live.preflight(cfg) else 1)
    if a.cmd == "run":
        from . import score
        try:
            print(json.dumps(live.run(cfg), indent=1))
        finally:
            if (live.RUNS / cfg.study / "organization.sqlite").exists():
                print(score.write(live.RUNS / cfg.study))
        return
    ledger = sqlite3.connect(f"{(live.HOME / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        print(json.dumps(dict(version=version(), config=cfg.digest(), settings=cfg.public(), accounting=live.POLICY,
                              today=live.room(ledger, cfg, time.time())), indent=1))
    finally:
        ledger.close()


if __name__ == "__main__":
    main()
