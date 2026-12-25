"""Stage 2 gates: independent fixtures, not policies or experiments.

SPECIFICATION.md §§3,5–6, §11 Stage 2; ASSUMPTIONS.md A05, A07,
A09–A13, A17, A26, P03/P07. Fractions below are hand calculated.
"""

from dataclasses import FrozenInstanceError, asdict, replace

import pytest

from agentonomics.market import (
    EvidenceLedger, IdentityChange, MarketState, ReplacementReason,
    TransactionEvidence, Worker,
)
from agentonomics.reputation import Institution, ReputationParameters, observe


@pytest.fixture
def empty():
    return MarketState(("left", "right"), (
        Worker("slot-A", "org-A", "agent-A", "left"),
        Worker("slot-B", "org-A", "agent-B", "right"),
        Worker("slot-C", "org-B", "agent-C", "left"),
    ))


def completed(state, transaction="tx-1", slot="slot-A", delivery=True):
    return state.record_outcome(
        transaction, slot, funded=True, delivery=delivery,
    ).commit_round()


@pytest.mark.parametrize("institution", list(Institution))
def test_empty_history_has_half_score(empty, institution):
    """§5, P03: no seeded observations and prior (1,1)."""
    view = observe(empty, "slot-A", institution)
    assert view.effective_score == .5
    for record in (view.agent, view.organization):
        if record is not None:
            assert record.score == .5
            assert record.evidence_count == 0


@pytest.mark.parametrize("delivery,expected", [(True, 2 / 3), (False, 1 / 3)])
@pytest.mark.parametrize("institution", list(Institution)[1:])
def test_one_report_scores_independent_hand_fraction(empty, delivery, expected, institution):
    view = observe(completed(empty, delivery=delivery), "slot-A", institution)
    assert view.effective_score == pytest.approx(expected)
    for record in (view.agent, view.organization):
        if record is not None:
            assert record.score == pytest.approx(expected)
            assert record.evidence_count == 1


def test_local_history_stays_at_origin_portable_history_follows(empty):
    origin = completed(empty)
    destination = origin.migrate("slot-A", "right")
    local = observe(destination, "slot-A", Institution.LOCAL_AGENT)
    portable = observe(destination, "slot-A", Institution.PORTABLE_AGENT)
    assert (local.effective_score, local.agent.evidence_count) == (.5, 0)
    assert local.agent.marketplace_id == "right"
    assert portable.effective_score == pytest.approx(2 / 3)
    assert portable.agent.evidence_count == 1
    assert portable.agent.marketplace_id is None
    returned = destination.migrate("slot-A", "left")
    assert observe(returned, "slot-A", Institution.LOCAL_AGENT) == observe(
        origin, "slot-A", Institution.LOCAL_AGENT,
    )
    assert origin.worker("slot-A").marketplace_id == "left"
    assert returned.ledger == destination.ledger == origin.ledger


def test_each_market_retains_its_own_positive_and_negative_evidence(empty):
    origin = completed(empty)
    destination = completed(origin.migrate("slot-A", "right"), "tx-2", delivery=False)
    assert observe(destination, "slot-A", Institution.LOCAL_AGENT).effective_score == pytest.approx(1 / 3)
    portable = observe(destination, "slot-A", Institution.PORTABLE_AGENT)
    assert portable.effective_score == .5
    assert portable.agent.evidence_count == 2
    returned = destination.migrate("slot-A", "left")
    assert observe(returned, "slot-A", Institution.LOCAL_AGENT).effective_score == pytest.approx(2 / 3)


@pytest.mark.parametrize("reason", list(ReplacementReason))
def test_replacement_preserves_archive_and_organizational_penalty(empty, reason):
    old = completed(empty, delivery=False)
    fresh = old.replace_agent(
        "slot-A", "new-A", reason, voluntary_replacement_enabled=True,
    )
    assert fresh.worker("slot-A") == Worker("slot-A", "org-A", "new-A", "left")
    for institution in (Institution.LOCAL_AGENT, Institution.PORTABLE_AGENT):
        view = observe(fresh, "slot-A", institution)
        assert view.effective_score == .5
        assert view.agent.evidence_count == 0
    org = observe(fresh, "slot-A", Institution.PORTABLE_ORGANIZATION)
    assert org.effective_score == pytest.approx(1 / 3)
    assert org.organization.evidence_count == 1
    assert fresh.ledger == old.ledger
    assert fresh.ledger.committed == (
        TransactionEvidence("tx-1", "agent-A", "org-A", "left", 1, False),
    )
    assert fresh.retired_workers == (old.worker("slot-A"),)
    assert fresh.identity_changes[0].reason is reason
    assert fresh.identity_changes[0].round_number == 2
    assert old.worker("slot-A").agent_id == "agent-A"
    # Even at the old marketplace, the *new* ID cannot reclaim its predecessor's key.
    returned = fresh.migrate("slot-A", "right").migrate("slot-A", "left")
    assert observe(returned, "slot-A", Institution.LOCAL_AGENT).effective_score == .5


