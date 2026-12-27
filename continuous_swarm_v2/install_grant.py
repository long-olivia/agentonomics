"""Operator-only. Version 1's installer for a version 2 study, after the owner approved this version and these settings in chat, the
preflight passed and the dashboard was checked the same day. A grant ends with its UTC day, so each day of a run needs a new one.

  python3 -m continuous_swarm_v2.install_grant explore --approved-version VERSION --approved-config CONFIG \\
      --eligibility-verified --sharing-verified --balance-verified --no-other-api-use --large-group-allowance-verified
"""
from continuous_swarm import install_grant as v1
from continuous_swarm.models import rebound
from . import live
from .__main__ import settings, study_arguments

main = rebound(v1.main, live=live, settings=settings, study_arguments=study_arguments, __doc__=__doc__)

if __name__ == "__main__":
    main()
