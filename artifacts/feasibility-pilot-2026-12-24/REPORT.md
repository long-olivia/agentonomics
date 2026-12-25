# Agentonomics: mandatory feasibility pilot

The approved economic settings, main factors, seeds, and horizon sensitivities were unchanged. This report concerns computation and correctness only; it does not test the research hypotheses. No production run was executed and no production sample size was frozen.

## Execution and resource ceiling

- Preflight: `389 passed in 0.63s`.
- Status: **complete**; 306/306 unique registered runs and 327/327 total executions completed.
- Main pilot: 240/240 runs; scaling: 72/72 entries (six entries reuse main runs). Three paired seeds 0,1,2 use namespace `pilot`.
- Total wall time including preflight, worker launches, replay/control/profile diagnostics, serialization, and monitoring: **813.02 s** against 1,200 s.
- Sampled aggregate controller+worker RSS: **1255.34 MiB**; aggregate physical footprint: 1310.10 MiB, against 2,048 MiB.
- The watchdog polls current RSS/physical footprint every 50 ms and reserves 128 MiB and two seconds for safe termination. Worker OS RSS high-water snapshots additionally capture between-sample peaks before the worker's final interpreter/cache teardown. Neither is an instantaneous hard OS memory limit.
- Stop reason: `None`. Unfinished execution IDs are listed in `summary.json`.
- Platform: macOS-26.5.1-arm64-arm-64bit-Mach-O; logical CPUs reported: 8; Python 3.13.7 (v3.13.7:bcee1c32211, Aug 14 2025, 19:10:51) [Clang 16.0.0 (clang-1600.0.26.6)]; pytest 9.0.2. CPU model and physical RAM sysctl queries were sandbox-restricted. Execution was serial.

The 306 unique runs are the exact approved design. Twenty-one additional planned executions are validation/profiling repeats: eight analytical control checks, twelve replay checks, and one profiled repeat. They introduce no new experimental settings. Fresh processes prevent cross-cell cache reuse. All diagnostic work counts toward the pilot budget.

## Correctness and replay

The maximum sum of separately recorded controller/worker OS RSS high-water snapshots was **1132.98 MiB**. The raw harness calls this field `sum_process_peak_rss_upper_bound`, but that name is too strong: worker snapshots precede final interpreter/cache teardown, which can produce a larger monitored peak. Use the aggregate watchdog measurement for observed whole-job peak, and treat 50 ms sampling as a measurement limitation. A future harness should also collect terminated-child resource usage after `wait()`.

- Economic/accounting invariants passed in all 327 completed executions: payment conservation, payoff/welfare identity, resource costs even on refusal, welfare upper bound, actual/report attribution, one report per funded transaction, and atomic round commits.
- Completed analytical controls: 8/8. At C1, always-deliver gives buyer payoff 1, organizational profit .6, and welfare 1.6 per offer. The other three controls withhold, never benefit from resetting, and give buyer payoff −1, organizational profit 1, and welfare 0. These are analytical checks, not mechanism-effect estimates.
- Completed replay checks: 12/12. Each completed replay and the profiled repeat matched its original full serialized outcome digest, not just summary metrics.
- Paired-randomness checks passed: **True**. The first two organizations' first 20 rounds have identical exogenous-draw and initialization digests within each seed across all completed conditions, populations, and lengths. Replication domains/digests differ across seeds. This verifies construction/coupling, not statistical independence empirically.
- Additional saved-data checks: **24/24** full-pilot C2=C3 zero-migration path/final-state pairs and **48/48** C1 main-policy analytical benchmarks passed. Failures: `[]`.
- The 389-test preflight includes the prior exhaustive-oracle, no-future-realized-randomness, institutional-equivalence, divergent-path, and immutable-history checks. Instrumentation has its own output-equivalence test and changes no model decisions.

## Main pilot computation (O=2, T=20, H=3)

| Institution | Runs | Mean simulation seconds | Maximum worker RSS MiB | Mean state-depth expansions | Cache hit rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| C1 | 48 | 0.0539 | 31.2 | 1564 | 37.9% |
| C2 | 48 | 0.0535 | 32.4 | 1583 | 37.6% |
| C3 | 48 | 0.0555 | 32.9 | 1563 | 38.1% |
| C4 | 48 | 0.0533 | 31.4 | 1564 | 37.9% |
| C5 | 48 | 0.0565 | 31.5 | 1584 | 37.5% |

