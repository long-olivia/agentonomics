"""Stage 3: exact finite-branch organizational profit planning, without RNG.

SPECIFICATION.md §§3,5,7,10 and §11 Stage 3; ASSUMPTIONS.md A09–A18,
P02–P07. Root states are AFTER current migration/involuntary replacement,
BEFORE voluntary replacement/funding. Histories are compressed once at entry.
"""

from dataclasses import dataclass, field, replace
from functools import cache
from math import fsum, isfinite
from typing import Callable, ClassVar

from .economics import EconomicParameters, _amount
from .market import MarketState
from .reputation import Institution, ReputationParameters


def _probability(name, value):
    value = _amount(name, value)
    if value > 1:
        raise ValueError(f"{name} must lie in [0,1]")
    return value


def _index(name, value, size):
    if type(value) is not int:
        raise TypeError(f"{name} must be an integer")
    if not 0 <= value < size:
        raise ValueError(f"{name} is out of range")


@dataclass(frozen=True, slots=True)
class BinaryBranch:
    probability: float
    outcome: bool


def binary_branches(probability: float) -> tuple[BinaryBranch, ...]:
    """Enumerate a Bernoulli law; never draw or accept a realized random value."""
    p = _probability("probability", probability)
    return tuple(BinaryBranch(weight, outcome) for weight, outcome in (
        (1 - p, False), (p, True)
    ) if weight > 0)


def funding_probability(
    score: float, economics: EconomicParameters, experimentation: float,
) -> float:
    """§7, A15: fund at equality, with no tolerance applied to the threshold."""
    b = _probability("score", score)
    epsilon = _probability("experimentation", experimentation)
    if not isinstance(economics, EconomicParameters):
        raise TypeError("economics must be EconomicParameters")
    return 1.0 if economics.service_value * b - economics.price >= 0 else epsilon


def report_branches(delivery: bool, report_error: float) -> tuple[BinaryBranch, ...]:
    """§10/P07: reported success may flip; actual delivery determines cost."""
    if type(delivery) is not bool:
        raise TypeError("delivery must be a boolean")
    error = _probability("report_error", report_error)
    return binary_branches(1 - error if delivery else error)


@dataclass(frozen=True, slots=True)
class Counts:
    successes: int = 0
    failures: int = 0

    def __post_init__(self):
        for count in (self.successes, self.failures):
            if type(count) is not int:
                raise TypeError("evidence counts must be integers")
            if count < 0:
                raise ValueError("evidence counts must be nonnegative")

    def add(self, success: bool) -> "Counts":
        if type(success) is not bool:
            raise TypeError("success must be a boolean")
        return Counts(self.successes + int(success), self.failures + int(not success))

    def score(self, parameters: ReputationParameters) -> float:
        return (parameters.alpha + self.successes) / (
            parameters.alpha + parameters.beta + self.successes + self.failures
        )


@dataclass(frozen=True, slots=True)
class WorkerStatistics:
    marketplace: int
    local: tuple[Counts, ...]

    def __post_init__(self):
        object.__setattr__(self, "local", tuple(self.local))
        if not self.local or any(not isinstance(item, Counts) for item in self.local):
            raise ValueError("local must contain Counts for each marketplace")
        _index("marketplace", self.marketplace, len(self.local))

    @property
    def portable(self) -> Counts:
        return Counts(sum(item.successes for item in self.local), sum(item.failures for item in self.local))


