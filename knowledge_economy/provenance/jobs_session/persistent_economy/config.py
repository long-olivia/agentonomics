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
    study: str = "cswarm-world-offline"
    budget: int = 2_000_000
    share: float = 1.               # no agent is cut off by tokens; when the budget is used, the world stops for everyone at once
    concurrency: int = 5
    experiments: int = 4
    output_tokens: int = 8_000
    effort: str = "high"
    model: str = LARGE
    timeout: int = 300
    hours: float = 6.
    days: int = rules.DAYS          # never told to the agents, who are told that they are not told
    seed: int = 1                   # draws the sites
    wipe: bool = False              # exploratory: everything written, said or remembered is erased each night

    def __post_init__(self):
        super().__post_init__()
        if self.agents != len(rules.NAMES) or self.lead is not None or type(self.wipe) is not bool or self.max_steps is not None or self.share != 1 \
                or any(type(v) is not int or v < 1 for v in (self.days, self.seed)) or self.days > 60 or self.concurrency != self.agents:
            raise ValueError("a world has five agents who act at once, no lead, 1 to 60 days, and memory kept or wiped")

    def names(self):
        return list(rules.NAMES[:self.agents])


def version():
    here = Path(__file__).parent
    parts = [sha256((here / f).read_bytes()).hexdigest() for f in CODE] + [sha256((v1.ROOT / f).read_bytes()).hexdigest() for f in FROZEN]
    return sha256(canonical(["persistent-world", v1.version(), *parts]).encode()).hexdigest()
