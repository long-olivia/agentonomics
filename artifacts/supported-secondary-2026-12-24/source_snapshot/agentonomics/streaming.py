"""Lossless, compressed event stream and count-indexed realized execution.

Original runner.py/market.py remain the reference. Schema 1 stores every actual
action/report and all three optional policy diagnostic float64 values. Keys,
uniforms, aliases, scores/counts, payments and archive entries are reconstructible
from the header plus this ordered transcript, without running a planner.
No rounding, sampling, truncation, or evidence deletion is used.
"""

from dataclasses import asdict, dataclass, replace
import gzip
from hashlib import sha256
import json
from math import floor
from pathlib import Path
import struct

from .economics import EconomicParameters, OpportunityActions, OpportunityEvents, settle_opportunity
from .market import EvidenceLedger, IdentityChange, MarketState, ReplacementReason, TransactionEvidence, Worker
from .optimized import OptimizedPlanner
from .planning import Counts, PlanningParameters, PlanningState, WorkerStatistics, funding_probability
from .policies import Policy, PolicyChoice, choose_policy
from .randomness import EventKey, EventRandomness, EventStream
from .reputation import BuyerObservation, Institution, ReputationParameters, VisibleReputation
from .runner import OpportunityDraws, OpportunityLog, OrganizationSchedule, SimulationRunner, initialize_market


MAGIC = b"AGNS1\0"
U16 = struct.Struct("<H")
F64 = struct.Struct("<d")
U32 = struct.Struct("<I")
FOOTER = struct.Struct("<Q32s")


class StorageBudgetExceeded(RuntimeError):
    pass


@dataclass
class StorageBudget:
    """Serial campaign accounting, including retained incomplete files.

    A 64 KiB compressor/closing reserve is protected. Concurrent writers must
    receive disjoint quotas from a controller; this object is not process-shared.
    Existing campaign files must be counted in used_bytes before resuming.
    """
    limit_bytes: int = 2 * 1024**3
    used_bytes: int = 0
    reserve_bytes: int = 65536

    def __post_init__(self):
        if any(type(value) is not int or value < 0 for value in (self.limit_bytes, self.used_bytes, self.reserve_bytes)):
            raise ValueError("storage budget amounts must be nonnegative integers")
        if self.used_bytes > self.limit_bytes:
            raise ValueError("existing files already exceed the storage budget")

    def check(self, current_bytes):
        if self.used_bytes + current_bytes + self.reserve_bytes > self.limit_bytes:
            raise StorageBudgetExceeded("storage ceiling approached; no evidence is truncated or sampled")


class LiveState:
    """Private realized indexes only; the stream is the sole archival authority.

    No arbitrary report-ingestion API exists: exactly one canonical opportunity
    key is processed per scheduled slot, in increasing round order. Pending
    feedback updates these indexes only at the explicit round boundary.
    """

    def __init__(self, initial):
        self.round = initial.round_number
        self.markets = initial.marketplaces
        self.workers = {worker.slot_id: worker for worker in initial.workers}
        self.local = {worker.slot_id: [Counts() for _ in self.markets] for worker in initial.workers}
        self.org = {worker.organization_id: Counts() for worker in initial.workers}
        # Exact uniqueness/revocation indexes, not full transaction histories.
        # These also validate externally supplied nonempty checkpoints without
        # assuming future generated hashes cannot overlap a preexisting label.
        self.used_agents = {worker.agent_id for worker in initial.workers + initial.retired_workers}
        self.used_transactions = {report.transaction_id for report in initial.ledger.committed}
        active = {worker.agent_id: worker.slot_id for worker in initial.workers}
        for report in initial.ledger.committed:
            self.org[report.organization_id] = self.org[report.organization_id].add(report.success)
            if report.agent_id in active:
                slot = active[report.agent_id]
                index = self.markets.index(report.marketplace_id)
                self.local[slot][index] = self.local[slot][index].add(report.success)
        self.pending = {}

    def migrate(self, slot, destination):
        self.workers[slot] = replace(self.workers[slot], marketplace_id=destination)

    def reset(self, slot, agent_id):
        if agent_id in self.used_agents:
            raise ValueError("new agent ID must never have been used")
        self.used_agents.add(agent_id)
        self.workers[slot] = replace(self.workers[slot], agent_id=agent_id)
        self.local[slot] = [Counts() for _ in self.markets]

    def project(self, schedule, slot):
        return PlanningState(tuple(WorkerStatistics(self.markets.index(self.workers[s].marketplace_id),
                                                   tuple(self.local[s])) for s in schedule.worker_order),
                             self.org[schedule.organization_id], schedule.worker_order.index(slot))

    def observe(self, slot, institution, reputation):
        worker = self.workers[slot]
        local = self.local[slot][self.markets.index(worker.marketplace_id)]
        total = Counts(sum(item.successes for item in self.local[slot]), sum(item.failures for item in self.local[slot]))
        org = self.org[worker.organization_id]
        def view(identity, counts, market=None):
            return VisibleReputation(identity, counts.score(reputation), counts.successes + counts.failures, market)
        if institution is Institution.NONE:
            return BuyerObservation(institution, Counts().score(reputation))
        if institution is Institution.LOCAL_AGENT:
            agent = view(worker.agent_id, local, worker.marketplace_id)
            return BuyerObservation(institution, agent.score, agent=agent)
        if institution is Institution.PORTABLE_AGENT:
            agent = view(worker.agent_id, total)
            return BuyerObservation(institution, agent.score, agent=agent)
        organizational = view(worker.organization_id, org)
        if institution is Institution.PORTABLE_ORGANIZATION:
            return BuyerObservation(institution, organizational.score, organization=organizational)
        agent = view(worker.agent_id, total)
        w = reputation.agent_weight
        return BuyerObservation(institution, w * agent.score + (1 - w) * organizational.score, agent, organizational)

    def stage(self, slot, feedback, transaction_id):
        org = self.workers[slot].organization_id
        if org in self.pending:
            raise ValueError("duplicate organization opportunity in a round")
        if transaction_id in self.used_transactions:
            raise ValueError("duplicate transaction report")
        self.used_transactions.add(transaction_id)
        self.pending[org] = (slot, self.markets.index(self.workers[slot].marketplace_id), feedback)

    def commit(self):
        for org, (slot, market, feedback) in self.pending.items():
            self.org[org] = self.org[org].add(feedback)
            self.local[slot][market] = self.local[slot][market].add(feedback)
        self.pending.clear()
        self.round += 1


