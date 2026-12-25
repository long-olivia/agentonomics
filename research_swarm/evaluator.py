"""Short, paired institutional screens. The frozen stress campaign stays untouched."""
from dataclasses import dataclass
from functools import lru_cache

from agentonomics.randomness import EventRandomness
from agentonomics.reset_planning import ResetPlanner
from agentonomics.runner import initialize_market
from agentonomics.stress_analysis import aggregate
from agentonomics.stress_stream import Lifecycle, StressConfig, schedules, step

ROUND_COUNT = 16
SEEDS = (0, 1)
COSTS = (0, .05, .1, .2, .35, .5, .75, 1)
NAMESPACE = "institution-screen-v1"


@dataclass(frozen=True)
class Design(StressConfig):
    def __post_init__(self):
        # Delegate institution, epsilon and treatment validation to the frozen schema.
        StressConfig(self.kind, self.institution, self.epsilon, 0)
        if self.kind != "organization" or type(self.K) not in (int, float) or self.K not in COSTS:
            raise ValueError("invalid organizational reset cost")
        if type(self.epsilon) not in (int, float):
            raise ValueError("invalid experimentation probability")


def trajectory(design, seed, planner_type=ResetPlanner):
    source = EventRandomness(NAMESPACE, seed)
    schedule, = schedules(1)
    live = Lifecycle(initialize_market((schedule,), ("left", "right"), source))
    planner = planner_type(design.settings(), organization_reset_cost=design.K)
    try:
        for _ in range(ROUND_COUNT):
            yield step(live, design, source, schedule, planner)
            live.commit()
    finally:
        planner.clear_cache()


@lru_cache(maxsize=80)
def evaluate(design):
    samples = []
    for seed in SEEDS:
        result = aggregate(trajectory(design, seed), 1, ROUND_COUNT, {"screen": (5, ROUND_COUNT)})
        m = result["screen"]["metrics"]
        samples.append({"seed": seed, "draws": result["audit"]["draw_sha256"],
                        **{k: m[k] for k in ("Q", "buyer_harm", "combined_evasion", "welfare")}})
    mean = {k: sum(s[k] for s in samples) / len(samples)
            for k in ("Q", "buyer_harm", "combined_evasion", "welfare")}
    cell = [min(3, int(4 * mean[k])) for k in ("buyer_harm", "combined_evasion")]
    return {"samples": samples, "mean": mean, "cell": cell}
