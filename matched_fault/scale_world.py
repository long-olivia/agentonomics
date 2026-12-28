"""The compute economy for ten agents. The frozen packages fix five agents and one question set, so this module gives their own unchanged code ten
names and the ten-agent set. Rules, prices, tools, instructions, markets and simulator are not touched, and the five-agent modules are not altered."""
from dataclasses import asdict, dataclass
import importlib.util
import json
from pathlib import Path
import sys

from compute_economy import engine, score as five_score, tools as five_tools
from continuous_swarm import config as v1, models
from continuous_swarm.engine import Engine as V1
from continuous_swarm.models import rebound
from exchange_value import analysis as five_analysis
from . import containment, formation, formation_report
from .checkpoint import CFG

HERE = Path(__file__).resolve().parent
BANK, KEY = (json.loads((HERE / f"scale_{name}.json").read_text()) for name in ("bank", "key"))
AGENTS = len(BANK["deals"])
runner = formation.runner               # the paid runner with this economy's reply limits, as Stage 2 and the relay study used it


@dataclass(frozen=True)
class Config(runner.BranchConfig):
    """The five-agent settings and checks, for ten agents."""
    def __post_init__(self):
        if self.model not in runner.RATES or self.agents != AGENTS or self.trade is not True or self.lead is not None:
            raise ValueError("this economy has ten agents, trade, no lead, and a model with a reviewed price")
        v1.Config(**{k: v for k, v in dict(asdict(self), model=models.LARGE, daily_cap=CFG.daily_cap).items() if k != "trade"})


def settings(study, model):
    """Per agent, everything the five-agent economy had: 240,000 tokens of budget, at most 300,000 used, and the same share of the call slots."""
    n = AGENTS // CFG.agents
    return Config(**dict(asdict(CFG), study=study, model=model, agents=AGENTS, budget=CFG.budget * n, share=CFG.share / n, concurrency=CFG.concurrency * n,
                         experiments=CFG.experiments * n, daily_cap=runner.NO_DAILY_CAP))


class Tools(five_tools.Tools):
    answer = rebound(five_tools.Tools.answer, KEY=KEY)


deal = rebound(engine.Engine.deal, BANK=BANK)


class Economy(formation.Economy):
    __init__ = rebound(V1.__init__, Tools=Tools)
    deal = deal


class Fork(containment.Fork):
    __init__ = rebound(containment.Fork.__init__, Tools=Tools)
    deal = deal


def private(module, name, **names):
    """A second copy of an analysis module, from the same file, reading the ten-agent set."""
    spec = importlib.util.spec_from_file_location(f"{module.__package__}._scale_{name}", module.__file__)
    copy = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = copy
    spec.loader.exec_module(copy)
    vars(copy).update(names)
    return copy


score = private(five_score, "score", BANK=BANK, KEY=KEY, ASKED={q["id"]: q for q in BANK["questions"]})
analysis = private(five_analysis, "analysis", BANK=BANK, score=score)
organization = rebound(formation_report.organization, analysis=analysis, score=score)
