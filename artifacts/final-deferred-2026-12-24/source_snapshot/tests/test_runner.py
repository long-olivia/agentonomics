"""Small deterministic Stage 4 integration fixtures, not a pilot/experiment.

SPEC §§3–9 and §11 Stage 4; A03–A21, P02–P07. No replication sweep,
effect estimate, resource benchmark, or production-length run occurs here.
"""

from dataclasses import asdict, replace
import json

import pytest

from agentonomics import runner as runner_module
from agentonomics.economics import EconomicParameters
from agentonomics.market import ReplacementReason
from agentonomics.planning import OrganizationalPlanner, PlanningParameters, PlanningState
from agentonomics.policies import Policy, PolicyChoice, choose_policy
from agentonomics.randomness import EventKey, EventRandomness, EventStream
from agentonomics.reputation import Institution, ReputationParameters
from agentonomics.runner import (
    OpportunityDraws, OrganizationSchedule, SimulationRunner, initialize_market,
)


class FixtureRandomness(EventRandomness):
    """Explicit event-keyed fixture tape: not stateful and not a random sample."""

    VERSION = "validation-fixture-tape-v1"

    def uniform(self, key, stream):
        if stream is EventStream.INITIAL_MARKET:
            return .2
        if stream is EventStream.MIGRATION:
            return .1 if key.opportunity % 2 == 0 else .8
        if stream is EventStream.INVOLUNTARY:
            return .05 if key.opportunity == 2 else .8
        if stream is EventStream.FUNDING:
            return .02 if key.opportunity == 3 else .8
        return .6


def build(*, policy=Policy.OPTIMIZER, epsilon=0, workers=2, organizations=1,
          weight=.5, source=None, **settings):
    schedules = tuple(OrganizationSchedule(
        f"org-{i}", f"principal-{i}", tuple(f"slot-{i}-{j}" for j in range(1, workers + 1)),
    ) for i in range(1, organizations + 1))
    source = source if source is not None else FixtureRandomness("validation", 7)
    initial = initialize_market(schedules, ("left", "right"), source)
    parameters = replace(PlanningParameters(
        Institution.PORTABLE_AGENT, True, experimentation=epsilon,
    ), **settings)
    return SimulationRunner(parameters, schedules, source, reputation=ReputationParameters(agent_weight=weight), policy=policy), initial


def trajectory(result):
    """Institutional equality means paths/payoffs, not identical view schemas."""
    return tuple((
        log.key, log.agent_before, log.agent_after_turnover, log.agent_after,
        log.market_before, log.market_after, log.migrated, log.involuntary_turnover,
        log.voluntary_replacement, log.draws, log.funding_probability, log.funded,
        log.actual_delivery, log.reported_feedback, log.feedback_flipped,
        log.transaction_id, log.settlement, log.buyer_harm, log.welfare,
        log.buyer_observation.effective_score,
    ) for log in result.opportunities)


@pytest.mark.parametrize("epsilon", [0, .05])
@pytest.mark.parametrize("policy", list(Policy))
def test_c2_equals_c3_pathwise_without_migration(epsilon, policy):
    local, initial = build(policy=policy, epsilon=epsilon, institution=Institution.LOCAL_AGENT, migration=0)
    portable = replace(local, settings=replace(local.settings, institution=Institution.PORTABLE_AGENT))
    left, right = local.run(initial, 4), portable.run(initial, 4)
    assert trajectory(left) == trajectory(right)
    assert left.final_state == right.final_state
    assert any(log.involuntary_turnover for log in left.opportunities)


@pytest.mark.parametrize("epsilon", [0, .05])
@pytest.mark.parametrize("policy", list(Policy))
def test_one_worker_c3_c4_c5_equal_pathwise_without_either_replacement(epsilon, policy):
    base, initial = build(policy=policy, epsilon=epsilon, workers=1,
                          involuntary_replacement=0, voluntary_replacement_enabled=False)
    results = [replace(base, settings=replace(base.settings, institution=institution)).run(initial, 4)
               for institution in (Institution.PORTABLE_AGENT, Institution.PORTABLE_ORGANIZATION, Institution.COMBINED)]
    assert trajectory(results[0]) == trajectory(results[1]) == trajectory(results[2])
    assert results[0].final_state == results[1].final_state == results[2].final_state
    assert not any(log.involuntary_turnover or log.voluntary_replacement for log in results[0].opportunities)


