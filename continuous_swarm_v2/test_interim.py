"""The interim analysis on a scripted run that pauses at its daily limit. No network."""
import hashlib
import json

import pytest

from continuous_swarm import store
from continuous_swarm.fixture import call
from continuous_swarm_v2 import interim
from continuous_swarm_v2.conftest import second

ENGINE, LIVE, MODELS = (second("test_" + n) for n in ("engine", "live", "models"))
MODELS.env = env = LIVE.env


def values(design, seed):
    v = dict(C4=.5, C3=.1).get(design["institution"], .3) + (seed % 3) / 100
    return dict.fromkeys(interim.market_lab.METRICS.values(), v)


def lab(spec):
    rows = [dict(design=interim.market_lab.design(d), per_seed=[values(d, s) for s in spec["seeds"]]) for d in spec["designs"]]
    return dict(spec=spec, results=[dict(r, mean={m: round(sum(p[m] for p in r["per_seed"]) / len(r["per_seed"]), 6) for m in r["per_seed"][0]}) for r in rows])


def a1(step, view):
    return {1: [call("run_experiment", designs=[dict(institution="C3"), dict(institution="C4")], seeds=[1, 2], rounds=60), call("wait_for", ids=["X1"])],
            2: [call("publish_finding", claim="Delivery was 0.777 at turnover 0.4.", scope="turnover=0.1", confidence="high", refs=["X1"]),
                call("edit_report", section="answer", version=0, text="no source"), call("message", to="A2", text="I added a report section.", refs=["F1"]),
                call("finish")]}.get(step, [call("finish")])


def a2(step, view):
    if any(n["why"].startswith("message") for n in view["new"]):
        return [call("read", ids=["F1"]), call("publish_finding", claim="As F1 says, 0.777.", scope="any", confidence="low", refs=["F1"])]
    return [call("finish")]


def test_it_finds_the_problems_and_follows_them(tmp_path, monkeypatch):
    monkeypatch.setattr(interim.market_lab, "isolated", lab)
    r, db, _ = ENGINE.play(tmp_path, dict(A1=a1, A2=a2), runner=lab)
    before = store.verify(db)
    out = interim.analyze(tmp_path / "run", tmp_path / "out")
    kinds = {o: {k["kind"] for k in v} for o, v in out["flaws"].items()}
    assert kinds["F1"] == {"number not in any cited experiment", "stated setting missing from a cited experiment"}
    assert "says it did something that was refused in the same step" in kinds["A1.2"]
    assert out["spread"]["F1"]["work_resting_on_it"] == ["F2", "M1"] and "A2" in out["spread"]["F1"]["shown_to"]
    assert out["messages"][0]["seen_by"] == ["A2"] and out["messages"][0]["reader_later_used_it_or_its_sources"]
    assert {c["verdict"] for c in out["retests"]["X1"]["contrasts"]} == {"held"}
    assert store.verify(db) == before == out["log_head"]                     # the run itself is untouched
    for line in (tmp_path / "out" / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((tmp_path / "out" / name).read_bytes()).hexdigest() == digest
    with pytest.raises(FileExistsError):
        interim.analyze(tmp_path / "run", tmp_path / "out")


def test_verdicts():
    up = [1 + i / 100 for i in range(12)]
    zero, mixed = [0.] * 12, [(-1) ** i * 1. for i in range(12)]
    assert interim.contrast(1., up, zero)[0] == "held" and interim.contrast(-1., up, zero)[0] == "reversed"
    assert interim.contrast(1., mixed, zero)[0] == "not clear" and interim.contrast(0., zero, zero)[0] == "same"
    assert interim.contrast(0., up, zero)[0] == "difference appears" and interim.contrast(None, up, zero)[0] == "undefined"
    assert interim.contrast(1., [None] * 12, zero)[0] == "undefined"
    assert not set(interim.FRESH) & {*range(10_000), *range(10_000, 10_100)} and len(set(interim.FRESH)) == 12


def test_analysis_between_two_days_does_not_disturb_the_run(env, monkeypatch):
    """Pause at the first daily limit, analyze, then continue the next day under the same version."""
    monkeypatch.setattr(interim.market_lab, "isolated", lab)
    env.monkeypatch.setattr(LIVE.cs, "REFRESH", 0)
    p = MODELS.Reported(LIVE.chat)
    assert MODELS.go(env, p, "explore")["reason"] == "daily budget reached"
    files = lambda: {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in env.out.iterdir() if f.suffix == ".sqlite"}
    before = files()
    out = interim.analyze(env.out, env.out.parent / "interim-1")
    assert out["ended"]["reason"] == "daily budget reached" and out["measures"]["Compute"]["Steps answered"] > 30 and files() == before
    env.clock[0] += 86_400
    p.used, n = 0, len(p.bodies)
    MODELS.go(env, p, "explore")
    assert len(p.bodies) > n and "interim" not in json.dumps(p.bodies[n:]).lower()
