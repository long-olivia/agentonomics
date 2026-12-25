"""Cold-process paired benchmark on the existing 72 registered scaling entries.

No production design is executed. Original planning.py/runner.py are untouched.
Each probe runs reference, optimized/reference-storage, and optimized/streaming.
"""

import argparse
from dataclasses import asdict
import gzip
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

from .pilot import Probe, budget_stop, high_water_rss, memory_usage, registered_probes, stop_child, write_json
from .planning import PlanningParameters
from .randomness import EventRandomness
from .reputation import Institution
from .runner import OrganizationSchedule, SimulationRunner, initialize_market
from .streaming import OptimizedSimulationRunner, StreamingRunner, StorageBudget, iter_logs, materialize_reference


def compare_logs(actual, expected):
    error = 0.0
    for key in ("value", "replacement_advantage", "delivery_advantage"):
        a, b = actual["choice"][key], expected["choice"][key]
        if a is None or b is None:
            assert a is b, (key, a, b)
        else:
            error = max(error, abs(a - b))
            assert abs(a - b) <= 1e-10, (key, a, b)
    # Choice diagnostics may differ by roundoff; every other field must match.
    a, b = dict(actual), dict(expected)
    a["choice"] = dict(a["choice"], **{key: b["choice"][key] for key in ("value", "replacement_advantage", "delivery_advantage")})
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True), actual["key"]
    return error


def worker(job, directory, reference_path):
    probe = Probe(**job["probe"])
    schedules = tuple(OrganizationSchedule(f"org-{i}", f"principal-{i}", (f"slot-{i}-1", f"slot-{i}-2"))
                      for i in range(1, probe.organizations + 1))
    source = EventRandomness("pilot", probe.seed)
    initial = initialize_market(schedules, ("left", "right"), source)
    settings = PlanningParameters(Institution(probe.institution), probe.reset, horizon=probe.horizon,
                                  migration=probe.migration, involuntary_replacement=probe.turnover,
                                  experimentation=probe.epsilon)
    classes = {"reference": SimulationRunner, "optimized": OptimizedSimulationRunner, "stream": StreamingRunner}
    runner = classes[job["mode"]](settings, schedules, source)
    started = time.perf_counter()
    if job["mode"] == "stream":
        output = runner.run_to_disk(initial, probe.rounds, directory / "events.agn.gz", budget=StorageBudget())
        core_seconds = time.perf_counter() - started
        stored_bytes = output.bytes_written
        raw_bytes = None
        result = None
    else:
        result = runner.run(initial, probe.rounds)
        core_seconds = time.perf_counter() - started
        encoded = json.dumps(asdict(result), sort_keys=True, separators=(",", ":")).encode()
        compressed = gzip.compress(encoded, mtime=0)
        raw_bytes, stored_bytes = len(encoded), len(compressed)
        if job["mode"] == "reference":
            reference_path.write_bytes(compressed)
            if job.get("prior_digest"):
                assert sha256(encoded).hexdigest() == job["prior_digest"], "original baseline drifted from saved pilot"
    end_to_end = time.perf_counter() - started
    execution_peak = high_water_rss()
    cache = runner._planner.cache_info()._asdict()
    started_check = time.perf_counter()
    discrepancy = 0.0
    if job["mode"] != "reference":
        reference = json.loads(gzip.decompress(reference_path.read_bytes()))
        actual_logs = iter_logs(directory / "events.agn.gz") if job["mode"] == "stream" else iter(result.opportunities)
        for actual, expected in zip(actual_logs, reference["opportunities"], strict=True):
            discrepancy = max(discrepancy, compare_logs(asdict(actual), expected))
        final = materialize_reference(directory / "events.agn.gz") if job["mode"] == "stream" else result.final_state
        assert json.dumps(asdict(final), sort_keys=True) == json.dumps(reference["final_state"], sort_keys=True)
    summary = {"job": job, "status": "complete", "core_seconds": core_seconds,
               "end_to_end_seconds": end_to_end, "validation_seconds": time.perf_counter() - started_check,
               "execution_peak_rss_bytes": execution_peak, "worker_peak_rss_bytes": high_water_rss(),
               "cache": cache, "opportunities": probe.organizations * probe.rounds,
               "stored_bytes": stored_bytes, "raw_bytes": raw_bytes,
               "max_abs_diagnostic_error": discrepancy, "trajectory_discrepancies": 0,
               "archive_round_trip_passed": True, "production_executed": False}
    write_json(directory / "summary.json", summary)