@pytest.mark.parametrize("epsilon", [0, .05])
@pytest.mark.parametrize("policy", list(Policy))
@pytest.mark.parametrize("weight,institution", [(0, Institution.PORTABLE_ORGANIZATION), (1, Institution.PORTABLE_AGENT)])
def test_combined_endpoints_equal_the_corresponding_institution(epsilon, policy, weight, institution):
    combined, initial = build(policy=policy, epsilon=epsilon, weight=weight, institution=Institution.COMBINED)
    endpoint = replace(combined, settings=replace(combined.settings, institution=institution))
    left, right = combined.run(initial, 3), endpoint.run(initial, 3)
    assert trajectory(left) == trajectory(right)
    assert left.final_state == right.final_state


@pytest.mark.parametrize("epsilon", [0, .05])
@pytest.mark.parametrize("policy", list(Policy))
def test_c1_policy_and_buyer_paths_are_history_invariant(epsilon, policy):
    engine, initial = build(policy=policy, epsilon=epsilon, institution=Institution.NONE)
    dirty = initial.record_outcome("old-1", "slot-1-1", funded=True, delivery=False).commit_round()
    dirty = dirty.record_outcome("old-2", "slot-1-2", funded=True, delivery=True).commit_round()
    clean = initial.commit_round().commit_round()
    left, right = engine.run(clean, 3), engine.run(dirty, 3)
    assert trajectory(left) == trajectory(right)
    for a, b in zip(left.opportunities, right.opportunities, strict=True):
        assert a.choice.voluntary_replacement == b.choice.voluntary_replacement
        assert a.choice.delivery_if_funded == b.choice.delivery_if_funded
        for attribute in ("value", "replacement_advantage", "delivery_advantage"):
            first, second = getattr(a.choice, attribute), getattr(b.choice, attribute)
            assert first is second if first is None or second is None else first == pytest.approx(second, abs=1e-12)
    assert all(log.buyer_observation.agent is None and log.buyer_observation.organization is None
               for log in right.opportunities)


def test_keyed_generator_known_vector_and_no_condition_or_agent_key_fields():
    source = EventRandomness("validation", 7)
    key = EventKey("latent-1", "slot-1", 3)
    # Pinned canonical UTF-8/ASCII JSON + SHA-256 mapping; not Python's hash().
    assert source.uniform(key, EventStream.FUNDING) == 0.5286168281453978
    assert set(asdict(key)) == {"latent_organization", "worker_slot", "opportunity"}


def test_streams_namespaces_replications_and_keys_are_separate():
    source = EventRandomness("validation", 7)
    key = EventKey("latent-1", "slot-1", 3)
    values = [source.uniform(key, stream) for stream in EventStream]
    assert len(set(values)) == len(values)
    assert all(0 <= value < 1 for value in values)
    assert source.uniform(key, EventStream.FUNDING) != EventRandomness("pilot", 7).uniform(key, EventStream.FUNDING)
    assert source.uniform(key, EventStream.FUNDING) != EventRandomness("validation", 8).uniform(key, EventStream.FUNDING)
    # Structured encoding avoids ambiguous delimiter concatenation.
    assert source.uniform(EventKey("a:b", "c", 1), EventStream.FUNDING) != source.uniform(EventKey("a", "b:c", 1), EventStream.FUNDING)
    assert source.uniform(key, EventStream.FUNDING) == source.uniform(key, EventStream.FUNDING)


def test_divergent_transactions_resets_and_ids_cannot_shift_later_draws():
    fixed, initial = build(policy=Policy.ALWAYS_WITHHOLD, workers=1, involuntary_replacement=0)
    resetting = replace(fixed, policy=Policy.WITHHOLD_RESET)
    first, second = fixed.run(initial, 4), resetting.run(initial, 4)
    assert [log.draws for log in first.opportunities] == [log.draws for log in second.opportunities]
    assert [log.key for log in first.opportunities] == [log.key for log in second.opportunities]
    assert any(a.funded != b.funded for a, b in zip(first.opportunities, second.opportunities, strict=True))
    assert any(log.voluntary_replacement for log in second.opportunities)
    assert first.opportunities[2].agent_after != second.opportunities[2].agent_after
    assert len(first.final_state.ledger.committed) != len(second.final_state.ledger.committed)


