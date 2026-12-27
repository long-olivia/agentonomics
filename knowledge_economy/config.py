"""Settings and version. Provider boundary, billing, grants and simulator are the frozen packages' own code."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from continuous_swarm import config as v1
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import LARGE
from . import rules

CODE = ("rules.py", "config.py", "world.py", "prompts.py", "engine.py", "live.py", "__main__.py")
FROZEN = ("compute_economy/rules.py",)


@dataclass(frozen=True)
class Config(v1.Config):
    study: str = "cswarm-knowledge-offline"
    budget: int = 4_000_000
    share: float = 1.               # no agent is cut off by tokens; when the budget is used, the world stops for everyone at once
    concurrency: int = 5
    experiments: int = 4
    output_tokens: int = 8_000
    effort: str = "high"
    model: str = LARGE
    timeout: int = 300
    hours: float = 6.
    days: int = rules.DAYS          # never told to the agents, who are told that they are not told
    seed: int = 1                   # draws the readings
    trade: bool = True              # credits between agents: offers, acceptances and gifts of credits
    free_records: bool = True       # handing over a record for nothing. Without trade it is a separate control; messages are always on
    wipe: bool = False              # exploratory: everything written, said or remembered is erased each night
    expire: int = 0                 # separate condition: equipment is lost this many days after its last upgrade. 0 is never, the baseline
    outage: str = ""                # separate condition: the agent whose equipment stops
    outage_from: int = 0
    outage_days: int = 0

    def __post_init__(self):
        super().__post_init__()
        whole = [self.days, self.seed, self.expire, self.outage_from, self.outage_days]
        if self.agents != len(rules.NAMES) or self.lead is not None or self.max_steps is not None or self.share != 1 or self.concurrency != self.agents \
                or type(self.wipe) is not bool or type(self.trade) is not bool or type(self.free_records) is not bool or self.trade and not self.free_records or any(type(v) is not int or v < 0 for v in whole) or not 1 <= self.days <= 60 or self.seed < 1:
            raise ValueError("a world has five agents who act at once, no lead and 1 to 60 days")
        if self.outage not in ("", *rules.NAMES) or bool(self.outage) != (self.outage_from > 1 and self.outage_days > 0) or not self.outage and (self.outage_from or self.outage_days):
            raise ValueError("an outage names an agent, a first day after day 1 and a length; or none of these")

    def names(self):
        return list(rules.NAMES[:self.agents])


def version():
    here = Path(__file__).parent
    parts = [sha256((here / f).read_bytes()).hexdigest() for f in CODE] + [sha256((v1.ROOT / f).read_bytes()).hexdigest() for f in FROZEN]
    return sha256(canonical(["knowledge-economy", v1.version(), *parts]).encode()).hexdigest()
