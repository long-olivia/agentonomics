"""Version 1's billing, grant and limit tests on version 2, with the studies those tests use added for their duration."""
import pytest

from continuous_swarm import __main__ as cli1
from continuous_swarm_v2 import __main__ as cli
from continuous_swarm_v2.conftest import take

take("test_live", globals(), dict(
    test_settings_and_room="version 1's study list and figures; see test_v2",
    test_tonights_smoke_run_fits_with_everything_counted_twice="figures of version 1's amendment",
    test_the_digest_covers_the_grant_and_the_study_settings="version 1's file list; see test_v2"))


@pytest.fixture(autouse=True)
def studies(monkeypatch):
    for k, v in cli1.STUDIES.items():
        if k != "explore":
            monkeypatch.setitem(cli.STUDIES, k, v)