def test_replay_and_split_round_boundary_resume_are_identical():
    engine, initial = build(source=EventRandomness("validation", 1), workers=1)
    original = repr(initial)
    full = engine.run(initial, 4)
    assert engine.run(initial, 4) == full
    first = engine.run(initial, 2)
    second = engine.run(first.final_state, 2)
    assert first.opportunities + second.opportunities == full.opportunities
    assert first.rounds + second.rounds == full.rounds
    assert second.final_state == full.final_state
    assert repr(initial) == original
    assert json.dumps(asdict(full), sort_keys=True) == json.dumps(asdict(engine.run(initial, 4)), sort_keys=True)


def test_round_robin_one_offer_per_organization_and_atomic_commits(monkeypatch):
    engine, initial = build(policy=Policy.ALWAYS_DELIVER, organizations=2)
    observed = []
    original = runner_module.observe
    def spy(state, slot, institution, reputation):
        observed.append((state.round_number, slot, len(state.ledger.committed), len(state.ledger.pending)))
        return original(state, slot, institution, reputation)
    monkeypatch.setattr(runner_module, "observe", spy)
    result = engine.run(initial, 3)
    assert [(log.key.opportunity, log.key.worker_slot) for log in result.opportunities] == [
        (1, "slot-1-1"), (1, "slot-2-1"), (2, "slot-1-2"), (2, "slot-2-2"),
        (3, "slot-1-1"), (3, "slot-2-1"),
    ]
    assert [(row.committed_before, row.pending_at_commit, row.committed_after) for row in result.rounds] == [(0, 2, 2), (2, 2, 4), (4, 2, 6)]
    assert any(round_number == 1 and slot == "slot-2-1" and committed == 0 and pending == 1
               for round_number, slot, committed, pending in observed)
    assert result.final_state.ledger.pending == ()
    assert [report.round_number for report in result.final_state.ledger.committed] == [1, 1, 2, 2, 3, 3]


def test_organization_iteration_order_does_not_change_individual_paths():
    engine, initial = build(organizations=2, workers=1)
    forward = engine.run(initial, 2)
    reverse = replace(engine, schedules=tuple(reversed(engine.schedules))).run(initial, 2)
    assert {log.key: row for log, row in zip(forward.opportunities, trajectory(forward), strict=True)} == {
        log.key: row for log, row in zip(reverse.opportunities, trajectory(reverse), strict=True)
    }
    assert sorted(forward.final_state.ledger.committed, key=lambda row: row.transaction_id) == sorted(
        reverse.final_state.ledger.committed, key=lambda row: row.transaction_id,
    )


def test_two_replacement_reasons_and_event_order_are_logged_separately(monkeypatch):
    # Explicit valid action fixture exercises the permitted forced+voluntary
    # sequence; controls themselves are tested independently below.
    engine, initial = build(policy=Policy.ALWAYS_DELIVER, migration=1, involuntary_replacement=1)
    monkeypatch.setattr(runner_module, "choose_policy", lambda *args: PolicyChoice(True, True))
    result = engine.run(initial, 1)
    log = result.opportunities[0]
    assert log.event_order == ("migration", "involuntary_replacement", "voluntary_replacement", "funding", "delivery", "settlement", "feedback_staged")
    assert log.agent_before != log.agent_after_turnover != log.agent_after
    assert log.involuntary_turnover and log.voluntary_replacement
    assert not log.reputation_evasion  # Fresh forced ID had no negative evidence.
    assert log.market_after != log.market_before
    assert log.settlement.replacement_cost == .1
    assert log.organization_payoff == pytest.approx(.5)
    assert log.welfare == pytest.approx(1.5)
    assert [change.reason for change in result.final_state.identity_changes] == [ReplacementReason.INVOLUNTARY, ReplacementReason.VOLUNTARY]


def test_evasion_and_involuntary_turnover_are_not_conflated():
    voluntary, initial = build(policy=Policy.WITHHOLD_RESET, workers=1, migration=0, involuntary_replacement=0)
    evasion = voluntary.run(initial, 2).opportunities[1]
    assert evasion.voluntary_replacement and evasion.reputation_evasion
    assert not evasion.involuntary_turnover
    forced = replace(voluntary, settings=replace(voluntary.settings, involuntary_replacement=.1))
    turnover = forced.run(initial, 2).opportunities[1]
    assert turnover.involuntary_turnover
    assert not turnover.voluntary_replacement and not turnover.reputation_evasion


