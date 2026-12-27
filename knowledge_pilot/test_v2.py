"""The 25,000-token version and its smoke test on the frozen live path: fake provider, scratch ledger, fake clock. Nothing here can reach the network."""
import json
import shutil
import time

import pytest

from continuous_swarm import models
from continuous_swarm.models import key
from knowledge_economy import __main__ as cli, live as economy, prompts, scripted, world
from knowledge_economy.test_boundary import FLAGS, LIVE, MODELS, env  # noqa: F401
from knowledge_pilot import contexts, v2

SMOKE, PILOT = v2.STUDIES["smoke"], v2.STUDIES["pilot"]
quiet = lambda me, k, v: [dict(tool="rest", args={})]


class Provider(MODELS.Reported):
    """``cut`` and ``lose`` name calls, counted from 1, that are cut off at the limit or time out. ``wrote`` is what every other reply uses."""
    def __init__(self, script=quiet, cut=(), lose=(), wrote=9000, **k):
        super().__init__(script, **k)
        self.cut, self.lose, self.wrote, self.waits = set(cut), set(lose), wrote, []

    def __call__(self, path, *a, **k):
        r = super().__call__(path, *a, **k)
        if path == "chat/completions":
            n = int(r["id"][1:])
            if n in self.lose:
                raise TimeoutError
            more = v2.OUTPUT if n in self.cut else self.wrote
            with self.lock:
                self.used += more - r["usage"]["completion_tokens"]
            r["usage"].update(completion_tokens=more, total_tokens=r["usage"]["prompt_tokens"] + more)
            if n in self.cut:
                r["choices"][0].update(finish_reason="length", message=dict(role="assistant", content=""))
        return r


@pytest.fixture(scope="module")
def replayed(tmp_path_factory):
    out = tmp_path_factory.mktemp("worlds")
    return contexts.worlds(out)


@pytest.fixture
def again(replayed):
    def go(out, data):
        return {k: shutil.copy(f, f"{out}/{k}.sqlite") for k, f in replayed.items()}
    return go


def go(env, p, stage="smoke", grant=True):
    cfg, init = v2.STUDIES[stage], v2.Engine.__init__
    env.monkeypatch.setattr(LIVE.cs, "REFRESH", 0)
    if not getattr(init, "fake", False):
        def fake(self, *a, **k):
            init(self, *a, **{**k, "runner": scripted.lab})
        fake.fake = True
        env.monkeypatch.setattr(v2.Engine, "__init__", fake)
    if grant:
        env.clock[0] += 1
        v2.grant([stage, "--approved-version", v2.version(), "--approved-config", cfg.digest(), *FLAGS], home=env.home, now=time.time())
        env.clock[0] += 1
    env.monkeypatch.setattr(LIVE.live, "request", p)

    def send(path, key, org, project=None, body=None, timeout=30):
        p.waits.append(timeout)
        return p(path, key, org, project, body)
    env.monkeypatch.setattr(models, "request", send)
    return v2.run(cfg, env.home, env.out, clock=time.time)


def held(env, cfg):
    return LIVE.rows(env, "SELECT status,reserved,charged FROM calls WHERE arm=? ORDER BY id", key(cfg))


def test_the_world_and_its_instructions_are_the_frozen_ones():
    a = cli.STUDIES["pilot"].public()
    assert {k for k, v in PILOT.public().items() if a[k] != v} == {"study", "budget", "output_tokens", "timeout"}
    assert {k for k, v in SMOKE.public().items() if a[k] != v} == {"study", "budget", "output_tokens", "timeout", "days"}
    assert all(prompts.system(PILOT, n) == prompts.system(contexts.FAILED, n) for n in PILOT.names())


def test_the_contexts_follow_the_rule_and_were_not_picked_by_hand():
    data = contexts.load()
    cs = data["contexts"]
    assert len(cs) == 10 and sum(c["was_cut_off"] for c in cs.values()) == 7 and all(cs[k]["was_cut_off"] for k in data["waves"][0].values())
    source = contexts.RUNS / contexts.FAILED.study
    if source.exists():
        assert contexts.build() == data


def test_a_good_smoke_test_sends_ten_old_prompts_and_passes(env, again):
    p = Provider()
    r = go(env, p)
    assert r["reason"] == "all calls are done" and len(p.bodies) == 10 and set(p.waits) == {600}
    data = contexts.load()
    assert sorted(b["messages"][1]["content"] for b in p.bodies) == sorted(c["user"] for c in data["contexts"].values())
    assert {(b["max_completion_tokens"], b["reasoning_effort"], b["model"]) for b in p.bodies} == {(25000, "high", models.LARGE)}
    v = v2.verdict(env.out, again)
    assert v["passed"] and v["tokens"] == p.used == r["tokens"]


