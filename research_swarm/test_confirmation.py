"""Held-out confirmation panel. These tests compare implementations on panel seeds and never
assert, print or select on panel outcome values."""
import json
import random

import pytest

from agentonomics.reset_planning import ReferenceResetPlanner
from agentonomics.stress_analysis import aggregate
from agentonomics.stress_stream import StressConfig, iter_logs, run as frozen_run
from research_swarm import confirmation as conf
from research_swarm.evaluator import Design, NAMESPACE, ROUND_COUNT, trajectory
from research_swarm.investigator import __main__ as engine, diagnostic as lab, work

PANEL = json.loads(conf.PANEL.read_text())
SPEC = dict(primitive=lab.PRIMITIVE, control=dict(institution="C4", epsilon=0, K=.2),
            treatment=dict(institution="C4", epsilon=0, K=.35))


def test_frozen_files_and_panel_are_intact():
    panel = conf.verify()
    assert panel["seeds"] == list(range(10000, 10100))
    assert panel["workflow_version"] == work.fingerprint()


@pytest.mark.parametrize("seed", [10000, 10050, 10099, 2**40])
def test_investigators_cannot_submit_panel_seeds(seed):
    with pytest.raises(ValueError, match="seeds"):
        lab.validate(dict(SPEC, seeds=[seed]))


@pytest.mark.parametrize("i,e,k", [("C1", 0, 0), ("C2", .05, 1), ("C3", 0, .2), ("C4", 0, .35), ("C4", .05, 1),
                                   ("C5", .05, .05)])
def test_simulator_matches_reference_planner_on_panel_seeds(i, e, k):
    design = Design("organization", i, e, k)
    for seed in (10000, 10099):
        fast = list(trajectory(design, seed))
        slow = list(trajectory(design, seed, ReferenceResetPlanner))
        assert [(r["action"], r["delivery"], r["welfare"]) for r in fast] == \
               [(r["action"], r["delivery"], r["welfare"]) for r in slow]


def test_panel_seed_matches_independent_frozen_stream(tmp_path):
    path = tmp_path / "reference.gz"
    frozen_run(StressConfig("organization", "C5", .05, 1), 10042, path, namespace=NAMESPACE, rounds=ROUND_COUNT,
               population=1, planner_class=ReferenceResetPlanner)
    reference = aggregate(iter_logs(path), 1, ROUND_COUNT, {"screen": (5, ROUND_COUNT)})
    spec = lab.validate(dict(SPEC, control=dict(institution="C5", epsilon=.05, K=1), seeds=[0]))
    pair, = conf.measure(spec, [10042])
    assert pair["draws"] == reference["audit"]["draw_sha256"]
    assert pair["control"] == pytest.approx({m: reference["screen"]["metrics"][m] for m in lab.METRICS})


def test_panel_shocks_are_distinct_and_paired():
    spec = lab.validate(dict(SPEC, seeds=[0]))
    panel = {p["draws"] for p in conf.measure(spec, PANEL["seeds"])}
    agents = {p["draws"] for p in conf.measure(spec, range(100))}
    assert len(panel) == 100 and not panel & agents


def test_panel_never_enters_investigator_context(db_args):
    request = engine.body(db_args, 0, work.context(db_args.db, 0))
    text = json.dumps(request)
    assert not any(str(s) in text for s in PANEL["seeds"])
    assert all("calibration-200" not in path for path, _ in work.SOURCES)


@pytest.fixture
def db_args(tmp_path):
    from types import SimpleNamespace
    cfg = dict(study="t", agents=2, budget=1000, profile="pilot", submission="combined", archive="on-demand",
               arm="swarm", model=engine.MODEL, version="v")
    db = work.connect(tmp_path / "s")
    work.initialize(db, cfg)
    yield SimpleNamespace(**cfg, db=db)
    db.close()


@pytest.mark.parametrize("diffs,assertion,margin,survives", [
    ([.2] * 10, "increase", .05, True),
    ([.2, -.1] * 5, "increase", .05, False),
    ([-.3, -.2] * 5, "decrease", .05, True),
    ([0.0] * 10, "increase", .05, False),
    ([0.0] * 10, "no_difference", .05, True),
    ([.01, -.01] * 5, "no_difference", .05, True),
    ([.2, -.2] * 5, "no_difference", .05, False),
    ([.04] * 10, "no_difference", .01, False),
])
def test_decision_rule(diffs, assertion, margin, survives):
    assert conf.verdict(diffs, assertion, margin)["survives"] is survives


def test_confirm_end_to_end_on_explored_seeds():
    # Uses explored seeds 0-1 (known from the offline fixture), never the panel.
    claim = dict(id="x", control=SPEC["control"], treatment=SPEC["treatment"], metric="welfare",
                 assertion="increase", value=1.0)
    out = conf.confirm(claim, dict(PANEL, seeds=[0, 1]))
    assert out["survives"] and out["magnitude_preserved"] and len(out["pairs"]) == 2
    with pytest.raises(ValueError, match="stricter"):
        conf.confirm(dict(claim, assertion="no_difference", margin=.5), dict(PANEL, seeds=[0]))


def test_blinded_packet_hides_condition_and_includes_submit_text():
    def report(kind, text):
        content = json.dumps(dict(kind=kind, text=text, refs=[1], prediction="p", experiment={}))
        return dict(archive=[dict(id=1, kind="source", author=-1, refs=[], data=dict(text="memo")),
                             dict(id=7, kind="review", author=0, refs=[1], data=dict(text="review " + text))],
                    responses=[dict(actor=1, trace=dict(response=dict(choices=[dict(content=content)])),
                                    validation=dict(status="accepted", action=9, normalized=None))])
    items, key = conf.packet({"combined": report("review", "a"), "separate": report("submit", "b")},
                             random.Random(0))
    blob = json.dumps(items)
    for word in ("combined", "separate", '"kind"', "submit"):
        assert word not in blob
    assert any(i["content"].get("text") == "b" for i in items)
    assert {v["condition"] for v in key.values()} == {"combined", "separate"}
