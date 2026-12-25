"""Production-length computational validation only (SPEC §§8,11; A17,A28).

Never launches production; the recommendation is inert configuration data.
No treatment outcomes are aggregated, compared, or used to select settings.
"""
import argparse
from dataclasses import asdict
import gc
from hashlib import sha256
from itertools import product
import json
import math
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import time

from .pilot import Probe, budget_stop, high_water_rss, memory_usage, stop_child, write_json
from .planning import PlanningParameters
from .randomness import EventRandomness
from .reputation import Institution
from .runner import OrganizationSchedule, initialize_market
from .streaming import StorageBudget, StreamingRunner, iter_logs

NAMESPACE = "validation-production-length-2026-12-24-v1"
LIMIT = 2 * 1024**3
RESERVE = 64 * 1024**2


def probes():
    # Selection fixed before execution: both epsilon/Z levels, three paired seeds,
    # high-shock corner; H5 checks at both epsilon levels; quiet-corner coverage.
    main = [Probe(i.value, 20, 500, 3, .25, .1, z, e, s)
            for i, z, e, s in product(Institution, (False, True), (0, .05), range(3))]
    scaling = [Probe(i, 20, 500, 5, .25, .1, True, e, s)
               for i, e, s in product(("C2", "C5"), (0, .05), range(3))]
    quiet = [Probe(i.value, 20, 500, 3, 0, 0, False, e, 0)
             for i, e in product(Institution, (0, .05))]
    return main + scaling + quiet


def primary_cells():
    return [dict(institution=i.value, migration=mu, involuntary_replacement=r,
                 voluntary_replacement_enabled=z, experimentation=e)
            for i, mu, r, z, e in product(Institution, (0, .25), (0, .1), (False, True), (0, .05))]


def primary_contrasts():
    # Each term is [coefficient, institution, turnover, Z, epsilon], at mu=.25.
    rows = []
    for z, e in product((False, True), (0, .05)):
        rows.append(dict(family="portability", terms=[[1,"C3",0,z,e],[-1,"C2",0,z,e]]))
        for g in ("C4", "C5"):
            rows.append(dict(family="turnover", terms=[[1,g,.1,z,e],[-1,"C3",.1,z,e],[-1,g,0,z,e],[1,"C3",0,z,e]]))
    for g, e in product(("C4", "C5"), (0, .05)):
        rows.append(dict(family="strategic", terms=[[1,g,0,True,e],[-1,"C3",0,True,e],[-1,g,0,False,e],[1,"C3",0,False,e]]))
    for i, z in product(Institution, (False, True)):
        rows.append(dict(family="experimentation", terms=[[1,i.value,0,z,.05],[-1,i.value,0,z,0]]))
    return rows


def check_economics(log):
    """Independent hand identities (§4; A04/A06/A12); no outcome summaries."""
    d = int(log.actual_delivery is True)
    z = int(log.voluntary_replacement)
    assert math.isclose(log.buyer_payoff, 2*d-int(log.funded), abs_tol=1e-12)
    assert math.isclose(log.organization_payoff, int(log.funded)-.4*d-.1*z, abs_tol=1e-12)
    assert math.isclose(log.welfare, 1.6*d-.1*z, abs_tol=1e-12)
    assert math.isclose(log.welfare, log.buyer_payoff+log.organization_payoff, abs_tol=1e-12)
    assert log.welfare <= 1.6+1e-12
    assert log.settlement.buyer_transfer + log.settlement.organization_transfer == 0
    assert log.buyer_harm == int(log.funded and not d)
    assert (log.actual_delivery is None) == (not log.funded)
    assert (log.reported_feedback is None) == (not log.funded)


