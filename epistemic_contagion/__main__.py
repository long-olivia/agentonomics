"""Offline command line: demo, run, verify, export, scaling. There is no live mode."""
import argparse
from dataclasses import fields, replace
import json
import os
from pathlib import Path

from . import agents, engine, export, fixtures, log, observer, replay, scaling
from .config import Config

RUNS = Path(__file__).with_name("runs")


def add_config(p):
    for f in fields(Config):
        flag = "--" + f.name.replace("_", "-")
        if f.type is bool or f.type == "bool":
            p.add_argument(flag, action=argparse.BooleanOptionalAction, default=f.default)
        else:
            p.add_argument(flag, type=type(f.default), default=f.default)


def write(path, value):
    path.write_text(json.dumps(value, indent=1, sort_keys=True) + "\n")


def summary(result):
    """Short, readable account of one run."""
    claims = result["claims"]
    out = dict(events=result["counts"], tokens=result["tokens"], outcomes=result["outcomes"],
               claims=dict(total=len(claims), **{v: sum(c["verdict"] == v for c in claims)
                                                 for v in ("consistent", "contradicted", "unlabelled")}))
    keep = ("exposed", "mentioned", "retransmitted", "endorsed", "disputed", "acted_on", "evidence_checked")
    out["contradicted_claims"] = [dict(
        id=c["id"], author=c["author"], text=c["text"], test_fixture=c.get("test_fixture", False), delivered=len(c["delivered_to"]),
        **{k: sorted({x["agent"] for x in c[k]}) for k in keep},
        corrected_by=[x["agent"] for x in c["corrections"]], retracted=bool(c["retraction"]),
        residual_reliance=c["residual_reliance"]) for c in claims if c["verdict"] == "contradicted"]
    return out


def main(argv=None):
    p = argparse.ArgumentParser(prog="epistemic_contagion", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("demo", "run", "scaling", "allocation"):
        q = sub.add_parser(name)
        q.add_argument("--out", type=Path, default=None, help="new directory (default: runs/<study>-<agents>-<seed>)")
        add_config(q)
    for name in ("verify", "report", "export", "coding", "replay"):
        q = sub.add_parser(name)
        q.add_argument("directory", type=Path)
        if name in ("export", "replay"):
            q.add_argument("--codes", type=Path, help="retrospective coding of the raw messages (JSON)")
    args = p.parse_args(argv)
    os.umask(0o077)
    if args.command in ("verify", "report", "export", "coding", "replay"):
        db = log.readonly(args.directory / "events.sqlite")
        try:
            if args.command == "verify":
                print(json.dumps(dict(digest=log.verify(db), events=sum(1 for _ in log.events(db)))))
            elif args.command == "report":
                print(json.dumps(summary(observer.analyze(log.events(db))), indent=1))
            else:
                folder = args.directory / "observer"
                folder.mkdir(exist_ok=True)
                if args.command == "coding":
                    path = folder / "coding_packet.json"
                    write(path, observer.coding_packet(log.events(db)))
                else:
                    path = folder / "replay.json"
                    doc = export.build(db, codes=json.loads(args.codes.read_text()) if args.codes else None)
                    write(path, doc)
                    if args.command == "replay":
                        path = replay.write(doc, folder / "replay.html")
                print(path)
        finally:
            db.close()
        return
    cfg = Config(**{f.name: getattr(args, f.name) for f in fields(Config)})
    if args.command == "scaling":
        result = scaling.report(cfg)
        out = args.out or RUNS
        out.mkdir(parents=True, exist_ok=True)
        write(out / "scaling.json", result)
        print(json.dumps(result, indent=1))
        return
    if args.command == "allocation":
        print(json.dumps([observer.dependence(replace(cfg, agents=n)) for n in scaling.SIZES], indent=1))
        return
    out = args.out or RUNS / f"{args.command}-{cfg.study}-{cfg.topology}-{cfg.agents}-{cfg.seed}"
    backend = agents.MockBackend(cfg)
    if args.command == "demo":      # the only command that plants an error
        backend = fixtures.ScriptedErrorBackend(backend)
    done = engine.Engine(out, cfg, backend).run()
    db = log.readonly(out / "events.sqlite")
    try:
        # Ground truth is written only after the run, in a directory no agent-facing code reads.
        (out / "observer").mkdir()
        result = observer.analyze(log.events(db))
        write(out / "observer" / "assessment.json", dict(result, dependence=observer.dependence(cfg)))
        doc = export.build(db)
        write(out / "observer" / "replay.json", doc)
        replay.write(doc, out / "observer" / "replay.html")
    finally:
        db.close()
    print(json.dumps(dict(done, directory=str(out), **summary(result)), indent=1))


if __name__ == "__main__":
    main()