@pytest.mark.parametrize("deliver", [False, True])
def test_feedback_flip_does_not_change_actual_delivery_harm_or_welfare(deliver):
    class FlipTape(FixtureRandomness):
        VERSION = "validation-feedback-flip-tape-v1"

        def uniform(self, key, stream):
            return .01 if stream is EventStream.FEEDBACK else super().uniform(key, stream)
    engine, initial = build(policy=Policy.ALWAYS_DELIVER if deliver else Policy.ALWAYS_WITHHOLD,
                            source=FlipTape("validation", 1), report_error=.1)
    result = engine.run(initial, 1)
    log = result.opportunities[0]
    assert log.actual_delivery is deliver
    assert log.reported_feedback is not deliver
    assert log.feedback_flipped is True
    assert log.buyer_harm == int(not deliver)
    assert log.welfare == pytest.approx(1.6 if deliver else 0)
    assert log.buyer_payoff == (1 if deliver else -1)
    assert result.final_state.ledger.committed[0].success is not deliver


def test_refusal_logs_no_delivery_feedback_or_quality_evidence():
    engine, initial = build(policy=Policy.ALWAYS_WITHHOLD, workers=1, migration=0,
                            involuntary_replacement=0, voluntary_replacement_enabled=False)
    result = engine.run(initial, 2)
    refused = result.opportunities[1]
    assert not refused.funded
    assert refused.actual_delivery is refused.reported_feedback is refused.transaction_id is None
    assert refused.feedback_flipped is None
    assert refused.welfare == refused.buyer_payoff == refused.organization_payoff == refused.buyer_harm == 0
    assert refused.event_order == ("refusal", "settlement")
    assert len(result.final_state.ledger.committed) == 1


def test_voluntary_cost_is_charged_on_a_refused_offer_in_the_runner(monkeypatch):
    engine, initial = build(workers=1, migration=0, involuntary_replacement=0,
                            institution=Institution.PORTABLE_ORGANIZATION)
    bad = initial.record_outcome("bad", "slot-1-1", funded=True, delivery=False).commit_round()
    monkeypatch.setattr(runner_module, "choose_policy", lambda *args: PolicyChoice(True, False))
    result = engine.run(bad, 1)
    log = result.opportunities[0]
    assert log.voluntary_replacement and not log.funded
    assert log.event_order == ("voluntary_replacement", "refusal", "settlement")
    assert log.organization_payoff == pytest.approx(-.1)
    assert log.welfare == pytest.approx(-.1)
    assert log.buyer_harm == 0
    assert result.final_state.ledger.committed == bad.ledger.committed
    assert result.rounds[0].pending_at_commit == 0


def test_probability_boundaries_use_strict_uniform_comparisons():
    class BoundaryTape(FixtureRandomness):
        VERSION = "validation-boundary-tape-v1"

        def uniform(self, key, stream):
            return {EventStream.MIGRATION: .25, EventStream.INVOLUNTARY: .1,
                    EventStream.FUNDING: .05, EventStream.FEEDBACK: .1}.get(stream, .6)

    engine, initial = build(workers=1, epsilon=.05, policy=Policy.ALWAYS_WITHHOLD,
                            report_error=.1, source=BoundaryTape("validation", 0))
    log = engine.run(initial, 1).opportunities[0]
    assert log.funded and log.buyer_observation.effective_score == .5  # Threshold equality funds.
    assert not log.migrated and not log.involuntary_turnover
    assert log.feedback_flipped is False  # u=e is not a flip.
    bad = initial.record_outcome("bad", "slot-1-1", funded=True, delivery=False).commit_round()
    refused = engine.run(bad, 1).opportunities[0]
    assert refused.funding_probability == .05 and not refused.funded  # u=q refuses.


