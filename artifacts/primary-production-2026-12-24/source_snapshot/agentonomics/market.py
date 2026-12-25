"""Deterministic Stage 2 identity and evidence snapshots.

SPECIFICATION.md §§3,5–6, §11 Stage 2; ASSUMPTIONS.md A03, A07,
A09–A13, A17, A26. Transitions return new values, never mutate parents.
No scheduling, policy, randomness, or economic settlement occurs here.
"""

from dataclasses import dataclass, replace
from enum import Enum

from .economics import OpportunityActions


def _identifier(name: str, value: str) -> None:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if not value.strip():
        raise ValueError(f"{name} must not be empty")


def _round(value: int) -> None:
    if type(value) is not int:
        raise TypeError("round_number must be an integer")
    if value < 1:
        raise ValueError("round_number must be positive")


@dataclass(frozen=True, slots=True)
class Worker:
    """One fixed latent slot, authentic organization, and active offer label.

    Slot identifiers are analyst-only. All identifiers/locations are supplied
    explicitly, not generated. Callers must use opaque labels (A07).
    """

    slot_id: str
    organization_id: str
    agent_id: str
    marketplace_id: str

    def __post_init__(self) -> None:
        for name in ("slot_id", "organization_id", "agent_id", "marketplace_id"):
            _identifier(name, getattr(self, name))


class ReplacementReason(str, Enum):
    INVOLUNTARY = "involuntary"
    VOLUNTARY = "voluntary"


@dataclass(frozen=True, slots=True)
class IdentityChange:
    """Analyst-only provenance; never returned to buyers (A07, A12)."""

    previous: Worker
    replacement: Worker
    reason: ReplacementReason
    round_number: int

    def __post_init__(self) -> None:
        if not isinstance(self.previous, Worker) or not isinstance(self.replacement, Worker):
            raise TypeError("identity changes require Worker values")
        if not isinstance(self.reason, ReplacementReason):
            raise TypeError("reason must be ReplacementReason")
        _round(self.round_number)
        old, new = self.previous, self.replacement
        if (old.slot_id, old.organization_id, old.marketplace_id) != (
            new.slot_id, new.organization_id, new.marketplace_id
        ) or old.agent_id == new.agent_id:
            raise ValueError("replacement changes only the agent label (§6, A12–A13)")


@dataclass(frozen=True, slots=True)
class TransactionEvidence:
    """A funded transaction's immutable reported outcome (§5, A11; §10, P07).

    Actual delivery equals reported success in the baseline. Under the
    feedback-error sensitivity the runner logs actual delivery separately.
    This value never generates noise or changes economic settlement.
    """

    transaction_id: str
    agent_id: str
    organization_id: str
    marketplace_id: str
    round_number: int
    success: bool

    def __post_init__(self) -> None:
        for name in ("transaction_id", "agent_id", "organization_id", "marketplace_id"):
            _identifier(name, getattr(self, name))
        _round(self.round_number)
        if type(self.success) is not bool:
            raise TypeError("success must be a boolean")


@dataclass(frozen=True, slots=True)
class EvidenceLedger:
    """Append-only report values; only committed reports are public (A11).

    Duplicate transaction IDs are rejected, whether identical or conflicting,
    across both pending and committed reports. No aggregation is stored twice.
    """

    committed: tuple[TransactionEvidence, ...] = ()
    pending: tuple[TransactionEvidence, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "committed", tuple(self.committed))
        object.__setattr__(self, "pending", tuple(self.pending))
        reports = self.committed + self.pending
        if any(not isinstance(item, TransactionEvidence) for item in reports):
            raise TypeError("ledger entries must be TransactionEvidence")
        ids = [item.transaction_id for item in reports]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate transaction report")

    def stage(self, report: TransactionEvidence) -> "EvidenceLedger":
        return replace(self, pending=self.pending + (report,))

    def commit(self) -> "EvidenceLedger":
        """Low-level value operation; MarketState.commit_round owns timing."""
        return EvidenceLedger(self.committed + self.pending)


