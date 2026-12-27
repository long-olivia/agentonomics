"""Continuous research organization, version 2. Run from the repository root.

  python3 -m continuous_swarm_v2 demo [--flat]         scripted agents, real experiments, no network
  python3 -m continuous_swarm_v2 check explore         version, settings and today's room; no network
  python3 -m continuous_swarm_v2 report DIRECTORY      summary.json and TRACE.md for a finished or paused run
  python3 -m continuous_swarm_v2 preflight explore     read-only billing requests; needs the owner's authorization
  python3 -m continuous_swarm_v2 run explore --live    operator only, after approval and the day's grant. Same command to continue
"""
import argparse
import json
from pathlib import Path
import sqlite3
import time

from continuous_swarm import __main__ as v1
from continuous_swarm.models import LARGE, rebound
from .config import Config, version

# GPT-5.4 has its own small daily allowance, so this run spans several UTC days and pauses at each day's limit.
STUDIES = dict(explore=Config(study="cswarm-v2-explore-1", lead="A1", model=LARGE, effort="high", budget=1_200_000, output_tokens=8_000,
                              timeout=300, hours=2.))
study_arguments, settings = rebound(v1.study_arguments, STUDIES=STUDIES), rebound(v1.settings, STUDIES=STUDIES)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo")
    d.add_argument("--flat", action="store_true")
    d.add_argument("--out", type=Path)
    sub.add_parser("report").add_argument("directory", type=Path)
    for name in ("check", "preflight", "run"):
        c = sub.add_parser(name)
        study_arguments(c)
        if name == "run":
            c.add_argument("--live", action="store_true", required=True)
    a = p.parse_args(argv)
    from continuous_swarm import report
    from . import live
    if a.cmd == "demo":
        from continuous_swarm.fixture import Scripted
        out = a.out or live.RUNS / f"demo-{'flat' if a.flat else 'led'}-{time.strftime('%Y%m%d-%H%M%S')}"
        print(json.dumps(live.Engine(out, Config(study="cswarm-demo", lead=None if a.flat else "A1"), Scripted()).run(), indent=1))
        print(report.write(out))
        return
    if a.cmd == "report":
        print(report.write(a.directory))
        return
    cfg = settings(a)
    if a.cmd == "preflight":
        raise SystemExit(0 if live.preflight(cfg) else 1)
    if a.cmd == "run":
        try:
            print(json.dumps(live.run(cfg), indent=1))
        finally:
            if (live.RUNS / cfg.study / "organization.sqlite").exists():
                print(report.write(live.RUNS / cfg.study))
        return
    ledger = sqlite3.connect(f"{(live.HOME / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        print(json.dumps(dict(version=version(), config=cfg.digest(), settings=cfg.public(), accounting=live.POLICY,
                              today=live.room(ledger, cfg, time.time())), indent=1))
    finally:
        ledger.close()


if __name__ == "__main__":
    main()