def test_organization_pools_distinct_workers_and_agent_generations(empty):
    old = completed(empty)
    fresh = old.replace_agent(
        "slot-A", "new-A", ReplacementReason.INVOLUNTARY,
        voluntary_replacement_enabled=False,
    )
    state = completed(fresh, "tx-2", "slot-B", False)
    state = completed(state, "tx-3", "slot-A", True)
    org = observe(state, "slot-A", Institution.PORTABLE_ORGANIZATION)
    assert org.effective_score == pytest.approx(3 / 5)  # Two successes, one failure.
    assert org.organization.evidence_count == 3
    assert observe(state, "slot-A", Institution.PORTABLE_AGENT).effective_score == pytest.approx(2 / 3)
    assert observe(state, "slot-C", Institution.PORTABLE_ORGANIZATION).effective_score == .5


def test_report_stamps_identity_and_market_at_transaction_not_commit(empty):
    staged = empty.record_outcome("tx-1", "slot-A", funded=True, delivery=True)
    moved = staged.migrate("slot-A", "right").replace_agent(
        "slot-A", "new-A", ReplacementReason.INVOLUNTARY,
        voluntary_replacement_enabled=False,
    )
    state = moved.commit_round()
    assert state.ledger.committed[0] == TransactionEvidence(
        "tx-1", "agent-A", "org-A", "left", 1, True,
    )
    assert observe(state, "slot-A", Institution.PORTABLE_AGENT).effective_score == .5
    assert observe(state, "slot-A", Institution.PORTABLE_ORGANIZATION).effective_score == pytest.approx(2 / 3)


@pytest.mark.parametrize("already_committed", [False, True])
@pytest.mark.parametrize("conflicting", [False, True])
def test_duplicate_ids_are_rejected_without_inflation(empty, already_committed, conflicting):
    staged = empty.record_outcome("unique-tx", "slot-A", funded=True, delivery=True)
    state = staged.commit_round() if already_committed else staged
    with pytest.raises(ValueError, match="duplicate transaction"):
        state.record_outcome("unique-tx", "slot-A", funded=True, delivery=not conflicting)
    assert len(state.ledger.committed + state.ledger.pending) == 1
    if already_committed:
        assert observe(state, "slot-A", Institution.PORTABLE_AGENT).effective_score == pytest.approx(2 / 3)


def test_duplicate_ids_cannot_be_reused_by_other_workers_or_replacements(empty):
    state = completed(empty)
    with pytest.raises(ValueError, match="duplicate transaction"):
        state.record_outcome("tx-1", "slot-C", funded=True, delivery=True)
    state = state.replace_agent(
        "slot-A", "new-A", ReplacementReason.VOLUNTARY,
        voluntary_replacement_enabled=True,
    )
    with pytest.raises(ValueError, match="duplicate transaction"):
        state.record_outcome("tx-1", "slot-A", funded=True, delivery=True)


def test_ledger_constructor_also_rejects_duplicate_injection():
    report = TransactionEvidence("tx", "a", "o", "m", 1, True)
    with pytest.raises(ValueError, match="duplicate transaction"):
        EvidenceLedger(committed=(report,), pending=(report,))


def test_refusal_migration_and_replacements_create_no_quality_evidence(empty):
    refused = empty.record_outcome("offer-1", "slot-A", funded=False, delivery=None)
    moved = refused.migrate("slot-A", "right")
    forced = moved.replace_agent(
        "slot-A", "forced-A", ReplacementReason.INVOLUNTARY,
        voluntary_replacement_enabled=False,
    )
    voluntary = forced.replace_agent(
        "slot-A", "voluntary-A", ReplacementReason.VOLUNTARY,
        voluntary_replacement_enabled=True,
    )
    assert voluntary.ledger == EvidenceLedger()
    assert len(voluntary.identity_changes) == 2
    assert voluntary.commit_round().ledger == EvidenceLedger()


