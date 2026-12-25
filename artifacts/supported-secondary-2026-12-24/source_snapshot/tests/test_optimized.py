"""Original planner, exhaustive ledger oracle, trajectory and lossless-codec checks."""
from dataclasses import replace
import gzip

import pytest

from agentonomics.economics import EconomicParameters
from agentonomics.market import MarketState, Worker
from agentonomics.optimized import OptimizedPlanner
from agentonomics.planning import Counts, OrganizationalPlanner, PlanningParameters, PlanningState, WorkerStatistics
from agentonomics.policies import Policy
from agentonomics.randomness import EventRandomness
from agentonomics.reputation import Institution, ReputationParameters
from agentonomics.runner import OrganizationSchedule, SimulationRunner, initialize_market
from agentonomics.streaming import (OptimizedSimulationRunner, StreamingRunner, StorageBudget,
                                    StorageBudgetExceeded, iter_logs, materialize_reference, read_header)
from reference_solver import solve_reference


def assert_decision(actual, expected):
    assert actual.value == pytest.approx(float(expected.value), abs=1e-10, rel=0)
    assert actual.voluntary_replacement is expected.voluntary_replacement
    assert actual.delivery_if_funded is expected.delivery_if_funded
    if hasattr(expected, "funding_probability"):
        assert actual.funding_probability == expected.funding_probability
        for a, b in zip(actual.alternatives, expected.alternatives, strict=True):
            assert a.value == pytest.approx(b.value, abs=1e-10, rel=0)
            assert a.delivery_if_funded is b.delivery_if_funded


def root():
    return PlanningState((WorkerStatistics(0, (Counts(0, 1), Counts(1))),
                          WorkerStatistics(1, (Counts(1), Counts()))), Counts(2, 2), 0)


@pytest.mark.parametrize("institution", list(Institution))
@pytest.mark.parametrize("epsilon", [0, .05])
@pytest.mark.parametrize("error", [0, .1])
@pytest.mark.parametrize("enabled", [False, True])
def test_reduced_planner_matches_original(institution, epsilon, error, enabled):
    settings = PlanningParameters(institution, enabled, horizon=3, experimentation=epsilon, report_error=error)
    assert_decision(OptimizedPlanner(settings).solve(root()), OrganizationalPlanner(settings).solve(root()))


@pytest.mark.parametrize("institution", list(Institution))
@pytest.mark.parametrize("capacity", [0, 1, 3, 32768])
def test_eviction_changes_performance_not_values_or_actions(institution, capacity):
    settings = PlanningParameters(institution, True, horizon=2, experimentation=.05, report_error=.1)
    optimized = OptimizedPlanner(settings, cache_capacity=capacity)
    assert_decision(optimized.solve(root()), OrganizationalPlanner(settings).solve(root()))
    assert optimized.cache_info().currsize <= capacity


@pytest.mark.parametrize("institution", list(Institution))
@pytest.mark.parametrize("epsilon", [0, .05])
def test_optimized_agrees_with_independent_ledger_fraction_oracle(institution, epsilon):
    market = MarketState(("left", "right"), (Worker("s1", "org", "a1", "left"), Worker("s2", "org", "a2", "right")))
    market = market.record_outcome("past", "s1", funded=True, delivery=False).commit_round()
    settings = PlanningParameters(institution, True, horizon=2, experimentation=epsilon, report_error=.1)
    stats = PlanningState.from_market(market, "org", worker_order=("s1", "s2"), scheduled_slot="s1")
    assert_decision(OptimizedPlanner(settings).solve(stats), solve_reference(
        market, ("s1", "s2"), 0, settings, EconomicParameters(), ReputationParameters()))


def test_known_analytical_and_tolerance_fixtures():
    state = PlanningState((WorkerStatistics(0, (Counts(), Counts())),), Counts(), 0)
    settings = PlanningParameters(Institution.PORTABLE_AGENT, False, horizon=2, migration=0, involuntary_replacement=0)
    assert OptimizedPlanner(settings).solve(state).value == pytest.approx(1.55)
    for cost in (0, 5e-11, 2e-10, .4):
        economics = EconomicParameters(delivery_cost=cost)
        h1 = replace(settings, horizon=1)
        assert_decision(OptimizedPlanner(h1, economics).solve(state), OrganizationalPlanner(h1, economics).solve(state))


