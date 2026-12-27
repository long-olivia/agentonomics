import json
import subprocess
import sys

import pytest

from continuous_swarm import market_lab as lab

SPEC = dict(designs=[dict(institution="C4"), dict(institution="C2", epsilon=.05)], seeds=[2, 1], rounds=40)


def test_equal_requests_become_one_experiment():
    a = lab.validate(SPEC)
    b = lab.validate(dict(primitive=lab.PRIMITIVE, rounds=40, seeds=[1, 2], designs=[
        dict(institution="C2", epsilon=.05, horizon=3), dict(institution="C4", epsilon=0, organization_weight=.9)]))
    assert a == b and lab.validate(a) == a
    assert lab.validate(dict(designs=[dict(institution="C1")], seeds=[0]))["rounds"] == 100


@pytest.mark.parametrize("change", [
    dict(seeds=[]), dict(seeds=[1, 1]), dict(seeds=[10_000]), dict(seeds=[10_050]), dict(seeds=[20_001]), dict(seeds=[-1]), dict(seeds=[True]),
    dict(seeds=["1"]), dict(rounds=39), dict(rounds=201), dict(rounds=100.0), dict(designs=[]), dict(code="print(1)"),
    dict(primitive="paired_reset_v1"), dict(designs=[dict(institution="C6")]), dict(designs=[dict(institution=["C1"])]),
    dict(designs=[dict(institution="C1", horizon=6)]), dict(designs=[dict(institution="C1", horizon=2.0)]),
    dict(designs=[dict(institution="C1", epsilon=float("nan"))]), dict(designs=[dict(institution="C1", epsilon="0")]),
    dict(designs=[dict(institution="C1", epsilon=True)]), dict(designs=[dict(institution="C1", path="/etc")]),
    dict(designs=[dict(institution="C1")] * 2), dict(designs=[dict(institution=f"C{i}") for i in range(1, 6)]),
    dict(designs=[dict(institution=f"C{i}") for i in range(1, 5)], seeds=[1, 2, 3], rounds=100)])
def test_bad_input_is_refused(change):
    with pytest.raises(ValueError):
        lab.validate({**SPEC, **change})


def test_replication_uses_seeds_nobody_chose():
    a, b = lab.replication(lab.validate(SPEC), 0), lab.replication(lab.validate(SPEC), 1)
    assert a == lab.replication(lab.validate(SPEC), 0) and a["seeds"] != b["seeds"] and a["designs"] == lab.validate(SPEC)["designs"]
    assert all(s in lab.HARNESS_SEEDS for s in a["seeds"] + b["seeds"])
    assert not set(range(10_000, 10_100)) & (set(lab.OWN_SEEDS) | set(lab.HARNESS_SEEDS))
    with pytest.raises(ValueError):
        lab.validate(a)                         # an agent cannot ask for them directly


def test_matches_the_frozen_streaming_runner(tmp_path):
    """The reference is the runner behind the frozen campaigns, read back from its own transcript."""
    from agentonomics.economics import EconomicParameters
    from agentonomics.planning import PlanningParameters
    from agentonomics.randomness import EventRandomness
    from agentonomics.reputation import Institution, ReputationParameters
    from agentonomics.runner import initialize_market
    from agentonomics.secondary import topology
    from agentonomics.secondary_aggregation import aggregate
    from agentonomics.streaming import StreamingRunner, iter_logs
    d = lab.design(dict(institution="C5", epsilon=.05, organization_weight=.3, report_error=.1, replacement_cost=.23, horizon=2,
                        migration=.4, turnover=.2, prior_good=2))
    schedules, source = topology(2), EventRandomness(lab.NAMESPACE, 7)
    economics = EconomicParameters(delivery_cost=.4, voluntary_replacement_cost=.23)
    runner = StreamingRunner(PlanningParameters(Institution("C5"), True, horizon=2, discount=.95, migration=.4,
                             involuntary_replacement=.2, experimentation=.05, report_error=.1), schedules, source, economics,
                             ReputationParameters(2., 1., .3))
    runner.run_to_disk(initialize_market(schedules, ("left", "right"), source), 40, tmp_path / "x.gz")
    want = aggregate(iter_logs(tmp_path / "x.gz"), tuple(s.organization_id for s in schedules), experimentation=.05,
                     economics=economics, rounds=40, transient=lab.TRANSIENT)
    got, draws = lab.simulate(d, 7, 40)
    assert got == want["primary"]["metrics"] and draws == want["audit"]["draw_sha256"] and 0 < got["Q"] < 1


def test_isolated_run_is_reproducible_and_paired(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "should-not-be-inherited")
    a, b = lab.isolated(SPEC), lab.isolated(SPEC)
    a.pop("compute"), b.pop("compute")
    assert a == b and a["artifact"] == lab.evaluate(SPEC)["artifact"] and len(a["draws"]) == 2      # both designs share each seed
    assert a["results"][0]["mean"].keys() == set(lab.METRICS.values())


def test_undefined_results_stay_null():
    r = lab.evaluate(dict(designs=[dict(institution="C4", horizon=1)], seeds=[1], rounds=40))["results"][0]
    assert r["mean"]["participation"] == 0 and r["mean"]["delivery_given_trade"] is None


def worker(code):
    """The real worker with its limits, given one line that misbehaves instead of an experiment."""
    boot = ("import sys,runpy;sys.path.insert(0,sys.argv[1]);import json;import continuous_swarm.market_lab;"
            "src=open(continuous_swarm.market_lab.__file__).read().split('if __name__')[1].split('begun =')[0];"
            f"exec('if __name__'+src.replace('CPU_SECONDS','continuous_swarm.market_lab.CPU_SECONDS'));{code}")
    return subprocess.run([sys.executable, "-IB", "-c", boot, str(lab.ROOT)], env={}, capture_output=True, text=True, timeout=30)


def test_worker_limits_hold(tmp_path):
    r = worker("print(json.dumps([resource.getrlimit(resource.RLIMIT_CPU),resource.getrlimit(resource.RLIMIT_FSIZE)]))")
    assert json.loads(r.stdout) == [[60, 61], [0, 0]]
    target = tmp_path / "written"
    refused = worker(f"f=open({str(target)!r},'w');f.write('x'*10);f.flush()")
    assert refused.returncode != 0 and "File too large" in refused.stderr and not target.read_bytes()


def test_worker_inherits_no_environment(monkeypatch):
    seen = {}

    def fake(args, **kw):
        seen.update(kw)
        raise TimeoutError
    monkeypatch.setattr(lab.subprocess, "run", fake)
    with pytest.raises(TimeoutError):
        lab.isolated(SPEC)
    assert seen["env"] == {} and seen["timeout"] == 90
