"""Stage 4 deterministic replay/integration, not an experiment launcher.

SPEC §§3–9, §11 Stage 4; A03–A21. A run has one opportunity per organization
per round, one round-end evidence commit, and immutable input/output states.
The mandatory Stage 5 feasibility pilot and production runs are separate gates.
"""

from dataclasses import dataclass, field, replace
from math import floor

from .economics import EconomicParameters, OpportunityActions, OpportunityEvents, Settlement, settle_opportunity
from .market import MarketState, ReplacementReason, Worker, _identifier, _round
from .planning import OrganizationalPlanner, PlanningParameters, PlanningState, _probability, funding_probability
from .policies import Policy, PolicyChoice, choose_policy
from .randomness import EventKey, EventRandomness, EventStream
from .reputation import BuyerObservation, ReputationParameters, observe


@dataclass(frozen=True, slots=True)
class OrganizationSchedule:
    organization_id: str
    latent_id: str
    worker_order: tuple[str, ...]

    def __post_init__(self):
        _identifier("organization_id", self.organization_id)
        _identifier("latent_id", self.latent_id)
        object.__setattr__(self, "worker_order", tuple(self.worker_order))
        for slot in self.worker_order:
            _identifier("worker slot", slot)
        if not self.worker_order or len(set(self.worker_order)) != len(self.worker_order):
            raise ValueError("worker_order must contain distinct slots")

    def slot(self, round_number: int) -> str:
        _round(round_number)
        return self.worker_order[(round_number - 1) % len(self.worker_order)]


def _validate_schedules(schedules):
    if not schedules or any(not isinstance(item, OrganizationSchedule) for item in schedules):
        raise ValueError("schedules must contain OrganizationSchedule values")
    for attribute in ("organization_id", "latent_id"):
        if len({getattr(item, attribute) for item in schedules}) != len(schedules):
            raise ValueError(f"duplicate {attribute}")
    slots = [slot for item in schedules for slot in item.worker_order]
    if len(set(slots)) != len(slots):
        raise ValueError("worker slots must be globally distinct")
    if len({len(item.worker_order) for item in schedules}) != 1:
        raise ValueError("approved environment uses the same worker count per organization")


def initialize_market(
    schedules: tuple[OrganizationSchedule, ...], marketplaces: tuple[str, ...],
    randomness: EventRandomness,
) -> MarketState:
    """Explicit topology, empty histories, keyed uniform initial locations (§3).

    No default population or replication loop is executed by this helper.
    """
    schedules, marketplaces = tuple(schedules), tuple(marketplaces)
    _validate_schedules(schedules)
    if not marketplaces or len(set(marketplaces)) != len(marketplaces):
        raise ValueError("marketplaces must be nonempty and distinct")
    if not isinstance(randomness, EventRandomness):
        raise TypeError("randomness must be EventRandomness")
    workers = []
    for schedule in schedules:
        for slot in schedule.worker_order:
            key = EventKey(schedule.latent_id, slot, 0)
            uniform = _uniform(randomness.uniform(key, EventStream.INITIAL_MARKET))
            workers.append(Worker(slot, schedule.organization_id,
                                  randomness.opaque_identifier(key, "initial-agent"),
                                  marketplaces[floor(uniform * len(marketplaces))]))
    return MarketState(marketplaces, tuple(workers))


def _uniform(value):
    value = _probability("event uniform", value)
    if value == 1:
        raise ValueError("event uniforms must lie in [0,1)")
    return value


@dataclass(frozen=True, slots=True)
class OpportunityDraws:
    migration: float
    destination: float
    involuntary: float
    funding: float
    feedback: float

    def __post_init__(self):
        for name in ("migration", "destination", "involuntary", "funding", "feedback"):
            object.__setattr__(self, name, _uniform(getattr(self, name)))


@dataclass(frozen=True, slots=True)
class OpportunityLog:
    key: EventKey
    organization_id: str
    agent_before: str
    agent_after_turnover: str
    agent_after: str
    market_before: str
    market_after: str
    migrated: bool
    involuntary_turnover: bool
    voluntary_replacement: bool
    reputation_evasion: bool
    draws: OpportunityDraws
    before_voluntary_replacement: BuyerObservation
    buyer_observation: BuyerObservation
    choice: PolicyChoice
    funding_probability: float
    funded: bool
    actual_delivery: bool | None
    reported_feedback: bool | None
    feedback_flipped: bool | None
    transaction_id: str | None
    settlement: Settlement
    buyer_harm: int
    buyer_payoff: float
    organization_payoff: float
    welfare: float
    event_order: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RoundLog:
    round_number: int
    committed_before: int
    pending_at_commit: int
    committed_after: int
    transaction_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RunManifest:
    randomness_version: str
    namespace: str
    replication: int
    settings: PlanningParameters
    economics: EconomicParameters
    reputation: ReputationParameters
    policy: Policy
    schedules: tuple[OrganizationSchedule, ...]


@dataclass(frozen=True, slots=True)
class RunResult:
    final_state: MarketState
    opportunities: tuple[OpportunityLog, ...]
    rounds: tuple[RoundLog, ...]
    manifest: RunManifest


