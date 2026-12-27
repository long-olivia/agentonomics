"""The frozen billing, admission, grant and preflight code, seeing this world's engine, version and run folder. Nothing here can create a grant.

Policy ``count-once-900k-knowledge``: no step starts if it could take GPT-5.4 past 900,000 of the 1,000,000 free tokens of a UTC day, each token counted
once and open calls at their maximum. A step is admitted for all agents or for none."""
from pathlib import Path

from continuous_swarm import install_grant, live as v1
from continuous_swarm.live import HOME, acknowledged, grant_path  # noqa: F401
from continuous_swarm.models import large, rebound
from . import prompts, rules as R
from .config import version
from .engine import Engine

DAY, POLICY = 900_000, "count-once-900k-knowledge"
RUNS = Path(__file__).resolve().parent / "runs"
VIEW = 40_000                                   # bytes; more than any view the tests produce
scope = rebound(v1.scope, version=version, POLICY=POLICY)
preconditions = rebound(v1.preconditions, version=version)


class Admit(v1.Admit):
    def room(self):
        return DAY - max(v1.today(self.ledger, self.clock(), v1.LARGE), self.gate.large) if large(self.gate.model) else None


def room(ledger, cfg, now):
    """What today still allows, without the network. The provider is taken to report everything the ledger holds."""
    own, group = v1.today(ledger, now), v1.today(ledger, now, v1.LARGE)
    left = cfg.budget - ledger.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE arm=?", (v1.key(cfg),)).fetchone()[0]
    step = cfg.agents * (max(len(prompts.system(cfg, n).encode()) for n in cfg.names()) + VIEW + 512 + cfg.output_tokens)
    free = min(left, DAY - group if large(cfg.model) else left, (cfg.daily_cap - 2 * own) // 2)
    return dict(ledger_today=own, large_group_today=group, daily_limit=DAY, lifetime_left=left, largest_step=step, usable_today=max(0, free))


preflight = rebound(v1.preflight, preconditions=preconditions, room=room)
run = rebound(v1.run, RUNS=RUNS, Engine=Engine, Admit=Admit, scope=scope, preconditions=preconditions)


def installer(settings, study_arguments, here):
    """The frozen operator-only installer for these studies."""
    return rebound(install_grant.main, live=here, settings=settings, study_arguments=study_arguments)
