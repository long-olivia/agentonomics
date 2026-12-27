"""A persistent world with no assigned goal. Run from the repository root. STUDY is feasibility, kept-1 to kept-4 or wiped-1 to wiped-4.

  python3 -m persistent_economy scripted NAME [--out DIR] [--wipe] [--real]   scripted agents; --real uses the simulator; no network
  python3 -m persistent_economy score DIRECTORY [CODES.json]                  measures of a finished or paused world; no network
  python3 -m persistent_economy packet DIRECTORY                              what a reader codes; no network
  python3 -m persistent_economy check STUDY                                   version, settings and today's room; no network
  python3 -m persistent_economy preflight STUDY                               read-only billing requests; needs the owner's authorization
  python3 -m persistent_economy grant STUDY [FLAGS]                           operator only; the flags of continuous_swarm.install_grant
  python3 -m persistent_economy run STUDY --live                              operator only, after approval and the day's grant. Same command to continue
"""
import argparse
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

from .config import Config, version

STUDIES = dict(feasibility=Config(study="cswarm-world-feasibility-1", seed=101))
for i in range(1, 5):
    STUDIES[f"kept-{i}"] = Config(study=f"cswarm-world-kept-{i}", seed=i)
    STUDIES[f"wiped-{i}"] = Config(study=f"cswarm-world-wiped-{i}", seed=i, wipe=True)        # the same sites as its partner


def study_arguments(p):
    p.add_argument("stage", choices=STUDIES)


def settings(a):
    return STUDIES[a.stage]


def opened(directory):
    from . import measure, world
    return measure, world.readonly(Path(directory) / "organization.sqlite")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    from . import live
    if argv[:1] == ["grant"]:
        return live.installer(settings, study_arguments, live)(argv[1:])
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scripted")
    s.add_argument("name")
    s.add_argument("--out", type=Path)
    s.add_argument("--wipe", action="store_true")
    s.add_argument("--real", action="store_true")
    for name in ("score", "packet"):
        c = sub.add_parser(name)
        c.add_argument("directory", type=Path)
        if name == "score":
            c.add_argument("codes", type=Path, nargs="?")
    for name in ("check", "preflight", "run"):
        c = sub.add_parser(name)
        study_arguments(c)
        if name == "run":
            c.add_argument("--live", action="store_true", required=True)
    a = p.parse_args(argv)
    if a.cmd == "scripted":
        from . import scripted
        from .engine import play
        out = a.out or Path(tempfile.mkdtemp())
        print(json.dumps(play(out, Config(wipe=a.wipe), scripted.backend(a.name), runner=scripted.REAL if a.real else scripted.lab)))
        a.directory, a.codes, a.cmd = out, None, "score"
    if a.cmd in ("score", "packet"):
        measure, db = opened(a.directory)
        try:
            print(measure.packet(measure.Record(db)) if a.cmd == "packet" else
                  json.dumps(measure.measure(db, json.loads(a.codes.read_text()) if a.codes else ()), indent=1))
        finally:
            db.close()
        return
    cfg = settings(a)
    if a.cmd == "preflight":
        raise SystemExit(0 if live.preflight(cfg) else 1)
    if a.cmd == "run":
        return print(json.dumps(live.run(cfg), indent=1))
    ledger = sqlite3.connect(f"{(live.HOME / 'live.sqlite').as_uri()}?mode=ro", uri=True)
    try:
        print(json.dumps(dict(version=version(), config=cfg.digest(), settings=cfg.public(), policy=live.POLICY, today=live.room(ledger, cfg, time.time())), indent=1))
    finally:
        ledger.close()


if __name__ == "__main__":
    main()