@dataclass(frozen=True, slots=True)
class PlanningState:
    """Sufficient statistics: O(workers × markets), independent of ledger length.

    Organizational counts include retired agents; each current worker holds
    only its current ID's market-indexed counts. No IDs, report lists, round
    boundary, or future realized events enter the Bellman state (A16–A18).
    """

    workers: tuple[WorkerStatistics, ...]
    organization: Counts
    scheduled: int

    def __post_init__(self):
        object.__setattr__(self, "workers", tuple(self.workers))
        if not self.workers or any(not isinstance(item, WorkerStatistics) for item in self.workers):
            raise ValueError("workers must contain WorkerStatistics")
        if not isinstance(self.organization, Counts):
            raise TypeError("organization must be Counts")
        _index("scheduled", self.scheduled, len(self.workers))
        if len({len(item.local) for item in self.workers}) != 1:
            raise ValueError("all workers must use the same marketplace dimension")
        if (sum(item.portable.successes for item in self.workers) > self.organization.successes
                or sum(item.portable.failures for item in self.workers) > self.organization.failures):
            raise ValueError("current agent evidence cannot exceed organizational evidence")

    @classmethod
    def from_market(
        cls, state: MarketState, organization_id: str, *, worker_order: tuple[str, ...],
        scheduled_slot: str,
    ) -> "PlanningState":
        """Compress committed Stage 2 evidence once, at the §7 decision boundary.

        Explicit worker order defines j(t); string sorting cannot invent it.
        Pending reports for this organization indicate a post-transaction root
        and are rejected. Other organizations' records/slots are irrelevant.
        """
        if not isinstance(state, MarketState):
            raise TypeError("state must be MarketState")
        order = tuple(worker_order)
        owned = {item.slot_id: item for item in state.workers if item.organization_id == organization_id}
        if not owned or len(order) != len(set(order)) or set(order) != set(owned):
            raise ValueError("worker_order must list exactly this organization's slots once")
        if scheduled_slot not in order:
            raise ValueError("scheduled_slot must be in worker_order")
        if any(item.organization_id == organization_id for item in state.ledger.pending):
            raise ValueError("planning root must precede this organization's transaction")
        markets = {market: index for index, market in enumerate(state.marketplaces)}
        active = {worker.agent_id: slot for slot, worker in owned.items()}
        local = {slot: [Counts() for _ in markets] for slot in order}
        organization = Counts()
        for report in state.ledger.committed:
            if report.organization_id != organization_id:
                continue
            organization = organization.add(report.success)
            if report.agent_id in active:
                slot = active[report.agent_id]
                index = markets[report.marketplace_id]
                local[slot][index] = local[slot][index].add(report.success)
        return cls(tuple(
            WorkerStatistics(markets[owned[slot].marketplace_id], tuple(local[slot])) for slot in order
        ), organization, order.index(scheduled_slot))

    def _worker(self, worker: WorkerStatistics) -> "PlanningState":
        return replace(self, workers=self.workers[:self.scheduled] + (worker,) + self.workers[self.scheduled + 1:])

    def reset_agent(self) -> "PlanningState":
        worker = self.workers[self.scheduled]
        return self._worker(replace(worker, local=tuple(Counts() for _ in worker.local)))

    def move(self, marketplace: int) -> "PlanningState":
        worker = self.workers[self.scheduled]
        return self._worker(replace(worker, marketplace=marketplace))

    def record_report(self, success: bool) -> "PlanningState":
        worker = self.workers[self.scheduled]
        index = worker.marketplace
        local = worker.local[:index] + (worker.local[index].add(success),) + worker.local[index + 1:]
        updated = replace(worker, local=local)
        return replace(self, workers=self.workers[:self.scheduled] + (updated,) + self.workers[self.scheduled + 1:],
                       organization=self.organization.add(success))

    def score(self, institution: Institution, parameters: ReputationParameters) -> float:
        if not isinstance(institution, Institution):
            raise TypeError("institution must be Institution")
        if not isinstance(parameters, ReputationParameters):
            raise TypeError("parameters must be ReputationParameters")
        worker = self.workers[self.scheduled]
        if institution is Institution.NONE:
            return Counts().score(parameters)
        if institution is Institution.LOCAL_AGENT:
            return worker.local[worker.marketplace].score(parameters)
        if institution is Institution.PORTABLE_AGENT:
            return worker.portable.score(parameters)
        if institution is Institution.PORTABLE_ORGANIZATION:
            return self.organization.score(parameters)
        w = parameters.agent_weight
        return w * worker.portable.score(parameters) + (1 - w) * self.organization.score(parameters)


@dataclass(frozen=True, slots=True)
class PlanningParameters:
    institution: Institution
    voluntary_replacement_enabled: bool
    horizon: int = 3
    discount: float = .95
    migration: float = .25
    involuntary_replacement: float = .1
    experimentation: float = 0.0
    report_error: float = 0.0

    def __post_init__(self):
        if not isinstance(self.institution, Institution):
            raise TypeError("institution must be Institution")
        if type(self.voluntary_replacement_enabled) is not bool:
            raise TypeError("voluntary_replacement_enabled must be a boolean")
        if type(self.horizon) is not int:
            raise TypeError("horizon must be an integer")
        if self.horizon < 1:
            raise ValueError("horizon must be positive")
        for name in ("discount", "migration", "involuntary_replacement", "experimentation", "report_error"):
            object.__setattr__(self, name, _probability(name, getattr(self, name)))


@dataclass(frozen=True, slots=True)
class StateBranch:
    probability: float
    state: PlanningState


def future_branches(state: PlanningState, parameters: PlanningParameters) -> tuple[StateBranch, ...]:
    """After current feedback: next worker, then migration, then forced reset.

    Forced reset erases that worker's counts in every market, preserves its
    post-migration location, leaves organizational counts intact, and costs 0.
    Identical sufficient states are merged by probability addition only.
    """
    advanced = replace(state, scheduled=(state.scheduled + 1) % len(state.workers))
    worker = advanced.workers[advanced.scheduled]
    size = len(worker.local)
    if size == 1 and parameters.migration > 0:
        raise ValueError("positive migration requires at least two marketplaces")
    locations = [(worker.marketplace, 1 - parameters.migration)]
    locations += [(index, parameters.migration / (size - 1)) for index in range(size)
                  if index != worker.marketplace]
    merged = {}
    for location, movement_weight in locations:
        if movement_weight == 0:
            continue
        moved = advanced.move(location)
        for reset in binary_branches(parameters.involuntary_replacement):
            successor = moved.reset_agent() if reset.outcome else moved
            merged.setdefault(successor, []).append(movement_weight * reset.probability)
    return tuple(StateBranch(fsum(weights), successor) for successor, weights in merged.items())


