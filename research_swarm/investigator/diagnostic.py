"""The only executable primitive in this increment. All inputs are data."""
from hashlib import sha256
import json
import subprocess
import sys
import tempfile
import time

from agentonomics.stress_analysis import aggregate
from research_swarm.evaluator import Design, NAMESPACE, ROUND_COUNT, trajectory
from research_swarm.store import ROOT

PRIMITIVE = "paired_reset_v1"
METRICS = ("Q", "buyer_harm", "combined_evasion", "welfare")
CONTRACT = """paired_reset_v1 accepts control and treatment, each {institution:C1..C5,
epsilon:0 or 0.05,K:0,.05,.1,.2,.35,.5,.75 or 1}, and seeds (1-4 distinct integers 0..9999).
Measures treatment minus control on offers 5-16. Same seed means shared shocks.
C1 hides records; C2 local worker; C3 portable worker; C4 portable organization; C5 mixed.
Q is delivery/offer; harm is funded nondelivery/offer; evasion is score-improving replacement."""


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False)


def digest(obj):
    return sha256(canonical(obj).encode()).hexdigest()


def validate(spec):
    if not isinstance(spec, dict) or set(spec) != {"primitive", "control", "treatment", "seeds"} or spec["primitive"] != PRIMITIVE:
        raise ValueError("unsupported experiment; propose a primitive for independent validation")
    out = {"primitive": PRIMITIVE}
    for key in ("control", "treatment"):
        d = spec[key]
        if not isinstance(d, dict) or set(d) != {"institution", "epsilon", "K"}:
            raise ValueError("invalid design fields")
        checked = Design("organization", **d)
        out[key] = dict(institution=checked.institution, epsilon=float(checked.epsilon) or 0.,
                        K=float(checked.K) or 0.)
    seeds = spec["seeds"]
    if not isinstance(seeds, list) or not 1 <= len(seeds) <= 4 or any(type(n) != int or not 0 <= n < 10000 for n in seeds):
        raise ValueError("invalid paired seeds")
    if len(set(seeds)) != len(seeds) or out["control"] == out["treatment"]:
        raise ValueError("comparison needs distinct designs and unique seeds")
    return dict(out, seeds=sorted(seeds))


def evaluate(spec):
    spec = validate(spec)
    pairs = []
    for seed in spec["seeds"]:
        pair = {"seed": seed}
        for key in ("control", "treatment"):
            design = Design("organization", **spec[key])
            result = aggregate(trajectory(design, seed), 1, ROUND_COUNT, {"screen": (5, ROUND_COUNT)})
            draws = result["audit"]["draw_sha256"]
            if "draws" in pair and pair["draws"] != draws:
                raise RuntimeError("paired shock mismatch")
            pair["draws"] = draws
            pair[key] = {k: result["screen"]["metrics"][k] for k in METRICS}
        pair["difference"] = {k: pair["treatment"][k] - pair["control"][k] for k in METRICS}
        pairs.append(pair)
    return dict(spec=spec, namespace=NAMESPACE, offers=[5, ROUND_COUNT], pairs=pairs,
                mean_difference={k:sum(p["difference"][k] for p in pairs)/len(pairs) for k in METRICS})


def receipt(result, version):
    """Map this primitive's measurements to stable artifacts and dependency roots."""
    measurement={key:value for key,value in result.items() if key!="compute"}
    measurement["evaluator"]=version
    roots=[]
    for pair in result["pairs"]:
        roots.append("shock:"+result["namespace"]+":"+pair["draws"])
        for side in ("control","treatment"):
            roots.append("trajectory:"+digest([version,result["namespace"],result["spec"][side],
                                               pair["seed"],pair["draws"]]))
    return dict(result,evaluator=version,artifact=digest(measurement)),roots


def brief(data):
    return {key:data[key] for key in ("spec","mean_difference","artifact","namespace","offers")}


def isolated(spec):
    # Only this fixed, repository-owned module is executable. No inherited credentials.
    boot = ("import sys,runpy;sys.path.insert(0,sys.argv[1]);"
            "runpy.run_module('research_swarm.investigator.diagnostic',run_name='__main__')")
    started=time.monotonic()
    with tempfile.TemporaryDirectory() as cwd:
        run = subprocess.run([sys.executable, "-IB", "-c", boot, str(ROOT)], cwd=cwd, env={},
                             input=canonical(validate(spec)), capture_output=True, text=True, timeout=30)
    if run.returncode:
        raise RuntimeError(f"diagnostic worker exited {run.returncode}")
    result=json.loads(run.stdout)
    result["compute"]["wall_seconds"]=time.monotonic()-started
    return result


if __name__ == "__main__":
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    started=time.process_time()
    result=evaluate(json.loads(sys.stdin.read(4096)))
    result["compute"]={"cpu_seconds":time.process_time()-started,"offers":2*ROUND_COUNT*len(result["pairs"])}
    print(canonical(result))
