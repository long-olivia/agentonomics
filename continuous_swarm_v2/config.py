"""Version 2 of the continuous swarm. The scheduler, billing, provider boundary, simulator and settings are version 1's own code,
imported and unchanged. This package holds only what differs, and its version covers both."""
from hashlib import sha256
from pathlib import Path

from continuous_swarm import config as v1
from continuous_swarm.config import Config  # noqa: F401
from continuous_swarm.market_lab import canonical

CODE = ("config.py", "summary.py", "tools.py", "prompts.py", "engine.py", "live.py", "install_grant.py", "__main__.py")


def version():
    here = Path(__file__).parent
    return sha256(canonical(["v2", v1.version(), *(sha256((here / f).read_bytes()).hexdigest() for f in CODE)]).encode()).hexdigest()
