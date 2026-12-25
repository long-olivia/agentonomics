"""Stage 3 mathematical gates; tiny deterministic fixtures, not experiments.

SPECIFICATION.md §7, §10, §11 Stage 3; A09–A18, P02–P07. Independent
expected fractions/values and a ledger/Fraction exhaustive oracle verify the
compact memoized Bellman solver. No random samples are used.
"""

from dataclasses import FrozenInstanceError, asdict, replace
from inspect import signature
from math import fsum, nextafter

import pytest

from agentonomics import planning
from agentonomics.economics import EconomicParameters
from agentonomics.market import MarketState, ReplacementReason, Worker
from agentonomics.planning import (
    Counts, OrganizationalPlanner, PlanningParameters, PlanningState,
    WorkerStatistics, binary_branches, funding_probability, future_branches,
    report_branches,
)
from agentonomics.reputation import Institution, ReputationParameters, observe
from reference_solver import solve_reference


def configuration(**changes):
    return replace(PlanningParameters(
        Institution.PORTABLE_AGENT, False, migration=0, involuntary_replacement=0,
    ), **changes)


def compact(successes=0, failures=0):
    counts = Counts(successes, failures)
    return PlanningState((WorkerStatistics(0, (counts, Counts())),), counts, 0)


@pytest.fixture
def market():
    return MarketState(("left", "right"), (
        Worker("s1", "org", "a1", "left"),
        Worker("s2", "org", "a2", "right"),
        Worker("other", "other-org", "other-agent", "left"),
    ))


def project(market, scheduled="s1"):
    return PlanningState.from_market(market, "org", worker_order=("s1", "s2"), scheduled_slot=scheduled)


@pytest.mark.parametrize("epsilon", [0, .05])
def test_buyer_funds_at_equality_without_threshold_tolerance(epsilon):
    economics = EconomicParameters()
    assert funding_probability(.5, economics, epsilon) == 1
    assert funding_probability(nextafter(.5, 0), economics, epsilon) == epsilon
    assert funding_probability(nextafter(.5, 1), economics, epsilon) == 1
    assert funding_probability(1 / 3, economics, epsilon) == epsilon
    assert funding_probability(2 / 3, economics, epsilon) == 1


@pytest.mark.parametrize("institution", list(Institution))
@pytest.mark.parametrize("epsilon", [0, .05])
def test_h1_withholds_when_funded_and_optimizes_profit(institution, epsilon):
    decision = OrganizationalPlanner(configuration(
        institution=institution, horizon=1, experimentation=epsilon,
    )).solve(compact())
    assert decision.value == 1  # Withholding surplus is 0, but profit is 1.
    assert decision.delivery_if_funded is False
    assert decision.voluntary_replacement is False


def test_required_c3_single_worker_h2_exact_hand_calculation():
    decision = OrganizationalPlanner(configuration(horizon=2)).solve(compact())
    assert decision.delivery_if_funded is True
    assert decision.voluntary_replacement is False
    assert decision.value == pytest.approx(1.55)
    assert decision.alternatives[0].withholding_value == 1
    assert decision.alternatives[0].delivery_value == pytest.approx(.6 + .95)


@pytest.mark.parametrize("epsilon,keep,reset", [(0, 0, -.1), (.05, .05, -.05)])
def test_replacement_cost_is_paid_outside_funding_branches(epsilon, keep, reset):
    # C4's organizational failure persists through agent reset: both offers
    # remain below threshold, so the reset alternative pays k even on refusal.
    decision = OrganizationalPlanner(configuration(
        institution=Institution.PORTABLE_ORGANIZATION, horizon=1,
        voluntary_replacement_enabled=True, experimentation=epsilon,
    )).solve(compact(failures=1))
    assert decision.alternatives[0].value == pytest.approx(keep)
    assert decision.alternatives[1].value == pytest.approx(reset)
    assert decision.alternatives[1].funding_probability == epsilon
    assert decision.voluntary_replacement is False


