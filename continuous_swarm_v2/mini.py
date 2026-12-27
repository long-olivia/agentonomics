"""The GPT-5.4 mini study of version 2: settings only. Everything it calls is the unchanged version 2 code, so the approved version is the
same, and the grant names these settings through their digest. Kept outside the version so the prepared GPT-5.4 study stays valid.

  python3 -m continuous_swarm_v2.mini check                    no network
  python3 -m continuous_swarm_v2.mini preflight                read-only billing requests; needs the owner's authorization
  python3 -m continuous_swarm_v2.mini grant [FLAGS]            operator only; the flags of install_grant
  python3 -m continuous_swarm_v2.mini run --live               operator only, after approval and the grant
"""
from dataclasses import replace
import sys

from continuous_swarm.models import MINI
from . import __main__ as cli, install_grant

# The prepared GPT-5.4 study with another model and name. Effort, budget, reply limits, organization and hours are the same.
cli.STUDIES.setdefault("mini", replace(cli.STUDIES["explore"], study="cswarm-v2-mini-1", model=MINI))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("check", "preflight", "grant", "run"):
        raise SystemExit(__doc__)
    if argv[0] == "grant":
        return install_grant.main(["mini", *argv[1:]])
    return cli.main([argv[0], "mini", *argv[1:]])


if __name__ == "__main__":
    main()
