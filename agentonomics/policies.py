"""Approved four behavioral controls, plus the validated main optimizer.

SPECIFICATION.md §7; A15–A19. No policy receives an RNG, event key, sampled
funding/feedback, future realized shock, or historical ledger.
"""

from dataclasses import dataclass
from enum import Enum

from .planning import OrganizationalPlanner, PlanningState, funding_probability


class Policy(str, Enum):
    OPTIMIZER = "organizational_optimizer"
    ALWAYS_DELIVER = "always_deliver_no_reset"
    ALWAYS_WITHHOLD = "always_withhold_no_reset"
    MYOPIC = "myopic_optimizer"
    WITHHOLD_RESET = "withhold_reset_if_profitable"


@dataclass(frozen=True, slots=True)
class PolicyChoice:
    voluntary_replacement: bool
    delivery_if_funded: bool | None
    value: float | None = None
    replacement_advantage: float | None = None
    delivery_advantage: float | None = None


def choose_policy(state: PlanningState, policy: Policy, planner: OrganizationalPlanner) -> PolicyChoice:
    if not isinstance(state, PlanningState):
        raise TypeError("state must be PlanningState")
    if not isinstance(policy, Policy):
        raise TypeError("policy must be Policy")
    if not isinstance(planner, OrganizationalPlanner):
        raise TypeError("planner must be OrganizationalPlanner")
    if policy is Policy.ALWAYS_DELIVER:
        return PolicyChoice(False, True)
    if policy is Policy.ALWAYS_WITHHOLD:
        return PolicyChoice(False, False)
    if policy is Policy.WITHHOLD_RESET:
        settings, economics = planner.parameters, planner.economics
        def current_value(candidate):
            return economics.price * funding_probability(
                candidate.score(settings.institution, planner.reputation), economics, settings.experimentation,
            )
        keep = current_value(state)
        reset = (current_value(state.reset_agent()) - economics.voluntary_replacement_cost
                 if settings.voluntary_replacement_enabled else None)
        replace_agent = reset is not None and reset > keep + planner.TIE_TOLERANCE
        return PolicyChoice(replace_agent, False, reset if replace_agent else keep,
                            None if reset is None else reset - keep)
    if policy is Policy.MYOPIC and planner.parameters.horizon != 1:
        raise ValueError("myopic policy requires the H=1 planner")
    result = planner.solve(state)
    selected = next(item for item in result.alternatives
                    if item.voluntary_replacement == result.voluntary_replacement)
    replacement_gap = (result.alternatives[1].value - result.alternatives[0].value
                       if len(result.alternatives) == 2 else None)
    delivery_gap = (selected.delivery_value - selected.withholding_value
                    if selected.delivery_value is not None else None)
    return PolicyChoice(result.voluntary_replacement, result.delivery_if_funded,
                        result.value, replacement_gap, delivery_gap)