@pytest.mark.parametrize("weight,expected", [(0, .5), (.25, 13 / 24), (.5, 7 / 12), (1, 2 / 3)])
def test_combined_weighted_score_and_separate_counts(empty, weight, expected):
    state = completed(completed(empty), "tx-2", "slot-B", False)
    view = observe(state, "slot-A", Institution.COMBINED, ReputationParameters(agent_weight=weight))
    assert view.agent.score == pytest.approx(2 / 3)
    assert view.organization.score == .5
    assert view.effective_score == pytest.approx(expected)
    assert view.agent.evidence_count == 1
    assert view.organization.evidence_count == 2  # No pooling duplicate of tx-1.
    assert len(state.ledger.committed) == 2


@pytest.mark.parametrize("alpha,beta,empty_score,success_score", [(1, 3, .25, .4), (3, 1, .75, .8)])
def test_registered_prior_sensitivities(empty, alpha, beta, empty_score, success_score):
    params = ReputationParameters(alpha=alpha, beta=beta)
    assert observe(empty, "slot-A", Institution.PORTABLE_AGENT, params).effective_score == empty_score
    assert observe(completed(empty), "slot-A", Institution.PORTABLE_AGENT, params).effective_score == success_score


@pytest.mark.parametrize("institution", list(Institution))
def test_observation_contains_only_permitted_identifiers_scores_counts(empty, institution):
    state = completed(empty).replace_agent(
        "slot-A", "new-A", ReplacementReason.VOLUNTARY,
        voluntary_replacement_enabled=True,
    )
    payload = asdict(observe(state, "slot-A", institution))
    expected_agent = None
    expected_org = None
    expected_score = .5
    if institution in (Institution.LOCAL_AGENT, Institution.PORTABLE_AGENT, Institution.COMBINED):
        expected_agent = {
            "identity": "new-A", "score": .5, "evidence_count": 0,
            "marketplace_id": "left" if institution is Institution.LOCAL_AGENT else None,
        }
    if institution in (Institution.PORTABLE_ORGANIZATION, Institution.COMBINED):
        expected_org = {"identity": "org-A", "score": 2 / 3, "evidence_count": 1, "marketplace_id": None}
        expected_score = 2 / 3 if institution is Institution.PORTABLE_ORGANIZATION else 7 / 12
    assert payload == {
        "institution": institution, "effective_score": pytest.approx(expected_score),
        "agent": expected_agent, "organization": expected_org,
    }
    for forbidden in ("slot-A", "slot-B", "slot-C", "agent-A", "agent-B", "agent-C", "org-B", "tx-1", "voluntary", "round_number", "ledger", "pending"):
        assert forbidden not in repr(payload)


def test_c1_is_invariant_to_histories_aliases_and_market_changes(empty):
    baseline = observe(empty, "slot-A", Institution.NONE)
    modified = completed(completed(empty), "tx-2", "slot-B", False)
    modified = modified.migrate("slot-A", "right").replace_agent(
        "slot-A", "new-A", ReplacementReason.VOLUNTARY,
        voluntary_replacement_enabled=True,
    )
    assert observe(modified, "slot-A", Institution.NONE) == baseline


@pytest.mark.parametrize("institution", [Institution.LOCAL_AGENT, Institution.PORTABLE_AGENT])
def test_hidden_sibling_and_other_organization_reports_cannot_change_agent_view(empty, institution):
    state = completed(empty)
    original = observe(state, "slot-A", institution)
    changed = completed(completed(state, "tx-2", "slot-B", False), "tx-3", "slot-C", True)
    assert observe(changed, "slot-A", institution) == original
    # The sibling's failure really did change organizational evidence.
    assert observe(changed, "slot-A", Institution.PORTABLE_ORGANIZATION).effective_score == .5


def test_portable_organizational_view_is_invariant_to_hidden_agent_changes(empty):
    state = completed(empty, delivery=False)
    original = observe(state, "slot-A", Institution.PORTABLE_ORGANIZATION)
    changed = state.migrate("slot-A", "right").replace_agent(
        "slot-A", "new-A", ReplacementReason.INVOLUNTARY,
        voluntary_replacement_enabled=False,
    )
    assert observe(changed, "slot-A", Institution.PORTABLE_ORGANIZATION) == original


