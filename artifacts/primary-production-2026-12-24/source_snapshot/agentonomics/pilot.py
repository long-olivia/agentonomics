"""Registered Stage 5 feasibility workload; never a production launcher.

SPECIFICATION.md §11, A17/A26/A28, P11-C. Economic settings and seeds are
fixed by the approved design. Instrumentation is local to isolated workers.
"""

import argparse
from dataclasses import asdict, dataclass, replace
import cProfile
import ctypes
import gzip
from hashlib import sha256
from importlib.metadata import version
from itertools import product
import json
import math
import os
from pathlib import Path
import platform
import pstats
import resource
import subprocess
import sys
import time
import traceback

from .economics import EconomicParameters
from .planning import OrganizationalPlanner, PlanningParameters
from .policies import Policy
from .randomness import EventRandomness
from .reputation import Institution
from .runner import OrganizationSchedule, SimulationRunner, initialize_market


SECONDS = 20 * 60
MEMORY_BYTES = 2 * 1024**3
MEMORY_RESERVE = 128 * 1024**2
POLL_SECONDS = .05


@dataclass(frozen=True)
class Probe:
    institution: str
    organizations: int
    rounds: int
    horizon: int
    migration: float
    turnover: float
    reset: bool
    epsilon: float
    seed: int

    @property
    def identifier(self):
        return sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:16]


def registered_probes():
    """240 main runs plus 66 new scaling runs; six overlap entries reused."""
    main = [Probe(i.value, 2, 20, 3, mu, r, z, e, seed)
            for i, mu, r, z, e, seed in product(Institution, (0, .25), (0, .1),
                                              (False, True), (0, .05), range(3))]
    scaling = [Probe(i.value, o, t, h, .25, .1, True, .05, seed)
               for h, o, t, i, seed in product((1, 3, 5), (2, 20), (20, 50),
                                              (Institution.LOCAL_AGENT, Institution.COMBINED), range(3))]
    unique = dict.fromkeys(main + scaling)
    return tuple(unique), tuple(main), tuple(scaling)


def execution_plan():
    unique, main, scaling = registered_probes()
    jobs = []
    def add(probe, kind="measurement", policy=Policy.OPTIMIZER, **extra):
        jobs.append({"id": f"{len(jobs):03d}-{kind}-{probe.identifier}",
                     "probe": asdict(probe), "kind": kind, "policy": policy.value, **extra})
    for probe in main:
        add(probe)
    # Diagnostics repeat existing configurations; they are not extra design cells.
    for policy, epsilon in product(tuple(Policy)[1:], (0, .05)):
        add(Probe("C1", 2, 20, 3, .25, .1, False, epsilon, 0), "control", policy)
    for institution, epsilon in product(Institution, (0, .05)):
        add(Probe(institution.value, 2, 20, 3, .25, .1, True, epsilon, 0), "replay")
    add(Probe("C5", 2, 20, 3, .25, .1, True, .05, 0), "profile")
    for probe in unique:
        if probe not in set(main):
            add(probe)
    for institution in ("C2", "C5"):
        add(Probe(institution, 2, 20, 5, .25, .1, True, .05, 0), "replay")
    return jobs


def write_json(path, data):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
    temporary.replace(path)


def memory_usage(pid):
    """Current RSS and footprint bytes; macOS layout verified in SDK headers.

    rusage_info_v2 ri_resident_size/ri_phys_footprint are byte offsets 64/72.
    Reading our own/child rusage works without spawning ps or privileged tools.
    """
    if sys.platform == "darwin":
        library = _libproc()
        buffer = ctypes.create_string_buffer(512)
        if library.proc_pid_rusage(pid, 2, ctypes.byref(buffer)) != 0:
            raise ProcessLookupError(pid)
        return (ctypes.c_uint64.from_buffer(buffer, 64).value,
                ctypes.c_uint64.from_buffer(buffer, 72).value)
    if sys.platform.startswith("linux"):
        fields = {}
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith(("VmRSS:", "VmHWM:")):
                fields[line.split(":")[0]] = int(line.split()[1]) * 1024
        return fields["VmRSS"], fields["VmRSS"]
    raise RuntimeError("pilot memory guard supports macOS and Linux only")


_LIBPROC = None


def _libproc():
    global _LIBPROC
    if _LIBPROC is None:
        _LIBPROC = ctypes.CDLL("/usr/lib/libproc.dylib")
    return _LIBPROC