## Registered scaling probes

Simulation times below exclude separately timed same-root H3 shadow solves during H5 runs. They include count/state instrumentation and decision-log writes; they are not uninstrumented timings. RSS includes both primary and shadow caches and instrumentation's reference sets. n is the number of completed seeds, with no selective omission.

| Institution | H | O | Rounds | n | Mean seconds | Max worker RSS MiB | Mean expansions | Mean distinct compact states | Cache hit rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| C2 | 1 | 2 | 20 | 3 | 0.0053 | 27.8 | 39 | 39 | 2.5% |
| C2 | 1 | 2 | 50 | 3 | 0.0150 | 28.5 | 97 | 97 | 2.7% |
| C2 | 1 | 20 | 20 | 3 | 0.0904 | 32.2 | 223 | 223 | 44.3% |
| C2 | 1 | 20 | 50 | 3 | 0.4158 | 41.3 | 572 | 572 | 42.8% |
| C2 | 3 | 2 | 20 | 3 | 0.2068 | 32.4 | 4816 | 4148 | 58.9% |
| C2 | 3 | 2 | 50 | 3 | 0.5360 | 40.3 | 12179 | 10475 | 59.0% |
| C2 | 3 | 20 | 20 | 3 | 0.7524 | 44.2 | 13042 | 10789 | 67.9% |
| C2 | 3 | 20 | 50 | 3 | 2.1950 | 72.7 | 34548 | 28569 | 67.8% |
| C2 | 5 | 2 | 20 | 3 | 6.6181 | 133.2 | 99606 | 75658 | 76.2% |
| C2 | 5 | 2 | 50 | 3 | 17.3419 | 280.7 | 250509 | 189956 | 76.1% |
| C2 | 5 | 20 | 20 | 3 | 15.5781 | 228.0 | 197788 | 140627 | 80.3% |
| C2 | 5 | 20 | 50 | 3 | 41.6937 | 495.6 | 523114 | 371410 | 80.4% |
| C5 | 1 | 2 | 20 | 3 | 0.0035 | 27.7 | 21 | 21 | 48.3% |
| C5 | 1 | 2 | 50 | 3 | 0.0080 | 28.2 | 45 | 45 | 55.3% |
| C5 | 1 | 20 | 20 | 3 | 0.0322 | 31.2 | 81 | 81 | 79.8% |
| C5 | 1 | 20 | 50 | 3 | 0.0846 | 36.8 | 198 | 198 | 80.2% |
| C5 | 3 | 2 | 20 | 3 | 0.1832 | 31.5 | 3930 | 3347 | 60.6% |
| C5 | 3 | 2 | 50 | 3 | 0.4787 | 38.2 | 10328 | 8808 | 60.3% |
| C5 | 3 | 20 | 20 | 3 | 1.2112 | 52.5 | 22065 | 18399 | 64.8% |
| C5 | 3 | 20 | 50 | 3 | 3.7109 | 103.7 | 69516 | 58309 | 63.7% |
| C5 | 5 | 2 | 20 | 3 | 5.5614 | 109.0 | 85045 | 65872 | 75.0% |
| C5 | 5 | 2 | 50 | 3 | 14.8019 | 249.6 | 225047 | 174437 | 74.7% |
| C5 | 5 | 20 | 20 | 3 | 28.6243 | 415.7 | 394633 | 295389 | 77.2% |
| C5 | 5 | 20 | 50 | 3 | 94.1872 | 1103.0 | 1342756 | 1020240 | 76.0% |

A state expansion is one uncached `(compact_state, remaining_horizon)` evaluation. Distinct compact states ignore remaining horizon. Cache hits, misses, entries, and per-decision expansions/times/evidence depth are preserved in each job directory.

### Matched scaling ratios

Ratios below average over the three fixed seeds. Time is measured, not an asymptotic guarantee.