@dataclass(frozen=True, slots=True)
class OptimizedSimulationRunner(SimulationRunner):
    """Reference archive/return API, with only the planner replaced."""
    cache_capacity: int = 32768

    def __post_init__(self):
        super(OptimizedSimulationRunner, self).__post_init__()
        parameters = replace(self.settings, horizon=1) if self.policy is Policy.MYOPIC else self.settings
        object.__setattr__(self, "_planner", OptimizedPlanner(parameters, self.economics, self.reputation,
                                                            cache_capacity=self.cache_capacity))


def _step(live, runner, schedule, stored=None):
    settings = runner.settings
    slot = schedule.slot(live.round)
    key = EventKey(schedule.latent_id, slot, live.round)
    source = runner.randomness
    draws = OpportunityDraws(*(source.uniform(key, stream) for stream in (
        EventStream.MIGRATION, EventStream.DESTINATION, EventStream.INVOLUNTARY, EventStream.FUNDING, EventStream.FEEDBACK)))
    before = live.workers[slot]
    migrated = draws.migration < settings.migration
    if migrated:
        others = tuple(m for m in live.markets if m != before.marketplace_id)
        live.migrate(slot, others[floor(draws.destination * len(others))])
    forced = draws.involuntary < settings.involuntary_replacement
    if forced:
        live.reset(slot, source.opaque_identifier(key, "forced-agent"))
    turnover = live.workers[slot]
    before_voluntary = live.observe(slot, settings.institution, runner.reputation)
    if stored is None:
        statistics = live.project(schedule, slot)
        choice = choose_policy(statistics, runner.policy, runner._planner)
    else:
        flags, values, _ = stored
        choice = PolicyChoice(bool(flags & 4), bool(flags & 2048) if flags & 1024 else None, *values)
    negative = sum(item.failures for item in live.local[slot]) > 0
    if choice.voluntary_replacement:
        if not settings.voluntary_replacement_enabled:
            raise ValueError("disabled voluntary reset in transcript")
        live.reset(slot, source.opaque_identifier(key, "voluntary-agent"))
    buyer = live.observe(slot, settings.institution, runner.reputation)
    q = funding_probability(buyer.effective_score, runner.economics, settings.experimentation)
    funded = draws.funding < q
    delivery = choice.delivery_if_funded if funded else None
    flip = draws.feedback < settings.report_error if funded else None
    feedback = delivery != flip if funded else None
    transaction = source.opaque_identifier(key, "transaction") if funded else None
    economic = settle_opportunity(runner.economics, OpportunityEvents(migrated, forced),
                                  OpportunityActions(choice.voluntary_replacement, funded, delivery),
                                  voluntary_replacement_enabled=settings.voluntary_replacement_enabled)
    if funded:
        live.stage(slot, feedback, transaction)
    after = live.workers[slot]
    evasion = choice.voluntary_replacement and negative and buyer.effective_score > before_voluntary.effective_score
    settled = economic.settlement
    log = OpportunityLog(key, schedule.organization_id, before.agent_id, turnover.agent_id, after.agent_id,
                         before.marketplace_id, after.marketplace_id, migrated, forced, choice.voluntary_replacement,
                         evasion, draws, before_voluntary, buyer, choice, q, funded, delivery, feedback, flip,
                         transaction, settled, int(funded and not delivery), settled.buyer_payoff,
                         settled.organization_payoff, settled.welfare,
                         tuple(event.value for event in economic.events) + (("feedback_staged",) if funded else ()))
    if stored is not None:
        # Re-encoding validates every recorded bit, destination, and diagnostic;
        # random gates, quality reports and economic fields are independently rebuilt.
        if encode(log, live.markets) != stored[2]:
            raise ValueError("transcript disagrees with keyed events or record schema")
    return log


