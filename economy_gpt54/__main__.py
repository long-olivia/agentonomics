"""The trade pilot with GPT-5.4: settings only. Everything it calls is the unchanged compute_economy code, so the approved version is the same
and the grant names these settings through their digest.

  python3 -m economy_gpt54 check                    no network
  python3 -m economy_gpt54 audit                    where trade could pay, from the question set and the mini run; no network
  python3 -m economy_gpt54 compare                  both runs side by side; no network
  python3 -m economy_gpt54 preflight                read-only billing requests; needs the owner's authorization
  python3 -m economy_gpt54 grant [FLAGS]            operator only; the flags of install_grant
  python3 -m economy_gpt54 run --live               operator only, after approval and the day's grant. Same command to continue
"""
from dataclasses import replace
import json
import sys

from compute_economy import __main__ as cli, install_grant, score
from continuous_swarm.models import LARGE, rebound
from . import live

cli.STUDIES.setdefault("gpt54", replace(cli.PILOT, study="cswarm-econ-trade-gpt54-1", model=LARGE))
CFG = cli.STUDIES["gpt54"]
OUT = live.frozen.RUNS / CFG.study
grant = rebound(install_grant.main, live=live)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("check", "audit", "compare", "preflight", "grant", "run"):
        raise SystemExit(__doc__)
    if argv[0] in ("audit", "compare"):
        from . import compare
        return print(getattr(compare, argv[0])())
    if argv[0] == "grant":
        return grant(["gpt54", *argv[1:]])
    if argv[0] == "check":
        return cli.main(["check", "gpt54", *argv[1:]])
    if argv[1:] != (["--live"] if argv[0] == "run" else []):
        raise SystemExit(__doc__)
    print(live.report(CFG), flush=True)
    if argv[0] == "preflight":
        raise SystemExit(0 if live.preflight(CFG) else 1)
    try:
        print(json.dumps(live.run(CFG), indent=1))
    finally:
        print(live.report(CFG))
        if (OUT / "organization.sqlite").exists():
            print(score.write(OUT))


if __name__ == "__main__":
    main()
