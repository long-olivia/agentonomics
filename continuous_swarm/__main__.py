"""Continuous research organization. Run from the repository root.

  python3 -m continuous_swarm demo [--flat]           scripted agents, real experiments, no network
  python3 -m continuous_swarm check STAGE             version, settings and today's room; no network
  python3 -m continuous_swarm report DIRECTORY        summary.json and TRACE.md for a finished or paused run
  python3 -m continuous_swarm preflight STAGE         read-only billing requests; needs the owner's authorization
  python3 -m continuous_swarm run STAGE --live        operator only, after approval and the grant. Same command to continue

STAGE is smoke (finished), explore, or diag-a, diag-b and diag-c, the three-model comparison.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
import time

from .config import Config, version
from .models import LARGE

STUDIES = dict(smoke=Config(study="cswarm-smoke-1", lead="A1", budget=150_000, share=.5, hours=1.),
               explore=Config(study="cswarm-explore-1", lead="A1"))
# The diagnostic comparison: the same organization three times. Only the model and its reasoning effort differ.
DIAGNOSTIC = Config(study="cswarm-diag-a", lead="A1", budget=375_000, output_tokens=8_000, timeout=300, max_steps=40, hours=2., effort="low")
STUDIES.update({"diag-a": DIAGNOSTIC, "diag-b": replace(DIAGNOSTIC, study="cswarm-diag-b", effort="high"),
                "diag-c": replace(DIAGNOSTIC, study="cswarm-diag-c", effort="high", model=LARGE)})


def study_arguments(p):
    p.add_argument("stage", choices=STUDIES)
    p.add_argument("--study", help="another study name, starting with cswarm-")
    p.add_argument("--flat", action="store_true", help="no lead; everything else is the same")
    p.add_argument("--budget", type=int, help="lifetime tokens")
    p.add_argument("--daily-cap", type=int, help="at most 5,000,000, the approved limit")
    p.add_argument("--hours", type=float)


def settings(a):
    changes = {k: getattr(a, k) for k in ("study", "budget", "daily_cap", "hours") if getattr(a, k) is not None}
    if a.flat:
        changes["lead"] = None
        changes.setdefault("study", STUDIES[a.stage].study + "-flat")
    return replace(STUDIES[a.stage], **changes)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo")
    d.add_argument("--flat", action="store_true")
    d.add_argument("--out", type=Path)
    r = sub.add_parser("report")
    r.add_argument("directory", type=Path)
    for name in ("check", "preflight", "run"):
        c = sub.add_parser(name)
        study_arguments(c)
        if name == "run":
            c.add_argument("--live", action="store_true", required=True)
    a = p.parse_args(argv)
    from . import live, report
    if a.cmd == "demo":
        from .fixture import Scripted
        from .engine import Engine
        out = a.out or live.RUNS / f"demo-{'flat' if a.flat else 'led'}-{time.strftime('%Y%m%d-%H%M%S')}"
        print(json.dumps(Engine(out, Config(study="cswarm-demo", lead=None if a.flat else "A1"), Scripted()).run(), indent=1))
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
