"""Settings for one organization. ``lead`` is the only difference between a flat and a led organization."""
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path

from research_swarm import live
from .market_lab import canonical, version as lab_version

ROOT = Path(__file__).resolve().parents[1]
DAILY_CAP = 5_000_000           # owner-approved for this package only (AMENDMENT_CSWARM_OPS_001.md); live.MAX_DAILY still binds
CODE = ("config.py", "store.py", "tools.py", "prompts.py", "engine.py", "market_lab.py", "live.py", "models.py", "install_grant.py", "__main__.py")
SHARED = ("research_swarm/live.py", "research_swarm/store.py", "research_swarm/investigator/trace.py",
          "research_swarm/investigator/__main__.py", "epistemic_contagion/engine.py",
          "epistemic_contagion/live_backend.py", "epistemic_contagion/log.py", "contagion_pilot_v2/runtime.py")


@dataclass(frozen=True)
class Config:
    study: str = "cswarm-offline"
    agents: int = 5
    lead: str | None = None             # None, or an agent name such as "A1"
    budget: int = 2_000_000             # lifetime tokens, prompt and completion
    daily_cap: int = DAILY_CAP          # today's rule counts a token twice once the provider reports it
    share: float = .35                  # most of the budget one agent may use
    concurrency: int = 4
    experiments: int = 2                # experiments running at once
    steps: int = 8                      # steps before a session is checkpointed
    calls: int = 4                      # tool requests per step
    context_bytes: int = 28_000
    output_tokens: int = 3_000          # the provider client gives up after 30 s; at about 120 tokens/s this fits
    effort: str = "medium"
    stall: int = 2                      # sessions without anything new before an agent sleeps until an event
    wait_minutes: float = 30.
    lease_minutes: float = 30.
    hours: float = 6.
    model: str = live.MODEL
    timeout: int = 30                   # seconds to wait for one reply; a slower one is lost and never retried
    max_steps: int | None = None        # stop after this many steps in all, so that arms get equally many turns

    def __post_init__(self):
        ints = ("agents", "budget", "daily_cap", "concurrency", "experiments", "steps", "calls", "context_bytes",
                "output_tokens", "stall")
        if any(type(getattr(self, k)) is not int or getattr(self, k) < 1 for k in ints):
            raise ValueError("counts and limits must be positive integers")
        if not 2 <= self.agents <= 20 or self.lead is not None and self.lead not in self.names():
            raise ValueError("use 2 to 20 agents; the lead must be one of them")
        if self.daily_cap > min(DAILY_CAP, live.MAX_DAILY):
            raise ValueError(f"the daily cap may not exceed {min(DAILY_CAP, live.MAX_DAILY)}")
        if not 1 / self.agents <= self.share <= 1 or self.effort not in ("low", "medium", "high"):
            raise ValueError("share must allow the whole budget to be used; effort is low, medium or high")
        if self.context_bytes < 26_000 or not all(0 < getattr(self, k) <= 48 for k in ("wait_minutes", "lease_minutes")) \
                or not 0 < self.hours <= 20:
            raise ValueError("invalid context size or time limit")
        from .models import MODELS
        if self.model not in MODELS or type(self.timeout) is not int or not 30 <= self.timeout <= 600:
            raise ValueError(f"model is one of {', '.join(MODELS)}; timeout is 30 to 600 seconds")
        if self.max_steps is not None and (type(self.max_steps) is not int or self.max_steps < 1):
            raise ValueError("max_steps is a positive integer")
        if not self.study.replace("-", "").isalnum() or not self.study.startswith("cswarm-"):
            raise ValueError("a study name starts with cswarm- and has letters, digits and hyphens")

    def names(self):
        return [f"A{i + 1}" for i in range(self.agents)]

    def public(self):
        return asdict(self)

    def digest(self):
        return sha256(canonical(self.public()).encode()).hexdigest()


def version():
    """Everything that decides what an agent sees, what it can do, what a call may cost or what a grant says."""
    here = Path(__file__).parent
    parts = [sha256((here / f).read_bytes()).hexdigest() for f in CODE] + \
            [sha256((ROOT / f).read_bytes()).hexdigest() for f in SHARED] + [lab_version()]
    return sha256(canonical(parts).encode()).hexdigest()