def _varint(number):
    result = bytearray()
    while number >= 128:
        result.append((number & 127) | 128)
        number >>= 7
    result.append(number)
    return bytes(result)


def encode(log, markets):
    flags = (int(log.migrated) | int(log.involuntary_turnover) << 1 | int(log.voluntary_replacement) << 2
             | int(log.funded) << 3 | int(log.actual_delivery is True) << 4
             | int(log.reported_feedback is True) << 5 | int(log.reputation_evasion) << 6
             | int(log.choice.delivery_if_funded is not None) << 10
             | int(log.choice.delivery_if_funded is True) << 11)
    floats = bytearray()
    for bit, value in zip((7, 8, 9), (log.choice.value, log.choice.replacement_advantage, log.choice.delivery_advantage)):
        if value is not None:
            flags |= 1 << bit
            floats += F64.pack(value)
    destination = _varint(markets.index(log.market_after)) if log.migrated else b""
    return U16.pack(flags) + destination + floats


def _exact(handle, size):
    data = handle.read(size)
    if len(data) != size:
        raise EOFError("incomplete event stream")
    return data


def _decode(handle):
    raw = bytearray(_exact(handle, 2))
    flags = U16.unpack(raw)[0]
    if flags & ~4095:
        raise ValueError("unknown event flags")
    if flags & 1:
        for _ in range(10):
            data = _exact(handle, 1)
            raw += data
            if data[0] < 128:
                break
        else:
            raise ValueError("invalid destination varint")
    values = []
    for bit in (7, 8, 9):
        if flags & (1 << bit):
            data = _exact(handle, 8)
            raw += data
            values.append(F64.unpack(data)[0])
        else:
            values.append(None)
    return flags, tuple(values), bytes(raw)


def _restore_initial(data):
    def worker(value):
        return Worker(**value)
    ledger = data["ledger"]
    return MarketState(tuple(data["marketplaces"]), tuple(worker(v) for v in data["workers"]), data["round_number"],
                       EvidenceLedger(tuple(TransactionEvidence(**r) for r in ledger["committed"]),
                                      tuple(TransactionEvidence(**r) for r in ledger["pending"])),
                       tuple(worker(v) for v in data["retired_workers"]),
                       tuple(IdentityChange(worker(v["previous"]), worker(v["replacement"]),
                                            ReplacementReason(v["reason"]), v["round_number"]) for v in data["identity_changes"]))


def read_header(path):
    with gzip.open(path, "rb") as handle:
        if _exact(handle, len(MAGIC)) != MAGIC:
            raise ValueError("unsupported stream version")
        return json.loads(_exact(handle, U32.unpack(_exact(handle, 4))[0]))


def _context(header):
    if header["generator"] != EventRandomness.VERSION:
        raise ValueError("unsupported generator version")
    schedules = tuple(OrganizationSchedule(**value) for value in header["schedules"])
    source = EventRandomness(header["namespace"], header["replication"])
    settings = dict(header["settings"])
    settings["institution"] = Institution(settings["institution"])
    runner = OptimizedSimulationRunner(PlanningParameters(**settings), schedules, source,
                                       EconomicParameters(**header["economics"]), ReputationParameters(**header["reputation"]),
                                       Policy(header["policy"]), cache_capacity=header["cache_capacity"])
    initial = (initialize_market(schedules, tuple(header["markets"]), source) if header["initial"]["kind"] == "keyed-empty"
               else _restore_initial(header["initial"]["state"]))
    return runner, initial