def test_reset_precedes_funding_and_fresh_agent_can_restore_access():
    decision = OrganizationalPlanner(configuration(
        horizon=1, voluntary_replacement_enabled=True,
    )).solve(compact(failures=1))
    assert decision.voluntary_replacement is True
    assert decision.funding_probability == 1
    assert decision.delivery_if_funded is False
    assert decision.value == pytest.approx(.9)
    assert decision.alternatives[0].funding_probability == 0


@pytest.mark.parametrize("epsilon,delivery_value,withholding_value", [
    (0, 1.455, 1.095), (.05, 1.45975, 1.13775),
])
def test_feedback_error_affects_future_reports_not_current_service_cost(
    epsilon, delivery_value, withholding_value,
):
    decision = OrganizationalPlanner(configuration(
        horizon=2, report_error=.1, experimentation=epsilon,
    )).solve(compact())
    assert decision.delivery_if_funded is True
    assert decision.value == pytest.approx(delivery_value)
    assert decision.alternatives[0].withholding_value == pytest.approx(withholding_value)


@pytest.mark.parametrize("epsilon", [0, .05])
def test_below_threshold_h1_expected_value_is_epsilon_times_price(epsilon):
    decision = OrganizationalPlanner(configuration(horizon=1, experimentation=epsilon)).solve(compact(failures=1))
    assert decision.value == epsilon
    assert decision.delivery_if_funded is (False if epsilon else None)


def test_discount_zero_eliminates_future_incentive_even_at_h5():
    decision = OrganizationalPlanner(configuration(horizon=5, discount=0)).solve(compact())
    assert decision.value == 1
    assert decision.delivery_if_funded is False


@pytest.mark.parametrize("cost,delivery", [(0, True), (5e-11, True), (2e-10, False), (.4, False)])
def test_delivery_ties_use_prescribed_absolute_tolerance(cost, delivery):
    decision = OrganizationalPlanner(configuration(horizon=1), EconomicParameters(delivery_cost=cost)).solve(compact())
    assert decision.delivery_if_funded is delivery
    assert decision.value == pytest.approx(1 - (cost if delivery else 0))


@pytest.mark.parametrize("reset_cost,reset", [(1, False), (1 - 5e-11, False), (1 - 2e-10, True)])
def test_reset_ties_prefer_keeping_identity(reset_cost, reset):
    # Old C3 record is excluded: keep value 0, reset value p-k. The selected
    # value must belong to the chosen action, including near-tie keep choices.
    economics = EconomicParameters(voluntary_replacement_cost=reset_cost)
    decision = OrganizationalPlanner(configuration(
        horizon=1, voluntary_replacement_enabled=True,
    ), economics).solve(compact(failures=1))
    assert decision.voluntary_replacement is reset
    assert decision.alternatives[1].value == pytest.approx(1 - reset_cost, abs=1e-15)
    assert decision.value == (decision.alternatives[1].value if reset else 0)


def test_h2_experimentation_enables_conditional_recovery_without_free_delivery():
    # At score 1/3, fund with .05. If funded, delivery yields .6+.95*1.
    # If refused, next period still funds with .05 and withholds at H=1.
    decision = OrganizationalPlanner(configuration(horizon=2, experimentation=.05)).solve(compact(failures=1))
    assert decision.delivery_if_funded is True
    assert decision.value == pytest.approx(.05 * 1.55 + .95 * .95 * .05)
    assert decision.value == pytest.approx(.122625)


def test_current_forced_replacement_is_not_reapplied_at_root():
    decision = OrganizationalPlanner(configuration(horizon=2, involuntary_replacement=1)).solve(compact(failures=1))
    assert decision.funding_probability == 0  # Root remains the supplied bad identity.
    assert decision.delivery_if_funded is None
    assert decision.value == pytest.approx(.95)  # Next identity is forcibly replaced, free.


def test_zero_cost_reset_tie_avoids_reset():
    decision = OrganizationalPlanner(configuration(horizon=1, voluntary_replacement_enabled=True),
                                     EconomicParameters(voluntary_replacement_cost=0)).solve(compact())
    assert decision.alternatives[0].value == decision.alternatives[1].value == 1
    assert decision.voluntary_replacement is False