| Institution | H | O: 2→20 at T=20 | T: 20→50 at O=20 | H: 3→5 at O=20,T=50 |
| --- | ---: | ---: | ---: | ---: |
| C2 | 1 | 17.07× | 4.60× | — |
| C2 | 3 | 3.64× | 2.92× | — |
| C2 | 5 | 2.35× | 2.68× | 19.00× |
| C5 | 1 | 9.32× | 2.62× | — |
| C5 | 3 | 6.61× | 3.06× | — |
| C5 | 5 | 5.15× | 3.29× | 25.38× |

### Horizon truncation and evidence-rich decisions

Completed H5 probes compared H3 and H5 on **9240 identical root states**; **1815** reset/delivery choices differed. These are diagnostics of truncation, not evidence of institutional efficacy and not a basis for choosing the favorable horizon.

| H | Organization evidence count | Decisions | Median milliseconds |
| --- | --- | ---: | ---: |
| 3 | 0–9 | 2640 | 1.524 |
| 3 | 10–29 | 3960 | 3.480 |
| 3 | 30+ | 2640 | 3.583 |
| 5 | 0–9 | 2640 | 26.518 |
| 5 | 10–29 | 3960 | 81.362 |
| 5 | 30+ | 2640 | 91.659 |

These buckets mix institutions and trajectories and therefore do not identify a causal effect of evidence depth; the raw decision logs allow finer computational diagnostics.

## Observed bottlenecks and model-preserving improvements

One C5/O2/T20/H3/seed0 measurement was repeated under cProfile and excluded from scaling averages. Largest self-time entries:

| Function | Calls | Self seconds | Cumulative seconds |
| --- | ---: | ---: | ---: |
| `<built-in method builtins.sum>` | 204316 | 0.0801 | 0.2116 |
| `portable` | 83228 | 0.0478 | 0.1860 |
| `_replace` | 35248 | 0.0354 | 0.3537 |
| `<built-in method builtins.hash>` | 191824 | 0.0334 | 0.0594 |
| `__post_init__` | 18850 | 0.0314 | 0.2612 |
| `__post_init__` | 106749 | 0.0215 | 0.0215 |
| `_solve_uncached` | 3914 | 0.0182 | 0.6536 |
| `replace` | 35248 | 0.0156 | 0.3791 |

The measured hotspots include repeated portable-count aggregation, frozen dataclass construction/validation, and state hashing. Exact branching and retained state-depth results make H5 substantially more expensive. The realized runner also repeatedly scans/copies cumulative evidence, while final serialization duplicates archive/log structures; their cost can grow at longer recording lengths not tested here.

Recommended future computational changes, all requiring the existing exhaustive-oracle, replay, and institution-equivalence validations before another pilot:

1. Store/hash compact integer statistics more cheaply and avoid recomputing portable sums and revalidating already-valid internal immutable states at every branch. Preserve public validation.
   Also canonicalize institution-irrelevant planning state after oracle validation: C1 needs no history, C4 needs organizational totals, and portable-agent/combined scopes need agent totals rather than their marketplace distribution. Keep the full realized archive and visibility filters.
2. Use a memory-bounded transposition/LRU cache or root-scoped cache lifetime. Eviction recomputes the same Bellman values; it changes performance, not incentives, probabilities, or the horizon.
3. Maintain deterministic committed count indexes for realized transitions and stream append-only event logs/checkpoints to disk. Retain round-end visibility, archival evidence, and duplicate rejection.
4. Run independent jobs in a bounded process pool only after a RAM budget is approved. Event keys already support schedule-independent replay; aggregate worker memory must constrain concurrency.
5. Reuse actual count/state equivalences and optimize native hot loops only after proving the same actions/values within the approved tolerance. Do not shorten H, drop conditions, alter priors, or select seeds because of economic outcomes.

## Conditional production projections (not a size freeze)

The **unfrozen candidate** 100 replications × 80 primary cells × 20 organizations × 500 rounds contains **8,000 runs and 80,000,000 opportunities**. Nothing of that size was executed.