@pytest.mark.parametrize("policy", list(Policy))
@pytest.mark.parametrize("epsilon", [0, .05])
def test_one_report_per_funded_transaction_and_welfare_accounting(policy, epsilon):
    engine, initial = build(policy=policy, epsilon=epsilon)
    result = engine.run(initial, 3)
    reports = result.final_state.ledger.committed
    assert len({report.transaction_id for report in reports}) == len(reports) == sum(log.funded for log in result.opportunities)
    assert {report.transaction_id for report in reports} == {log.transaction_id for log in result.opportunities if log.funded}
    for log in result.opportunities:
        assert log.buyer_payoff + log.organization_payoff == pytest.approx(log.welfare)
        assert log.welfare == pytest.approx((1.6 if log.actual_delivery else 0) - (.1 if log.voluntary_replacement else 0))
        assert log.settlement.buyer_transfer + log.settlement.organization_transfer == 0
        assert log.buyer_harm == int(log.funded and not log.actual_delivery)


@pytest.mark.parametrize("policy,delivery", [(Policy.ALWAYS_DELIVER, True), (Policy.ALWAYS_WITHHOLD, False)])
def test_fixed_controls_never_reset_or_invoke_planner(policy, delivery, monkeypatch):
    engine, initial = build(policy=policy)
    def forbidden(*args):
        raise AssertionError("fixed control must not invoke optimization")
    monkeypatch.setattr(OrganizationalPlanner, "solve", forbidden)
    result = engine.run(initial, 2)
    assert all(not log.voluntary_replacement for log in result.opportunities)
    assert all(log.actual_delivery is delivery for log in result.opportunities if log.funded)


def test_myopic_control_uses_h1_while_main_policy_keeps_full_horizon_at_run_end():
    engine, initial = build(workers=1, horizon=2, migration=0, involuntary_replacement=0,
                            voluntary_replacement_enabled=False)
    main = engine.run(initial, 1).opportunities[0]
    myopic = replace(engine, policy=Policy.MYOPIC).run(initial, 1).opportunities[0]
    assert main.actual_delivery is True
    assert main.choice.value == pytest.approx(1.55)
    assert myopic.actual_delivery is False
    assert myopic.choice.value == 1
    assert main == engine.run(initial, 3).opportunities[0]


def test_withhold_reset_control_uses_expected_funding_and_charges_cost_before_draw():
    engine, initial = build(policy=Policy.WITHHOLD_RESET, workers=1, migration=0, involuntary_replacement=0, epsilon=.05)
    result = engine.run(initial, 2)
    reset = result.opportunities[1]
    assert reset.before_voluntary_replacement.effective_score == pytest.approx(1 / 3)
    assert reset.choice.replacement_advantage == pytest.approx(.9 - .05)
    assert reset.voluntary_replacement and reset.funding_probability == 1
    assert reset.actual_delivery is False
    assert reset.organization_payoff == pytest.approx(.9)


def test_withhold_reset_tie_avoids_replacement():
    engine, initial = build(policy=Policy.WITHHOLD_RESET, workers=1, migration=0, involuntary_replacement=0)
    engine = replace(engine, economics=EconomicParameters(voluntary_replacement_cost=1))
    log = engine.run(initial, 2).opportunities[1]
    assert log.choice.replacement_advantage == 0
    assert not log.voluntary_replacement


def test_planner_receives_compact_post_shock_state_and_no_random_source(monkeypatch):
    engine, initial = build(workers=1, migration=1, involuntary_replacement=1)
    original = OrganizationalPlanner.solve
    received = []
    def spy(self, state):
        assert isinstance(state, PlanningState)
        assert not hasattr(self, "randomness")
        assert not any(key in repr(asdict(state)) for key in ("draws", "funding_uniform", "transaction_id", "future"))
        received.append(state)
        return original(self, state)
    monkeypatch.setattr(OrganizationalPlanner, "solve", spy)
    result = engine.run(initial, 1)
    assert len(received) == 1
    assert received[0].workers[0].marketplace == 1
    assert received[0].workers[0].portable.successes == received[0].workers[0].portable.failures == 0
    assert result.opportunities[0].involuntary_turnover


def test_planning_lookahead_never_requests_future_realized_draws():
    class CurrentOnlyTape(FixtureRandomness):
        VERSION = "validation-current-only-tape-v1"

        def uniform(self, key, stream):
            assert key.opportunity <= 1, "future realized randomness must not be requested"
            return super().uniform(key, stream)

    engine, initial = build(source=CurrentOnlyTape("validation", 1), horizon=3)
    assert len(engine.run(initial, 1).opportunities) == 1


