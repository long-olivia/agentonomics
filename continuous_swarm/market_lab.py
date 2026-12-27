"""``market_lab_v1``: typed experiments on the frozen market simulator. Every input is data; nothing an agent writes is executed.

An experiment compares one to four designs on the same seeds. ``validate`` turns a request into one canonical form, so
equal experiments are recognized and never run twice. ``isolated`` runs it in a separate process with an empty
environment, no file writes and a 60-second CPU limit. ``agentonomics`` is used as it is and is not changed."""
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
PRIMITIVE, NAMESPACE = "market_lab_v1", "market-lab-v1"
CPU_SECONDS, WALL_SECONDS, MEMORY = 60, 90, 1 << 30
MAX_WORK = 800                      # designs x seeds x rounds; the slowest designs need about 4 CPU seconds per 100
OWN_SEEDS, HARNESS_SEEDS = range(0, 10_000), range(20_000, 30_000)      # never the reserved panel seeds 10000-10099
TRANSIENT = 20                      # rounds left out of every measurement
INSTITUTIONS = ("C1", "C2", "C3", "C4", "C5")
# name: (type, low, high, default). Defaults are the simulator's own baseline.
NUMBERS = dict(epsilon=(float, 0, .5, 0.), horizon=(int, 1, 5, 3), discount=(float, 0, .99, .95),
               replacement_cost=(float, 0, 2, .1), delivery_cost=(float, 0, 1, .4), organization_weight=(float, 0, 1, .5),
               workers=(int, 1, 2, 2), report_error=(float, 0, .5, 0.), migration=(float, 0, 1, .25),
               turnover=(float, 0, 1, .1), prior_good=(float, .5, 5, 1.), prior_bad=(float, .5, 5, 1.))
METRICS = {"Q": "delivery_per_offer", "participation": "participation", "delivery_given_trade": "delivery_given_trade",
           "buyer_harm": "buyer_harm", "evasion_per_offer": "evasion_per_offer", "voluntary_per_offer": "replacement_per_offer",
           "organization_profit_per_offer": "organization_profit_per_offer",
           "buyer_payoff_per_offer": "buyer_payoff_per_offer", "welfare_per_offer": "welfare_per_offer"}
CONTRACT = """run_experiment {"designs":[1 to 4 designs],"seeds":[1 to 4 integers 0-9999],"rounds":40 to 200}
(designs x seeds x rounds must be at most 800; rounds defaults to 100). It simulates 20 organizations selling a service in two
marketplaces. Buyers fund an offer when the visible reputation is good enough. Organizations plan ahead, may fail to
deliver after being paid, and may replace a worker's identity to escape a bad record.
A design is {"institution":"C1".."C5", plus any of these, else the default}:
  C1 no records; C2 records stay in one marketplace; C3 records follow the worker; C4 records follow the
  organization; C5 mixes worker and organization records, using organization_weight.
""" + "\n".join(f"  {k}: {lo:g} to {hi:g}{' (integer)' if t is int else ''}, default {d:g}" for k, (t, lo, hi, d) in NUMBERS.items()) + """
epsilon is the chance that a buyer funds a poorly rated offer; report_error is the chance that a record is wrong;
turnover is forced identity replacement; replacement_cost is the price of a voluntary one.
Results give each design's mean and per-seed values after the first 20 rounds: delivery_per_offer, participation,
delivery_given_trade, buyer_harm (paid but not delivered, per offer), evasion_per_offer (replacements that raise the
visible score), replacement_per_offer, organization_profit_per_offer, buyer_payoff_per_offer, welfare_per_offer.
null means undefined, not zero. The same seed gives designs with the same number of workers the same random shocks."""


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False)


def design(d):
    if not isinstance(d, dict) or not set(d) <= {"institution", *NUMBERS}:
        raise ValueError("a design has an institution and only the listed settings")
    if not isinstance(d.get("institution"), str) or d["institution"] not in INSTITUTIONS:
        raise ValueError("institution must be C1, C2, C3, C4 or C5")
    out = dict(institution=d["institution"])
    for name, (kind, low, high, default) in NUMBERS.items():
        v = d.get(name, default)
        if type(v) not in ((int,) if kind is int else (int, float)) or not math.isfinite(v) or not low <= v <= high:
            raise ValueError(f"{name} must be {'an integer' if kind is int else 'a number'} from {low:g} to {high:g}")
        out[name] = v if kind is int else round(float(v), 4) + 0.
    if out["institution"] != "C5":
        out["organization_weight"] = NUMBERS["organization_weight"][3]      # has no effect elsewhere
    return out


