"""The mini study: only the model and name differ, and its whole budget fits one fresh day. Fake provider, no network."""
from dataclasses import asdict
import time

import pytest

from continuous_swarm import models
from continuous_swarm.fixture import call
from continuous_swarm_v2 import __main__ as cli, config, install_grant, interim, live, mini
from continuous_swarm_v2.conftest import second

ENGINE, LIVE, MODELS = (second("test_" + n) for n in ("engine", "live", "models"))
MODELS.env = env = LIVE.env
CFG = cli.STUDIES["mini"]


def test_only_the_model_and_the_name_differ_from_the_prepared_study():
    a, b = asdict(cli.STUDIES["explore"]), asdict(CFG)
    assert {k for k in a if a[k] != b[k]} == {"model", "study"} and b["model"] == models.MINI and b["effort"] == "high" and b["budget"] == 1_200_000
    assert not models.large(CFG.model) and models.key(CFG) == "continuous/cswarm-v2-mini-1/swarm"
    assert cli.STUDIES["explore"].digest() == "649296911c8870da1445eb41caccdf9598bb2b1c7a17aed3a11671b8d6673417"
    assert config.version() == "68081fe4b1d22c41b89ca12f8205e8a9cf2b3dd9982423bbae4d3de2e09e3686"


@pytest.mark.parametrize("lag", [0., 1.])
def test_the_whole_budget_fits_one_fresh_day_with_large_prompts(env, lag):
    """Long notes and messages fill the prompts, and every token is counted twice when monitoring keeps up."""
    talk = lambda who, k, view: [call("note", section=f"s{k % 5}", text="x" * 950), call("message", to="all", text="y" * 1100)]
    p = MODELS.Reported(talk, model=CFG.model, lag=lag)
    env.monkeypatch.setattr(LIVE.cs, "REFRESH", 0)
    now = time.time()
    install_grant.main(["mini", "--approved-version", config.version(), "--approved-config", CFG.digest(), *LIVE.FLAGS], home=env.home, now=now)
    env.clock[0] += 1
    env.monkeypatch.setattr(LIVE.live, "request", p)
    env.monkeypatch.setattr(models, "request", lambda path, key, org, project=None, body=None, timeout=30: p(path, key, org, project, body))
    r = live.run(CFG, env.home, env.out, clock=time.time)
    days = LIVE.rows(env, "SELECT DISTINCT day FROM calls")
    assert r["reason"] == "lifetime budget reached" and len(days) == 1 and 1_100_000 < r["tokens"] == p.used <= 1_200_000
    assert {(b["model"], b["reasoning_effort"], b["max_completion_tokens"]) for b in p.bodies} == {(CFG.model, "high", 8000)}
    print(len(p.bodies), r)


def test_the_commands_reach_the_unchanged_code(env, monkeypatch, capsys):
    seen = []
    monkeypatch.setattr(live, "run", lambda cfg: seen.append(cfg) or {})
    mini.main(["run", "--live"])
    assert seen == [CFG]
    for bad in ([], ["explore"], ["demo"]):
        with pytest.raises(SystemExit):
            mini.main(bad)
    with pytest.raises(SystemExit):
        mini.main(["run"])
    with pytest.raises(SystemExit):
        mini.main(["grant", "--approved-version", "x", "--approved-config", CFG.digest(), *LIVE.FLAGS])
    assert len(seen) == 1