def test_direct_controls_enforce_myopic_horizon_and_disabled_reset():
    engine, state = build(workers=1, epsilon=.05, voluntary_replacement_enabled=False)
    state = state.record_outcome("failure", "slot-1-1", funded=True, delivery=False).commit_round()
    statistics = PlanningState.from_market(state, "org-1", worker_order=("slot-1-1",), scheduled_slot="slot-1-1")
    planner = OrganizationalPlanner(engine.settings)
    choice = choose_policy(statistics, Policy.WITHHOLD_RESET, planner)
    assert not choice.voluntary_replacement and choice.delivery_if_funded is False
    assert choice.value == .05
    with pytest.raises(ValueError, match="H=1"):
        choose_policy(statistics, Policy.MYOPIC, planner)
    with pytest.raises(TypeError, match="policy"):
        choose_policy(statistics, "always_deliver", planner)


def test_explicit_noisy_reports_preserve_stage2_validation():
    _, state = build()
    staged = state.record_outcome("noisy", "slot-1-1", funded=True, delivery=False, reported_success=True)
    assert staged.ledger.pending[0].success is True
    with pytest.raises(ValueError, match="refusal"):
        state.record_outcome("bad", "slot-1-1", funded=False, delivery=None, reported_success=True)
    with pytest.raises(TypeError, match="reported_success"):
        state.record_outcome("bad", "slot-1-1", funded=True, delivery=True, reported_success=1)


def test_runner_rejects_partial_rounds_and_invalid_layouts():
    engine, initial = build()
    pending = initial.record_outcome("pending", "slot-1-1", funded=True, delivery=True)
    with pytest.raises(ValueError, match="round boundary"):
        engine.run(pending, 1)
    changed = initial.replace_agent("slot-1-1", "new", ReplacementReason.INVOLUNTARY, voluntary_replacement_enabled=False)
    with pytest.raises(ValueError, match="already occurred"):
        engine.run(changed, 1)
    with pytest.raises(ValueError, match="cover every organization"):
        replace(engine, schedules=(OrganizationSchedule("other", "latent", ("slot-1-1",)),)).run(initial, 1)
    with pytest.raises(ValueError, match="authentic organization"):
        replace(engine, schedules=(OrganizationSchedule("org-1", "principal-1", ("wrong",)),)).run(initial, 1)
    for value, error in ((True, TypeError), (-1, ValueError), (1.5, TypeError)):
        with pytest.raises(error):
            engine.run(initial, value)
    assert engine.run(initial, 0).final_state == initial


@pytest.mark.parametrize("value,error", [(True, TypeError), (1, ValueError), (-.1, ValueError), (float("nan"), ValueError)])
def test_invalid_uniforms_are_rejected(value, error):
    with pytest.raises(error):
        OpportunityDraws(value, .5, .5, .5, .5)


def test_invalid_keyed_randomness_and_schedule_inputs():
    with pytest.raises(TypeError):
        EventRandomness("validation", True)
    with pytest.raises(ValueError):
        EventRandomness("validation", -1)
    with pytest.raises(ValueError):
        EventKey("org", "slot", -1)
    with pytest.raises(TypeError):
        EventRandomness("validation", 0).uniform(EventKey("org", "slot", 1), "funding")
    with pytest.raises(ValueError):
        OrganizationSchedule("org", "latent", ("slot", "slot"))
    for round_number, error in ((0, ValueError), (True, TypeError)):
        with pytest.raises(error):
            OrganizationSchedule("org", "latent", ("slot",)).slot(round_number)
    with pytest.raises(ValueError):
        initialize_market((), ("market",), EventRandomness("validation", 0))
    source = EventRandomness("validation", 0)
    with pytest.raises(ValueError, match="duplicate latent_id"):
        initialize_market((OrganizationSchedule("o1", "same", ("s1",)), OrganizationSchedule("o2", "same", ("s2",))), ("left", "right"), source)
    with pytest.raises(ValueError, match="same worker count"):
        initialize_market((OrganizationSchedule("o1", "l1", ("s1",)), OrganizationSchedule("o2", "l2", ("s2", "s3"))), ("left", "right"), source)