def validate(spec, seeds=OWN_SEEDS):
    """The canonical experiment, or ValueError. ``seeds`` is the range this caller may use."""
    if not isinstance(spec, dict) or not {"designs", "seeds"} <= set(spec) <= {"primitive", "designs", "seeds", "rounds"}:
        raise ValueError("an experiment has designs, seeds and optionally rounds")
    if spec.get("primitive", PRIMITIVE) != PRIMITIVE:
        raise ValueError(f"only {PRIMITIVE} can run here")
    ds, ss, rounds = spec["designs"], spec["seeds"], spec.get("rounds", 100)
    if not isinstance(ds, list) or not 1 <= len(ds) <= 4:
        raise ValueError("give 1 to 4 designs")
    ds = sorted((design(d) for d in ds), key=canonical)
    if len({canonical(d) for d in ds}) != len(ds):
        raise ValueError("two designs are the same")
    if not isinstance(ss, list) or not 1 <= len(ss) <= 4 or any(type(s) is not int or s not in seeds for s in ss) \
            or len(set(ss)) != len(ss):
        raise ValueError(f"give 1 to 4 different integer seeds from {seeds.start} to {seeds.stop - 1}")
    if type(rounds) is not int or not 40 <= rounds <= 200:
        raise ValueError("rounds must be an integer from 40 to 200")
    if len(ds) * len(ss) * rounds > MAX_WORK:
        raise ValueError(f"designs x seeds x rounds must be at most {MAX_WORK}")
    return dict(primitive=PRIMITIVE, designs=ds, seeds=sorted(ss), rounds=rounds)


def replication(spec, number):
    """The same designs on seeds the requester could not choose. ``number`` counts earlier replications."""
    spec = validate(spec, range(0, HARNESS_SEEDS.stop))
    base = canonical([spec["designs"], spec["rounds"], number])
    n = min(4, MAX_WORK // (len(spec["designs"]) * spec["rounds"]))
    picked, i = [], 0
    while len(picked) < n:
        s = HARNESS_SEEDS.start + int(sha256(f"{base}|{i}".encode()).hexdigest(), 16) % len(HARNESS_SEEDS)
        i += 1
        if s not in picked:
            picked.append(s)
    return validate(dict(spec, seeds=picked), HARNESS_SEEDS)


def simulate(d, seed, rounds):
    from agentonomics.economics import EconomicParameters
    from agentonomics.planning import PlanningParameters
    from agentonomics.randomness import EventRandomness
    from agentonomics.reputation import Institution, ReputationParameters
    from agentonomics.runner import initialize_market
    from agentonomics.secondary import topology
    from agentonomics.secondary_aggregation import aggregate
    from agentonomics.streaming import OptimizedSimulationRunner
    settings = PlanningParameters(Institution(d["institution"]), True, horizon=d["horizon"], discount=d["discount"],
                                  migration=d["migration"], involuntary_replacement=d["turnover"],
                                  experimentation=d["epsilon"], report_error=d["report_error"])
    economics = EconomicParameters(delivery_cost=d["delivery_cost"], voluntary_replacement_cost=d["replacement_cost"])
    reputation = ReputationParameters(d["prior_good"], d["prior_bad"], d["organization_weight"])
    schedules, source = topology(d["workers"]), EventRandomness(NAMESPACE, seed)
    runner = OptimizedSimulationRunner(settings, schedules, source, economics, reputation)
    result = runner.run(initialize_market(schedules, ("left", "right"), source), rounds)
    summary = aggregate(result.opportunities, tuple(s.organization_id for s in schedules),
                        experimentation=d["epsilon"], economics=economics, rounds=rounds, transient=TRANSIENT)
    return summary["primary"]["metrics"], summary["audit"]["draw_sha256"]


def evaluate(spec):
    spec = validate(spec, range(0, HARNESS_SEEDS.stop))
    rows, draws = [], {}
    for d in spec["designs"]:
        per_seed = []
        for seed in spec["seeds"]:
            m, sha = simulate(d, seed, spec["rounds"])
            if draws.setdefault((d["workers"], seed), sha) != sha:
                raise RuntimeError("designs on one seed did not get the same random shocks")
            per_seed.append({name: None if m[key] is None else round(m[key], 6) for key, name in METRICS.items()})
        mean = {}
        for name in METRICS.values():
            known = [r[name] for r in per_seed if r[name] is not None]
            mean[name] = round(sum(known) / len(known), 6) if known else None
        rows.append(dict(design=d, mean=mean, per_seed=per_seed))
    measured = dict(spec=spec, namespace=NAMESPACE, measured_rounds=[TRANSIENT + 1, spec["rounds"]], results=rows,
                    draws=[dict(workers=w, seed=s, sha256=sha) for (w, s), sha in sorted(draws.items())])
    return dict(measured, artifact=sha256(canonical([version(), measured]).encode()).hexdigest())


def version():
    """This file and every simulator file it can import."""
    files = [Path(__file__), *sorted((ROOT / "agentonomics").glob("*.py"))]
    return sha256(b"".join(sha256(p.read_bytes()).digest() for p in files)).hexdigest()


def isolated(spec):
    boot = ("import sys,runpy;sys.path.insert(0,sys.argv[1]);"
            "runpy.run_module('continuous_swarm.market_lab',run_name='__main__')")
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as cwd:
        done = subprocess.run([sys.executable, "-IB", "-c", boot, str(ROOT)], cwd=cwd, env={}, capture_output=True, text=True,
                              input=canonical(validate(spec, range(0, HARNESS_SEEDS.stop))), timeout=WALL_SECONDS)
    if done.returncode:
        raise RuntimeError(f"experiment worker exited {done.returncode}")
    out = json.loads(done.stdout)
    out["compute"]["wall_seconds"] = round(time.monotonic() - started, 3)
    return out


if __name__ == "__main__":
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS + 1))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    begun = time.process_time()
    answer = evaluate(json.loads(sys.stdin.read(8192)))
    print(canonical(dict(answer, compute=dict(cpu_seconds=round(time.process_time() - begun, 3)))))
