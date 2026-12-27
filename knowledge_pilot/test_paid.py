"""The paid rules on the frozen live path: fake provider, scratch ledger, fake clock. Nothing here can reach the network."""
import json
import time

import pytest

from continuous_swarm import models
from continuous_swarm.models import key
from knowledge_economy import __main__ as cli, live as economy, scripted, world
from knowledge_economy.config import version as frozen_version
from knowledge_economy.test_boundary import FLAGS, LIVE, MODELS, env  # noqa: F401
from knowledge_pilot import paid, readout
from research_swarm import store


def earlier(env, tokens, arm="continuous-large/cswarm-earlier/swarm"):
    """Tokens already used today by a finished study."""
    db = store.connect(env.home / "live.sqlite")
    with store.transaction(db):
        db.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status,seen,cursor) VALUES(?,0,?,?,?,'done','[]',0)", (arm, store.utc_day(time.time()), tokens, tokens))
    db.close()


def install(env):
    paid.grant(["--charges-accepted", "--approved-version", paid.version(), "--approved-config", paid.CFG.digest(), *FLAGS], home=env.home, now=time.time())
    env.clock[0] += 1


def go(env, provider, grant=True):
    init = economy.Engine.__init__
    env.monkeypatch.setattr(LIVE.cs, "REFRESH", 0)
    if not getattr(init, "fake", False):
        def fake(self, *a, **k):
            init(self, *a, **{**k, "runner": scripted.lab})
        fake.fake = True
        env.monkeypatch.setattr(economy.Engine, "__init__", fake)
    if grant:
        install(env)
    env.monkeypatch.setattr(LIVE.live, "request", provider)
    env.monkeypatch.setattr(models, "request", lambda path, key, org, project=None, body=None, timeout=30: provider(path, key, org, project, body))
    return paid.run(paid.CFG, env.home, env.out, clock=time.time)


def test_the_pilot_finishes_in_one_day_though_the_free_tokens_are_gone_and_charges_appear(env):
    earlier(env, 1_084_952)
    earlier(env, 545_645, "continuous/mini/swarm")
    p = MODELS.Reported(scripted.backend("narrow").script, cost="0.55")
    p.used = 1_084_952                                      # what OpenAI already reports for the day
    r = go(env, p)
    assert r["reason"] == "the planned days are over" and len(p.bodies) == 60
    assert readout.read(env.out)["criteria"]["usable"]
    log = world.readonly(env.out / "organization.sqlite")
    assert json.loads(log.execute("SELECT body FROM events WHERE kind='run_started'").fetchone()[0])["version"] == frozen_version()


def test_charges_above_the_ceiling_halt_it(env):
    p = MODELS.Reported(cost="9.99")

    def script(me, k, v):
        if len(p.bodies) >= 12:
            p.cost = "10.01"
        return []
    p.script = script
    with pytest.raises(RuntimeError, match="above the"):
        go(env, p)
    assert len(p.bodies) == 15


def test_the_token_ceiling_holds(env):
    class Long(MODELS.Reported):
        def __call__(self, path, *a, **k):
            r = super().__call__(path, *a, **k)
            if path == "chat/completions":
                with self.lock:
                    self.used += 30_000
                r["usage"]["prompt_tokens"] += 30_000
                r["usage"]["total_tokens"] += 30_000
            return r
    p = Long(lambda *a: [])
    try:
        assert go(env, p)["reason"] == "lifetime budget reached"
    except Exception:                               # a reply above its reservation may halt the run instead; either way the ceiling holds
        pass
    assert p.bodies and p.used <= paid.TOKENS


def test_use_the_ledger_cannot_explain_still_halts_it(env):
    p = MODELS.Reported(lambda *a: [], outside=5000)
    with pytest.raises(RuntimeError, match="something else"):
        go(env, p)
    assert not p.bodies


def test_grants_for_the_free_and_the_paid_run_do_not_cover_each_other(env):
    p = MODELS.Reported(lambda *a: [])
    with pytest.raises(SystemExit):
        paid.grant(["--approved-version", paid.version(), "--approved-config", paid.CFG.digest(), *FLAGS], home=env.home, now=time.time())
    with pytest.raises(FileNotFoundError):
        go(env, p, grant=False)
    install(env)
    path = economy.grant_path(env.home, paid.CFG)
    good = json.loads(path.read_text())
    assert good["policy"] == paid.POLICY and good["budget"] == paid.TOKENS
    for k, v in dict(policy=economy.POLICY, version=frozen_version(), config=cli.STUDIES["pilot"].digest()).items():
        path.write_text(json.dumps(dict(good, **{k: v})))
        with pytest.raises((ValueError, PermissionError, RuntimeError)):
            go(env, p, grant=False)
    assert not p.bodies


def test_preflight_passes_with_todays_charge_and_fails_above_the_ceiling(env):
    earlier(env, 1_084_952)
    for cost, ok in (("0.55", True), ("10.5", False)):
        p = MODELS.Reported(cost=cost)
        p.used = 1_084_952
        env.monkeypatch.setattr(LIVE.live, "request", p)
        assert paid.preflight(paid.CFG, home=env.home, clock=time.time) is ok and not p.bodies


def test_only_the_study_name_and_token_ceiling_differ_from_the_frozen_pilot():
    a, b = cli.STUDIES["pilot"].public(), paid.CFG.public()
    assert {k for k in a if a[k] != b[k]} == {"study", "budget"} and key(paid.CFG).startswith("continuous-large/")