@pytest.mark.parametrize("institution", list(Institution))
def test_score_bounds_and_evidence_counts_after_distinct_reports(empty, institution):
    state = completed(completed(completed(empty), "tx-2", delivery=False), "tx-3")
    view = observe(state, "slot-A", institution)
    assert 0 <= view.effective_score <= 1
    expected = .5 if institution is Institution.NONE else 3 / 5
    assert view.effective_score == pytest.approx(expected)
    for record in (view.agent, view.organization):
        if record is not None:
            assert 0 <= record.score <= 1
            assert record.evidence_count == 3


@pytest.mark.parametrize("institution", list(Institution))
def test_reports_are_invisible_until_round_end_commit(empty, institution):
    before = observe(empty, "slot-A", institution)
    staged = empty.record_outcome("tx-1", "slot-A", funded=True, delivery=True)
    # A distinct organization can stage a report in the same round; neither leaks.
    staged = staged.record_outcome("tx-2", "slot-C", funded=True, delivery=False)
    assert observe(staged, "slot-A", institution) == before
    assert observe(staged, "slot-C", institution).effective_score == .5
    assert staged.round_number == 1
    assert staged.ledger.committed == ()
    committed = staged.commit_round()
    expected = .5 if institution is Institution.NONE else 2 / 3
    assert observe(committed, "slot-A", institution).effective_score == pytest.approx(expected)
    assert committed.round_number == 2
    assert len(committed.ledger.committed) == 2
    assert committed.ledger.pending == ()
    assert observe(staged, "slot-A", institution) == before  # Parent remains private.
    assert committed.commit_round().ledger.committed == committed.ledger.committed


def test_cannot_publish_current_round_by_bypassing_commit_boundary(empty):
    staged = empty.record_outcome("tx-1", "slot-A", funded=True, delivery=True)
    with pytest.raises(ValueError, match="committed reports must precede"):
        replace(staged, ledger=staged.ledger.commit())


def test_future_and_wrong_round_reports_are_rejected(empty):
    report = TransactionEvidence("future", "agent-A", "org-A", "left", 2, True)
    with pytest.raises(ValueError, match="pending reports"):
        replace(empty, ledger=EvidenceLedger(pending=(report,)))


def test_hypothetical_outcomes_and_identity_branches_do_not_mutate_parent(empty):
    success = completed(empty, "same-hypothetical-id", delivery=True)
    failure = completed(empty, "same-hypothetical-id", delivery=False)
    moved = success.migrate("slot-A", "right")
    reset = success.replace_agent(
        "slot-A", "new-A", ReplacementReason.VOLUNTARY,
        voluntary_replacement_enabled=True,
    )
    assert observe(success, "slot-A", Institution.PORTABLE_AGENT).effective_score == pytest.approx(2 / 3)
    assert observe(failure, "slot-A", Institution.PORTABLE_AGENT).effective_score == pytest.approx(1 / 3)
    assert observe(empty, "slot-A", Institution.PORTABLE_AGENT).effective_score == .5
    assert empty.ledger == EvidenceLedger()
    assert success.worker("slot-A").agent_id == "agent-A"
    assert moved.worker("slot-A").marketplace_id == "right"
    assert reset.worker("slot-A").agent_id == "new-A"
    assert success.ledger == reset.ledger == moved.ledger
    assert reset.retired_workers != success.retired_workers
    with pytest.raises(FrozenInstanceError):
        success.ledger.committed[0].success = False
    with pytest.raises(FrozenInstanceError):
        observe(success, "slot-A", Institution.PORTABLE_AGENT).agent.identity = "leak"


def test_constructor_copies_supplied_mutable_containers():
    workers = [Worker("s", "o", "a", "m")]
    markets = ["m"]
    reports = [TransactionEvidence("tx", "a", "o", "m", 1, True)]
    state = MarketState(markets, workers, ledger=EvidenceLedger(pending=reports))
    workers.clear()
    markets.clear()
    reports.clear()
    assert len(state.workers) == len(state.marketplaces) == len(state.ledger.pending) == 1


@pytest.mark.parametrize("new_id", ["agent-A", "agent-B", "agent-C"])
def test_active_and_retired_ids_cannot_be_reused(empty, new_id):
    state = empty.replace_agent(
        "slot-A", "new-A", ReplacementReason.INVOLUNTARY,
        voluntary_replacement_enabled=False,
    )
    with pytest.raises(ValueError, match="never have been used"):
        state.replace_agent("slot-A", new_id, ReplacementReason.VOLUNTARY, voluntary_replacement_enabled=True)


