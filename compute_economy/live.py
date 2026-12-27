"""The frozen billing, admission, grant and preflight code, seeing the economy's engine, instructions, version and run folder.
Nothing about money, limits or grants is written here."""
from pathlib import Path

from continuous_swarm import live as v1
from continuous_swarm.live import HOME, POLICY, acknowledged, grant_path, today  # noqa: F401
from continuous_swarm.models import rebound
from . import prompts
from .config import version
from .engine import Engine

RUNS = Path(__file__).resolve().parent / "runs"
scope = rebound(v1.scope, version=version)
preconditions = rebound(v1.preconditions, version=version)
room = rebound(v1.room, prompts=prompts)
preflight = rebound(v1.preflight, preconditions=preconditions, room=room)
run = rebound(v1.run, RUNS=RUNS, Engine=Engine, scope=scope, preconditions=preconditions)