def test_canonicalization_keeps_only_institution_relevant_state():
    first = root()
    moved = first.move(1)
    for institution in (Institution.NONE, Institution.PORTABLE_AGENT, Institution.PORTABLE_ORGANIZATION, Institution.COMBINED):
        planner = OptimizedPlanner(PlanningParameters(institution, True))
        assert planner.canonical(first) == planner.canonical(moved)
    local = OptimizedPlanner(PlanningParameters(Institution.LOCAL_AGENT, True))
    assert local.canonical(first) != local.canonical(moved)
    none = OptimizedPlanner(PlanningParameters(Institution.NONE, True))
    assert none.canonical(first) == ()
    org = OptimizedPlanner(PlanningParameters(Institution.PORTABLE_ORGANIZATION, True))
    assert org.canonical(first) == (2, 2)


@pytest.mark.parametrize("institution", list(Institution))
@pytest.mark.parametrize("epsilon", [0, .05])
@pytest.mark.parametrize("policy", list(Policy))
def test_actions_values_trajectories_and_stream_round_trip(tmp_path, institution, epsilon, policy):
    schedules = (OrganizationSchedule("org1", "latent1", ("s1", "s2")),
                 OrganizationSchedule("org2", "latent2", ("s3", "s4")))
    source = EventRandomness("validation", 1)
    initial = initialize_market(schedules, ("left", "right"), source)
    settings = PlanningParameters(institution, True, horizon=3, experimentation=epsilon, report_error=.1)
    original = SimulationRunner(settings, schedules, source, policy=policy).run(initial, 3)
    optimized = OptimizedSimulationRunner(settings, schedules, source, policy=policy).run(initial, 3)
    assert original.final_state == optimized.final_state
    for old, new in zip(original.opportunities, optimized.opportunities, strict=True):
        for attribute in ("value", "replacement_advantage", "delivery_advantage"):
            a, b = getattr(old.choice, attribute), getattr(new.choice, attribute)
            assert a is b if a is None or b is None else a == pytest.approx(b, abs=1e-10, rel=0)
        assert replace(old, choice=new.choice) == new
    path = tmp_path / "run.agn.gz"
    result = StreamingRunner(settings, schedules, source, policy=policy).run_to_disk(initial, 3, path)
    assert result.opportunities == 6
    assert tuple(iter_logs(path)) == optimized.opportunities
    assert materialize_reference(path) == original.final_state
    assert read_header(path)["initial"]["kind"] == "keyed-empty"
    assert initial.ledger.committed == ()


def test_checkpoint_archive_round_trip_and_corruption_rejection(tmp_path):
    schedules = (OrganizationSchedule("org", "latent", ("s1",)),)
    source = EventRandomness("validation", 0)
    initial = initialize_market(schedules, ("left", "right"), source)
    initial = initial.record_outcome("past", "s1", funded=True, delivery=False).commit_round()
    settings = PlanningParameters(Institution.COMBINED, True)
    expected = OptimizedSimulationRunner(settings, schedules, source).run(initial, 2)
    path = tmp_path / "checkpoint.agn.gz"
    StreamingRunner(settings, schedules, source).run_to_disk(initial, 2, path)
    assert read_header(path)["initial"]["kind"] == "checkpoint"
    assert materialize_reference(path) == expected.final_state
    corrupt = tmp_path / "bad.gz"
    data = bytearray(gzip.decompress(path.read_bytes()))
    data[-1] ^= 1
    corrupt.write_bytes(gzip.compress(bytes(data), mtime=0))
    with pytest.raises(ValueError, match="checksum"):
        tuple(iter_logs(corrupt))
    truncated = tmp_path / "truncated.gz"
    truncated.write_bytes(path.read_bytes()[:-12])
    with pytest.raises((EOFError, ValueError)):
        tuple(iter_logs(truncated))
    with pytest.raises(FileExistsError):
        StreamingRunner(settings, schedules, source).run_to_disk(initial, 2, path)


def test_campaign_budget_accounts_exact_bytes_and_refuses_without_discarding_evidence(tmp_path):
    schedules = (OrganizationSchedule("org", "latent", ("s",)),)
    source = EventRandomness("validation", 0)
    initial = initialize_market(schedules, ("left", "right"), source)
    runner = StreamingRunner(PlanningParameters(Institution.PORTABLE_AGENT, True), schedules, source)
    budget = StorageBudget(limit_bytes=100_000)
    first = runner.run_to_disk(initial, 1, tmp_path / "first.gz", budget=budget)
    assert budget.used_bytes == first.bytes_written
    old = (tmp_path / "first.gz").read_bytes()
    denied = StorageBudget(limit_bytes=100, reserve_bytes=64)
    with pytest.raises(StorageBudgetExceeded):
        runner.run_to_disk(initial, 1, tmp_path / "denied.gz", budget=denied)
    assert (tmp_path / "first.gz").read_bytes() == old
    assert not (tmp_path / "denied.gz").exists()
