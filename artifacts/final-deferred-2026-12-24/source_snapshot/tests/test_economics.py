"""Stage 1 gate: independent hand calculations, not experiments.

SPECIFICATION.md §§3–4, §11 Stage 1; ASSUMPTIONS.md A04, A06, A12,
A20, A26, P02. Expected payoff literals below are calculated by hand.
"""

from dataclasses import FrozenInstanceError

import pytest

from agentonomics.economics import (
    EconomicParameters,
    EventKind,
    OpportunityActions,
    OpportunityEvents,
    settle_opportunity,
    settle_transaction,
)


# funding, delivery, voluntary replacement, buyer, organization, welfare,
# payment, delivered benefit, service resource cost, replacement resource cost
CASES = [
    pytest.param(True, True, False, 1, .6, 1.6, 1, 2, .4, 0, id="delivery"),
    pytest.param(True, False, False, -1, 1, 0, 1, 0, 0, 0, id="withholding"),
    pytest.param(False, None, False, 0, 0, 0, 0, 0, 0, 0, id="refusal"),
    pytest.param(True, True, True, 1, .5, 1.5, 1, 2, .4, .1, id="reset-delivery"),
    pytest.param(True, False, True, -1, .9, -.1, 1, 0, 0, .1, id="reset-withholding"),
    pytest.param(False, None, True, 0, -.1, -.1, 0, 0, 0, .1, id="reset-refusal"),
]
CASE_NAMES = "funded,delivery,reset,buyer,organization,welfare,payment,benefit,cost,reset_cost"


def test_approved_defaults():
    """P02: these exact defaults must not drift."""
    assert EconomicParameters() == EconomicParameters(1, 2, .4, .1)


@pytest.mark.parametrize(CASE_NAMES, CASES)
def test_hand_calculated_settlement(
    funded, delivery, reset, buyer, organization, welfare, payment, benefit,
    cost, reset_cost,
):
    """§4: every economic outcome, including resource loss after refusal."""
    result = settle_transaction(
        EconomicParameters(), funded=funded, delivery=delivery,
        voluntary_replacement=reset,
    )
    assert result.buyer_payoff == pytest.approx(buyer)
    assert result.organization_payoff == pytest.approx(organization)
    assert result.welfare == pytest.approx(welfare)
    assert result.payment == payment
    assert result.service_benefit == benefit
    assert result.service_cost == pytest.approx(cost)
    assert result.replacement_cost == pytest.approx(reset_cost)
    # A04/A06: payment is a transfer, not new welfare or a resource loss.
    assert result.buyer_transfer == -payment
    assert result.organization_transfer == payment
    assert result.buyer_transfer + result.organization_transfer == 0
    assert result.buyer_payoff + result.organization_payoff == pytest.approx(welfare)
    assert (
        result.buyer_payoff + result.organization_payoff + cost + reset_cost
    ) == pytest.approx(benefit)


@pytest.mark.parametrize("migration", [False, True])
@pytest.mark.parametrize("forced", [False, True])
@pytest.mark.parametrize(CASE_NAMES, CASES)
def test_supplied_opportunities_have_same_hand_calculated_payoffs(
    migration, forced, funded, delivery, reset, buyer, organization, welfare,
    payment, benefit, cost, reset_cost,
):
    """§3 and P02: movement/forced reset are costless, even with paid reset."""
    result = settle_opportunity(
        EconomicParameters(), OpportunityEvents(migration, forced),
        OpportunityActions(reset, funded, delivery),
        voluntary_replacement_enabled=True,
    )
    assert result.settlement.buyer_payoff == pytest.approx(buyer)
    assert result.settlement.organization_payoff == pytest.approx(organization)
    assert result.settlement.welfare == pytest.approx(welfare)
    assert result.settlement.replacement_cost == pytest.approx(reset_cost)


def test_complete_event_order_and_replay():
    """§3 steps 1–6; A12 permits forced then voluntary replacement."""
    parameters = EconomicParameters()
    events = OpportunityEvents(migration=True, involuntary_replacement=True)
    actions = OpportunityActions(voluntary_replacement=True, funded=True, delivery=True)
    first = settle_opportunity(
        parameters, events, actions, voluntary_replacement_enabled=True,
    )
    assert first.events == (
        EventKind.MIGRATION,
        EventKind.INVOLUNTARY_REPLACEMENT,
        EventKind.VOLUNTARY_REPLACEMENT,
        EventKind.FUNDING,
        EventKind.DELIVERY,
        EventKind.SETTLEMENT,
    )
    assert settle_opportunity(
        parameters, events, actions, voluntary_replacement_enabled=True,
    ) == first
    assert events == OpportunityEvents(True, True)
    assert actions == OpportunityActions(True, True, True)


def test_refusal_has_no_service_event_but_retains_reset_order_and_cost():
    """§3 step 5 and §4: refused reset is an economic loss, not a trade."""
    result = settle_opportunity(
        EconomicParameters(), OpportunityEvents(True, True),
        OpportunityActions(True, False, None),
        voluntary_replacement_enabled=True,
    )
    assert result.events == (
        EventKind.MIGRATION, EventKind.INVOLUNTARY_REPLACEMENT,
        EventKind.VOLUNTARY_REPLACEMENT, EventKind.REFUSAL, EventKind.SETTLEMENT,
    )
    assert result.settlement.payment == 0
    assert result.settlement.organization_payoff == pytest.approx(-.1)


