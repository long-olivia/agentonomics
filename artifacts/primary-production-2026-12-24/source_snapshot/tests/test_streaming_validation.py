"""Audit edge cases and registered scoring sensitivities for optimized execution."""
from dataclasses import replace
import struct

import pytest

from agentonomics import streaming
from agentonomics.market import MarketState, Worker
from agentonomics.optimized import OptimizedPlanner
from agentonomics.planning import Counts, OrganizationalPlanner, PlanningParameters, PlanningState, WorkerStatistics
from agentonomics.policies import Policy, PolicyChoice
from agentonomics.randomness import EventKey, EventRandomness
from agentonomics.reputation import Institution, ReputationParameters
from agentonomics.runner import OrganizationSchedule, SimulationRunner, initialize_market
from agentonomics.streaming import StreamingRunner, iter_logs


@pytest.mark.parametrize("institution", list(Institution))
@pytest.mark.parametrize("alpha,beta", [(1, 1), (1, 3), (3, 1)])
@pytest.mark.parametrize("weight", [0, .5, 1])
def test_registered_scoring_sensitivities_agree_with_original(institution, alpha, beta, weight):
    settings = PlanningParameters(institution, True, horizon=2, report_error=.1, experimentation=.05)
    state = PlanningState((WorkerStatistics(0, (Counts(2, 1), Counts(0, 1))),
                           WorkerStatistics(1, (Counts(), Counts(1)))), Counts(4, 3), 0)
    reputation = ReputationParameters(alpha, beta, weight)
    reference = OrganizationalPlanner(settings, reputation=reputation).solve(state)
    optimized = OptimizedPlanner(settings, reputation=reputation).solve(state)
    assert abs(reference.value - optimized.value) <= 1e-10
    assert (reference.voluntary_replacement, reference.delivery_if_funded) == (
        optimized.voluntary_replacement, optimized.delivery_if_funded)


def test_retired_alias_reuse_is_rejected_like_reference(tmp_path):
    source = EventRandomness("validation", 0)
    schedules = (OrganizationSchedule("org", "latent", ("slot",)),)
    # Opaque externally supplied starting labels may coincide with a future
    # generated label; no assumption of unique hashes replaces the exact guard.
    old_id = source.opaque_identifier(EventKey("latent", "slot", 2), "forced-agent")
    initial = MarketState(("left", "right"), (Worker("slot", "org", old_id, "left"),))
    settings = PlanningParameters(Institution.NONE, False, involuntary_replacement=1)
    for runner in (SimulationRunner(settings, schedules, source), StreamingRunner(settings, schedules, source)):
        with pytest.raises(ValueError, match="never have been used"):
            if isinstance(runner, StreamingRunner):
                runner.run_to_disk(initial, 2, tmp_path / "invalid.gz")
            else:
                runner.run(initial, 2)


def test_existing_transaction_id_reuse_is_rejected_like_reference(tmp_path):
    source = EventRandomness("validation", 0)
    schedules = (OrganizationSchedule("org", "latent", ("slot",)),)
    initial = initialize_market(schedules, ("left", "right"), source)
    tx = source.opaque_identifier(EventKey("latent", "slot", 2), "transaction")
    initial = initial.record_outcome(tx, "slot", funded=True, delivery=True).commit_round()
    settings = PlanningParameters(Institution.NONE, False)
    with pytest.raises(ValueError, match="duplicate transaction"):
        SimulationRunner(settings, schedules, source).run(initial, 1)
    with pytest.raises(ValueError, match="duplicate transaction"):
        StreamingRunner(settings, schedules, source).run_to_disk(initial, 1, tmp_path / "duplicate.gz")


def test_audit_does_not_invoke_planning_and_preserves_float_bits(tmp_path, monkeypatch):
    source = EventRandomness("validation", 0)
    schedules = (OrganizationSchedule("org", "latent", ("slot",)),)
    initial = initialize_market(schedules, ("left", "right"), source)
    diagnostics = (-0.0, 1.2345678901234567, -1e-300)
    monkeypatch.setattr(streaming, "choose_policy", lambda *args: PolicyChoice(False, False, *diagnostics))
    path = tmp_path / "bits.gz"
    StreamingRunner(PlanningParameters(Institution.NONE, False), schedules, source).run_to_disk(initial, 1, path)
    def forbidden(*args):
        raise AssertionError("audit must not rerun a planner")
    monkeypatch.setattr(OptimizedPlanner, "solve", forbidden)
    log = tuple(iter_logs(path))[0]
    for actual, expected in zip((log.choice.value, log.choice.replacement_advantage, log.choice.delivery_advantage), diagnostics, strict=True):
        assert struct.pack("<d", actual) == struct.pack("<d", expected)