def high_water_rss():
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value if sys.platform == "darwin" else value * 1024


def canonical_digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check_economic_invariants(result):
    """Correctness assertions only; no treatment-effect estimation/selection."""
    economics = result.manifest.economics
    reports = result.final_state.ledger.committed
    by_id = {report.transaction_id: report for report in reports}
    assert len(by_id) == len(reports) == sum(log.funded for log in result.opportunities)
    for log in result.opportunities:
        expected = ((economics.service_value - economics.delivery_cost) if log.actual_delivery else 0)
        expected -= economics.voluntary_replacement_cost if log.voluntary_replacement else 0
        assert math.isclose(log.welfare, expected, abs_tol=1e-10)
        assert math.isclose(log.buyer_payoff + log.organization_payoff, expected, abs_tol=1e-10)
        assert log.welfare <= economics.service_value - economics.delivery_cost + 1e-10
        assert log.settlement.buyer_transfer + log.settlement.organization_transfer == 0
        assert log.buyer_harm == int(log.funded and not log.actual_delivery)
        assert log.settlement.replacement_cost == (economics.voluntary_replacement_cost if log.voluntary_replacement else 0)
        if log.funded:
            report = by_id[log.transaction_id]
            assert (report.success, report.agent_id, report.marketplace_id, report.round_number) == (
                log.reported_feedback, log.agent_after, log.market_after, log.key.opportunity)
        else:
            assert log.actual_delivery is log.reported_feedback is log.transaction_id is None
    assert not result.final_state.ledger.pending
    for row in result.rounds:
        assert row.committed_after == row.committed_before + row.pending_at_commit
        assert row.pending_at_commit == len(row.transaction_ids)
    if result.manifest.policy is not Policy.OPTIMIZER:
        # C1 control validations have fixed known outcomes, even with turnover.
        deliver = result.manifest.policy is Policy.ALWAYS_DELIVER
        assert result.manifest.settings.institution is Institution.NONE
        for log in result.opportunities:
            assert log.funded and log.actual_delivery is deliver
            assert not log.voluntary_replacement
            assert math.isclose(log.welfare, 1.6 if deliver else 0, abs_tol=1e-10)
            assert math.isclose(log.organization_payoff, .6 if deliver else 1, abs_tol=1e-10)


class Instrumentation:
    """Observation-only wrappers; no pruning, alternate actions, or cache changes."""

    def __init__(self, directory):
        self.directory = directory
        self.stats = {}
        self.root_rows = []
        self.shadow = None
        self.shadow_seconds = 0.0
        self.total_expansions = 0
        self.original_expand = OrganizationalPlanner._solve_uncached
        self.original_solve = OrganizationalPlanner.solve
        self.file = (directory / "decisions.jsonl").open("w")

    def entry(self, planner):
        return self.stats.setdefault(id(planner), {"expansions": 0, "states": set(), "seconds": 0.0})

    def install(self):
        metrics = self
        def expand(planner, state, horizon):
            entry = metrics.entry(planner)
            entry["expansions"] += 1
            entry["states"].add(state)
            metrics.total_expansions += 1
            if metrics.total_expansions % 4096 == 0:
                write_json(metrics.directory / "expansion_progress.json", {
                    "total_expansions": metrics.total_expansions,
                    "active_planner_horizon": planner.parameters.horizon,
                    "active_planner_expansions": entry["expansions"],
                    "distinct_states": len(entry["states"]),
                    "cache": planner.cache_info()._asdict(),
                    "peak_rss_bytes": high_water_rss()})
            return metrics.original_expand(planner, state, horizon)
        def solve(planner, state):
            before = planner.cache_info()
            start = time.perf_counter()
            decision = metrics.original_solve(planner, state)
            elapsed = time.perf_counter() - start
            after = planner.cache_info()
            metrics.entry(planner)["seconds"] += elapsed
            row = {"decision": len(metrics.root_rows), "horizon": planner.parameters.horizon,
                   "seconds": elapsed, "cache_hits": after.hits - before.hits,
                   "state_depth_expansions": after.misses - before.misses,
                   "cache_entries": after.currsize,
                   "distinct_states": len(metrics.entry(planner)["states"]),
                   "organization_evidence": state.organization.successes + state.organization.failures,
                   "peak_rss_bytes": high_water_rss()}
            if metrics.shadow is not None:
                start_shadow = time.perf_counter()
                shadow = metrics.original_solve(metrics.shadow, state)
                shadow_seconds = time.perf_counter() - start_shadow
                metrics.shadow_seconds += shadow_seconds
                row.update({"shadow_h3_seconds": shadow_seconds,
                            "h5_minus_h3_value": decision.value - shadow.value,
                            "h3_h5_action_difference": (decision.voluntary_replacement, decision.delivery_if_funded)
                            != (shadow.voluntary_replacement, shadow.delivery_if_funded)})
            metrics.root_rows.append(row)
            metrics.file.write(json.dumps(row, sort_keys=True) + "\n")
            metrics.file.flush()
            return decision
        OrganizationalPlanner._solve_uncached = expand
        OrganizationalPlanner.solve = solve

    def close(self):
        OrganizationalPlanner._solve_uncached = self.original_expand
        OrganizationalPlanner.solve = self.original_solve
        self.file.close()


