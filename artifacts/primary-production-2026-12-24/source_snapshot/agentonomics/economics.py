"""Pure Stage 1 economic kernel.

Traceability: SPECIFICATION.md §§3–4, §11 Stage 1; ASSUMPTIONS.md
A02–A06, A08, A12, A26, P02. No identities, histories, randomness,
decision policies, round scheduling, or experiment execution are implemented.
"""

from dataclasses import dataclass
from enum import Enum
from math import isfinite
from numbers import Real


def _amount(name: str, value: Real) -> float:
    """Validate numeric representation, without imposing payoff inequalities."""
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a real number, not a boolean")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be finite") from exc
    if not isfinite(result) or result < 0:
        raise ValueError(f"{name} must be finite and nonnegative")
    return result


def _boolean(name: str, value: bool) -> None:
    if type(value) is not bool:
        raise TypeError(f"{name} must be a boolean")


def _service_action(funded: bool, delivery: bool | None) -> None:
    _boolean("funded", funded)
    if funded:
        _boolean("delivery", delivery)
    elif delivery is not None:
        raise ValueError("delivery must be None after refusal (no service action)")


@dataclass(frozen=True)
class EconomicParameters:
    """Approved defaults: §4; A04, P02. All amounts use payoff units.

    Finite nonnegative inputs are supported without requiring v > p > c.
    Supporting arithmetic outside the approved settings does not authorize
    experiments with those settings. Costs of migration, withholding, and
    involuntary replacement are fixed at zero, not configurable parameters.
    """

    price: float = 1.0
    service_value: float = 2.0
    delivery_cost: float = 0.4
    voluntary_replacement_cost: float = 0.1

    def __post_init__(self) -> None:
        for name in (
            "price", "service_value", "delivery_cost", "voluntary_replacement_cost"
        ):
            object.__setattr__(self, name, _amount(name, getattr(self, name)))


@dataclass(frozen=True)
class Settlement:
    """One opportunity's payoff increments, not balances (§4; A04, A06).

    Transfers conserve payment; service and replacement costs are resource
    losses, not transfers to a third party. Welfare is computed independently
    from benefits and resource costs, not by summing the two payoffs.
    """

    payment: float
    service_benefit: float
    service_cost: float
    replacement_cost: float

    @property
    def buyer_transfer(self) -> float:
        return -self.payment

    @property
    def organization_transfer(self) -> float:
        return self.payment

    @property
    def buyer_payoff(self) -> float:
        return self.service_benefit - self.payment

    @property
    def organization_payoff(self) -> float:
        return self.payment - self.service_cost - self.replacement_cost

    @property
    def welfare(self) -> float:
        return self.service_benefit - self.service_cost - self.replacement_cost


def settle_transaction(
    parameters: EconomicParameters,
    *,
    funded: bool,
    delivery: bool | None,
    voluntary_replacement: bool,
) -> Settlement:
    """Settle supplied actions under §4's equations (A04, A06, A12).

    Funded delivery=True/False means delivery/withholding. Refusal requires
    delivery=None (§3 step 5). Replacement is charged even after refusal.
    This low-level function accounts for an action, not its availability;
    settle_opportunity additionally enforces the supplied availability flag.
    """
    if not isinstance(parameters, EconomicParameters):
        raise TypeError("parameters must be EconomicParameters")
    _service_action(funded, delivery)
    _boolean("voluntary_replacement", voluntary_replacement)
    delivered = funded and delivery is True
    result = Settlement(
        payment=parameters.price if funded else 0.0,
        service_benefit=parameters.service_value if delivered else 0.0,
        service_cost=parameters.delivery_cost if delivered else 0.0,
        replacement_cost=(
            parameters.voluntary_replacement_cost if voluntary_replacement else 0.0
        ),
    )
    if not all(isfinite(value) for value in (
        result.buyer_payoff, result.organization_payoff, result.welfare
    )):
        raise ValueError("settlement exceeds finite floating-point representation")
    return result


@dataclass(frozen=True)
class OpportunityEvents:
    """Explicitly supplied realized events (§3 steps 1–2; A02, A12).

    Flags record occurrence only. Locations and identity lifecycle belong
    to later stages, and no probability or random draw is accepted here.
    """

    migration: bool
    involuntary_replacement: bool

    def __post_init__(self) -> None:
        _boolean("migration", self.migration)
        _boolean("involuntary_replacement", self.involuntary_replacement)


@dataclass(frozen=True)
class OpportunityActions:
    """Realized supplied actions, not a policy (§3 steps 3–5; A04, A12)."""

    voluntary_replacement: bool
    funded: bool
    delivery: bool | None

    def __post_init__(self) -> None:
        _boolean("voluntary_replacement", self.voluntary_replacement)
        _service_action(self.funded, self.delivery)


class EventKind(str, Enum):
    """Occurred events in §3 order; absent events are not emitted."""

    MIGRATION = "migration"
    INVOLUNTARY_REPLACEMENT = "involuntary_replacement"
    VOLUNTARY_REPLACEMENT = "voluntary_replacement"
    FUNDING = "funding"
    REFUSAL = "refusal"
    DELIVERY = "delivery"
    WITHHOLDING = "withholding"
    SETTLEMENT = "settlement"


@dataclass(frozen=True)
class OpportunityResult:
    events: tuple[EventKind, ...]
    settlement: Settlement


def settle_opportunity(
    parameters: EconomicParameters,
    events: OpportunityEvents,
    actions: OpportunityActions,
    *,
    voluntary_replacement_enabled: bool,
) -> OpportunityResult:
    """Order and settle one supplied opportunity (§§3–4, §11 Stage 1).

    A forced and a voluntary replacement can both occur (§3 step 3), but
    only the latter is charged (A12, P02). This pure accounting function
    neither selects actions nor models what information selected them.
    Feedback production/commit, identity changes, and round scheduling
    are deferred; the trace ends at economic settlement.
    """
    if not isinstance(events, OpportunityEvents):
        raise TypeError("events must be OpportunityEvents")
    if not isinstance(actions, OpportunityActions):
        raise TypeError("actions must be OpportunityActions")
    _boolean("voluntary_replacement_enabled", voluntary_replacement_enabled)
    if actions.voluntary_replacement and not voluntary_replacement_enabled:
        raise ValueError("voluntary replacement is disabled (§8, A20)")

    settlement = settle_transaction(
        parameters,
        funded=actions.funded,
        delivery=actions.delivery,
        voluntary_replacement=actions.voluntary_replacement,
    )
    ordered = []
    if events.migration:
        ordered.append(EventKind.MIGRATION)
    if events.involuntary_replacement:
        ordered.append(EventKind.INVOLUNTARY_REPLACEMENT)
    if actions.voluntary_replacement:
        ordered.append(EventKind.VOLUNTARY_REPLACEMENT)
    ordered.append(EventKind.FUNDING if actions.funded else EventKind.REFUSAL)
    if actions.funded:
        ordered.append(EventKind.DELIVERY if actions.delivery else EventKind.WITHHOLDING)
    ordered.append(EventKind.SETTLEMENT)
    return OpportunityResult(tuple(ordered), settlement)
