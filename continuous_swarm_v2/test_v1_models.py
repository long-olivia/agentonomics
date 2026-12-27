"""Version 1's GPT-5.4 allowance tests on version 2."""
import pytest

from continuous_swarm import __main__ as cli1
from continuous_swarm_v2 import __main__ as cli, engine
from continuous_swarm_v2.conftest import second, take

e, l = second("test_engine"), second("test_live")
m = take("test_models", globals(), dict(
    test_the_arms_differ_only_in_model_and_effort="the frozen arms", test_compare_reads_the_kept_smoke_record="a frozen record"))
m.play, m.env, env = e.play, l.env, l.env


@pytest.fixture(autouse=True)
def studies(monkeypatch):
    for k, v in cli1.STUDIES.items():
        if k != "explore":
            monkeypatch.setitem(cli.STUDIES, k, v)