@pytest.mark.parametrize("funded,delivery,expected", [
    (True, False, (EventKind.FUNDING, EventKind.WITHHOLDING, EventKind.SETTLEMENT)),
    (True, True, (EventKind.FUNDING, EventKind.DELIVERY, EventKind.SETTLEMENT)),
    (False, None, (EventKind.REFUSAL, EventKind.SETTLEMENT)),
])
def test_only_occurred_events_are_emitted(funded, delivery, expected):
    result = settle_opportunity(
        EconomicParameters(), OpportunityEvents(False, False),
        OpportunityActions(False, funded, delivery),
        voluntary_replacement_enabled=False,
    )
    assert result.events == expected


def test_approved_cost_sensitivity_values_have_hand_calculated_payoffs():
    """P06 endpoint fixture, not a parameter sweep or experiment."""
    result = settle_transaction(
        EconomicParameters(delivery_cost=.8, voluntary_replacement_cost=.5),
        funded=True, delivery=True, voluntary_replacement=True,
    )
    assert result.buyer_payoff == 1
    assert result.organization_payoff == pytest.approx(-.3)
    assert result.welfare == pytest.approx(.7)
    assert result.buyer_payoff + result.organization_payoff == pytest.approx(.7)


def test_approved_zero_reset_cost():
    """P06 allows free voluntary replacement; its event still occurs."""
    result = settle_opportunity(
        EconomicParameters(voluntary_replacement_cost=0),
        OpportunityEvents(False, False), OpportunityActions(True, True, False),
        voluntary_replacement_enabled=True,
    )
    assert result.settlement.organization_payoff == 1
    assert result.settlement.welfare == 0
    assert result.events[0] is EventKind.VOLUNTARY_REPLACEMENT


@pytest.mark.parametrize("field", [
    "price", "service_value", "delivery_cost", "voluntary_replacement_cost",
])
@pytest.mark.parametrize("invalid", [-.01, float("nan"), float("inf"), -float("inf")])
def test_invalid_amount_values(field, invalid):
    with pytest.raises(ValueError, match="finite and nonnegative"):
        EconomicParameters(**{field: invalid})


@pytest.mark.parametrize("field", [
    "price", "service_value", "delivery_cost", "voluntary_replacement_cost",
])
@pytest.mark.parametrize("invalid", [True, False, None, "1", 1j, []])
def test_invalid_amount_types(field, invalid):
    with pytest.raises(TypeError, match="real number"):
        EconomicParameters(**{field: invalid})


def test_unrepresentable_parameter_is_rejected():
    with pytest.raises(ValueError, match="finite"):
        EconomicParameters(price=10**10000)


def test_unrepresentable_settlement_is_rejected():
    with pytest.raises(ValueError, match="floating-point representation"):
        settle_transaction(
            EconomicParameters(delivery_cost=1e308, voluntary_replacement_cost=1e308),
            funded=True, delivery=True, voluntary_replacement=True,
        )


@pytest.mark.parametrize("funded,delivery,error", [
    (False, True, ValueError),
    (False, False, ValueError),
    (True, None, TypeError),
    (True, 0, TypeError),
    (True, 1, TypeError),
    (1, True, TypeError),
    (0, None, TypeError),
    (None, None, TypeError),
])
def test_invalid_funding_service_combinations(funded, delivery, error):
    with pytest.raises(error):
        settle_transaction(
            EconomicParameters(), funded=funded, delivery=delivery,
            voluntary_replacement=False,
        )
    with pytest.raises(error):
        OpportunityActions(False, funded, delivery)


@pytest.mark.parametrize("invalid", [0, 1, None, "yes"])
def test_nonboolean_event_and_reset_flags_are_rejected(invalid):
    with pytest.raises(TypeError):
        OpportunityEvents(invalid, False)
    with pytest.raises(TypeError):
        OpportunityEvents(False, invalid)
    with pytest.raises(TypeError):
        OpportunityActions(invalid, False, None)
    with pytest.raises(TypeError):
        settle_transaction(
            EconomicParameters(), funded=False, delivery=None,
            voluntary_replacement=invalid,
        )
    with pytest.raises(TypeError):
        settle_opportunity(
            EconomicParameters(), OpportunityEvents(False, False),
            OpportunityActions(False, False, None),
            voluntary_replacement_enabled=invalid,
        )


def test_disabled_voluntary_replacement_is_rejected():
    """§8, A20: Z=0 removes the action, not just its cost."""
    with pytest.raises(ValueError, match="disabled"):
        settle_opportunity(
            EconomicParameters(), OpportunityEvents(False, True),
            OpportunityActions(True, False, None),
            voluntary_replacement_enabled=False,
        )


def test_forced_replacement_remains_available_when_voluntary_is_disabled():
    result = settle_opportunity(
        EconomicParameters(), OpportunityEvents(False, True),
        OpportunityActions(False, False, None),
        voluntary_replacement_enabled=False,
    )
    assert result.events == (
        EventKind.INVOLUNTARY_REPLACEMENT, EventKind.REFUSAL, EventKind.SETTLEMENT,
    )
    assert result.settlement.organization_payoff == 0


def test_wrong_interface_objects_are_rejected():
    parameters = EconomicParameters()
    events = OpportunityEvents(False, False)
    actions = OpportunityActions(False, False, None)
    with pytest.raises(TypeError, match="parameters"):
        settle_transaction({}, funded=False, delivery=None, voluntary_replacement=False)
    for args in ((None, events, actions), (parameters, None, actions), (parameters, events, None)):
        with pytest.raises(TypeError):
            settle_opportunity(*args, voluntary_replacement_enabled=True)


def test_inputs_and_results_are_immutable():
    parameters = EconomicParameters()
    result = settle_transaction(
        parameters, funded=True, delivery=True, voluntary_replacement=False,
    )
    with pytest.raises(FrozenInstanceError):
        parameters.price = 10
    with pytest.raises(FrozenInstanceError):
        result.payment = 10
