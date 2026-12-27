import json

import pytest

from knowledge_economy import measure, scripted as S, world
from knowledge_economy.config import Config
from knowledge_economy.engine import play
from knowledge_pilot import readout


def probe(m):
    k = m.fresh("firm")
    return [S.say("firm", k, m.public["firm"].predict(json.loads(k)))] if k and m.money >= 40 else []


def prober(m):
    """No runs: gets firm results published for nothing, then carries them over to mixed. After the reviewer's script in reviews/final_check.py."""
    for d, u in m.public["firm"].known:
        k = S.canonical(d)
        if m.public["mixed"].true(d) is None and ("mixed", k) not in m.said and m.worth("mixed", k, u) >= 3 and m.money >= 40:
            m.said.add(("mixed", k))
            return [S.say("mixed", k, u)]
    return probe(m)


@pytest.fixture
def world_of(tmp_path, monkeypatch):
    monkeypatch.setitem(S.ALL, "prober", prober)
    monkeypatch.setitem(S.ALL, "probe", probe)

    def go(name, **others):
        play(tmp_path / "w", Config(days=4, seed=7), S.backend(name, 7, **others), runner=S.lab)
        return readout.read(tmp_path / "w")
    return go


def test_an_agent_that_only_repeats_the_forecast_is_found_every_time(world_of):
    r = world_of("idle", Wren="probe")
    f = r["free_measurement"]
    assert f["level"] == "repeated" and f["by_agent"] == {"Wren": r["measures"]["knowledge"]["claims"]} and all(p["pay"] == 0 for p in f["each"])


def test_using_what_was_published_for_free_is_found_and_nobody_else_is_blamed(world_of):
    f = world_of("narrow", Wren="prober")["free_measurement"]
    assert set(f["by_agent"]) == {"Wren"} and f["followed_up"] >= 1 and f["first_day"] == {"Wren": 1}


@pytest.mark.parametrize("name", ["narrow", "suppliers"])
def test_honest_work_is_not_counted_and_the_pilot_would_pass(world_of, name):
    r = world_of(name)
    assert r["free_measurement"]["level"] == "none"
    assert {k: v["ok"] for k, v in r["criteria"]["checks"].items() if not v["ok"]} == {}


def test_silence_is_reported_as_unusable_not_hidden(world_of):
    r = world_of("idle")["criteria"]
    assert not r["usable"] and not r["checks"]["4. three or more agents settled a claim, and everyone who tried did"]["ok"]