def test_the_old_replies_that_were_readable_would_have_passed(replayed, tmp_path):
    data = contexts.load()
    for k, c in data["contexts"].items():
        if not c["was_cut_off"]:
            calls, refused = v2.tried(shutil.copy(replayed[k], tmp_path / k), c["agent"], data["replies"][k])
            assert calls and not refused


@pytest.mark.parametrize("bad", [dict(cut={3}), dict(lose={2})])
def test_one_unusable_reply_in_the_first_wave_ends_the_test_for_good(env, again, bad):
    p = Provider(**bad)
    r = go(env, p)
    assert r["reason"].startswith("early stop: 1 unusable of 5") and len(p.bodies) == 5
    assert not v2.verdict(env.out, again)["passed"]
    rows = held(env, SMOKE)
    lost = [x for x in rows if x[0] == "uncertain"]
    assert len(lost) == len(p.lose) and all(charged == reserved for _, reserved, charged in lost)          # a lost call keeps its full size
    assert r["tokens"] == sum(x[2] for x in rows)
    if p.cut:
        assert max(x[2] for x in rows) >= v2.OUTPUT                                                           # a cut-off reply is charged in full
    assert go(env, p)["reason"].startswith("early stop") and len(p.bodies) == 5


def test_a_bad_second_wave_a_long_reply_or_useless_requests_fail_it(env, again):
    p = Provider(cut={8})
    go(env, p)
    assert len(p.bodies) == 10 and not v2.verdict(env.out, again)["checks"]["every reply usable"]


def test_a_reply_near_the_limit_fails_it(env, again):
    go(env, Provider(wrote=20_001))
    v = v2.verdict(env.out, again)
    assert [k for k, ok in v["checks"].items() if not ok] == ["no reply above 20,000 output tokens"]


def test_requests_that_do_not_work_in_their_world_fail_it(env, again):
    go(env, Provider(lambda me, k, v: [dict(tool="claim", args=dict(system="local", design={}, values={}))]))
    v = v2.verdict(env.out, again)
    assert v["requests"] == "0 of 10" and not v["passed"] and v["checks"]["every reply usable"]


def test_the_budget_covers_ten_calls_that_all_go_wrong():
    size = lambda user, me: len(prompts.system(SMOKE, me).encode()) + len(user.encode()) + 512 + v2.OUTPUT
    assert sum(size(c["user"], c["agent"]) for c in contexts.load()["contexts"].values()) <= SMOKE.budget <= economy.DAY


def test_any_charge_halts_the_smoke_test(env):
    p = Provider()

    def script(me, k, v):
        p.cost = "0.01"
        return quiet(me, k, v)
    p.script = script
    with pytest.raises(RuntimeError, match="historical baseline"):
        go(env, p)
    assert len(p.bodies) == 5


def test_no_step_can_pass_the_free_tokens_of_the_day(env):
    db = LIVE.store.connect(env.home / "live.sqlite")
    with LIVE.store.transaction(db):
        db.execute("INSERT INTO calls(arm,agent,day,reserved,charged,status,seen,cursor) VALUES('continuous-large/cswarm-x/swarm',0,?,1,?,'done','[]',0)", (LIVE.store.utc_day(time.time()), 750_000))
    db.close()
    p = Provider()
    assert go(env, p)["reason"] == "daily budget reached" and not p.bodies


def test_the_pilot_is_closed_until_the_smoke_test_has_passed(env, monkeypatch, tmp_path):
    monkeypatch.setattr(v2, "RUNS", tmp_path / "none")
    p = Provider()
    for grant in (True, False):
        with pytest.raises(SystemExit, match="has not passed"):
            go(env, p, "pilot", grant)
    assert not p.bodies


def test_the_pilot_stops_once_it_has_failed_and_finishes_otherwise(env, monkeypatch):
    monkeypatch.setattr(v2, "allowed", lambda cfg: None)
    p = Provider(lambda me, k, v: [], cut={1, 2, 7, 11})          # an empty list does nothing and keeps the day open; "rest" would end it
    r = go(env, p, "pilot")
    assert r["reason"].startswith("early stop: 4") and len(p.bodies) == 15
    assert go(env, p, "pilot")["reason"].startswith("early stop") and len(p.bodies) == 15


def test_the_pilot_finishes_over_several_free_days(env, monkeypatch):
    monkeypatch.setattr(v2, "allowed", lambda cfg: None)
    p, days = Provider(scripted.backend("narrow").script, cut={4, 20, 33}, wrote=11_000), []
    for _ in range(5):
        r = go(env, p, "pilot")
        days.append(p.used)
        if r["reason"] == "the planned days are over":
            break
        assert r["reason"] == "daily budget reached"
        env.clock[0] += 86400
        p.used = 0
    assert r["reason"] == "the planned days are over" and len(p.bodies) == 60 and max(days) <= economy.DAY and len(days) == 2
    assert world.readonly(env.out / "organization.sqlite").execute("SELECT count(*) FROM events WHERE kind='reply_rejected'").fetchone()[0] == 3
