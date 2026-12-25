"""Small exhaustive ledger-based Stage 3 oracle, deliberately without caching.

It uses Stage 2 archives and Fraction probability/payoff arithmetic, not the
production sufficient states, transitions, probability helpers, or recursion.
Only tiny hand-selected unit fixtures are suitable; this is not a runner.
Traceability: SPECIFICATION.md §7 and §11 Stage 3, A15–A18, P04-C.
"""

from dataclasses import dataclass, replace
from fractions import Fraction

from agentonomics.market import ReplacementReason, TransactionEvidence
from agentonomics.reputation import observe


def F(value):
    return Fraction(str(value))


@dataclass(frozen=True)
class ReferenceDecision:
    value: Fraction
    voluntary_replacement: bool
    delivery_if_funded: bool | None
    alternatives: tuple


def solve_reference(market, order, scheduled, settings, economics, reputation, horizon=None):
    """Exhaustive contingent-action tree, with independent ledger transitions."""
    h = settings.horizon if horizon is None else horizon
    slot = order[scheduled]
    discount = F(settings.discount)
    tolerance = Fraction(1, 10**10)

    def new_identity(state, reason):
        old = state.worker(slot).agent_id
        label = f"reference:{state.round_number}:{reason.value}:{old}"
        return state.replace_agent(slot, label, reason, voluntary_replacement_enabled=True)

    def q(state):
        score = observe(state, slot, settings.institution, reputation).effective_score
        return Fraction(1) if economics.service_value * score >= economics.price else F(settings.experimentation)

    def next_value(state):
        if h == 1 or discount == 0:
            return Fraction(0)
        state = state.commit_round()
        next_index = (scheduled + 1) % len(order)
        next_slot = order[next_index]
        current_market = state.worker(next_slot).marketplace_id
        total = Fraction(0)
        destinations = [(current_market, 1 - F(settings.migration))]
        if len(state.marketplaces) > 1:
            destinations += [(label, F(settings.migration) / (len(state.marketplaces) - 1))
                             for label in state.marketplaces if label != current_market]
        for destination, pm in destinations:
            if pm == 0:
                continue
            moved = state if destination == current_market else state.migrate(next_slot, destination)
            for reset, pr in ((False, 1 - F(settings.involuntary_replacement)),
                              (True, F(settings.involuntary_replacement))):
                if pr == 0:
                    continue
                successor = moved
                if reset:
                    old = moved.worker(next_slot).agent_id
                    successor = moved.replace_agent(
                        next_slot, f"reference:{moved.round_number}:forced:{old}",
                        ReplacementReason.INVOLUNTARY, voluntary_replacement_enabled=True,
                    )
                total += pm * pr * solve_reference(
                    successor, order, next_index, settings, economics, reputation, h - 1,
                ).value
        return total

    candidates = []
    choices = (False, True) if settings.voluntary_replacement_enabled else (False,)
    for reset in choices:
        state = new_identity(market, ReplacementReason.VOLUNTARY) if reset else market
        funding = q(state)
        selected_action = None
        funded_value = Fraction(0)
        if funding > 0:
            action_values = {}
            for delivery in (True, False):
                future = Fraction(0)
                if h > 1 and discount > 0:
                    worker = state.worker(slot)
                    for flipped, probability in ((False, 1 - F(settings.report_error)),
                                                 (True, F(settings.report_error))):
                        if probability == 0:
                            continue
                        report = TransactionEvidence(
                            f"reference-tx:{state.round_number}:{slot}", worker.agent_id,
                            worker.organization_id, worker.marketplace_id,
                            state.round_number, delivery != flipped,
                        )
                        reported = replace(state, ledger=state.ledger.stage(report))
                        future += probability * next_value(reported)
                action_values[delivery] = F(economics.price) - (F(economics.delivery_cost) if delivery else 0) + discount * future
            selected_action = True
            if action_values[False] > action_values[True] + tolerance:
                selected_action = False
            funded_value = action_values[selected_action]
        refused = next_value(state) if funding < 1 else Fraction(0)
        value = -(F(economics.voluntary_replacement_cost) if reset else 0) + funding * funded_value + (1 - funding) * discount * refused
        candidates.append((reset, value, selected_action))
    selected = candidates[0]
    for item in candidates[1:]:
        if item[1] > selected[1] + tolerance:
            selected = item
    return ReferenceDecision(selected[1], selected[0], selected[2], tuple(candidates))