def run(output, pilot):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[1]
    pilot_rows = [json.loads(line) for line in (Path(pilot) / "jobs.jsonl").read_text().splitlines()]
    old = {Probe(**row["job"]["probe"]): row["outcome_digest"] for row in pilot_rows
           if row["status"] == "complete" and row["job"]["kind"] == "measurement"}
    scaling = registered_probes()[2]
    jobs = [{"id": f"{index:03d}-{mode}", "mode": mode, "probe": asdict(probe), "prior_digest": old[probe]}
            for index, probe in enumerate(scaling) for mode in ("reference", "optimized", "stream")]
    write_json(output / "manifest.json", {"jobs": jobs, "namespace": "pilot", "scaling_entries": 72,
                                          "cache_capacity": 32768, "ram_limit_bytes": 2*1024**3,
                                          "wall_limit_seconds": 1200, "production_executed": False,
                                          "source_hashes": {str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest()
                                                            for p in root.glob("agentonomics/*.py")}})
    start = time.perf_counter()
    with (output / "preflight.txt").open("w") as log:
        preflight = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=root, stdout=log, stderr=subprocess.STDOUT)
    if preflight.returncode:
        raise RuntimeError("preflight tests failed")
    print("Preflight passed. Benchmarking 72 fixed scaling entries × 3 implementations.", flush=True)
    records, stop_reason, peak_rss, peak_footprint = [], None, 0, 0
    child = None
    try:
        with (output / "jobs.jsonl").open("w") as progress:
            for job in jobs:
                stop_reason = budget_stop(time.perf_counter() - start, max(memory_usage(os.getpid())))
                if stop_reason:
                    break
                directory = output / "jobs" / job["id"]
                directory.mkdir(parents=True)
                reference = output / "references" / (Probe(**job["probe"]).identifier + ".json.gz")
                reference.parent.mkdir(exist_ok=True)
                write_json(directory / "job.json", job)
                started = time.perf_counter()
                with (directory / "worker.txt").open("w") as log:
                    child = subprocess.Popen([sys.executable, "-m", "agentonomics.optimization_benchmark", "--worker",
                                              str(directory), "--reference", str(reference)], cwd=root, stdout=log, stderr=subprocess.STDOUT)
                    heartbeat = time.perf_counter()
                    while child.poll() is None:
                        stop_reason = budget_stop(time.perf_counter() - start, 0)
                        if stop_reason:
                            stop_child(child)
                            break
                        try:
                            own, other = memory_usage(os.getpid()), memory_usage(child.pid)
                        except ProcessLookupError:
                            if child.poll() is not None:
                                break
                            stop_reason = "memory_monitor_unavailable"
                            stop_child(child)
                            break
                        peak_rss = max(peak_rss, own[0] + other[0])
                        peak_footprint = max(peak_footprint, own[1] + other[1])
                        stop_reason = budget_stop(time.perf_counter() - start, max(own[0]+other[0], own[1]+other[1]))
                        if stop_reason:
                            stop_child(child)
                            break
                        if time.perf_counter() - heartbeat > 30:
                            print(f"Running {job['id']}: {time.perf_counter()-started:.1f}s", flush=True)
                            heartbeat = time.perf_counter()
                        time.sleep(.05)
                    code = child.wait()
                path = directory / "summary.json"
                row = json.loads(path.read_text()) if path.exists() else {
                    "status": "incomplete", "job": job, "returncode": code, "reason": stop_reason or "worker_failed"}
                row["process_seconds"] = time.perf_counter() - started
                records.append(row)
                progress.write(json.dumps(row, sort_keys=True) + "\n")
                progress.flush()
                print(f"{len(records)}/{len(jobs)} {job['id']} {row['status']} {row['process_seconds']:.2f}s", flush=True)
                if stop_reason or row["status"] != "complete":
                    stop_reason = stop_reason or "worker_failed"
                    break
    finally:
        if child is not None:
            stop_child(child)
        done = {row["job"]["id"] for row in records if row["status"] == "complete"}
        summary = {"completed": len(done), "planned": len(jobs), "elapsed_seconds": time.perf_counter() - start,
                   "stop_reason": stop_reason, "aggregate_peak_rss_bytes": peak_rss,
                   "aggregate_peak_footprint_bytes": peak_footprint,
                   "incomplete": [job["id"] for job in jobs if job["id"] not in done], "production_executed": False}
        write_json(output / "summary.json", summary)
    print(json.dumps(summary), flush=True)
    return 0 if len(done) == len(jobs) else 2