def worker(directory):
    job = json.loads((directory / "job.json").read_text())
    p = Probe(**job["probe"])
    schedules = tuple(OrganizationSchedule(f"org-{i}", f"principal-{i}", (f"slot-{i}-1", f"slot-{i}-2"))
                      for i in range(1, 21))
    source = EventRandomness(NAMESPACE, p.seed)
    initial = initialize_market(schedules, ("left", "right"), source)
    settings = PlanningParameters(Institution(p.institution), p.reset, horizon=p.horizon,
                                  migration=p.migration, involuntary_replacement=p.turnover,
                                  experimentation=p.epsilon)
    budget = StorageBudget(limit_bytes=LIMIT-RESERVE, used_bytes=job["existing_bytes"])
    runner = StreamingRunner(settings, schedules, source)
    started = time.perf_counter()
    result = runner.run_to_disk(initial, 500, directory / "events.agn.gz", budget=budget)
    seconds = time.perf_counter()-started
    execution_peak = high_water_rss()
    cache = runner._planner.cache_info()._asdict()
    del runner
    gc.collect()
    # Fully consumed decode checks gzip CRC, transcript footer, keyed gates,
    # deterministic IDs, reports, round commits and independent payoff identities.
    started = time.perf_counter()
    draw_hash = sha256()
    count = 0
    for log in iter_logs(result.path):
        check_economics(log)
        draw_hash.update(struct.pack("<5d", *asdict(log.draws).values()))
        count += 1
    assert count == 10000
    audit_seconds = time.perf_counter()-started
    # Fresh planner, cold cache, complete production-length replay. The duplicate
    # is removed only after byte equality; no archival evidence is discarded.
    started = time.perf_counter()
    runner = StreamingRunner(settings, schedules, source)
    replay = runner.run_to_disk(initial, 500, directory / "replay.agn.gz", budget=budget)
    replay_seconds = time.perf_counter()-started
    original_bytes = Path(result.path).read_bytes()
    assert original_bytes == Path(replay.path).read_bytes(), "deterministic replay mismatch"
    checksum = sha256(original_bytes).hexdigest()
    Path(replay.path).unlink()
    write_json(directory / "summary.json", dict(job=job, status="complete", seconds=seconds,
               replay_seconds=replay_seconds, audit_seconds=audit_seconds,
               execution_peak_rss_bytes=execution_peak, worker_peak_rss_bytes=high_water_rss(),
               stored_bytes=result.bytes_written, opportunities=count, cache=cache,
               bytes_per_opportunity=result.bytes_written/count, file_sha256=checksum,
               draw_sha256=draw_hash.hexdigest(), replay_byte_identical=True,
               complete_audit_passed=True, independent_invariants_passed=True, production_executed=False))


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[1]
    jobs = [dict(id=f"{j:03d}", probe=asdict(p)) for j, p in enumerate(probes())]
    source_hashes = {str(p.relative_to(root)):sha256(p.read_bytes()).hexdigest()
                     for p in [root/"SPECIFICATION.md",root/"ASSUMPTIONS.md",*root.glob("agentonomics/*.py")]}
    write_json(output/"manifest.json", dict(namespace=NAMESPACE, seeds=[0,1,2], jobs=jobs,
               selection="fixed high-shock epsilon/Z crossing, H5 C2/C5, quiet corner; no outcome selection",
               hardware=platform.platform(), machine=platform.machine(), python=sys.version,
               source_hashes=source_hashes, memory_limit_bytes=LIMIT, wall_limit_seconds=1200,
               storage_limit_bytes=LIMIT, metadata_reserve_bytes=RESERVE, production_executed=False))
    for relative in source_hashes:
        target = output/"source_snapshot"/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root/relative).read_bytes())
    with (output/"preflight.txt").open("w") as handle:
        checked = subprocess.run([sys.executable,"-m","pytest","-q"],stdout=handle,stderr=subprocess.STDOUT,cwd=root)
    if checked.returncode:
        raise RuntimeError("validation tests failed before benchmark")
    started = time.perf_counter()
    rows, reason, child = [], None, None
    peak_rss = peak_footprint = 0
    print(f"Preflight passed; {len(jobs)} fixed validation probes, each replayed.", flush=True)
    try:
        with (output/"jobs.jsonl").open("w") as progress:
            for job in jobs:
                reason = budget_stop(time.perf_counter()-started, max(memory_usage(os.getpid())))
                if reason:
                    break
                directory = output/"jobs"/job["id"]
                directory.mkdir(parents=True)
                # Includes all existing artifacts, not just completed event streams.
                existing = sum(p.stat().st_size for p in output.rglob("*") if p.is_file())
                job = dict(job, existing_bytes=existing)
                write_json(directory/"job.json",job)
                tick = time.perf_counter()
                with (directory/"worker.txt").open("w") as handle:
                    child = subprocess.Popen([sys.executable,"-m","agentonomics.length_benchmark","--worker",str(directory)],
                                             stdout=handle,stderr=subprocess.STDOUT,cwd=root)
                    heartbeat = tick
                    while child.poll() is None:
                        try:
                            own, other = memory_usage(os.getpid()), memory_usage(child.pid)
                            peak_rss = max(peak_rss,own[0]+other[0])
                            peak_footprint = max(peak_footprint,own[1]+other[1])
                            reason = budget_stop(time.perf_counter()-started,max(own[0]+other[0],own[1]+other[1]))
                        except ProcessLookupError:
                            if child.poll() is None:
                                reason = "memory_monitor_unavailable"
                        if reason:
                            stop_child(child)
                            break
                        if time.perf_counter()-heartbeat > 30:
                            print(f"Running {job['id']} {time.perf_counter()-tick:.1f}s",flush=True)
                            heartbeat = time.perf_counter()
                        time.sleep(.05)
                    code = child.wait()
                summary = directory/"summary.json"
                row = json.loads(summary.read_text()) if summary.exists() else dict(job=job,status="incomplete",returncode=code)
                row["process_seconds"] = time.perf_counter()-tick
                rows.append(row)
                progress.write(json.dumps(row,sort_keys=True)+"\n")
                progress.flush()
                print(f"{len(rows)}/{len(jobs)} {job['id']} {row['status']} {row['process_seconds']:.2f}s",flush=True)
                if row["status"] != "complete" or reason:
                    reason = reason or "worker_failed"
                    break
    finally:
        if child:
            stop_child(child)
        done = {r["job"]["id"] for r in rows if r["status"]=="complete"}
        write_json(output/"summary.json",dict(completed=len(done),planned=len(jobs),
                   incomplete=[j["id"] for j in jobs if j["id"] not in done],stop_reason=reason,
                   aggregate_peak_rss_bytes=peak_rss,aggregate_peak_footprint_bytes=peak_footprint,
                   elapsed_seconds=time.perf_counter()-started,production_executed=False))
    if len(done) != len(jobs):
        return 2
    report(output)
    return 0