def execute_worker(job, directory):
    directory = Path(directory)
    probe = Probe(**job["probe"])
    assert probe.seed in (0, 1, 2), "pilot namespace/seed restriction"
    settings = PlanningParameters(Institution(probe.institution), probe.reset,
                                  horizon=probe.horizon, migration=probe.migration,
                                  involuntary_replacement=probe.turnover, experimentation=probe.epsilon)
    source = EventRandomness("pilot", probe.seed)
    schedules = tuple(OrganizationSchedule(f"org-{i}", f"principal-{i}",
                                           (f"slot-{i}-1", f"slot-{i}-2"))
                      for i in range(1, probe.organizations + 1))
    instrument = Instrumentation(directory)
    instrument.install()
    start = time.perf_counter()
    profiler = cProfile.Profile() if job["kind"] == "profile" else None
    try:
        initial = initialize_market(schedules, ("left", "right"), source)
        runner = SimulationRunner(settings, schedules, source, policy=Policy(job["policy"]))
        if probe.horizon == 5:
            instrument.shadow = OrganizationalPlanner(replace(settings, horizon=3))
        if profiler:
            profiler.enable()
        result = runner.run(initial, probe.rounds)
        if profiler:
            profiler.disable()
        run_seconds = time.perf_counter() - start
        start_check = time.perf_counter()
        check_economic_invariants(result)
        validation_seconds = time.perf_counter() - start_check
        cache = runner._planner.cache_info()
        metrics = instrument.entry(runner._planner)
        assert metrics["expansions"] == cache.misses == cache.currsize
        prefix = [asdict(log.draws) | {"key": asdict(log.key)} for log in result.opportunities
                  if log.key.latent_organization in ("principal-1", "principal-2") and log.key.opportunity <= 20]
        initial_prefix = [asdict(item) for item in initial.workers if item.organization_id in ("org-1", "org-2")]
        encoded = json.dumps(asdict(result), sort_keys=True, separators=(",", ":")).encode()
        (directory / "run.json.gz").write_bytes(gzip.compress(encoded, mtime=0))
        if profiler:
            profiler.dump_stats(directory / "profile.pstats")
            statistics = pstats.Stats(profiler)
            functions = [{"file": key[0], "line": key[1], "function": key[2],
                          "primitive_calls": value[0], "calls": value[1],
                          "self_seconds": value[2], "cumulative_seconds": value[3]}
                         for key, value in statistics.stats.items()]
            write_json(directory / "profile.json", sorted(functions, key=lambda item: item["cumulative_seconds"], reverse=True))
        summary = {"status": "complete", "job": job, "run_seconds": run_seconds,
                   "main_run_seconds_excluding_shadow": run_seconds - instrument.shadow_seconds,
                   "shadow_h3_seconds": instrument.shadow_seconds,
                   "validation_seconds": validation_seconds,
                   "worker_total_seconds": time.perf_counter() - start,
                   "peak_rss_bytes": high_water_rss(), "current_memory_bytes": memory_usage(os.getpid()),
                   "cache": cache._asdict(), "state_depth_expansions": metrics["expansions"],
                   "distinct_compact_states": len(metrics["states"]), "planner_seconds": metrics["seconds"],
                   "opportunities": len(result.opportunities), "reports": len(result.final_state.ledger.committed),
                   "raw_json_bytes": len(encoded), "gzip_bytes": (directory / "run.json.gz").stat().st_size,
                   "outcome_digest": sha256(encoded).hexdigest(),
                   "paired_prefix_draw_digest": canonical_digest(prefix),
                   "initial_prefix_digest": canonical_digest(initial_prefix),
                   "invariants_passed": True,
                   "h3_h5_same_state_comparisons": len(instrument.root_rows) if probe.horizon == 5 else 0,
                   "h3_h5_action_differences": sum(row.get("h3_h5_action_difference", False) for row in instrument.root_rows),
                   "h3_h5_value_gap_max": max((row.get("h5_minus_h3_value", 0) for row in instrument.root_rows), default=0)}
        write_json(directory / "summary.json", summary)
        return summary
    finally:
        instrument.close()


