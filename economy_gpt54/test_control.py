"""The no-trade control: matched settings, no way to move credits, and a daily limit that cannot be passed. Fake provider, no network."""
from dataclasses import asdict
import time

import pytest

from compute_economy import config, fixture, live as economy, prompts, store
from compute_economy.test_economy import sound
from compute_economy.test_live import LIVE, MODELS, env  # noqa: F401
from continuous_swarm import models
from continuous_swarm.fixture import call
from economy_gpt54 import compare, control
from economy_gpt54.test_gpt54 import TALK, lab  # noqa: F401


def go(env, p, install=control.grant):
    env.monkeypatch.setattr(LIVE.cs, "REFRESH", 0)
    if install:
        install(["solo54", "--approved-version", config.version(), "--approved-config", control.CFG.digest(), *LIVE.FLAGS, "--large-group-allowance-verified"],
                home=env.home, now=time.time())
        env.clock[0] += 1
    env.monkeypatch.setattr(LIVE.live, "request", p)
    env.monkeypatch.setattr(models, "request", lambda path, key, org, project=None, body=None, timeout=30: p(path, key, org, project, body))
    return control.run(control.CFG, env.home, env.out, clock=time.time)


def test_only_trade_and_the_name_differ_from_the_trade_run():
    a, b = asdict(control.TRADE), asdict(control.CFG)
    assert {k for k in a if a[k] != b[k]} == {"study", "trade"} and b["model"] == models.LARGE and not b["trade"]
    assert config.version() == "9e82cc08e4e00b192e06b460d42ae0c828d328752970a7101eb6311a9a22f55e"
    solo, trade = prompts.system(control.CFG, "A1"), prompts.system(control.TRADE, "A1")
    assert "contract" not in solo and "pay each other" not in solo and "- message(" in solo and set(solo.splitlines()) - set(trade.splitlines()) != set(trade.splitlines())


def test_loners_answer_everything_and_every_trade_tool_is_refused(env):
    alone, tried = fixture.Traders(), set()

    def play(me, k, view):
        if k == 1 and me == "A1":
            tried.add(me)
            return [call("pay", to="A2", amount=1), call("offer", role="sell", to="any", text="x", price=1, release="delivery"), call("message", to="A2", text="hello")]
        return alone(me, k, view)
    p = MODELS.Reported(play, model=control.CFG.model, lag=.3)
    assert go(env, p)["reason"] == "quiescent" and tried
    db = store.v1.connect(env.out / "organization.sqlite")
    sound(db)
    db.close()
    r = compare.measure(env.out)[0]
    assert r["Accuracy"]["Right / wrong / unanswered of 30"] == "30 / 0 / 0" and r["Duplicated expenditure (credits)"]["Total credits used"] == 780
    assert r["Completed trades"]["Contracts delivered"] == r["Completed trades"]["Credits paid directly"] == 0 and r["Attempted negotiation"]["Direct messages"] == 1
    text = control.compare(env.out, env.home)
    assert "| Credits used | 828 | 598 | 780 |" in text and "| Group credits at the end | 1122 | 1312 | 1170 |" in text


@pytest.mark.parametrize("lag", [0., 1.])
def test_no_day_passes_900k_and_the_next_day_continues(env, lag):
    p, used = MODELS.Reported(TALK, model=control.CFG.model, lag=lag), []
    for _ in range(3):
        p.used = 0
        r = go(env, p)
        used.append(p.used)
        assert p.used <= control.DAY
        if r["reason"] != "daily budget reached":
            break
        env.clock[0] += 86400
    assert len(used) == 2 and used[0] > 840_000 and sum(used) == r["tokens"] <= control.CFG.budget
    print(lag, used, r["reason"])


def test_a_charge_stops_it_and_blocks_the_next_day_too(env):
    p = MODELS.Reported(TALK, model=control.CFG.model, cost="0.01")
    with pytest.raises(RuntimeError, match="historical baseline"):
        go(env, p)
    assert not p.bodies and not control.preflight(control.CFG, env.home, time.time, lambda x: None)


def test_another_policys_grant_is_refused(env):
    from economy_gpt54.__main__ import grant
    p = MODELS.Reported(TALK, model=control.CFG.model)
    with pytest.raises(ValueError, match="policy"):
        go(env, p, grant)
    assert not p.bodies


def test_commands_need_their_flags(monkeypatch):
    monkeypatch.setattr(control, "run", lambda cfg: pytest.fail("ran"))
    for bad in ([], ["run"], ["trade"], ["preflight", "x"]):
        with pytest.raises(SystemExit):
            control.main(bad)
    assert economy.RUNS / "cswarm-econ-solo-gpt54-1" == control.OUT and not control.OUT.exists()
