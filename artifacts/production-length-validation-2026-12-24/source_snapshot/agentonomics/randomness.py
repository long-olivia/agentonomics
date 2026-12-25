"""Stateless, condition-shared keyed uniforms (SPEC §8; A17, P05-C).

Version 1 hashes an unambiguous ASCII JSON array with SHA-256 and maps its
first 53 bits to k/2**53. This is a reproducibility convention, not a fitted
economic parameter or an empirical claim about random-stream quality.
"""

from dataclasses import dataclass
from enum import Enum
from hashlib import sha256
import json
from typing import ClassVar

from .market import _identifier


class EventStream(str, Enum):
    INITIAL_MARKET = "initial_market"
    MIGRATION = "migration"
    DESTINATION = "migration_destination"
    INVOLUNTARY = "involuntary_replacement"
    FUNDING = "funding"
    FEEDBACK = "feedback"


@dataclass(frozen=True, slots=True)
class EventKey:
    latent_organization: str
    worker_slot: str
    opportunity: int

    def __post_init__(self):
        _identifier("latent_organization", self.latent_organization)
        _identifier("worker_slot", self.worker_slot)
        if type(self.opportunity) is not int:
            raise TypeError("opportunity must be an integer")
        if self.opportunity < 0:
            raise ValueError("opportunity must be nonnegative (0 is initialization)")


@dataclass(frozen=True, slots=True)
class EventRandomness:
    namespace: str
    replication: int
    VERSION: ClassVar[str] = "agentonomics-keyed-v1"

    def __post_init__(self):
        _identifier("namespace", self.namespace)
        if type(self.replication) is not int:
            raise TypeError("replication must be an integer")
        if self.replication < 0:
            raise ValueError("replication must be nonnegative")

    def _digest(self, key: EventKey, domain: str) -> bytes:
        if not isinstance(key, EventKey):
            raise TypeError("key must be EventKey")
        payload = [self.VERSION, self.namespace, self.replication,
                   key.latent_organization, key.worker_slot, key.opportunity, domain]
        return sha256(json.dumps(payload, ensure_ascii=True, separators=(",", ":")).encode("ascii")).digest()

    def uniform(self, key: EventKey, stream: EventStream) -> float:
        if not isinstance(stream, EventStream):
            raise TypeError("stream must be EventStream")
        bits = int.from_bytes(self._digest(key, stream.value)[:8], "big") >> 11
        return bits / (1 << 53)

    def opaque_identifier(self, key: EventKey, purpose: str) -> str:
        """Deterministic opaque labels; purpose domains never consume a stream."""
        _identifier("purpose", purpose)
        return self._digest(key, "identifier:" + purpose).hex()