@pytest.mark.parametrize("migration,expected,delivery", [(0, 1.55, True), (1, 1.95, False)])
def test_future_migration_changes_local_incentives_without_reapplying_root_shock(migration, expected, delivery):
    decision = OrganizationalPlanner(configuration(
        institution=Institution.LOCAL_AGENT, horizon=2, migration=migration,
    )).solve(compact())
    assert decision.value == pytest.approx(expected)
    assert decision.delivery_if_funded is delivery


def test_next_worker_is_scheduled_before_migration_and_forced_reset():
    worker0 = WorkerStatistics(0, (Counts(1), Counts()))
    worker1 = WorkerStatistics(0, (Counts(0, 1), Counts(2)))
    state = PlanningState((worker0, worker1), Counts(3, 1), 0)
    branches = future_branches(state, configuration(migration=1, involuntary_replacement=1))
    assert len(branches) == 1
    successor = branches[0].state
    assert branches[0].probability == 1
    assert successor.scheduled == 1
    assert successor.workers[0] == worker0
    assert successor.workers[1] == WorkerStatistics(1, (Counts(), Counts()))
    assert successor.organization == Counts(3, 1)
    assert state.workers[1] == worker1


@pytest.mark.parametrize("probability", [0, .05, .1, .25, .95, 1])
def test_binary_funding_and_feedback_laws_sum_to_one(probability):
    branches = binary_branches(probability)
    assert fsum(branch.probability for branch in branches) == pytest.approx(1)
    assert all(0 < branch.probability <= 1 for branch in branches)
    for delivery in (False, True):
        reports = report_branches(delivery, probability)
        assert fsum(report.probability for report in reports) == pytest.approx(1)


@pytest.mark.parametrize("migration", [0, .25, 1])
@pytest.mark.parametrize("forced", [0, .1, 1])
def test_future_joint_distribution_is_normalized_and_preserves_organization(migration, forced):
    state = compact(1, 1)
    branches = future_branches(state, configuration(migration=migration, involuntary_replacement=forced))
    assert fsum(item.probability for item in branches) == pytest.approx(1)
    assert all(item.state.organization == Counts(1, 1) for item in branches)
    if migration == .25 and forced == .1:
        assert sorted(item.probability for item in branches) == pytest.approx([.025, .075, .225, .675])


def test_uniform_destination_enumeration_and_joint_funding_report_future_mass():
    state = PlanningState((WorkerStatistics(0, (Counts(1), Counts(), Counts())),), Counts(1), 0)
    settings = configuration(migration=.25, involuntary_replacement=.1, experimentation=.05, report_error=.1)
    future = future_branches(state, settings)
    assert len(future) == 6
    assert sorted(item.probability for item in future) == pytest.approx([.0125, .0125, .075, .1125, .1125, .675])
    joint = []
    for funding in binary_branches(.05):
        reports = report_branches(False, .1) if funding.outcome else (planning.BinaryBranch(1, False),)
        for report in reports:
            after = state.record_report(report.outcome) if funding.outcome else state
            for next_state in future_branches(after, settings):
                joint.append(funding.probability * report.probability * next_state.probability)
    assert fsum(joint) == pytest.approx(1)


@pytest.mark.parametrize("institution", list(Institution))
@pytest.mark.parametrize("epsilon", [0, .05])
@pytest.mark.parametrize("report_error", [0, .1])
@pytest.mark.parametrize("enabled", [False, True])
def test_compact_solver_matches_exhaustive_ledger_fraction_oracle(
    market, institution, epsilon, report_error, enabled,
):
    # Pre-existing failure makes reset and stochastic refusal meaningful.
    market = market.record_outcome("past", "s1", funded=True, delivery=False).commit_round()
    settings = configuration(
        institution=institution, horizon=2, migration=.25, involuntary_replacement=.1,
        experimentation=epsilon, report_error=report_error, voluntary_replacement_enabled=enabled,
    )
    economics, reputation = EconomicParameters(), ReputationParameters()
    optimized = OrganizationalPlanner(settings, economics, reputation).solve(project(market))
    oracle = solve_reference(market, ("s1", "s2"), 0, settings, economics, reputation)
    assert optimized.value == pytest.approx(float(oracle.value), abs=1e-12)
    assert optimized.voluntary_replacement is oracle.voluntary_replacement
    assert optimized.delivery_if_funded is oracle.delivery_if_funded
    for actual, expected in zip(optimized.alternatives, oracle.alternatives, strict=True):
        assert actual.value == pytest.approx(float(expected[1]), abs=1e-12)
        assert actual.delivery_if_funded is expected[2]