def stop_child(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=1)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=1)


def budget_stop(elapsed, memory_bytes):
    if elapsed >= SECONDS - 2:
        return "wall_time_safety_guard"
    if memory_bytes >= MEMORY_BYTES - MEMORY_RESERVE:
        return "memory_safety_guard"
    return None


def run_pilot(output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    root = Path(__file__).resolve().parents[1]
    jobs = execution_plan()
    unique, main, scaling = registered_probes()
    source_files = [*root.glob("agentonomics/*.py"), *root.glob("tests/*.py"),
                    root / "pyproject.toml", root / "SPECIFICATION.md", root / "ASSUMPTIONS.md"]
    hashes = {}
    for path in source_files:
        relative = path.relative_to(root)
        data = path.read_bytes()
        hashes[str(relative)] = sha256(data).hexdigest()
        destination = output / "source_snapshot" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    manifest = {"protocol": "SPECIFICATION.md §11 / P11-C", "unique_runs": len(unique),
                "main_runs": len(main), "scaling_entries": len(scaling), "overlaps_reused": 6,
                "jobs": jobs, "namespace": "pilot", "seed_inputs": [0, 1, 2],
                "budget_seconds": SECONDS, "budget_bytes": MEMORY_BYTES,
                "memory_reserve_bytes": MEMORY_RESERVE, "poll_seconds": POLL_SECONDS,
                "python": sys.version, "platform": platform.platform(), "cpu_count": os.cpu_count(),
                "pytest": version("pytest"), "generator": EventRandomness.VERSION,
                "source_hashes": hashes, "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "instrumentation": "cache-miss/state set accounting; per-decision timers; fresh process per run; shadow H3 on H5 roots",
                "production_sizes_frozen": False}
    write_json(output / "manifest.json", manifest)
    with (output / "preflight_tests.txt").open("w") as log:
        tested = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=root, stdout=log, stderr=subprocess.STDOUT)
    if tested.returncode:
        write_json(output / "summary.json", {"status": "preflight_failed", "returncode": tested.returncode})
        return 1
    print("Preflight validation passed; 306 unique registered runs, 21 diagnostic executions.", flush=True)
    memory_usage(os.getpid())  # Fail closed before launching any probe if unavailable.
    completed, records, baseline, paired = 0, [], {}, {}
    peak_total_rss = peak_total_footprint = 0
    stop_reason = None
    progress_path = output / "jobs.jsonl"
    child = None
    try:
        with progress_path.open("w") as progress:
            for job in jobs:
                stop_reason = budget_stop(time.perf_counter() - start, max(memory_usage(os.getpid())))
                if stop_reason:
                    break
                directory = output / "jobs" / job["id"]
                directory.mkdir(parents=True)
                write_json(directory / "job.json", job)
                wall_start = time.perf_counter()
                with (directory / "worker.txt").open("w") as worker_log:
                    child = subprocess.Popen([sys.executable, "-m", "agentonomics.pilot", "--worker", str(directory)],
                                             cwd=root, stdout=worker_log, stderr=subprocess.STDOUT)
                    last_heartbeat = time.perf_counter()
                    job_rss = job_footprint = 0
                    while child.poll() is None:
                        stop_reason = budget_stop(time.perf_counter() - start, 0)
                        if stop_reason:
                            stop_child(child)
                            break
                        try:
                            own = memory_usage(os.getpid())
                            worker = memory_usage(child.pid)
                        except ProcessLookupError:
                            if child.poll() is not None:
                                break
                            stop_reason = "memory_monitor_unavailable"
                            stop_child(child)
                            break
                        rss, footprint = own[0] + worker[0], own[1] + worker[1]
                        job_rss, job_footprint = max(job_rss, rss), max(job_footprint, footprint)
                        peak_total_rss = max(peak_total_rss, rss)
                        peak_total_footprint = max(peak_total_footprint, footprint)
                        stop_reason = budget_stop(time.perf_counter() - start, max(rss, footprint))
                        if stop_reason:
                            stop_child(child)
                            break
                        if time.perf_counter() - last_heartbeat > 30:
                            print(f"Running {job['id']}: {time.perf_counter()-wall_start:.1f}s; aggregate RSS {rss/1024**2:.1f} MiB", flush=True)
                            last_heartbeat = time.perf_counter()
                        time.sleep(POLL_SECONDS)
                    returncode = child.wait()
                result_path = directory / "summary.json"
                record = json.loads(result_path.read_text()) if result_path.exists() else {
                    "status": "incomplete", "job": job, "returncode": returncode,
                    "reason": stop_reason or "worker_failed"}
                record.update({"process_wall_seconds": time.perf_counter() - wall_start,
                               "sampled_aggregate_peak_rss": job_rss,
                               "sampled_aggregate_peak_footprint": job_footprint})
                if record.get("peak_rss_bytes"):
                    record["sum_process_peak_rss_upper_bound"] = record["peak_rss_bytes"] + high_water_rss()
                    if record["sum_process_peak_rss_upper_bound"] > MEMORY_BYTES:
                        stop_reason = "recorded_peak_upper_bound_exceeds_ceiling"
                if record.get("status") == "complete":
                    probe = Probe(**job["probe"])
                    pair_key = probe.seed
                    digest_pair = (record["paired_prefix_draw_digest"], record["initial_prefix_digest"])
                    assert paired.setdefault(pair_key, digest_pair) == digest_pair, "condition/population/length coupling failure"
                    if job["kind"] == "measurement":
                        baseline[probe] = record["outcome_digest"]
                    elif job["kind"] in ("replay", "profile"):
                        assert baseline[probe] == record["outcome_digest"], "deterministic replay failure"
                    completed += 1
                records.append(record)
                progress.write(json.dumps(record, sort_keys=True) + "\n")
                progress.flush()
                print(f"{len(records)}/{len(jobs)} {job['id']} {record['status']} {record['process_wall_seconds']:.2f}s", flush=True)
                if stop_reason or record.get("status") != "complete":
                    stop_reason = stop_reason or "worker_failed"
                    break
            assert len(set(paired.values())) == len(paired), "replication stream domain collision"
    except BaseException as exc:
        stop_reason = f"controller_failure:{type(exc).__name__}:{exc}"
        if child is not None:
            stop_child(child)
        (output / "controller_error.txt").write_text(traceback.format_exc())
    finally:
        if child is not None:
            stop_child(child)
        completed_ids = {record["job"]["id"] for record in records if record.get("status") == "complete"}
        summary = {"status": "complete" if len(completed_ids) == len(jobs) else "incomplete",
                   "stop_reason": stop_reason, "elapsed_seconds": time.perf_counter() - start,
                   "completed_jobs": len(completed_ids), "planned_jobs": len(jobs),
                   "completed_registered_runs": sum(record.get("status") == "complete" and record["job"]["kind"] == "measurement" for record in records),
                   "registered_runs": len(unique), "main_registered_runs": len(main),
                   "sampled_aggregate_peak_rss_bytes": peak_total_rss,
                   "sampled_aggregate_peak_footprint_bytes": peak_total_footprint,
                   "paired_randomness_checks_passed": len(paired) == 3 and not (stop_reason or "").startswith("controller_failure"),
                   "incomplete_job_ids": [job["id"] for job in jobs if job["id"] not in completed_ids],
                   "production_executed": False, "production_sizes_frozen": False}
        write_json(output / "summary.json", summary)
    print(json.dumps(summary, sort_keys=True), flush=True)
    return 0 if summary["status"] == "complete" else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        job = json.loads((args.worker / "job.json").read_text())
        try:
            execute_worker(job, args.worker)
        except BaseException:
            (args.worker / "error.txt").write_text(traceback.format_exc())
            raise
        return 0
    if not args.output:
        parser.error("--output is required; no production mode exists")
    return run_pilot(args.output)


if __name__ == "__main__":
    raise SystemExit(main())
