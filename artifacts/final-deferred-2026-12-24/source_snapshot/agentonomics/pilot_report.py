"""Read-only computational analysis of the registered pilot's saved artifacts.

Does not run a simulation, select economic parameters, estimate treatment
effects, or freeze a production sample. All projections are conditional.
"""

import argparse
from collections import defaultdict
from dataclasses import replace
import gzip
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median

from .pilot import Probe, registered_probes, write_json


def analyze(directory):
    directory = Path(directory).resolve()
    manifest = json.loads((directory / "manifest.json").read_text())
    summary = json.loads((directory / "summary.json").read_text())
    records = [json.loads(line) for line in (directory / "jobs.jsonl").read_text().splitlines()]
    complete = [row for row in records if row["status"] == "complete"]
    measurements = {Probe(**row["job"]["probe"]): row for row in complete if row["job"]["kind"] == "measurement"}
    unique, main, scaling = registered_probes()
    main_rows = [measurements[probe] for probe in main if probe in measurements]
    scaling_rows = [measurements[probe] for probe in scaling if probe in measurements]
    groups = defaultdict(list)
    for row in scaling_rows:
        p = Probe(**row["job"]["probe"])
        groups[p.institution, p.horizon, p.organizations, p.rounds].append(row)

    def seconds(row):
        return row["main_run_seconds_excluding_shadow"]

    def mib(value):
        return value / 1024**2

    lines = ["# Agentonomics: mandatory feasibility pilot", "",
             "The approved economic settings, main factors, seeds, and horizon sensitivities were unchanged. "
             "This report concerns computation and correctness only; it does not test the research hypotheses. "
             "No production run was executed and no production sample size was frozen.", "",
             "## Execution and resource ceiling", "",
             f"- Preflight: `{(directory / 'preflight_tests.txt').read_text().strip().splitlines()[-1]}`.",
             f"- Status: **{summary['status']}**; {summary['completed_registered_runs']}/306 unique registered runs "
             f"and {summary['completed_jobs']}/{summary['planned_jobs']} total executions completed.",
             f"- Main pilot: {len(main_rows)}/240 runs; scaling: {len(scaling_rows)}/72 entries "
             "(six entries reuse main runs). Three paired seeds 0,1,2 use namespace `pilot`.",
             f"- Total wall time including preflight, worker launches, replay/control/profile diagnostics, "
             f"serialization, and monitoring: **{summary['elapsed_seconds']:.2f} s** against 1,200 s.",
             f"- Sampled aggregate controller+worker RSS: **{mib(summary['sampled_aggregate_peak_rss_bytes']):.2f} MiB**; "
             f"aggregate physical footprint: {mib(summary['sampled_aggregate_peak_footprint_bytes']):.2f} MiB, against 2,048 MiB.",
             "- The watchdog polls current RSS/physical footprint every 50 ms and reserves 128 MiB and two seconds "
             "for safe termination. Worker OS RSS high-water snapshots additionally capture between-sample peaks "
             "before the worker's final interpreter/cache teardown. Neither is an instantaneous hard OS memory limit.",
             f"- Stop reason: `{summary['stop_reason']}`. Unfinished execution IDs are listed in `summary.json`.",
             f"- Platform: {manifest['platform']}; logical CPUs reported: {manifest['cpu_count']}; "
             f"Python {manifest['python'].splitlines()[0]}; pytest {manifest['pytest']}. "
             "CPU model and physical RAM sysctl queries were sandbox-restricted. Execution was serial.", "",
             "The 306 unique runs are the exact approved design. Twenty-one additional planned executions are "
             "validation/profiling repeats: eight analytical control checks, twelve replay checks, and one profiled "
             "repeat. They introduce no new experimental settings. Fresh processes prevent cross-cell cache reuse. "
             "All diagnostic work counts toward the pilot budget.", "",
             "## Correctness and replay", ""]
    completed_kinds = defaultdict(list)
    for row in complete:
        completed_kinds[row["job"]["kind"]].append(row)
    peak_bound = max((row.get("sum_process_peak_rss_upper_bound", 0) for row in complete), default=0)
    lines += [f"The maximum sum of separately recorded controller/worker OS RSS high-water snapshots was "
              f"**{mib(peak_bound):.2f} MiB**. The raw harness calls this field "
              "`sum_process_peak_rss_upper_bound`, but that name is too strong: worker snapshots precede final "
              "interpreter/cache teardown, which can produce a larger monitored peak. Use the aggregate "
              "watchdog measurement for observed whole-job peak, and treat 50 ms sampling as a measurement limitation. "
              "A future harness should also collect terminated-child resource usage after `wait()`.", ""]
    def load_run(row):
        return json.loads(gzip.decompress((directory / "jobs" / row["job"]["id"] / "run.json.gz").read_bytes()))
    path_fields = ("key", "agent_before", "agent_after_turnover", "agent_after", "market_before", "market_after",
                   "migrated", "involuntary_turnover", "voluntary_replacement", "draws", "funding_probability",
                   "funded", "actual_delivery", "reported_feedback", "transaction_id", "settlement", "buyer_harm",
                   "buyer_payoff", "organization_payoff", "welfare", "event_order")
    equivalent_pairs, equivalence_failures, c1_benchmarks = 0, [], 0
    for probe in main:
        if probe not in measurements:
            continue
        if probe.institution == "C2" and probe.migration == 0:
            counterpart = replace(probe, institution="C3")
            if counterpart in measurements:
                left, right = load_run(measurements[probe]), load_run(measurements[counterpart])
                def path(run):
                    return [{key: row[key] for key in path_fields} |
                            {"score": row["buyer_observation"]["effective_score"]} for row in run["opportunities"]]
                if path(left) != path(right) or left["final_state"] != right["final_state"]:
                    equivalence_failures.append(probe.identifier)
                else:
                    equivalent_pairs += 1
        if probe.institution == "C1":
            data = load_run(measurements[probe])
            if all(row["funded"] and row["actual_delivery"] is False and not row["voluntary_replacement"]
                   and row["welfare"] == 0 for row in data["opportunities"]):
                c1_benchmarks += 1
            else:
                equivalence_failures.append("C1:" + probe.identifier)
    lines += [f"- Economic/accounting invariants passed in all {len(complete)} completed executions: "
              "payment conservation, payoff/welfare identity, resource costs even on refusal, welfare upper bound, "
              "actual/report attribution, one report per funded transaction, and atomic round commits.",
              f"- Completed analytical controls: {len(completed_kinds['control'])}/8. At C1, always-deliver gives "
              "buyer payoff 1, organizational profit .6, and welfare 1.6 per offer. The other three controls "
              "withhold, never benefit from resetting, and give buyer payoff −1, organizational profit 1, "
              "and welfare 0. These are analytical checks, not mechanism-effect estimates.",
              f"- Completed replay checks: {len(completed_kinds['replay'])}/12. Each completed replay and the "
              "profiled repeat matched its original full serialized outcome digest, not just summary metrics.",
              f"- Paired-randomness checks passed: **{summary['paired_randomness_checks_passed']}**. "
              "The first two organizations' first 20 rounds have identical exogenous-draw and initialization "
              "digests within each seed across all completed conditions, populations, and lengths. Replication "
              "domains/digests differ across seeds. This verifies construction/coupling, not statistical independence empirically.",
              f"- Additional saved-data checks: **{equivalent_pairs}/24** full-pilot C2=C3 zero-migration "
              f"path/final-state pairs and **{c1_benchmarks}/48** C1 main-policy analytical benchmarks passed. "
              f"Failures: `{equivalence_failures}`.",
              "- The 389-test preflight includes the prior exhaustive-oracle, no-future-realized-randomness, "
              "institutional-equivalence, divergent-path, and immutable-history checks. Instrumentation has "
              "its own output-equivalence test and changes no model decisions.", "",
              "## Main pilot computation (O=2, T=20, H=3)", "",
              "| Institution | Runs | Mean simulation seconds | Maximum worker RSS MiB | Mean state-depth expansions | Cache hit rate |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for institution in ("C1", "C2", "C3", "C4", "C5"):
        rows = [row for row in main_rows if row["job"]["probe"]["institution"] == institution]
        if not rows:
            continue
        hits, misses = sum(row["cache"]["hits"] for row in rows), sum(row["cache"]["misses"] for row in rows)
        lines.append(f"| {institution} | {len(rows)} | {mean(map(seconds, rows)):.4f} | "
                     f"{mib(max(row['peak_rss_bytes'] for row in rows)):.1f} | "
                     f"{mean(row['state_depth_expansions'] for row in rows):.0f} | {hits/(hits+misses):.1%} |")
    lines += ["", "## Registered scaling probes", "",
              "Simulation times below exclude separately timed same-root H3 shadow solves during H5 runs. "
              "They include count/state instrumentation and decision-log writes; they are not uninstrumented timings. "
              "RSS includes both primary and shadow caches and instrumentation's reference sets. "
              "n is the number of completed seeds, with no selective omission.", "",
              "| Institution | H | O | Rounds | n | Mean seconds | Max worker RSS MiB | Mean expansions | Mean distinct compact states | Cache hit rate |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    scaling_statistics = []
    all_group_keys = sorted({(p.institution, p.horizon, p.organizations, p.rounds) for p in scaling})
    for key in all_group_keys:
        rows = groups[key]
        if not rows:
            lines.append(f"| {key[0]} | {key[1]} | {key[2]} | {key[3]} | 0 | incomplete | — | — | — | — |")
            continue
        hits, misses = sum(row["cache"]["hits"] for row in rows), sum(row["cache"]["misses"] for row in rows)
        entry = {"institution": key[0], "horizon": key[1], "organizations": key[2], "rounds": key[3],
                 "n": len(rows), "seconds_mean": mean(map(seconds, rows)),
                 "peak_rss_bytes_max": max(row["peak_rss_bytes"] for row in rows),
                 "expansions_mean": mean(row["state_depth_expansions"] for row in rows),
                 "distinct_states_mean": mean(row["distinct_compact_states"] for row in rows),
                 "cache_hit_rate": hits / (hits + misses)}
        scaling_statistics.append(entry)
        lines.append(f"| {key[0]} | {key[1]} | {key[2]} | {key[3]} | {len(rows)} | "
                     f"{entry['seconds_mean']:.4f} | {mib(entry['peak_rss_bytes_max']):.1f} | "
                     f"{entry['expansions_mean']:.0f} | {entry['distinct_states_mean']:.0f} | {entry['cache_hit_rate']:.1%} |")
    lines += ["", "A state expansion is one uncached `(compact_state, remaining_horizon)` evaluation. "
              "Distinct compact states ignore remaining horizon. Cache hits, misses, entries, and per-decision "
              "expansions/times/evidence depth are preserved in each job directory.", "",
              "### Matched scaling ratios", "",
              "Ratios below average over the three fixed seeds. Time is measured, not an asymptotic guarantee.", "",
              "| Institution | H | O: 2→20 at T=20 | T: 20→50 at O=20 | H: 3→5 at O=20,T=50 |",
              "| --- | ---: | ---: | ---: | ---: |"]
    def ratio(first, second):
        if first in groups and second in groups and len(groups[first]) == len(groups[second]) == 3:
            return mean(map(seconds, groups[second])) / mean(map(seconds, groups[first]))
        return None
    def fmt(value):
        return "incomplete" if value is None else f"{value:.2f}×"
    for institution in ("C2", "C5"):
        for horizon in (1, 3, 5):
            pop = ratio((institution, horizon, 2, 20), (institution, horizon, 20, 20))
            length = ratio((institution, horizon, 20, 20), (institution, horizon, 20, 50))
            depth = ratio((institution, 3, 20, 50), (institution, 5, 20, 50))
            lines.append(f"| {institution} | {horizon} | {fmt(pop)} | {fmt(length)} | {fmt(depth) if horizon == 5 else '—'} |")

    h5_rows = [row for row in scaling_rows if row["job"]["probe"]["horizon"] == 5]
    comparisons = sum(row["h3_h5_same_state_comparisons"] for row in h5_rows)
    differences = sum(row["h3_h5_action_differences"] for row in h5_rows)
    lines += ["", "### Horizon truncation and evidence-rich decisions", "",
              f"Completed H5 probes compared H3 and H5 on **{comparisons} identical root states**; "
              f"**{differences}** reset/delivery choices differed. These are diagnostics of truncation, "
              "not evidence of institutional efficacy and not a basis for choosing the favorable horizon."]
    evidence = defaultdict(list)
    for row in scaling_rows:
        probe = Probe(**row["job"]["probe"])
        if probe.horizon not in (3, 5):
            continue
        path = directory / "jobs" / row["job"]["id"] / "decisions.jsonl"
        for line in path.read_text().splitlines():
            decision = json.loads(line)
            n = decision["organization_evidence"]
            bucket = "0–9" if n < 10 else "10–29" if n < 30 else "30+"
            evidence[probe.horizon, bucket].append(decision["seconds"])
    lines += ["", "| H | Organization evidence count | Decisions | Median milliseconds |", "| --- | --- | ---: | ---: |"]
    for (horizon, bucket), times in sorted(evidence.items()):
        lines.append(f"| {horizon} | {bucket} | {len(times)} | {1000*median(times):.3f} |")
    lines += ["", "These buckets mix institutions and trajectories and therefore do not identify a causal "
              "effect of evidence depth; the raw decision logs allow finer computational diagnostics.", "",
              "## Observed bottlenecks and model-preserving improvements", ""]
    profile_rows = completed_kinds["profile"]
    if profile_rows:
        profile = profile_rows[0]
        functions = json.loads((directory / "jobs" / profile["job"]["id"] / "profile.json").read_text())
        lines += ["One C5/O2/T20/H3/seed0 measurement was repeated under cProfile and excluded from scaling averages. "
                  "Largest self-time entries:", "",
                  "| Function | Calls | Self seconds | Cumulative seconds |", "| --- | ---: | ---: | ---: |"]
        for row in sorted(functions, key=lambda item: item["self_seconds"], reverse=True)[:8]:
            lines.append(f"| `{row['function']}` | {row['calls']} | {row['self_seconds']:.4f} | {row['cumulative_seconds']:.4f} |")
    lines += ["", "The measured hotspots include repeated portable-count aggregation, frozen dataclass "
              "construction/validation, and state hashing. Exact branching and retained state-depth results make "
              "H5 substantially more expensive. The realized runner also repeatedly scans/copies cumulative "
              "evidence, while final serialization duplicates archive/log structures; their cost can grow at "
              "longer recording lengths not tested here.", "",
              "Recommended future computational changes, all requiring the existing exhaustive-oracle, replay, "
              "and institution-equivalence validations before another pilot:", "",
              "1. Store/hash compact integer statistics more cheaply and avoid recomputing portable sums and "
              "revalidating already-valid internal immutable states at every branch. Preserve public validation.",
              "   Also canonicalize institution-irrelevant planning state after oracle validation: C1 needs no "
              "history, C4 needs organizational totals, and portable-agent/combined scopes need agent totals "
              "rather than their marketplace distribution. Keep the full realized archive and visibility filters.",
              "2. Use a memory-bounded transposition/LRU cache or root-scoped cache lifetime. Eviction recomputes "
              "the same Bellman values; it changes performance, not incentives, probabilities, or the horizon.",
              "3. Maintain deterministic committed count indexes for realized transitions and stream append-only "
              "event logs/checkpoints to disk. Retain round-end visibility, archival evidence, and duplicate rejection.",
              "4. Run independent jobs in a bounded process pool only after a RAM budget is approved. Event keys "
              "already support schedule-independent replay; aggregate worker memory must constrain concurrency.",
              "5. Reuse actual count/state equivalences and optimize native hot loops only after proving the "
              "same actions/values within the approved tolerance. Do not shorten H, drop conditions, alter priors, "
              "or select seeds because of economic outcomes.", "",
              "## Conditional production projections (not a size freeze)", ""]
    projections = {}
    if len(main_rows) == 240:
        primary_events = 80 * 100 * 20 * 500
        mean_time = mean(map(seconds, main_rows))
        linear_seconds = mean_time * primary_events / 40
        raw_rate = mean(row["raw_json_bytes"] / row["opportunities"] for row in main_rows)
        gzip_rate = mean(row["gzip_bytes"] / row["opportunities"] for row in main_rows)
        projections.update({"primary_candidate_runs": 8000, "primary_candidate_events": primary_events,
                            "linear_workload_simulation_seconds": linear_seconds,
                            "primary_raw_bytes": raw_rate * primary_events,
                            "primary_gzip_bytes": gzip_rate * primary_events})
        high_stress = [row for row in scaling_rows if row["job"]["probe"]["horizon"] == 3
                       and row["job"]["probe"]["organizations"] == 20 and row["job"]["probe"]["rounds"] == 50]
        high_rate = max((seconds(row) / row["opportunities"] for row in high_stress), default=0)
        projections["large_h3_rate_scenario_seconds"] = high_rate * primary_events
        projections["quadratic_recording_cost_scenario_seconds"] = high_rate * primary_events * 10
        lines += ["The **unfrozen candidate** 100 replications × 80 primary cells × 20 organizations × 500 rounds "
                  "contains **8,000 runs and 80,000,000 opportunities**. Nothing of that size was executed.", "",
                  "| Runtime scenario, serial | Estimated time | Assumption |", "| --- | ---: | --- |",
                  f"| Main-pilot linear-work scaling | {linear_seconds/3600:.2f} hours | Mean all-cell O2/T20 "
                  "simulation cost per opportunity scales linearly; optimistic about longer histories. |",
                  f"| Largest measured O20/T50 H3 rate | {high_rate*primary_events/3600:.2f} hours | Maximum "
                  "measured C2/C5 high-turnover/reset rate applied to all 80 cells; a workload proxy, not a bound. |",
                  f"| Quadratic recording-cost scenario | {high_rate*primary_events*10/3600:.2f} hours | "
                  "Per-opportunity cost increases tenfold between 50 and 500 rounds due to accumulated-state work. |",
                  "", "These are alternative scenarios, not confidence limits or guaranteed lower/upper bounds. "
                  "The longest observed recording length is 50, not 500. Instrumentation, OS scheduling, cache "
                  "growth, changed trajectory/state reuse, serialization, and multiprocessing can move actual "
                  "runtime outside this range. Pilot process-launch/diagnostic overhead is not multiplied as if "
                  "it were a per-opportunity economic cost.", "",
                  f"Raw full-result JSON storage projects to **{raw_rate*primary_events/1024**3:.2f} GiB**; "
                  f"gzip to **{gzip_rate*primary_events/1024**3:.2f} GiB**, using mean serialized bytes per "
                  "opportunity from all 240 main pilot runs. This includes opportunity logs, final archive, and "
                  "identity changes, but excludes backups, decision instrumentation, profiler traces, and database "
                  "indexes. Compression and archive duplication can change at longer horizons/lengths.", "",
                  "Additional one-factor sweeps, reusing baseline cells and inactive combined-weight endpoints, "
                  "have 144 extra candidate cells: k/c/H/discount/prior each 20, weights 4, worker count 10, "
                  "report error 10, and organizational reset 20. The pulse adds 10 more beyond reused no-pulse "
                  "controls. At the same unfrozen sizes, this totals **234 million opportunities** including "
                  "the primary design; control sampling is unspecified and excluded.",
                  f"The same storage rates imply {raw_rate*234_000_000/1024**3:.2f} GiB raw / "
                  f"{gzip_rate*234_000_000/1024**3:.2f} GiB gzip for that conditional total. "
                  "Runtime cannot simply be multiplied by 2.925: the H5 sweep is more costly, organizational "
                  "reset/pulse implementations have not been benchmarked, and changed priors/report error can "
                  "change branch costs, trajectories, and cache reuse.", ""]
        h5_large = [row for row in h5_rows if row["job"]["probe"]["organizations"] == 20
                    and row["job"]["probe"]["rounds"] == 50]
        if h5_large:
            rate = max(seconds(row) / row["opportunities"] for row in h5_large)
            projections["h5_secondary_10m_event_proxy_seconds"] = rate * 10_000_000
            lines.append(f"The H5 secondary sweep alone would add 10 million opportunities. Applying the "
                         f"largest completed O20/T50 H5 per-opportunity rate gives **{rate*10_000_000/3600:.2f} "
                         "serial hours**, before any further length-growth penalty; only C2/C5 were probed.")
    lines += ["", "### Memory extrapolation", "",
              "Linear extensions below use each seed's measured RSS change from T20 to T50 at O20, "
              "then extend to T500. Negative slopes are clamped to zero. They are cache-retention scenarios, "
              "not observed 500-round memory measurements or guaranteed limits.", "",
              "| Institution | H | Completed seed pairs | Maximum projected worker RSS at T500 |",
              "| --- | ---: | ---: | ---: |"]
    for institution in ("C2", "C5"):
        for horizon in (1, 3, 5):
            estimates = []
            for seed in range(3):
                p20 = Probe(institution, 20, 20, horizon, .25, .1, True, .05, seed)
                p50 = Probe(institution, 20, 50, horizon, .25, .1, True, .05, seed)
                if p20 in measurements and p50 in measurements:
                    m20, m50 = measurements[p20]["peak_rss_bytes"], measurements[p50]["peak_rss_bytes"]
                    estimates.append(m50 + max(0, (m50 - m20) / 30) * 450)
            estimate = "incomplete" if not estimates else f"{max(estimates)/1024**3:.3f} GiB"
            lines.append(f"| {institution} | {horizon} | {len(estimates)} | {estimate} |")
    lines += ["", "The 2 GiB ceiling was authorized for this pilot, not automatically approved as a production "
              "budget. Do not infer a safe production worker count from CPU count alone. Cache bounding and/or "
              "another approved resource test may be necessary before a production manifest can be frozen.", "",
              "## Failures, incomplete probes, and review boundary", ""]
    incomplete = [job for job in manifest["jobs"] if job["id"] in summary["incomplete_job_ids"]]
    if incomplete:
        lines.append(f"{len(incomplete)} planned executions are incomplete. None was removed or replaced by a favorable setting.")
        lines += ["", "| Execution ID | Kind | Registered settings |", "| --- | --- | --- |"]
        for job in incomplete:
            lines.append(f"| `{job['id']}` | {job['kind']} | `{json.dumps(job['probe'], sort_keys=True)}` |")
    else:
        lines.append("No registered probe, replay, control check, or profile repeat failed or remains incomplete.")
    lines += ["", "The feasibility portion is documented here; **Stage 5 is not closed** because a production "
              "resource budget and reviewed sample-size freeze remain pending. Production execution is a "
              "separate Stage 6 and was not authorized. Production budgets, "
              "extrapolation uncertainty, unsupported organizational-reset/pulse stresses, and any computational "
              "amendments require human review. No setting was chosen based on a favorable economic outcome.", "",
              "## Reproducibility artifacts", "",
              "- `manifest.json`: all predeclared jobs, environment, budgets, generator, and source hashes.",
              "- `source_snapshot/`: exact code, tests, approved documents, and configuration used at execution.",
              "- `preflight_tests.txt`: the complete before-execution validation result.",
              "- `jobs.jsonl` / `summary.json`: per-execution outcomes, timings, memory, status, and incomplete IDs.",
              "- `jobs/*/run.json.gz`: full replayable data/manifest/final state, not just performance summaries.",
              "- `jobs/*/decisions.jsonl`: per-decision timings, cache deltas, evidence richness, and same-state H3/H5 checks.",
              "- `jobs/*/expansion_progress.json`: last uncached-node checkpoint, including for interrupted probes.",
              "- `jobs/*/profile.pstats` / `profile.json`: isolated cProfile diagnostic.",
              "- `analysis.json`: computational aggregates and conditional projection assumptions.", ""]
    analysis = {"execution_summary": summary, "scaling": scaling_statistics,
                "conditional_projections": projections, "production_sizes_frozen": False,
                "sum_recorded_process_peak_rss": peak_bound,
                "c2_c3_full_pilot_pairs_passed": equivalent_pairs,
                "c1_main_benchmarks_passed": c1_benchmarks,
                "additional_validation_failures": equivalence_failures,
                "analysis_source_sha256": sha256(Path(__file__).read_bytes()).hexdigest()}
    write_json(directory / "analysis.json", analysis)
    (directory / "REPORT.md").write_text("\n".join(lines))
    return analysis


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    analyze(args.directory)