def refresh_streaming(output):
    """Repeat every streaming probe after checkpoint-ID validation hardening.

    Baseline/planner code and results are unchanged. Initial artifacts remain;
    latest paired rows supersede only the streaming performance measurements.
    The original 20-minute active-execution budget includes this entire phase.
    """
    output = Path(output).resolve()
    root = Path(__file__).resolve().parents[1]
    initial_summary = json.loads((output / "summary.initial.json").read_text())
    manifest = json.loads((output / "manifest.json").read_text())
    jobs = [dict(job, id=job["id"] + "-validated") for job in manifest["jobs"] if job["mode"] == "stream"]
    if len(jobs) != 72:
        raise ValueError("streaming refresh requires the original complete 72-probe manifest")
    hashes = {}
    for path in root.glob("agentonomics/*.py"):
        relative = path.relative_to(root)
        data = path.read_bytes()
        hashes[str(relative)] = sha256(data).hexdigest()
        destination = output / "source_snapshot_validated" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    manifest.update({"jobs": manifest["jobs"] + jobs, "validated_stream_source_hashes": hashes,
                     "stream_validation_revision": "exact retired-agent/transaction ID indexes; no wire-format or economic changes"})
    write_json(output / "manifest.json", manifest)
    started_phase = time.perf_counter()
    with (output / "preflight-stream-validation.txt").open("w") as log:
        checked = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=root, stdout=log, stderr=subprocess.STDOUT)
    if checked.returncode:
        raise RuntimeError("validated streaming preflight failed")
    done, stop_reason, identical = 0, None, 0
    peak_rss = initial_summary["aggregate_peak_rss_bytes"]
    peak_footprint = initial_summary["aggregate_peak_footprint_bytes"]
    child = None
    try:
        with (output / "jobs.jsonl").open("a") as progress:
            for job in jobs:
                directory = output / "jobs" / job["id"]
                directory.mkdir()
                write_json(directory / "job.json", job)
                reference = output / "references" / (Probe(**job["probe"]).identifier + ".json.gz")
                started = time.perf_counter()
                with (directory / "worker.txt").open("w") as log:
                    child = subprocess.Popen([sys.executable, "-m", "agentonomics.optimization_benchmark", "--worker",
                                              str(directory), "--reference", str(reference)], cwd=root, stdout=log, stderr=subprocess.STDOUT)
                    while child.poll() is None:
                        elapsed = initial_summary["elapsed_seconds"] + time.perf_counter() - started_phase
                        stop_reason = budget_stop(elapsed, 0)
                        try:
                            own, other = memory_usage(os.getpid()), memory_usage(child.pid)
                            peak_rss = max(peak_rss, own[0] + other[0])
                            peak_footprint = max(peak_footprint, own[1] + other[1])
                            stop_reason = stop_reason or budget_stop(elapsed, max(own[0]+other[0], own[1]+other[1]))
                        except ProcessLookupError:
                            if child.poll() is None:
                                stop_reason = "memory_monitor_unavailable"
                        if stop_reason:
                            stop_child(child)
                            break
                        time.sleep(.05)
                    code = child.wait()
                path = directory / "summary.json"
                row = json.loads(path.read_text()) if path.exists() else {"status": "incomplete", "job": job, "returncode": code}
                row["process_seconds"] = time.perf_counter() - started
                if row["status"] == "complete":
                    old_path = output / "jobs" / job["id"].removesuffix("-validated") / "events.agn.gz"
                    unchanged = old_path.read_bytes() == (directory / "events.agn.gz").read_bytes()
                    assert unchanged, "ID guards must not change registered transcripts"
                    row["byte_identical_to_initial_stream"] = unchanged
                    done += 1
                    identical += 1
                progress.write(json.dumps(row, sort_keys=True) + "\n")
                progress.flush()
                print(f"Validated stream {done}/72: {job['id']} {row['status']}", flush=True)
                if stop_reason or row["status"] != "complete":
                    stop_reason = stop_reason or "worker_failed"
                    break
    finally:
        if child is not None:
            stop_child(child)
        refreshed = {"completed": done, "planned": 72, "elapsed_seconds": time.perf_counter()-started_phase,
                     "identical_streams": identical}
        write_json(output / "summary.json", {"completed": 216+done, "planned": 288,
                   "elapsed_seconds": initial_summary["elapsed_seconds"]+refreshed["elapsed_seconds"],
                   "stop_reason": stop_reason, "aggregate_peak_rss_bytes": peak_rss,
                   "aggregate_peak_footprint_bytes": peak_footprint,
                   "incomplete": [job["id"] for job in jobs[done:]],
                   "stream_validation_refresh": refreshed, "production_executed": False})
    return 0 if done == 72 else 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--pilot", type=Path, default=Path("artifacts/feasibility-pilot-2026-12-24"))
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--reference", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--refresh-stream", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        try:
            worker(json.loads((args.worker / "job.json").read_text()), args.worker, args.reference)
        except BaseException:
            (args.worker / "error.txt").write_text(traceback.format_exc())
            raise
    elif args.output and args.refresh_stream:
        raise SystemExit(refresh_streaming(args.output))
    elif args.output:
        raise SystemExit(run(args.output, args.pilot))
    else:
        parser.error("--output is required; only registered scaling probes are supported")
