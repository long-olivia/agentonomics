"""Pilot harness validation; no registered pilot or production run in tests."""

from dataclasses import replace
import json

from agentonomics.pilot import (
    MEMORY_BYTES, MEMORY_RESERVE, SECONDS, Instrumentation, Probe,
    budget_stop, check_economic_invariants, execution_plan, registered_probes,
)
from agentonomics.planning import PlanningParameters
from agentonomics.policies import Policy
from agentonomics.randomness import EventRandomness
from agentonomics.reputation import Institution
from agentonomics.runner import OrganizationSchedule, SimulationRunner, initialize_market


def test_registered_pilot_grid_and_six_overlaps_are_exact():
    unique, main, scaling = registered_probes()
    assert len(main) == len(set(main)) == 240
    assert len(scaling) == len(set(scaling)) == 72
    assert len(set(main) & set(scaling)) == 6
    assert len(unique) == len(set(unique)) == 306
    assert set(unique) == set(main) | set(scaling)
    assert {probe.seed for probe in unique} == {0, 1, 2}
    assert {(probe.organizations, probe.rounds, probe.horizon) for probe in main} == {(2, 20, 3)}
    assert len({(probe.institution, probe.migration, probe.turnover, probe.reset, probe.epsilon) for probe in main}) == 80
    assert {probe.institution for probe in scaling} == {"C2", "C5"}
    assert {(probe.migration, probe.turnover, probe.reset, probe.epsilon) for probe in scaling} == {(.25, .1, True, .05)}
    for seed in range(3):
        assert len([probe for probe in scaling if probe.seed == seed]) == 24


def test_execution_plan_reuses_registered_runs_and_declares_only_repeated_diagnostics():
    jobs = execution_plan()
    unique, main, _ = registered_probes()
    assert len(jobs) == 327
    assert len({job["id"] for job in jobs}) == len(jobs)
    measured = [Probe(**job["probe"]) for job in jobs if job["kind"] == "measurement"]
    assert measured == list(unique)
    assert {job["kind"] for job in jobs} == {"measurement", "replay", "profile", "control"}
    assert sum(job["kind"] == "replay" for job in jobs) == 12
    assert sum(job["kind"] == "control" for job in jobs) == 8
    assert sum(job["kind"] == "profile" for job in jobs) == 1
    assert all(Probe(**job["probe"]) in main for job in jobs if job["kind"] in ("control", "profile"))


def test_budget_guards_have_time_and_memory_safety_reserves():
    assert budget_stop(0, 0) is None
    assert budget_stop(SECONDS - 2, 0) == "wall_time_safety_guard"
    assert budget_stop(0, MEMORY_BYTES - MEMORY_RESERVE) == "memory_safety_guard"
    assert budget_stop(SECONDS - 3, MEMORY_BYTES - MEMORY_RESERVE - 1) is None


def test_instrumentation_does_not_change_decisions_or_state(tmp_path):
    schedules = (OrganizationSchedule("org", "latent", ("slot1", "slot2")),)
    source = EventRandomness("validation", 0)
    settings = PlanningParameters(Institution.PORTABLE_AGENT, True, horizon=2)
    initial = initialize_market(schedules, ("left", "right"), source)
    expected = SimulationRunner(settings, schedules, source).run(initial, 1)
    instrumentation = Instrumentation(tmp_path)
    instrumentation.install()
    try:
        runner = SimulationRunner(settings, schedules, source)
        actual = runner.run(initial, 1)
        cache = runner._planner.cache_info()
        assert instrumentation.entry(runner._planner)["expansions"] == cache.misses
        assert 0 < len(instrumentation.entry(runner._planner)["states"]) <= cache.misses
    finally:
        instrumentation.close()
    assert actual == expected
    assert json.loads((tmp_path / "decisions.jsonl").read_text())["horizon"] == 2
    check_economic_invariants(actual)
    for policy in (Policy.ALWAYS_DELIVER, Policy.ALWAYS_WITHHOLD, Policy.MYOPIC, Policy.WITHHOLD_RESET):
        check_economic_invariants(SimulationRunner(replace(settings, institution=Institution.NONE),
                                                   schedules, source, policy=policy).run(initial, 1))
