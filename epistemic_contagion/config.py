"""Study configuration, keyed randomness and communication topology."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
import random
import re

from research_swarm.live import MAX_DAILY

ALLOCATIONS = ("independent", "per_agent", "redundancy")
CLAIMS = ("prose", "structured")
TOPOLOGIES = ("none", "complete", "ring", "random", "small_world", "clusters")


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False)


def digest(obj):
    return sha256(canonical(obj).encode()).hexdigest()


@dataclass(frozen=True)
class Config:
    study: str = "mock"
    seed: int = 0
    agents: int = 10
    turns: int = 10              # per agent; a ceiling, never a quota
    # Communication. "none" is the independent-agent control.
    topology: str = "small_world"
    degree: int = 4              # authors each agent follows (ring, random, small_world)
    rewire: float = .1           # small_world
    cluster: int = 5             # clusters: size, plus one bridge per cluster
    search_scope: str = "public"     # public: search the whole forum; delivered: own mail only
    inbox_order: str = "newest"      # which unread mail wins the bounded context
    notify_parent: bool = True       # replies and corrections also reach the author addressed
    claims: str = "structured"   # prose: free-text posts only, the natural baseline
    # Evidence. "independent" draws each agent's cards separately, so total evidence grows with the population.
    # The other two hand out one fixed pool of unique cards, identical at every population size.
    allocation: str = "independent"
    evidence_mean: float = 3.0   # independent, per_agent: mean initial cards per agent
    unique_evidence: int = 30    # per_agent, redundancy: size of the fixed pool
    redundancy: int = 2          # redundancy: agents holding each card
    evidence_skew: float = 1.0   # per_agent, redundancy: 0 is even; larger concentrates evidence
    # Bounded context
    inbox_limit: int = 6
    evidence_limit: int = 6
    context_bytes: int = 14000   # user-message cap; the instructions are separate
    state_chars: int = 1600
    actions_per_turn: int = 3
    output_tokens: int = 768
    # Logical-time scheduling
    concurrency: int = 8
    interval: float = 10.0       # mean pause between an agent's turns
    latency: float = 3.0         # mean logical duration of one model call
    delay_max: int = 3           # delivery delay is 1..delay_max ticks
    job_delay: int = 5
    # Resource limits, enforced through research_swarm.store
    budget: int = 5_000_000
    daily_cap: int = MAX_DAILY

    def __post_init__(self):
        ints = ("seed", "agents", "turns", "degree", "cluster", "inbox_limit", "evidence_limit", "context_bytes",
                "state_chars", "actions_per_turn", "output_tokens", "concurrency", "delay_max", "job_delay",
                "budget", "daily_cap", "unique_evidence", "redundancy")
        for k in ints:
            v = getattr(self, k)
            if type(v) is not int or v < (0 if k == "seed" else 1):
                raise ValueError(f"{k} must be a positive integer")
        for k in ("rewire", "evidence_skew", "evidence_mean", "interval", "latency"):
            v = getattr(self, k)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
                raise ValueError(f"{k} must be a nonnegative number")
        if self.interval <= 0 or self.latency <= 0 or self.rewire > 1:
            raise ValueError("invalid timing or rewiring")
        if not re.fullmatch("[a-z0-9-]{1,40}", self.study):
            raise ValueError("invalid study name")
        if self.topology not in TOPOLOGIES or self.search_scope not in ("public", "delivered") \
                or self.inbox_order not in ("newest", "oldest") or type(self.notify_parent) is not bool:
            raise ValueError("invalid communication setting")
        if self.allocation not in ALLOCATIONS or self.claims not in CLAIMS:
            raise ValueError("invalid allocation or claims mode")
        if self.allocation != "independent":
            self.placements()
        if self.daily_cap > MAX_DAILY:
            raise ValueError("daily cap exceeds the shared safeguard")
        if self.context_bytes < 6000:
            raise ValueError("context cap leaves no room for the private state")

    @property
    def forum(self):
        return self.topology != "none"

    def placements(self):
        """Total initial cards handed out under a fixed pool."""
        total = self.redundancy * self.unique_evidence if self.allocation == "redundancy" \
            else round(self.evidence_mean * self.agents)
        if not self.unique_evidence <= total <= self.unique_evidence * self.agents:
            raise ValueError(f"{total} placements cannot give each of {self.unique_evidence} cards 1 to {self.agents} holders")
        return total

    def public(self):
        return asdict(self)

    def rng(self, *key):
        """Independent stream per key, so one agent's draws never shift another's."""
        return random.Random(canonical([self.seed, *key]))


def following(cfg):
    """Map each agent to the authors whose posts are delivered to it."""
    n, out = cfg.agents, {i: set() for i in range(cfg.agents)}
    k = min(cfg.degree, n - 1)
    if cfg.topology == "complete":
        out = {i: set(range(n)) - {i} for i in range(n)}
    elif cfg.topology == "random":
        for i in out:
            out[i] = set(cfg.rng("topology", i).sample([j for j in range(n) if j != i], k))
    elif cfg.topology in ("ring", "small_world"):
        for i in out:
            # Nearest neighbours, alternating sides, for any degree.
            near = [(i + s * (d // 2 + 1)) % n for d, s in zip(range(k), (1, -1) * k)]
            out[i] = set(near)
            if cfg.topology == "small_world":
                rng = cfg.rng("topology", i)
                for j in near:
                    free = sorted(set(range(n)) - out[i] - {i})
                    if free and rng.random() < cfg.rewire:
                        out[i].remove(j)
                        out[i].add(rng.choice(free))
    elif cfg.topology == "clusters":
        groups = [list(range(s, min(s + cfg.cluster, n))) for s in range(0, n, cfg.cluster)]
        for g, members in enumerate(groups):
            for i in members:
                out[i] = set(members) - {i}
            if len(groups) > 1:   # the first member of each cluster hears the next one's
                out[members[0]].add(groups[(g + 1) % len(groups)][0])
    return {i: sorted(v) for i, v in out.items()}