| Runtime scenario, serial | Estimated time | Assumption |
| --- | ---: | --- |
| Main-pilot linear-work scaling | 30.30 hours | Mean all-cell O2/T20 simulation cost per opportunity scales linearly; optimistic about longer histories. |
| Largest measured O20/T50 H3 rate | 83.27 hours | Maximum measured C2/C5 high-turnover/reset rate applied to all 80 cells; a workload proxy, not a bound. |
| Quadratic recording-cost scenario | 832.68 hours | Per-opportunity cost increases tenfold between 50 and 500 rounds due to accumulated-state work. |

These are alternative scenarios, not confidence limits or guaranteed lower/upper bounds. The longest observed recording length is 50, not 500. Instrumentation, OS scheduling, cache growth, changed trajectory/state reuse, serialization, and multiprocessing can move actual runtime outside this range. Pilot process-launch/diagnostic overhead is not multiplied as if it were a per-opportunity economic cost.

Raw full-result JSON storage projects to **166.42 GiB**; gzip to **18.21 GiB**, using mean serialized bytes per opportunity from all 240 main pilot runs. This includes opportunity logs, final archive, and identity changes, but excludes backups, decision instrumentation, profiler traces, and database indexes. Compression and archive duplication can change at longer horizons/lengths.

Additional one-factor sweeps, reusing baseline cells and inactive combined-weight endpoints, have 144 extra candidate cells: k/c/H/discount/prior each 20, weights 4, worker count 10, report error 10, and organizational reset 20. The pulse adds 10 more beyond reused no-pulse controls. At the same unfrozen sizes, this totals **234 million opportunities** including the primary design; control sampling is unspecified and excluded.
The same storage rates imply 486.79 GiB raw / 53.25 GiB gzip for that conditional total. Runtime cannot simply be multiplied by 2.925: the H5 sweep is more costly, organizational reset/pulse implementations have not been benchmarked, and changed priors/report error can change branch costs, trajectories, and cache reuse.

The H5 secondary sweep alone would add 10 million opportunities. Applying the largest completed O20/T50 H5 per-opportunity rate gives **263.40 serial hours**, before any further length-growth penalty; only C2/C5 were probed.

### Memory extrapolation

Linear extensions below use each seed's measured RSS change from T20 to T50 at O20, then extend to T500. Negative slopes are clamped to zero. They are cache-retention scenarios, not observed 500-round memory measurements or guaranteed limits.

| Institution | H | Completed seed pairs | Maximum projected worker RSS at T500 |
| --- | ---: | ---: | ---: |
| C2 | 1 | 3 | 0.175 GiB |
| C2 | 3 | 3 | 0.493 GiB |
| C2 | 5 | 3 | 4.523 GiB |
| C5 | 1 | 3 | 0.119 GiB |
| C5 | 3 | 3 | 0.892 GiB |
| C5 | 5 | 3 | 11.308 GiB |

The 2 GiB ceiling was authorized for this pilot, not automatically approved as a production budget. Do not infer a safe production worker count from CPU count alone. Cache bounding and/or another approved resource test may be necessary before a production manifest can be frozen.

## Failures, incomplete probes, and review boundary

No registered probe, replay, control check, or profile repeat failed or remains incomplete.

The feasibility portion is documented here; **Stage 5 is not closed** because a production resource budget and reviewed sample-size freeze remain pending. Production execution is a separate Stage 6 and was not authorized. Production budgets, extrapolation uncertainty, unsupported organizational-reset/pulse stresses, and any computational amendments require human review. No setting was chosen based on a favorable economic outcome.

## Reproducibility artifacts

- `manifest.json`: all predeclared jobs, environment, budgets, generator, and source hashes.
- `source_snapshot/`: exact code, tests, approved documents, and configuration used at execution.
- `preflight_tests.txt`: the complete before-execution validation result.
- `jobs.jsonl` / `summary.json`: per-execution outcomes, timings, memory, status, and incomplete IDs.
- `jobs/*/run.json.gz`: full replayable data/manifest/final state, not just performance summaries.
- `jobs/*/decisions.jsonl`: per-decision timings, cache deltas, evidence richness, and same-state H3/H5 checks.
- `jobs/*/expansion_progress.json`: last uncached-node checkpoint, including for interrupted probes.
- `jobs/*/profile.pstats` / `profile.json`: isolated cProfile diagnostic.
- `analysis.json`: computational aggregates and conditional projection assumptions.