@dataclass(frozen=True, slots=True)
class Alternative:
    voluntary_replacement: bool
    value: float
    funding_probability: float
    delivery_if_funded: bool | None
    withholding_value: float | None
    delivery_value: float | None


@dataclass(frozen=True, slots=True)
class Decision:
    value: float
    voluntary_replacement: bool
    delivery_if_funded: bool | None
    funding_probability: float
    alternatives: tuple[Alternative, ...]


@dataclass(frozen=True, slots=True)
class OrganizationalPlanner:
    """Memoized finite-horizon Bellman solver; objective is profit only.

    No root shock is re-applied. Each solve uses the full configured horizon,
    independent of recording-end dates. The only mutable member is a cache
    keyed by compact immutable states and remaining horizon, never histories.
    Organizational-reset stress actions (A14/P09) remain unsupported.
    """

    parameters: PlanningParameters
    economics: EconomicParameters = EconomicParameters()
    reputation: ReputationParameters = ReputationParameters()
    _solve: Callable = field(init=False, repr=False, compare=False)
    TIE_TOLERANCE: ClassVar[float] = 1e-10  # §7, P04-C; not a buyer threshold tolerance.

    def __post_init__(self):
        if not isinstance(self.parameters, PlanningParameters):
            raise TypeError("parameters must be PlanningParameters")
        if not isinstance(self.economics, EconomicParameters):
            raise TypeError("economics must be EconomicParameters")
        if not isinstance(self.reputation, ReputationParameters):
            raise TypeError("reputation must be ReputationParameters")
        object.__setattr__(self, "_solve", cache(self._solve_uncached))

    def solve(self, state: PlanningState) -> Decision:
        if not isinstance(state, PlanningState):
            raise TypeError("state must be PlanningState, compressed at the decision boundary")
        if len(state.workers[0].local) == 1 and self.parameters.migration > 0:
            raise ValueError("positive migration requires at least two marketplaces")
        return self._solve(state, self.parameters.horizon)

    def cache_info(self):
        return self._solve.cache_info()

    def clear_cache(self):
        self._solve.cache_clear()

    def _continuation(self, state: PlanningState, remaining: int) -> float:
        # V_0=0: no report/future shock tree is needed at the terminal boundary.
        if remaining == 0 or self.parameters.discount == 0:
            return 0.0
        return fsum(branch.probability * self._solve(branch.state, remaining).value
                    for branch in future_branches(state, self.parameters))

    def _solve_uncached(self, state: PlanningState, horizon: int) -> Decision:
        settings, economics = self.parameters, self.economics
        alternatives = []
        for reset in ((False, True) if settings.voluntary_replacement_enabled else (False,)):
            after_reset = state.reset_agent() if reset else state
            q = funding_probability(after_reset.score(settings.institution, self.reputation), economics, settings.experimentation)
            funded_values = {}
            if q > 0:
                for delivery in (False, True):
                    continuation = 0.0
                    if horizon > 1 and settings.discount > 0:
                        continuation = fsum(report.probability * self._continuation(
                            after_reset.record_report(report.outcome), horizon - 1,
                        ) for report in report_branches(delivery, settings.report_error))
                    funded_values[delivery] = economics.price - (economics.delivery_cost if delivery else 0) + settings.discount * continuation
                delivery = not (funded_values[False] > funded_values[True] + self.TIE_TOLERANCE)
                funded_value = funded_values[delivery]
            else:
                delivery, funded_value = None, 0.0
            refused_value = (settings.discount * self._continuation(after_reset, horizon - 1)
                             if q < 1 else 0.0)
            value = -(economics.voluntary_replacement_cost if reset else 0) + q * funded_value + (1 - q) * refused_value
            if not isfinite(value):
                raise ValueError("planning value exceeds finite floating-point representation")
            alternatives.append(Alternative(reset, value, q, delivery, funded_values.get(False), funded_values.get(True)))
        chosen = alternatives[0]  # Tie preference: avoid reset, then funded delivery.
        for candidate in alternatives[1:]:
            if candidate.value > chosen.value + self.TIE_TOLERANCE:
                chosen = candidate
        return Decision(chosen.value, chosen.voluntary_replacement, chosen.delivery_if_funded,
                        chosen.funding_probability, tuple(alternatives))