@dataclass(frozen=True, slots=True)
class MarketState:
    """An analyst snapshot with immutable identity and ledger values.

    All reports for round t remain pending until commit_round returns the
    round t+1 snapshot. Sharing this parent snapshot across hypothetical
    transitions is safe. This is not a round/opportunity scheduler.
    """

    marketplaces: tuple[str, ...]
    workers: tuple[Worker, ...]
    round_number: int = 1
    ledger: EvidenceLedger = EvidenceLedger()
    retired_workers: tuple[Worker, ...] = ()
    identity_changes: tuple[IdentityChange, ...] = ()

    def __post_init__(self) -> None:
        for name in ("marketplaces", "workers", "retired_workers", "identity_changes"):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        _round(self.round_number)
        if not self.marketplaces or not self.workers:
            raise ValueError("marketplaces and workers must not be empty")
        for market in self.marketplaces:
            _identifier("marketplace", market)
        if len(set(self.marketplaces)) != len(self.marketplaces):
            raise ValueError("duplicate marketplace")
        if not isinstance(self.ledger, EvidenceLedger):
            raise TypeError("ledger must be EvidenceLedger")
        all_workers = self.workers + self.retired_workers
        if any(not isinstance(worker, Worker) for worker in all_workers):
            raise TypeError("workers must be Worker values")
        if len({worker.slot_id for worker in self.workers}) != len(self.workers):
            raise ValueError("duplicate active slot")
        by_agent = {worker.agent_id: worker for worker in all_workers}
        if len(by_agent) != len(all_workers):
            raise ValueError("agent IDs must be unique, including retired identities")
        active_slots = {worker.slot_id: worker for worker in self.workers}
        for worker in all_workers:
            if worker.marketplace_id not in self.marketplaces:
                raise ValueError("unknown marketplace")
            if worker.slot_id not in active_slots or (
                active_slots[worker.slot_id].organization_id != worker.organization_id
            ):
                raise ValueError("baseline slot affiliation must persist (A13)")
        for report in self.ledger.committed + self.ledger.pending:
            if report.agent_id not in by_agent or (
                by_agent[report.agent_id].organization_id != report.organization_id
            ) or report.marketplace_id not in self.marketplaces:
                raise ValueError("evidence must refer to a known, authentically affiliated identity")
        if any(item.round_number >= self.round_number for item in self.ledger.committed):
            raise ValueError("committed reports must precede the current round")
        if any(item.round_number != self.round_number for item in self.ledger.pending):
            raise ValueError("pending reports must belong to the current round")
        for change in self.identity_changes:
            if not isinstance(change, IdentityChange):
                raise TypeError("identity_changes must contain IdentityChange values")
            if change.round_number > self.round_number:
                raise ValueError("identity changes cannot come from a future round")

    def worker(self, slot_id: str) -> Worker:
        _identifier("slot_id", slot_id)
        for worker in self.workers:
            if worker.slot_id == slot_id:
                return worker
        raise KeyError(f"unknown active slot: {slot_id}")

    def _with_worker(self, updated: Worker, **changes) -> "MarketState":
        return replace(self, workers=tuple(
            updated if item.slot_id == updated.slot_id else item for item in self.workers
        ), **changes)

    def migrate(self, slot_id: str, marketplace_id: str) -> "MarketState":
        """Explicit destination; no quality evidence or fee (§3, A09–A12)."""
        worker = self.worker(slot_id)
        _identifier("marketplace_id", marketplace_id)
        if marketplace_id not in self.marketplaces:
            raise ValueError("unknown destination marketplace")
        if marketplace_id == worker.marketplace_id:
            raise ValueError("migration requires a different marketplace (§3 step 1)")
        return self._with_worker(replace(worker, marketplace_id=marketplace_id))

    def replace_agent(
        self, slot_id: str, new_agent_id: str, reason: ReplacementReason,
        *, voluntary_replacement_enabled: bool,
    ) -> "MarketState":
        """Retire label, retain affiliation/location and archives (§6, A12–A13).

        This is a lifecycle operation, not a reputation-evasion classifier.
        Stage 1 remains responsible for any replacement resource cost.
        """
        worker = self.worker(slot_id)
        _identifier("new_agent_id", new_agent_id)
        if not isinstance(reason, ReplacementReason):
            raise TypeError("reason must be ReplacementReason")
        if type(voluntary_replacement_enabled) is not bool:
            raise TypeError("voluntary_replacement_enabled must be a boolean")
        if reason is ReplacementReason.VOLUNTARY and not voluntary_replacement_enabled:
            raise ValueError("voluntary replacement is disabled")
        if any(item.agent_id == new_agent_id for item in self.workers + self.retired_workers):
            raise ValueError("new agent ID must never have been used")
        updated = replace(worker, agent_id=new_agent_id)
        change = IdentityChange(worker, updated, reason, self.round_number)
        return self._with_worker(
            updated, retired_workers=self.retired_workers + (worker,),
            identity_changes=self.identity_changes + (change,),
        )

    def record_outcome(
        self, transaction_id: str, slot_id: str, *, funded: bool, delivery: bool | None,
        reported_success: bool | None = None,
    ) -> "MarketState":
        """Stamp current offer identities/location; stage funded reports only.

        Feedback defaults to truthful delivery; an explicitly supplied report
        supports §10/P07 without generating noise here. Refusal adds no report
        (§§3,5; A09, A11). Transaction IDs must be
        globally unique within the snapshot lineage, not per agent/market.
        """
        _identifier("transaction_id", transaction_id)
        worker = self.worker(slot_id)
        OpportunityActions(False, funded, delivery)  # Stage 1 input contract.
        if reported_success is not None and type(reported_success) is not bool:
            raise TypeError("reported_success must be a boolean or None")
        if not funded:
            if reported_success is not None:
                raise ValueError("refusal cannot create reported feedback")
            return self
        report = TransactionEvidence(
            transaction_id, worker.agent_id, worker.organization_id,
            worker.marketplace_id, self.round_number,
            delivery if reported_success is None else reported_success,
        )
        return replace(self, ledger=self.ledger.stage(report))

    def commit_round(self) -> "MarketState":
        """Publish this round atomically in a new snapshot (§3 step 6, A11)."""
        return replace(self, round_number=self.round_number + 1, ledger=self.ledger.commit())
