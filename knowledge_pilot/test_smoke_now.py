"""The paid launcher of the smoke test. Fake provider, scratch ledger, fake clock; no network."""
import time

import pytest

from continuous_swarm import models
from knowledge_economy.test_boundary import FLAGS, LIVE, env  # noqa: F401
from knowledge_pilot import smoke_now, v2
from knowledge_pilot.test_paid import earlier
from knowledge_pilot.test_v2 import Provider, again, quiet, replayed  # noqa: F401


def go(env, p, grant=True):
    env.monkeypatch.setattr(LIVE.cs, "REFRESH", 0)
    if grant:
        env.clock[0] += 1
        smoke_now.grant(["--charges-accepted", "--approved-version", smoke_now.version(), "--approved-config", smoke_now.CFG.digest(), *FLAGS], home=env.home, now=time.time())
        env.clock[0] += 1
    env.monkeypatch.setattr(LIVE.live, "request", p)
    env.monkeypatch.setattr(models, "request", lambda path, key, org, project=None, body=None, timeout=30: p(path, key, org, project, body))
    return smoke_now.run(smoke_now.CFG, env.home, env.out, clock=time.time)


def today(env, p):
    earlier(env, 1_791_614)
    earlier(env, 545_645, "continuous/mini/swarm")
    p.used = 1_791_614
    return p


def test_it_runs_after_the_free_tokens_are_gone_and_its_result_counts(env, again):
    p = today(env, Provider(cost="8.00"))
    env.monkeypatch.setattr(LIVE.live, "request", p)
    assert smoke_now.preflight(smoke_now.CFG, home=env.home, clock=time.time)
    r = go(env, p)
    assert r["reason"] == "all calls are done" and len(p.bodies) == 10 and r["tokens"] <= smoke_now.CFG.budget
    assert v2.verdict(env.out, again)["passed"]


def test_it_still_stops_early(env):
    p = today(env, Provider(cost="8.00", cut={2}))
    assert go(env, p)["reason"].startswith("early stop") and len(p.bodies) == 5


def test_charges_above_the_ceiling_halt_it(env):
    p = today(env, Provider(cost="8.00"))

    def script(me, k, v):
        p.cost = "13.01"
        return quiet(me, k, v)
    p.script = script
    with pytest.raises(RuntimeError, match="above the"):
        go(env, p)
    assert len(p.bodies) == 5


def test_other_use_or_a_missing_consent_stops_it(env):
    with pytest.raises(SystemExit):
        smoke_now.grant(["--approved-version", smoke_now.version(), "--approved-config", smoke_now.CFG.digest(), *FLAGS], home=env.home, now=time.time())
    p = Provider(outside=5000)
    with pytest.raises(RuntimeError, match="something else"):
        go(env, p)
    assert not p.bodies