@pytest.mark.parametrize("institution", [Institution.LOCAL_AGENT, Institution.COMBINED])
def test_three_opportunity_two_worker_oracle_with_all_random_laws(market, institution):
    settings = configuration(
        institution=institution, horizon=3, migration=.25, involuntary_replacement=.1,
        experimentation=.05, report_error=.1, voluntary_replacement_enabled=True,
    )
    optimized = OrganizationalPlanner(settings).solve(project(market))
    oracle = solve_reference(market, ("s1", "s2"), 0, settings, EconomicParameters(), ReputationParameters())
    assert optimized.value == pytest.approx(float(oracle.value), abs=1e-12)
    assert optimized.voluntary_replacement is oracle.voluntary_replacement
    assert optimized.delivery_if_funded is oracle.delivery_if_funded


@pytest.mark.parametrize("horizon", [1, 2, 3, 5])
def test_single_worker_horizon_values_match_fraction_oracle(horizon):
    market = MarketState(("left", "right"), (Worker("only", "org", "a", "left"),))
    stats = PlanningState.from_market(market, "org", worker_order=("only",), scheduled_slot="only")
    settings = configuration(horizon=horizon)
    decision = OrganizationalPlanner(settings).solve(stats)
    oracle = solve_reference(market, ("only",), 0, settings, EconomicParameters(), ReputationParameters())
    assert decision.value == pytest.approx(float(oracle.value), abs=1e-12)
    assert decision.delivery_if_funded is oracle.delivery_if_funded
    if horizon == 2:
        assert str(oracle.value) == "31/20"


def test_registered_planning_defaults_and_tolerance():
    settings = PlanningParameters(Institution.PORTABLE_AGENT, False)
    assert settings.horizon == 3
    assert settings.discount == .95
    assert OrganizationalPlanner.TIE_TOLERANCE == 1e-10


@pytest.mark.parametrize("institution", list(Institution))
def test_compact_statistics_match_stage2_ledgers_across_transitions(market, institution):
    old = market.record_outcome("old", "s1", funded=True, delivery=False).commit_round()
    retired = old.replace_agent("s1", "new", ReplacementReason.INVOLUNTARY, voluntary_replacement_enabled=False)
    retired = retired.record_outcome("sibling", "s2", funded=True, delivery=True).commit_round()
    retired = retired.record_outcome("fresh", "s1", funded=True, delivery=True).commit_round()
    compact_state = project(retired)
    assert compact_state.organization == Counts(2, 1)  # Includes old agent failure.
    assert compact_state.workers[0].portable == Counts(1)
    assert compact_state.workers[1].portable == Counts(1)
    assert compact_state.score(institution, ReputationParameters()) == pytest.approx(
        observe(retired, "s1", institution).effective_score,
    )
    moved = retired.migrate("s1", "right")
    stats_moved = compact_state.move(1)
    assert stats_moved == project(moved)
    reset = moved.replace_agent("s1", "newer", ReplacementReason.VOLUNTARY, voluntary_replacement_enabled=True)
    assert stats_moved.reset_agent() == project(reset)
    reported = reset.record_outcome("next", "s1", funded=True, delivery=False).commit_round()
    assert stats_moved.reset_agent().record_report(False) == project(reported)


