"""Exact institution-specific Bellman reduction; planning.py is the reference.

No economic parameter or tie rule changes. Canonical states retain precisely
the information that can affect this institution's future buyer scores:
C1 (), C4 organization counts, C3 current-agent totals in schedule order,
C5 both totals, C2 all current-ID local counts and worker locations.
Uniform migration integrates to probability one in portable conditions.
"""

from dataclasses import dataclass, field
from functools import lru_cache
from math import fsum, isfinite

from .planning import Alternative, Decision, OrganizationalPlanner, PlanningState
from .reputation import Institution


@dataclass(frozen=True, slots=True)
class OptimizedPlanner(OrganizationalPlanner):
    cache_capacity: int = 32768
    _kind: str = field(init=False, repr=False)

    def __post_init__(self):
        super(OptimizedPlanner, self).__post_init__()
        if type(self.cache_capacity) is not int or self.cache_capacity < 0:
            raise ValueError("cache_capacity must be a nonnegative integer")
        institution = self.parameters.institution
        kind = {Institution.NONE: "none", Institution.LOCAL_AGENT: "local",
                Institution.PORTABLE_AGENT: "agent", Institution.PORTABLE_ORGANIZATION: "org",
                Institution.COMBINED: "combined"}[institution]
        if kind == "combined" and self.reputation.agent_weight in (0, 1):
            kind = "org" if self.reputation.agent_weight == 0 else "agent"
        object.__setattr__(self, "_kind", kind)
        object.__setattr__(self, "_solve", lru_cache(maxsize=self.cache_capacity)(self._evaluate))

    def canonical(self, state: PlanningState) -> tuple[int, ...]:
        if not isinstance(state, PlanningState):
            raise TypeError("state must be PlanningState")
        workers = state.workers[state.scheduled:] + state.workers[:state.scheduled]
        if self._kind == "none":
            return ()
        org = (state.organization.successes, state.organization.failures)
        if self._kind == "org":
            return org
        if self._kind == "local":
            return (len(workers[0].local),) + tuple(
                item for worker in workers for item in (worker.marketplace,) + tuple(
                    count for evidence in worker.local for count in (evidence.successes, evidence.failures)))
        totals = tuple(count for worker in workers for count in (
            sum(item.successes for item in worker.local), sum(item.failures for item in worker.local)))
        return org + totals if self._kind == "combined" else totals

    def solve(self, state: PlanningState) -> Decision:
        if not isinstance(state, PlanningState):
            raise TypeError("state must be PlanningState")
        if len(state.workers[0].local) == 1 and self.parameters.migration > 0:
            raise ValueError("positive migration requires at least two marketplaces")
        return self._solve(self.canonical(state), self.parameters.horizon)

    def _score(self, node):
        alpha, beta = self.reputation.alpha, self.reputation.beta
        def score(s, f):
            return (alpha + s) / (alpha + beta + s + f)
        kind = self._kind
        if kind == "none":
            return score(0, 0)
        if kind == "local":
            index = 2 + 2 * node[1]
            return score(node[index], node[index + 1])
        if kind in ("agent", "org"):
            return score(node[0], node[1])
        weight = self.reputation.agent_weight
        return weight * score(node[2], node[3]) + (1 - weight) * score(node[0], node[1])

    def _reset(self, node):
        if self._kind in ("none", "org"):
            return node
        if self._kind == "local":
            return node[:2] + (0,) * (2 * node[0]) + node[2 + 2 * node[0]:]
        offset = 2 if self._kind == "combined" else 0
        return node[:offset] + (0, 0) + node[offset + 2:]

    def _report(self, node, success):
        if self._kind == "none":
            return node
        values = list(node)
        offset = 0 if success else 1
        if self._kind == "local":
            values[2 + 2 * node[1] + offset] += 1
        elif self._kind == "combined":
            values[offset] += 1
            values[2 + offset] += 1
        else:
            values[offset] += 1
        return tuple(values)

    def _advance(self, node):
        if self._kind in ("none", "org"):
            return node
        if self._kind == "local":
            block = 1 + 2 * node[0]
            return node[:1] + node[1 + block:] + node[1:1 + block]
        offset = 2 if self._kind == "combined" else 0
        return node[:offset] + node[offset + 2:] + node[offset:offset + 2]

    def _future(self, node, horizon):
        if horizon == 0 or self.parameters.discount == 0:
            return 0.0
        advanced = self._advance(node)
        if self._kind in ("none", "org"):
            return self._solve(advanced, horizon).value
        settings = self.parameters
        if self._kind == "local":
            markets, location = advanced[0], advanced[1]
            movements = [(location, 1 - settings.migration)]
            movements += [(i, settings.migration / (markets - 1)) for i in range(markets) if i != location]
        else:
            movements = [(None, 1.0)]
        merged = {}
        for location, pm in movements:
            if pm == 0:
                continue
            moved = advanced[:1] + (location,) + advanced[2:] if location is not None else advanced
            for reset, probability in ((False, 1 - settings.involuntary_replacement),
                                       (True, settings.involuntary_replacement)):
                if probability:
                    successor = self._reset(moved) if reset else moved
                    merged.setdefault(successor, []).append(pm * probability)
        return fsum(fsum(weights) * self._solve(successor, horizon).value for successor, weights in merged.items())

    def _candidate(self, node, horizon):
        q = (1.0 if self.economics.service_value * self._score(node) - self.economics.price >= 0
             else self.parameters.experimentation)
        discount = self.parameters.discount
        false_value = true_value = None
        delivery = None
        funded_value = 0.0
        if q > 0:
            f0 = f1 = 0.0
            if horizon > 1 and discount > 0:
                f0 = self._future(self._report(node, False), horizon - 1)
                f1 = self._future(self._report(node, True), horizon - 1)
            e = self.parameters.report_error
            false_value = self.economics.price + discount * fsum(((1 - e) * f0, e * f1))
            true_value = self.economics.price - self.economics.delivery_cost + discount * fsum((e * f0, (1 - e) * f1))
            delivery = not (false_value > true_value + self.TIE_TOLERANCE)
            funded_value = true_value if delivery else false_value
        refused_value = discount * self._future(node, horizon - 1) if q < 1 else 0.0
        return Alternative(False, q * funded_value + (1 - q) * refused_value,
                           q, delivery, false_value, true_value)

    def _evaluate(self, node, horizon):
        keep = self._candidate(node, horizon)
        alternatives = [keep]
        if self.parameters.voluntary_replacement_enabled:
            reset_node = self._reset(node)
            reset = keep if reset_node == node else self._candidate(reset_node, horizon)
            alternatives.append(Alternative(True, reset.value - self.economics.voluntary_replacement_cost,
                                            reset.funding_probability, reset.delivery_if_funded,
                                            reset.withholding_value, reset.delivery_value))
        chosen = alternatives[0]
        for candidate in alternatives[1:]:
            if candidate.value > chosen.value + self.TIE_TOLERANCE:
                chosen = candidate
        if not isfinite(chosen.value):
            raise ValueError("planning value exceeds finite floating-point representation")
        return Decision(chosen.value, chosen.voluntary_replacement, chosen.delivery_if_funded,
                        chosen.funding_probability, tuple(alternatives))