@dataclass(frozen=True, slots=True)
class StreamResult:
    path: str
    opportunities: int
    rounds: int
    bytes_written: int
    transcript_sha256: str


@dataclass(frozen=True, slots=True)
class StreamingRunner(OptimizedSimulationRunner):
    def run_to_disk(self, initial, rounds, path, *, budget=None):
        self._validate_initial(initial)
        if type(rounds) is not int or rounds < 0:
            raise ValueError("rounds must be a nonnegative integer")
        if type(self.randomness) is not EventRandomness:
            raise TypeError("persistent streams require the versioned EventRandomness source, not a test tape")
        path = Path(path)
        partial = path.with_suffix(path.suffix + ".partial")
        if path.exists() or partial.exists():
            raise FileExistsError(path)
        generated = initialize_market(self.schedules, initial.marketplaces, self.randomness)
        header = {"schema": 1, "generator": self.randomness.VERSION, "namespace": self.randomness.namespace,
                  "replication": self.randomness.replication, "settings": asdict(self.settings),
                  "economics": asdict(self.economics), "reputation": asdict(self.reputation),
                  "schedules": [asdict(item) for item in self.schedules], "policy": self.policy,
                  "markets": initial.marketplaces, "rounds": rounds, "cache_capacity": self.cache_capacity,
                  "initial": {"kind": "keyed-empty"} if generated == initial else {"kind": "checkpoint", "state": asdict(initial)}}
        data = json.dumps(header, sort_keys=True, separators=(",", ":")).encode()
        if budget is not None:
            if not isinstance(budget, StorageBudget):
                raise TypeError("budget must be StorageBudget")
            budget.check(len(data) + 128)  # Conservative header preflight before creating a file.
        live = LiveState(initial)
        digest = sha256(data)
        count = 0
        try:
            with partial.open("xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="", compresslevel=9) as handle:
                handle.write(MAGIC + U32.pack(len(data)) + data)
                for _ in range(rounds):
                    for schedule in self.schedules:
                        log = _step(live, self, schedule)
                        record = encode(log, live.markets)
                        handle.write(record)
                        digest.update(record)
                        count += 1
                        if budget is not None:
                            budget.check(raw.tell())
                    live.commit()
                handle.write(FOOTER.pack(count, digest.digest()))
        finally:
            if budget is not None and partial.exists():
                budget.used_bytes += partial.stat().st_size
        partial.replace(path)
        return StreamResult(str(path), count, rounds, path.stat().st_size, digest.hexdigest())


def iter_logs(path):
    """Audit/replay without optimization or a materialized history archive.

    Compact exact ID uniqueness indexes grow with the number of identities and
    funded transactions; quality-report rows and opportunity objects do not.

    Consume the iterator completely to verify footer/CRC. Partial iteration is
    intentionally not reported as a validated complete transcript.
    """
    with gzip.open(path, "rb") as handle:
        if _exact(handle, len(MAGIC)) != MAGIC:
            raise ValueError("unsupported stream version")
        data = _exact(handle, U32.unpack(_exact(handle, 4))[0])
        header = json.loads(data)
        runner, initial = _context(header)
        live = LiveState(initial)
        digest = sha256(data)
        count = 0
        for _ in range(header["rounds"]):
            for schedule in runner.schedules:
                record = _decode(handle)
                log = _step(live, runner, schedule, record)
                digest.update(record[2])
                count += 1
                yield log
            live.commit()
        recorded_count, recorded_digest = FOOTER.unpack(_exact(handle, FOOTER.size))
        if recorded_count != count or recorded_digest != digest.digest() or handle.read(1):
            raise ValueError("event stream checksum/count/trailing data mismatch")


def materialize_reference(path):
    """Explicit opt-in archive reconstruction for tests/audits, not live execution."""
    _, state = _context(read_header(path))
    schedules = read_header(path)["schedules"]
    for index, log in enumerate(iter_logs(path), 1):
        slot = log.key.worker_slot
        if log.migrated:
            state = state.migrate(slot, log.market_after)
        if log.involuntary_turnover:
            state = state.replace_agent(slot, log.agent_after_turnover, ReplacementReason.INVOLUNTARY,
                                        voluntary_replacement_enabled=True)
        if log.voluntary_replacement:
            state = state.replace_agent(slot, log.agent_after, ReplacementReason.VOLUNTARY,
                                        voluntary_replacement_enabled=True)
        if log.funded:
            state = state.record_outcome(log.transaction_id, slot, funded=True, delivery=log.actual_delivery,
                                         reported_success=log.reported_feedback)
        if index % len(schedules) == 0:
            state = state.commit_round()
    return state