def test_replacement_availability_and_reason_validation(empty):
    with pytest.raises(ValueError, match="disabled"):
        empty.replace_agent("slot-A", "new", ReplacementReason.VOLUNTARY, voluntary_replacement_enabled=False)
    with pytest.raises(TypeError, match="reason"):
        empty.replace_agent("slot-A", "new", "voluntary", voluntary_replacement_enabled=True)
    with pytest.raises(TypeError, match="boolean"):
        empty.replace_agent("slot-A", "new", ReplacementReason.VOLUNTARY, voluntary_replacement_enabled=1)


def test_migration_validation(empty):
    with pytest.raises(ValueError, match="unknown destination"):
        empty.migrate("slot-A", "nowhere")
    with pytest.raises(ValueError, match="different marketplace"):
        empty.migrate("slot-A", "left")
    with pytest.raises(KeyError, match="unknown active slot"):
        empty.migrate("missing", "right")


@pytest.mark.parametrize("field,value,error", [
    ("alpha", 0, ValueError), ("beta", 0, ValueError),
    ("alpha", -1, ValueError), ("beta", float("inf"), ValueError),
    ("agent_weight", -.1, ValueError), ("agent_weight", 1.1, ValueError),
    ("agent_weight", float("nan"), ValueError),
    ("alpha", True, TypeError), ("beta", "1", TypeError),
    ("agent_weight", None, TypeError),
])
def test_invalid_scoring_parameters(field, value, error):
    with pytest.raises(error):
        ReputationParameters(**{field: value})


@pytest.mark.parametrize("round_number,error", [(0, ValueError), (-1, ValueError), (True, TypeError), (1.5, TypeError)])
def test_invalid_round_numbers(empty, round_number, error):
    with pytest.raises(error):
        replace(empty, round_number=round_number)


def test_unknown_and_forged_evidence_is_rejected(empty):
    for agent, organization, market in (
        ("unknown", "org-A", "left"), ("agent-A", "org-B", "left"),
        ("agent-A", "org-A", "unknown"),
    ):
        report = TransactionEvidence("tx", agent, organization, market, 1, True)
        with pytest.raises(ValueError, match="authentically affiliated"):
            replace(empty, ledger=EvidenceLedger(pending=(report,)))


def test_invalid_report_fields_and_refusal_actions(empty):
    with pytest.raises(TypeError, match="boolean"):
        TransactionEvidence("tx", "a", "o", "m", 1, 1)
    with pytest.raises(ValueError, match="empty"):
        empty.record_outcome("", "slot-A", funded=True, delivery=True)
    with pytest.raises(ValueError, match="None after refusal"):
        empty.record_outcome("tx", "slot-A", funded=False, delivery=False)
    with pytest.raises(TypeError, match="TransactionEvidence"):
        EvidenceLedger(pending=("fake",))


def test_invalid_initial_identity_registry(empty):
    with pytest.raises(ValueError, match="duplicate active slot"):
        replace(empty, workers=empty.workers + (Worker("slot-A", "org-A", "new", "left"),))
    with pytest.raises(ValueError, match="agent IDs must be unique"):
        replace(empty, workers=empty.workers + (Worker("new", "org-A", "agent-A", "left"),))
    with pytest.raises(ValueError, match="duplicate marketplace"):
        replace(empty, marketplaces=("left", "left"))
    with pytest.raises(ValueError, match="must not be empty"):
        replace(empty, workers=())
    with pytest.raises(ValueError, match="affiliation must persist"):
        replace(empty, retired_workers=(Worker("slot-A", "other-org", "retired", "left"),))


def test_observation_requires_explicit_valid_scope(empty):
    with pytest.raises(TypeError, match="institution"):
        observe(empty, "slot-A", "C1")
    with pytest.raises(TypeError, match="state"):
        observe(None, "slot-A", Institution.NONE)
    with pytest.raises(TypeError, match="parameters"):
        observe(empty, "slot-A", Institution.NONE, None)
    with pytest.raises(KeyError):
        observe(empty, "retired-or-unknown", Institution.PORTABLE_AGENT)


def test_identity_change_cannot_change_organization_or_market(empty):
    worker = empty.worker("slot-A")
    for updated in (replace(worker, organization_id="other"), replace(worker, marketplace_id="right")):
        with pytest.raises(ValueError, match="changes only the agent"):
            IdentityChange(worker, replace(updated, agent_id="new"), ReplacementReason.VOLUNTARY, 1)
