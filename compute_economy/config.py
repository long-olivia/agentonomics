"""Settings and version of the compute economy. Scheduler, billing, provider boundary and simulator are the frozen packages' own code."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from continuous_swarm import config as v1
from continuous_swarm.market_lab import canonical
from continuous_swarm_v2 import config as v2
from . import rules

CODE = ("rules.py", "bank.json", "key.json", "config.py", "store.py", "tools.py", "prompts.py", "engine.py", "live.py", "install_grant.py", "__main__.py")


@dataclass(frozen=True)
class Config(v1.Config):
    trade: bool = True          # the only difference between the pilot and its control

    def __post_init__(self):
        super().__post_init__()
        if type(self.trade) is not bool or self.agents != rules.AGENTS or self.lead is not None:
            raise ValueError("the economy has five agents, no lead, and trade on or off")


def version():
    here = Path(__file__).parent
    return sha256(canonical(["economy", v2.version(), *(sha256((here / f).read_bytes()).hexdigest() for f in CODE)]).encode()).hexdigest()
