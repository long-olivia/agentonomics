"""Stage 2 scoring and detached buyer-facing visibility projections.

SPECIFICATION.md §5, §11 Stage 2; ASSUMPTIONS.md A05, A07, A09–A11,
P03, P07. Scores are empirical heuristics, not decision policies.
"""

from dataclasses import dataclass
from enum import Enum

from .economics import _amount
from .market import MarketState


class Institution(str, Enum):
    NONE = "C1"
    LOCAL_AGENT = "C2"
    PORTABLE_AGENT = "C3"
    PORTABLE_ORGANIZATION = "C4"
    COMBINED = "C5"


@dataclass(frozen=True, slots=True)
class ReputationParameters:
    alpha: float = 1.0
    beta: float = 1.0
    agent_weight: float = 0.5

    def __post_init__(self) -> None:
        for name in ("alpha", "beta", "agent_weight"):
            object.__setattr__(self, name, _amount(name, getattr(self, name)))
        if self.alpha <= 0 or self.beta <= 0:
            raise ValueError("alpha and beta must be positive")
        if self.agent_weight > 1:
            raise ValueError("agent_weight must lie in [0,1]")
        # Reject a nonrepresentable denominator rather than silently returning 0.
        if self.alpha + self.beta == float("inf"):
            raise ValueError("prior denominator exceeds floating-point representation")


@dataclass(frozen=True, slots=True)
class VisibleReputation:
    """Permitted label, score, and n only; no individual transaction history."""

    identity: str
    score: float
    evidence_count: int
    marketplace_id: str | None = None


@dataclass(frozen=True, slots=True)
class BuyerObservation:
    """Detached whitelist projection; no state, lineage, slot, or ledger reference.

    An absent field is None, never a hidden record. In C4 the agent label
    itself is withheld; in C1 both historical identity labels are withheld.
    """

    institution: Institution
    effective_score: float
    agent: VisibleReputation | None = None
    organization: VisibleReputation | None = None


def observe(
    state: MarketState, slot_id: str, institution: Institution,
    parameters: ReputationParameters = ReputationParameters(),
) -> BuyerObservation:
    """Filter committed evidence only, then compute §5's exact scope/weight.

    Current identity/location changes can alter record selection immediately;
    current-round report values never enter any buyer's scores until commit.
    No age, previous aliases, other-market breakdown, or replacement reason
    is carried into the returned values (A07).
    """
    if not isinstance(state, MarketState):
        raise TypeError("state must be MarketState")
    if not isinstance(institution, Institution):
        raise TypeError("institution must be Institution")
    if not isinstance(parameters, ReputationParameters):
        raise TypeError("parameters must be ReputationParameters")
    worker = state.worker(slot_id)
    prior = parameters.alpha / (parameters.alpha + parameters.beta)
    if institution is Institution.NONE:
        return BuyerObservation(institution, prior)

    def summary(identity: str, *, organizational=False, local=False) -> VisibleReputation:
        reports = tuple(
            report for report in state.ledger.committed
            if (
                report.organization_id == identity if organizational else report.agent_id == identity
            ) and (not local or report.marketplace_id == worker.marketplace_id)
        )
        score = (parameters.alpha + sum(report.success for report in reports)) / (
            parameters.alpha + parameters.beta + len(reports)
        )
        return VisibleReputation(
            identity, score, len(reports), worker.marketplace_id if local else None,
        )

    if institution is Institution.LOCAL_AGENT:
        agent = summary(worker.agent_id, local=True)
        return BuyerObservation(institution, agent.score, agent=agent)
    if institution is Institution.PORTABLE_AGENT:
        agent = summary(worker.agent_id)
        return BuyerObservation(institution, agent.score, agent=agent)
    organization = summary(worker.organization_id, organizational=True)
    if institution is Institution.PORTABLE_ORGANIZATION:
        return BuyerObservation(institution, organization.score, organization=organization)
    agent = summary(worker.agent_id)
    weight = parameters.agent_weight
    return BuyerObservation(
        institution, weight * agent.score + (1 - weight) * organization.score,
        agent, organization,
    )