@dataclass(frozen=True, slots=True)
class SimulationRunner:
    settings: PlanningParameters
    schedules: tuple[OrganizationSchedule, ...]
    randomness: EventRandomness
    economics: EconomicParameters = EconomicParameters()
    reputation: ReputationParameters = ReputationParameters()
    policy: Policy = Policy.OPTIMIZER
    _planner: OrganizationalPlanner = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        object.__setattr__(self, "schedules", tuple(self.schedules))
        _validate_schedules(self.schedules)
        if not isinstance(self.policy, Policy):
            raise TypeError("policy must be Policy")
        if not isinstance(self.randomness, EventRandomness):
            raise TypeError("randomness must be EventRandomness")
        if not isinstance(self.settings, PlanningParameters):
            raise TypeError("settings must be PlanningParameters")
        parameters = replace(self.settings, horizon=1) if self.policy is Policy.MYOPIC else self.settings
        object.__setattr__(self, "_planner", OrganizationalPlanner(parameters, self.economics, self.reputation))

    def _validate_initial(self, state):
        if not isinstance(state, MarketState):
            raise TypeError("initial state must be MarketState")
        if state.ledger.pending:
            raise ValueError("runner must start at a round boundary with no pending reports")
        if any(item.round_number >= state.round_number for item in state.identity_changes):
            raise ValueError("current-round lifecycle events have already occurred")
        if {item.organization_id for item in state.workers} != {item.organization_id for item in self.schedules}:
            raise ValueError("schedules must cover every organization exactly once")
        for schedule in self.schedules:
            owned = {item.slot_id for item in state.workers if item.organization_id == schedule.organization_id}
            if owned != set(schedule.worker_order):
                raise ValueError("schedule slots must match their authentic organization")
        if len(state.marketplaces) < 2 and self.settings.migration > 0:
            raise ValueError("positive migration requires at least two marketplaces")

    def run(self, initial: MarketState, rounds: int) -> RunResult:
        """Run explicitly requested rounds, without a sweep, pilot, or estimator.

        Opportunity number equals the absolute organization-round, never a
        completed-transaction counter. Inputs remain valid immutable snapshots.
        """
        self._validate_initial(initial)
        if type(rounds) is not int:
            raise TypeError("rounds must be an integer")
        if rounds < 0:
            raise ValueError("rounds must be nonnegative")
        state, opportunities, round_logs = initial, [], []
        for _ in range(rounds):
            committed_before = len(state.ledger.committed)
            for schedule in self.schedules:
                state, log = self._opportunity(state, schedule)
                opportunities.append(log)
            pending = state.ledger.pending
            round_number = state.round_number
            state = state.commit_round()  # Exactly once, after all organizations.
            round_logs.append(RoundLog(round_number, committed_before, len(pending),
                                       len(state.ledger.committed), tuple(item.transaction_id for item in pending)))
        manifest = RunManifest(self.randomness.VERSION, self.randomness.namespace,
                               self.randomness.replication, self.settings, self.economics,
                               self.reputation, self.policy, self.schedules)
        return RunResult(state, tuple(opportunities), tuple(round_logs), manifest)

    def _opportunity(self, state, schedule):
        settings = self.settings
        slot = schedule.slot(state.round_number)
        key = EventKey(schedule.latent_id, slot, state.round_number)
        # Uniforms for inactive events are retained for coupling audits; they
        # are not realized reports and are never passed to choose_policy.
        draws = OpportunityDraws(*(self.randomness.uniform(key, stream) for stream in (
            EventStream.MIGRATION, EventStream.DESTINATION, EventStream.INVOLUNTARY,
            EventStream.FUNDING, EventStream.FEEDBACK,
        )))
        before = state.worker(slot)
        migrated = draws.migration < settings.migration
        if migrated:
            destinations = tuple(item for item in state.marketplaces if item != before.marketplace_id)
            state = state.migrate(slot, destinations[floor(draws.destination * len(destinations))])
        forced = draws.involuntary < settings.involuntary_replacement
        if forced:
            state = state.replace_agent(slot, self.randomness.opaque_identifier(key, "forced-agent"),
                                        ReplacementReason.INVOLUNTARY,
                                        voluntary_replacement_enabled=settings.voluntary_replacement_enabled)
        after_turnover = state.worker(slot)
        statistics = PlanningState.from_market(state, schedule.organization_id,
                                               worker_order=schedule.worker_order, scheduled_slot=slot)
        before_voluntary = observe(state, slot, settings.institution, self.reputation)
        choice = choose_policy(statistics, self.policy, self._planner)
        if choice.voluntary_replacement:
            state = state.replace_agent(slot, self.randomness.opaque_identifier(key, "voluntary-agent"),
                                        ReplacementReason.VOLUNTARY,
                                        voluntary_replacement_enabled=settings.voluntary_replacement_enabled)
        buyer = observe(state, slot, settings.institution, self.reputation)
        q = funding_probability(buyer.effective_score, self.economics, settings.experimentation)
        funded = draws.funding < q
        delivery = choice.delivery_if_funded if funded else None
        economic = settle_opportunity(
            self.economics, OpportunityEvents(migrated, forced),
            OpportunityActions(choice.voluntary_replacement, funded, delivery),
            voluntary_replacement_enabled=settings.voluntary_replacement_enabled,
        )
        flip = draws.feedback < settings.report_error if funded else None
        feedback = delivery != flip if funded else None
        transaction_id = self.randomness.opaque_identifier(key, "transaction") if funded else None
        after = state.worker(slot)
        if funded:
            state = state.record_outcome(transaction_id, slot, funded=True, delivery=delivery,
                                         reported_success=feedback)
        evasion = (choice.voluntary_replacement
                   and statistics.workers[statistics.scheduled].portable.failures > 0
                   and buyer.effective_score > before_voluntary.effective_score)
        settled = economic.settlement
        log = OpportunityLog(
            key, schedule.organization_id, before.agent_id, after_turnover.agent_id, after.agent_id,
            before.marketplace_id, after.marketplace_id, migrated, forced, choice.voluntary_replacement,
            evasion, draws, before_voluntary, buyer, choice, q, funded, delivery, feedback, flip,
            transaction_id, settled, int(funded and not delivery), settled.buyer_payoff,
            settled.organization_payoff, settled.welfare,
            tuple(item.value for item in economic.events) + (("feedback_staged",) if funded else ()),
        )
        return state, log
