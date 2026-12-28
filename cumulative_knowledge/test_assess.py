"""The offline assessment: matched tasks, scoring, and no leak of held-out data to a policy."""
import json
import random

import pytest

from . import assess as a, grid

pytestmark = pytest.mark.skipif(not grid.PATH.exists(), reason="the grid has not been built")
SCALE = dict(institution=.5, prior_bad=.7, delivery_cost=.4, report_error=.7, turnover=.7, replacement_cost=.7, mean=[.4, -.4, .1, .1], var=[.1, .1, .02, .07])


def tasks(seed=0):
    waves, runnable = a.world(seed)
    return [t for w in waves for ts in w for t in ts], runnable


def test_a_world_is_reproducible_and_balanced():
    assert a.world(3) == a.world(3)
    ts, runnable = tasks()
    assert len(ts) == 60 and all(sum(t["kind"] == f for t in ts) >= 12 for f in a.FAMILIES)
    assert len(runnable) == 14 * 5 * 12 and len(a.CELLS) == 1080


def test_held_out_markets_are_asked_about_and_never_run():
    ts, runnable = tasks()
    allowed, model, known = set(runnable), a.Model(SCALE), set()
    for t in ts[:24]:
        assert all((c in allowed) == (t["kind"] != "predict") for c in t["cells"])
        _, made = a.solve(t, known, model, runnable)
        assert len(made) <= a.LIMIT and len(set(made)) == len(made) and not set(made) & known and set(made) <= allowed
        known |= set(made)


def test_scoring_uses_the_truth_and_running_everything_is_right():
    ts, _ = tasks(1)
    for t in ts:
        y = [(a.TRUE[c][t["m"]], 0.) for c in t["cells"]]
        assert a.right(t, a.conclude(t, y))
        if t["kind"] != "predict":              # a single run of every named cell is enough: seed noise is small
            assert a.right(t, a.conclude(t, [(a.SEEN[c][t["m"]], 0.) for c in t["cells"]])) or t["kind"] in ("regime", "design")


def test_an_estimate_returns_a_known_run_and_grows_unsure_away_from_it():
    model, c = a.Model(SCALE), a.CELLS[500]
    near, sd = model.guess(c, {c}, 0)
    assert abs(near - a.SEEN[c][0]) < .01 and sd < .02
    centre, wide = model.guess(c, set(), 0)
    assert centre == SCALE["mean"][0] and abs(wide ** 2 - SCALE["var"][0]) < 1e-9


def test_a_policy_never_reads_the_truth(monkeypatch):
    ts, runnable = tasks(2)
    monkeypatch.setattr(a, "TRUE", None)
    pool = set(random.Random(0).sample(runnable, 60))
    for t in ts[:10]:
        a.solve(t, pool, a.Model(SCALE), runnable)


def test_the_grid_used_the_frozen_simulator_and_no_reserved_seed():
    from continuous_swarm.market_lab import version
    g = json.loads(grid.PATH.read_text())
    assert g["lab"] == version() and not {g["run_seed"], *g["truth_seeds"]} & set(range(10_000, 10_100))
