"""The GPT-5.4 no-trade control: settings only. The frozen economy with credits and contracts switched off, everything else as in the trade run.
GPT-5.4's daily limit is back, counting each token once: no call starts if it could take the day past 900,000 of the 1,000,000 free tokens.

  python3 -m economy_gpt54.control check | preflight | grant [FLAGS] | run --live | compare
"""
from dataclasses import replace
import json
import sqlite3
import sys

from compute_economy import __main__ as cli, install_grant, score
from continuous_swarm import live as v1
from continuous_swarm.models import rebound
from . import compare as sides, live
from .__main__ import CFG as TRADE

DAY = 900_000
POLICY = "count-once-900k"
CFG = cli.STUDIES.setdefault("solo54", replace(TRADE, study="cswarm-econ-solo-gpt54-1", trade=False))
OUT = live.frozen.RUNS / CFG.study
RECORD = sides.HERE / "record"
scope = rebound(live.frozen.scope, POLICY=POLICY)
HOME, grant_path, acknowledged, preconditions, report = live.HOME, live.grant_path, live.acknowledged, live.preconditions, live.report


class Admit(live.Admit):
    def room(self):
        return DAY - max(v1.today(self.ledger, self.clock(), v1.LARGE), self.gate.large)       # the ledger counts open calls at their maximum


def room(ledger, cfg, now):
    r = live.room(ledger, cfg, now)
    r.pop("could_pass_free_allowance_by")
    return dict(r, daily_limit=DAY, usable_today=max(0, min(r["usable_today"], DAY - r["gpt54_today"])))


preflight = rebound(live.frozen.preflight, room=room)
run = rebound(live.frozen.run, scope=scope, Admit=Admit)
grant = rebound(install_grant.main, live=sys.modules[__name__])


def compare(new=OUT, out=sides.HERE / "comparison"):
    """The primary numbers first, then every measure for the mini trade run, the GPT-5.4 trade run and this control."""
    runs = [("Mini, trade", sides.BASE), ("GPT-5.4, trade", RECORD)] + ([("GPT-5.4, no trade", new)] if (new / "organization.sqlite").exists() else [])
    got, head = [], []
    for name, d in runs:
        db = score.store.v1.readonly(d / "organization.sqlite")
        try:
            s = score.summarize(db)
        finally:
            db.close()
        t = s["together"]
        right, used = t["questions"]["correct"], t["resources_used"]["total"]
        head.append([right, used, round(used / right, 1) if right else None, 750 + t["rewards"] - used - t["stakes_lost"], round(t["tokens"] / right) if right else None, t["tokens"]])
        got.append(sides.measure(d)[0])
    line = lambda k, vs: f"| {k} | {' | '.join(str(v) for v in vs)} |"
    top = ["| |" + "".join(f" {n} |" for n, _ in runs), "|---" * (len(runs) + 1) + "|"]
    text = ["# With and without trade", "", "One run each. Differences may be chance.", "", "## Primary", "", *top]
    for i, k in enumerate(("Right answers of 30", "Credits used", "Credits used per right answer", "Group credits at the end", "Tokens per right answer", "Tokens")):
        text.append(line(k, [h[i] for h in head]))
    text += ["", "Benchmarks set beforehand: working alone with one sample per question uses 780 credits and ends with 1,170; full pooling uses 240 and ends with 1,710.", ""]
    for part, rows in got[0].items():
        text += [f"## {part}", "", *top, *(line(k, [g[part][k] for g in got]) for k in rows), ""]
    out.mkdir(exist_ok=True)
    (out / "TRADE_VALUE.md").write_text("\n".join(text))
    return "\n".join(text)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("check", "preflight", "grant", "run", "compare") or argv[0] != "grant" and argv[1:] != (["--live"] if argv[0] == "run" else []):
        raise SystemExit(__doc__)
    if argv[0] == "compare":
        return print(compare())
    if argv[0] == "grant":
        return grant(["solo54", *argv[1:]])
    if argv[0] == "check":
        cli.main(["check", "solo54"])
        import time
        db = sqlite3.connect(f"{(HOME / 'live.sqlite').as_uri()}?mode=ro", uri=True)
        try:
            return print(json.dumps(dict(policy=POLICY, room=room(db, CFG, time.time())), indent=1))
        finally:
            db.close()
    print(report(CFG), flush=True)
    if argv[0] == "preflight":
        raise SystemExit(0 if preflight(CFG) else 1)
    try:
        print(json.dumps(run(CFG), indent=1))
    finally:
        print(report(CFG))
        if (OUT / "organization.sqlite").exists():
            print(score.write(OUT))


if __name__ == "__main__":
    main()