def report(output):
    from collections import defaultdict
    from statistics import mean
    rows = [json.loads(line) for line in (output/"jobs.jsonl").read_text().splitlines()]
    complete = [r for r in rows if r["status"]=="complete"]
    assert len(complete)==len(probes())
    # Every condition shares all keyed exogenous uniforms, even when actions differ.
    for seed in range(3):
        assert len({r["draw_sha256"] for r in complete if r["job"]["probe"]["seed"]==seed})==1
    assert len({next(r["draw_sha256"] for r in complete if r["job"]["probe"]["seed"]==seed)
                for seed in range(3)})==3
    primary = [r for r in complete if r["job"]["probe"]["horizon"]==3]
    runtime_max = max(r["seconds"] for r in primary)
    rate_max = max(r["bytes_per_opportunity"] for r in primary)
    recommendation = dict(status="RECOMMENDED_PENDING_HUMAN_FREEZE",production_executed=False,
        namespace="production",replication_seeds=list(range(100)),organizations=20,workers_per_organization=2,
        marketplaces=["left","right"],rounds=500,transient_rounds=[1,100],primary_rounds=[101,500],
        full_run_rounds=[1,500],planning_horizon=3,discount=.95,price=1,service_value=2,delivery_cost=.4,
        replacement_cost=.1,alpha=1,beta=1,agent_weight=.5,report_error=0,policy="optimizer",
        initialization="empty histories; keyed uniform locations",cells=primary_cells(),
        runs=8000,opportunities=80000000,paired=True,contrast_migration=.25,
        primary_contrasts=primary_contrasts(),contrast_term_schema=["coefficient","institution","r","Z","epsilon"],
        inference=dict(unit="paired replication contrast",sidedness="two-sided",pointwise_confidence=.95,
                       familywise_alpha=.05,multiplicity="Holm jointly over all 26; nonestimable p=1"),
        pulse_windows=[[101,110],[101,150]],
        execution=dict(concurrency=1,runner="StreamingRunner",cache_capacity=32768,
                       randomness_version=EventRandomness.VERSION,future_realized_randomness_in_planner=False),
        storage=dict(format="AGNS1 gzip9",ceiling_bytes=LIMIT,metadata_reserve_bytes=RESERVE,
                     shared_serial_data_quota_bytes=LIMIT-RESERVE,retain="all 500 rounds and float64 diagnostics",
                     archive_copies=0,primary_projected_bytes_at_max_measured_rate=math.ceil(80000000*rate_max),
                     restart="count existing completed and partial bytes before allocating quota",
                     on_limit="stop explicitly; retain partial; never discard required evidence"),
        timing=dict(serial_primary_seconds_at_max_measured_h3=8000*runtime_max,
                    caveat="resource projection, no uniform upper runtime bound; not every primary corner benchmarked"),
        secondary_scope=dict(status="required; separate validated appendices before complete production approval",
          specification="SPECIFICATION.md §10, unchanged one-factor sweeps and replacement pulse",
          parameters={"k":[0,.1,.5],"c":[.1,.4,.8],"H":[1,3,5],"delta":[0,.8,.95],
                      "prior":[[1,3],[1,1],[3,1]],"w":[0,.5,1],"A":[1,2],"e":[0,.1],
                      "organizational_reset":["disabled",0,1]},
          institutions=[i.value for i in Institution],migration=.25,turnover=.1,Z=True,epsilon=[0,.05],
          seeds=list(range(100)),rounds=500,transient=100,
          deferred=["organizational-reset optimizer", "simultaneous all-worker replacement pulse"],
          total_storage_certified=False),
        benchmark_namespace=NAMESPACE,source_hashes=json.loads((output/"manifest.json").read_text())["source_hashes"])
    write_json(output/"recommended_production_manifest.json",recommendation)
    summary = json.loads((output/"summary.json").read_text())
    groups = defaultdict(list)
    for r in complete:
        p=r["job"]["probe"]
        groups[p["institution"],p["horizon"],p["migration"],p["turnover"],p["reset"],p["epsilon"]].append(r)
    lines=["# Production-length computational benchmark","",
           "Validation only; no institutional effect estimates, outcome comparisons, or production runs.","",
           f"Namespace `{NAMESPACE}`; seeds 0,1,2. All probes O=20, A=2, M=2, T=500. "
           "The design was fixed before execution: all five institutions at H3, both epsilon/Z levels, "
           "mu=.25/r=.1, three seeds (60); C2/C5 H5 at both epsilon levels, Z=1, three seeds (12); "
           "all institutions at H3, mu=r=0, Z=0, both epsilon levels, seed0 (10). "
           "All other economic settings are unchanged. No settings were selected using outcomes.","",
           f"Completed {len(complete)}/82 configurations, each independently rerun: "
           f"{sum(r['opportunities'] for r in complete):,} opportunities per pass. "
           "All 82 replays are byte-identical, all transcripts fully audited; independent accounting "
           "identities passed on every decoded opportunity. All five raw uniforms agree across every "
           "configuration for each seed; the three seed fingerprints differ. Tests: "
           f"`{(output/'preflight.txt').read_text().strip().splitlines()[-1]}`.","",
           f"Elapsed {summary['elapsed_seconds']:.2f}s, including cold processes, both simulation passes and audits. "
           f"Sampled controller+worker peak RSS {summary['aggregate_peak_rss_bytes']/1024**2:.1f} MiB, "
           f"footprint {summary['aggregate_peak_footprint_bytes']/1024**2:.1f} MiB. "
           "Guards: 20 minutes and 2 GiB aggregate memory, 2 GiB output quota with 64 MiB reserve. "
           f"Incomplete: {summary['incomplete']}; stop: {summary['stop_reason']}.","",
           "## Measurements","",
           "Cold fresh-process streaming execution includes gzip I/O. Replay uses a new planner with empty cache. "
           "RSS is OS high-water through the first execution; process/controller peaks also cover audits and replay. "
           "Means include all fixed seeds; largest-cache figures include retained entries and repeated expansions after eviction. "
           "Storage includes full header/footer and all events/diagnostics. No history archive is materialized.","",
           "| Institution | H | mu/r | Z | epsilon | n | Run mean s | Run max s | Replay mean s | Audit mean s | Peak RSS MiB | gzip KiB | MiB/million | Cache misses mean | Max entries | Hit rate |",
           "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for k,group in sorted(groups.items()):
        hits=sum(r["cache"]["hits"] for r in group); misses=sum(r["cache"]["misses"] for r in group)
        lines.append(f"| {k[0]} | {k[1]} | {k[2]}/{k[3]} | {int(k[4])} | {k[5]} | {len(group)} | "
          f"{mean(r['seconds'] for r in group):.3f} | {max(r['seconds'] for r in group):.3f} | "
          f"{mean(r['replay_seconds'] for r in group):.3f} | {mean(r['audit_seconds'] for r in group):.3f} | "
          f"{max(r['execution_peak_rss_bytes'] for r in group)/1024**2:.1f} | "
          f"{mean(r['stored_bytes'] for r in group)/1024:.2f} | "
          f"{mean(r['bytes_per_opportunity'] for r in group)*1e6/1024**2:.3f} | "
          f"{mean(r['cache']['misses'] for r in group):.0f} | {max(r['cache']['currsize'] for r in group)} | {hits/(hits+misses):.1%} |")
    lines += ["","## Production recommendation","",
        "Recommend the original primary candidate, subject to human manifest freeze: n=100 paired replications, "
        "all 80 cells, O20/A2/M2, 500 rounds, H3, transient 1–100 and primary 101–500. "
        "Keep both epsilon levels, Z availability levels, mobility/turnover levels, all five institutions, "
        "all 26 contrasts and one joint Holm family. Namespace production, seeds 0–99; validation data excluded. "
        "The accompanying inert JSON enumerates every cell and contrast term. It does not authorize or launch runs.","",
        f"At the maximum observed H3 per-run time, 8,000 primary runs project to "
        f"{8000*runtime_max/3600:.2f} serial hours before audit/controller overhead. "
        f"Using the maximum H3 bytes/opportunity gives {80000000*rate_max/1024**3:.3f} GiB primary data, "
        f"plus {RESERVE/1024**3:.4f} GiB reserved metadata/filesystem slack. "
        "This uses 500-round measured files, not extrapolation from 50 rounds. "
        "It is a conservative measured-rate scenario, not a bound for unmeasured corners or secondaries.","",
        "Use one gzip9 AGNS1 stream/run, serial workers, 32,768-entry cache, full float64 diagnostics, "
        "all 500 rounds, source/environment/decoder saved once, and no final archive copies. "
        "Enforce a shared 2 GiB minus 64 MiB serial quota; count all existing/partial files at restart. "
        "Check disk allocated bytes as well as logical bytes. A 4 KiB allocation unit wastes at most "
        "31.25 MiB for 8,000 files, within the reserve. "
        "The prior raw-record structural ceiling remains about 1.695 GiB plus metadata before gzip, "
        "under the unchanged canonical primary layout. Unexpected quota exhaustion must stop explicitly, "
        "without dropping evidence, seeds, rounds or conditions.","",
        "These representative checks do not exhaust all 80 cells, prove a global runtime bound, "
        "establish precision/power, or certify all secondary storage. No horizon/sample-size changes are recommended. "
        "Retain every §10 sweep and both pulse windows (101–110, 101–150). Organizational-reset optimization "
        "and simultaneous all-worker pulse remain unsupported and require implementation/validation plus "
        "a resource appendix before full-scope production approval. Do not silently omit them to fit 2 GiB. "
        "Runtime/storage margins for the primary design do not certify those additional mechanisms. "
        "No primary manifest is frozen by this computational recommendation."]
    (output/"REPORT.md").write_text("\n".join(lines)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path)
    parser.add_argument("--worker",type=Path)
    parser.add_argument("--report",type=Path)
    args=parser.parse_args()
    if args.worker:
        worker(args.worker)
    elif args.report:
        report(args.report)
    elif args.output:
        raise SystemExit(run(args.output.resolve()))
    else:
        parser.error("specify --output, --worker, or --report")
