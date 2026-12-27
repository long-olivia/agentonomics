"""Operator-only. The frozen installer for one economy study, after the owner approved this version and these settings in chat, the preflight passed
and the dashboard was checked the same day. A grant ends with its UTC day.

  python3 -m compute_economy.install_grant trade --approved-version VERSION --approved-config CONFIG \\
      --eligibility-verified --sharing-verified --balance-verified --no-other-api-use
"""
from continuous_swarm import install_grant as v1
from continuous_swarm.models import rebound
from . import live
from .__main__ import settings, study_arguments

main = rebound(v1.main, live=live, settings=settings, study_arguments=study_arguments, __doc__=__doc__)

if __name__ == "__main__":
    main()