def test_statistics_are_detached_compact_and_parent_market_is_unmodified(market, monkeypatch):
    before = repr(market)
    stats = project(market)
    payload = repr(asdict(stats))
    for forbidden in ("ledger", "transaction_id", "agent_id", "organization_id", "round_number", "pending"):
        assert forbidden not in payload
    def forbidden(*args, **kwargs):
        raise AssertionError("planner must never copy or transition the historical market ledger")
    monkeypatch.setattr(MarketState, "record_outcome", forbidden)
    monkeypatch.setattr(MarketState, "commit_round", forbidden)
    monkeypatch.setattr(MarketState, "replace_agent", forbidden)
    planner = OrganizationalPlanner(configuration(horizon=3))
    first = planner.solve(stats)
    assert planner.solve(stats) == first
    assert planner.cache_info().hits > 0
    assert repr(market) == before
    assert stats == project(market)
    with pytest.raises(FrozenInstanceError):
        stats.organization = Counts(100)
    with pytest.raises(FrozenInstanceError):
        planner.parameters = configuration(horizon=1)


def test_no_future_realized_randomness_or_terminal_shocks_are_observed(monkeypatch):
    assert tuple(signature(OrganizationalPlanner.solve).parameters) == ("self", "state")
    def forbidden(*args):
        raise AssertionError("terminal/zero-discount planning must not evaluate future shocks")
    monkeypatch.setattr(planning, "future_branches", forbidden)
    for settings in (configuration(horizon=1, migration=1, involuntary_replacement=1),
                     configuration(horizon=5, discount=0)):
        assert OrganizationalPlanner(settings).solve(compact()).value == 1


def test_same_round_target_reports_are_rejected_other_organization_pending_is_ignored(market):
    own_pending = market.record_outcome("own", "s1", funded=True, delivery=True)
    with pytest.raises(ValueError, match="must precede"):
        project(own_pending)
    other_pending = market.record_outcome("other", "other", funded=True, delivery=False)
    assert project(other_pending) == project(market)


@pytest.mark.parametrize("changes,error", [
    ({"horizon": 0}, ValueError), ({"horizon": True}, TypeError),
    ({"discount": -.1}, ValueError), ({"discount": float("nan")}, ValueError),
    ({"migration": 1.1}, ValueError), ({"involuntary_replacement": None}, TypeError),
    ({"experimentation": -.01}, ValueError), ({"report_error": float("inf")}, ValueError),
    ({"report_error": True}, TypeError), ({"voluntary_replacement_enabled": 1}, TypeError),
    ({"institution": "C3"}, TypeError),
])
def test_invalid_planner_configuration(changes, error):
    with pytest.raises(error):
        configuration(**changes)


def test_invalid_statistics_and_adapter_order_are_rejected(market):
    for successes, failures, error in ((-1, 0, ValueError), (True, 0, TypeError), (0, .1, TypeError)):
        with pytest.raises(error):
            Counts(successes, failures)
    with pytest.raises(ValueError, match="exceed"):
        PlanningState((WorkerStatistics(0, (Counts(1),)),), Counts(), 0)
    with pytest.raises(ValueError, match="same marketplace"):
        PlanningState((WorkerStatistics(0, (Counts(),)), WorkerStatistics(0, (Counts(), Counts()))), Counts(), 0)
    for order in (("s1",), ("s1", "s1"), ("s1", "other")):
        with pytest.raises(ValueError, match="worker_order"):
            PlanningState.from_market(market, "org", worker_order=order, scheduled_slot="s1")
    with pytest.raises(ValueError, match="scheduled_slot"):
        PlanningState.from_market(market, "org", worker_order=("s1", "s2"), scheduled_slot="missing")


def test_single_market_requires_zero_migration():
    state = PlanningState((WorkerStatistics(0, (Counts(),)),), Counts(), 0)
    with pytest.raises(ValueError, match="at least two"):
        OrganizationalPlanner(configuration(migration=.25)).solve(state)
    assert OrganizationalPlanner(configuration(horizon=2)).solve(state).value == pytest.approx(1.55)


@pytest.mark.parametrize("score,epsilon,error", [(-.1, 0, ValueError), (1.1, 0, ValueError), (.5, 2, ValueError), (True, 0, TypeError)])
def test_invalid_buyer_inputs(score, epsilon, error):
    with pytest.raises(error):
        funding_probability(score, EconomicParameters(), epsilon)
