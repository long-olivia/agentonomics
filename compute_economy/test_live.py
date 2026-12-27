"""The economy on the frozen live path: fake provider, scratch ledger, fake clock. Nothing here can reach the network."""
import json
import time

import pytest

from compute_economy import __main__ as cli, config, fixture, install_grant, live, store
from compute_economy.test_economy import sound
from continuous_swarm import models
from continuous_swarm.fixture import call
from continuous_swarm_v2.conftest import second

LIVE, MODELS = second("test_live"), second("test_models")
MODELS.env = env = LIVE.env


def go(env, stage, provider, install=True, cfg=None):
    cfg = cfg or cli.STUDIES[stage]
    env.monkeypatch.setattr(LIVE.cs, "REFRESH", 0)
    env.monkeypatch.setattr(live.Engine, "__init__", _with_lab(live.Engine.__init__))
    if install:
        install_grant.main([stage, "--approved-version", config.version(), "--approved-config", cfg.digest(), *LIVE.FLAGS], home=env.home, now=time.time())
        env.clock[0] += 1
    env.monkeypatch.setattr(LIVE.live, "request", provider)
    env.monkeypatch.setattr(models, "request", lambda path, key, org, project=None, body=None, timeout=30: provider(path, key, org, project, body))
    return live.run(cfg, env.home, env.out, clock=time.time)


def _with_lab(init):
    def wrapped(self, *a, **k):
        init(self, *a, **{**k, "runner": fixture.lab})
    return wrapped


@pytest.mark.parametrize("stage", ["trade", "solo"])
@pytest.mark.parametrize("lag", [0., 1.])
def test_the_whole_budget_fits_one_fresh_day(env, stage, lag):
    talk = lambda who, k, view: [call("note", section=f"s{k % 5}", text="x" * 950), call("message", to="all", text="y" * 1100)]
    p = MODELS.Reported(talk, model=cli.PILOT.model, lag=lag)
    r = go(env, stage, p)
    assert r["reason"] in ("lifetime budget reached", "every agent used its share") and 1_050_000 < r["tokens"] == p.used <= 1_200_000
    assert len(LIVE.rows(env, "SELECT DISTINCT day FROM calls")) == 1
    assert {(b["model"], b["reasoning_effort"], b["max_completion_tokens"], b["store"]) for b in p.bodies} == {(models.MINI, "high", 8000, False)}
    print(stage, lag, len(p.bodies), r)


def test_a_trading_run_goes_through_the_live_path(env):
    traders = fixture.Traders(release="correct")
    p = MODELS.Reported(lambda who, k, view: traders(who, k, view), model=cli.PILOT.model, lag=1.)
    r = go(env, "trade", p)
    db = store.v1.connect(env.out / "organization.sqlite")
    sound(db)
    assert r["reason"] == "quiescent" and db.execute("SELECT count(*) FROM questions WHERE status='correct'").fetchone()[0] == 30
    everything = b"".join(f.read_bytes() for f in env.out.iterdir() if f.is_file()) + json.dumps(p.bodies).encode()
    assert not [v for v in LIVE.SECRETS.values() if v.encode() in everything]


def test_a_grant_for_one_arm_does_not_cover_the_other(env):
    p = MODELS.Reported(lambda *a: [call("finish")], model=cli.PILOT.model, lag=1.)
    go(env, "trade", p)
    n = len(p.bodies)
    a, b = (live.grant_path(env.home, cli.STUDIES[k]) for k in ("trade", "solo"))
    env.monkeypatch.setattr(env, "out", env.out.with_name("other"))
    with pytest.raises(FileNotFoundError):
        go(env, "solo", p, install=False)
    b.parent.mkdir(mode=0o700)
    b.write_text(a.read_text())
    b.chmod(0o600)
    with pytest.raises((ValueError, RuntimeError, PermissionError)):
        go(env, "solo", p, install=False)
    b.write_text(json.dumps(dict(json.loads(a.read_text()), study=cli.STUDIES["solo"].study)))
    with pytest.raises(ValueError, match="config"):
        go(env, "solo", p, install=False)
    assert len(p.bodies) == n


def test_no_command_runs_without_its_flags(monkeypatch):
    monkeypatch.setattr(live, "run", lambda cfg: pytest.fail("ran"))
    for bad in (["run", "trade"], ["run", "explore", "--live"], ["demo"], []):
        with pytest.raises(SystemExit):
            cli.main(bad)
    with pytest.raises(SystemExit):
        install_grant.main(["trade", "--approved-version", "x", "--approved-config", "y", *LIVE.FLAGS])
