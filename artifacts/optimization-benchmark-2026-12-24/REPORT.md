# Bellman and storage optimization benchmark

Original `planning.py`, `runner.py`, and the independent exhaustive ledger/Fraction solver remain references. No economic assumptions, horizons, conditions, or proposed sample sizes changed. No production experiment ran.

## Design and validation

- Completed paired probes: **72/72**; completed executions: **288/288**. These are the exact existing registered scaling entries: C2/C5, O=2/20, T=20/50, H=1/3/5, three pilot seeds, μ=.25, r=.1, voluntary replacement enabled, ε=.05; other economic settings unchanged.
- Initial preflight: `513 passed in 1.43s`. Final streaming-validation preflight: `561 passed in 1.23s`.
- After the initial 216 executions, adversarial checkpoint tests identified missing exact retired-ID and transaction-ID reuse guards in the streaming draft. These guards were restored and all 72 streaming cases were remeasured. The final paired tables use these latest rows; earlier measurements remain in the raw log. Every refreshed compressed transcript was byte-identical to its first version. No valid registered trajectory or economic setting changed.
- Each original run matched its saved mandatory-pilot outcome digest. Optimized values and actions were checked against that original on every realized opportunity. Maximum absolute diagnostic difference: **8.88e-16**, against the approved 1e-10 tolerance.
- Zero categorical action, realized-path, or final-archive disagreements occurred in completed probes. Full stream decode reconstructs the exact optimized opportunity records, including diagnostic float64 bit patterns; reconstructed archives agree with the original. Small tests additionally compare the independent exhaustive solver, feedback-error sensitivity, eviction, and corruption detection.
- Summed timed benchmark phases: 814.37 seconds (excluding the code-review interval between phases). Peak sampled controller+worker RSS: 1150.9 MiB; physical footprint: 1201.0 MiB. The prior 20-minute/2-GiB safety guard was retained. Each mode ran in a fresh process, serially.
- Incomplete jobs: `[]`; stop reason: `None`.

## Mathematically equivalent reductions

| Institution | Retained planning state | Variables integrated out |
| --- | --- | --- |
| C1 | Empty tuple | Histories, worker phase, migration and turnover; none changes the fixed prior |
| C2 | Each current agent's per-market counts and location, in cyclic schedule order | Organizational counts and identity labels |
| C3 | Current-agent total counts in cyclic schedule order | Market distribution, locations, organizational counts |
| C4 | Organizational success/failure totals, including retired agents | Agent histories, labels, locations and worker phase |
| C5 | Organization totals and scheduled current-agent totals | Market distribution and locations; weights 0/1 reduce to C4/C3 |

All omitted variables are irrelevant under the approved identical-payoff, independent-opportunity model. Actual migration, turnover, IDs, and all evidence are still generated/logged. Only the planning projection is reduced. Cyclic worker rotation removes redundant phase labels. In portable conditions migration integrates to probability one; forced-reset branches remain when they affect agent scores. Identical successors are merged. Report continuations are computed once per reported outcome and reused for both actual service choices.

Flat integer tuple keys eliminate nested dataclass hashing/validation and repeated portable aggregation inside nodes. A 32,768-entry LRU replaces unbounded memoization. Eviction recomputes the same values; it does not truncate the horizon or approximate probabilities. The cache limit is an entry bound, not a universal byte bound for arbitrary topologies/count magnitudes.

## Paired performance

Means use the three prescribed seeds, without exclusion. Core reference/optimized timing excludes legacy JSON serialization. Stream timing includes direct compressed I/O. End-to-end reference timing includes legacy serialization/compression/write. Audits are outside these timers. Worker RSS below is the OS high-water snapshot at the end of timed execution; parent monitoring also covers subsequent audit and process teardown. No profiler/state-retention instrumentation was used in either mode, unlike the previous feasibility pilot.

| Inst | H | O | T | n | Ref core s | Opt core s | Core speedup | Stream s | Ref end-to-end / stream | Ref RSS MiB | Stream RSS MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| C2 | 1 | 2 | 20 | 3 | 0.00445 | 0.00383 | 1.16× | 0.00255 | 2.77× | 27.9 | 27.6 |
| C2 | 1 | 2 | 50 | 3 | 0.01394 | 0.01267 | 1.10× | 0.00565 | 3.59× | 28.6 | 27.6 |
| C2 | 1 | 20 | 20 | 3 | 0.08496 | 0.08531 | 1.00× | 0.01986 | 5.67× | 32.2 | 27.9 |
| C2 | 1 | 20 | 50 | 3 | 0.41471 | 0.41062 | 1.01× | 0.04821 | 10.02× | 41.1 | 28.1 |
| C2 | 3 | 2 | 20 | 3 | 0.20954 | 0.00837 | 25.04× | 0.00685 | 30.99× | 32.5 | 28.0 |
| C2 | 3 | 2 | 50 | 3 | 0.54653 | 0.01726 | 31.66× | 0.01004 | 55.10× | 39.8 | 28.0 |
| C2 | 3 | 20 | 20 | 3 | 0.81347 | 0.08811 | 9.23× | 0.02553 | 32.97× | 43.6 | 28.3 |
| C2 | 3 | 20 | 50 | 3 | 2.22172 | 0.41249 | 5.39× | 0.05407 | 42.37× | 71.1 | 28.6 |
| C2 | 5 | 2 | 20 | 3 | 6.74901 | 0.06370 | 105.95× | 0.06135 | 110.05× | 118.4 | 32.8 |
| C2 | 5 | 2 | 50 | 3 | 18.05941 | 0.07331 | 246.36× | 0.07036 | 256.87× | 240.2 | 33.1 |
| C2 | 5 | 20 | 20 | 3 | 15.50975 | 0.14159 | 109.54× | 0.08629 | 180.59× | 207.2 | 33.3 |
| C2 | 5 | 20 | 50 | 3 | 42.66538 | 0.48351 | 88.24× | 0.11176 | 382.42× | 492.7 | 33.6 |
| C5 | 1 | 2 | 20 | 3 | 0.00262 | 0.00233 | 1.13× | 0.00220 | 2.25× | 28.0 | 27.5 |
| C5 | 1 | 2 | 50 | 3 | 0.00632 | 0.00579 | 1.09× | 0.00486 | 2.27× | 28.3 | 27.6 |
| C5 | 1 | 20 | 20 | 3 | 0.02657 | 0.02543 | 1.04× | 0.01699 | 2.86× | 31.2 | 27.7 |
| C5 | 1 | 20 | 50 | 3 | 0.07368 | 0.06623 | 1.11× | 0.04102 | 2.95× | 36.7 | 27.9 |
| C5 | 3 | 2 | 20 | 3 | 0.18657 | 0.00891 | 20.95× | 0.00742 | 25.50× | 31.5 | 28.2 |
| C5 | 3 | 2 | 50 | 3 | 0.48964 | 0.02692 | 18.19× | 0.01991 | 24.90× | 37.7 | 29.4 |
| C5 | 3 | 20 | 20 | 3 | 1.21394 | 0.08044 | 15.09× | 0.03683 | 33.65× | 53.1 | 29.8 |
| C5 | 3 | 20 | 50 | 3 | 3.74741 | 0.34267 | 10.94× | 0.12819 | 30.00× | 99.8 | 37.5 |
| C5 | 5 | 2 | 20 | 3 | 5.88670 | 0.04403 | 133.69× | 0.04320 | 136.33× | 98.5 | 32.7 |
| C5 | 5 | 2 | 50 | 3 | 14.92688 | 0.12226 | 122.10× | 0.11928 | 125.21× | 223.5 | 40.5 |
| C5 | 5 | 20 | 20 | 3 | 28.57656 | 0.17765 | 160.86× | 0.13886 | 205.99× | 395.5 | 40.4 |
| C5 | 5 | 20 | 50 | 3 | 96.88184 | 0.80401 | 120.50× | 0.57751 | 167.94× | 1057.3 | 55.1 |

**Performance regressions are retained:** 1 grouped configurations have core speedup below 1. Cheap H1 work can be dominated by canonicalization and unchanged realized-ledger overhead. Small-run timing noise and process startup also limit conclusions; no claim of uniform speedup is made.

C2/H1/O20/T20: 0.085310 vs 0.084957 s (0.42% slower).

### Largest recording/population probes: cache and expansion counts

| Inst | H | Ref mean misses | Opt mean misses | Opt max entries | Opt mean evictions |
| --- | ---: | ---: | ---: | ---: | ---: |
| C2 | 1 | 572 | 36 | 36 | 0 |
| C2 | 3 | 34548 | 676 | 676 | 0 |
| C2 | 5 | 523114 | 7060 | 7060 | 0 |
| C5 | 1 | 198 | 42 | 53 | 0 |
| C5 | 3 | 69516 | 12477 | 12764 | 0 |
| C5 | 5 | 1342756 | 72256 | 32768 | 39488 |

## Lossless storage format and retained information

`streaming.py` writes gzip directly as opportunities execute. A private live index retains only current workers, active-ID per-market counts, organization totals, at most one pending report per organization, and exact used-ID membership indexes. ID indexes grow with aliases and funded transactions; this is not a claim of strictly constant RAM for arbitrary run lengths. It never retains complete growing quality-report rows or the opportunity-log list. All actual funded and refused opportunities remain records. Past evidence is the compressed stream, not a second serialized final archive.

The two-byte flags encode actual migration, turnover, voluntary replacement, funding, actual delivery, reported feedback, evasion label, and planned delivery/None. A migration adds an actual destination varint. Three optional diagnostic values are stored as full little-endian IEEE float64; None and signed zero remain distinguishable. No float rounding, quantization, event sampling, selective suppression, or burn-in deletion occurs.

| Original information | Lossless representation / reconstruction |
| --- | --- |
| Conditions, economic/scoring settings, policy, topology, seed, generator version | Once in header |
| Initial state | Keyed-empty recipe for primary runs; otherwise externally supplied initial checkpoint once |
| Opportunity keys and round boundaries | Header schedule, initial round, and record ordinal; every opportunity retained |
| Actual actions and reported feedback | Explicit record bits, including refusals and separate actual/report bits |
| Policy value and two gaps | Optional float64 payloads, without reduced precision |
| Raw random uniforms | Exact original event-keyed generator from header/key; decoder checks recorded gates |
| Agent aliases and transaction IDs | Original opaque identifier recipe plus initial state and replacement flags |
| Buyer-visible identities, scores and counts | Commit-index reconstruction using retained reported evidence and original scope/formula |
| Payoffs, resource costs, buyer harm, welfare, event order | Original Stage 1 kernel and recorded actions |
| Retired identities and archived quality evidence | Replay of ordered identity/report events; optional explicit Stage 2 archive materialization |

A footer stores record count and SHA-256 over header+records; gzip also supplies its CRC. Unknown schemas/generators, truncated records, conflicting random gates, wrong destinations, and checksum/count mismatches are rejected. Fully consume audit iterators to validate the footer. Planner execution is not needed to decode, analyze, or rebuild the archive. The private live index accepts no arbitrary external transaction-ingestion API: canonical scheduled keys occur once in sequence; duplicate/reordered rows are rejected on audit. Exact used-agent and used-transaction indexes also reject reuse of labels from arbitrary preexisting checkpoints, rather than assuming hash uniqueness. The general-purpose Stage 2 duplicate-report ledger remains unchanged as a reference.

Nonempty externally supplied checkpoints are embedded once because their earlier evidence may not exist in another stream. Primary runs start empty and have no checkpoint/archive duplication. Cross-file parent-linked checkpoint deduplication is not implemented. Old pilot and reference benchmark archives are retained as validation evidence, not copied into each production run.

## Storage normalized per million opportunities

**No million-opportunity simulation was run.** Figures below normalize the largest registered 1,000-opportunity runs (O20,T50). Each number includes a standalone header/footer; its per-event contribution becomes smaller in longer runs. The three fixed seeds are averaged.

| Inst | H | Legacy gzip MiB / million | Compact gzip MiB / million | Reduction |
| --- | ---: | ---: | ---: | ---: |
| C2 | 1 | 385.406 | 1.362 | 99.65% |
| C2 | 3 | 387.117 | 1.837 | 99.53% |
| C2 | 5 | 387.139 | 1.829 | 99.53% |
| C5 | 1 | 160.215 | 1.360 | 99.15% |
| C5 | 3 | 287.505 | 2.118 | 99.26% |
| C5 | 5 | 286.918 | 2.645 | 99.08% |

Across all 72 sizes, complete-file rates ranged from 1.415 to 23.325 bytes/opportunity. Small 40-record files have substantial header overhead; they are not used as if that overhead repeated per event in production.

## Proposed production storage configuration under 2 GiB

This is a computational proposal using the existing **unfrozen** primary candidate: 100 replications × 80 cells × 20 organizations × 500 rounds = 80 million opportunities. No horizon, condition, sample count, or economic assumption is reduced.

- One gzip-level-9 compact stream per run, with full float64 diagnostics and every funded/refused opportunity. Keep source, decoder, schema, generator, environment, checksums and campaign manifest once, in a reserved **64 MiB** metadata/filesystem allowance. A 4-KiB allocation unit can waste at most about 31.25 MiB across 8,000 files; verify actual allocation-unit size and include that slack rather than equating logical bytes with disk use.
- Share a serial `StorageBudget(limit_bytes=2*1024**3-64*1024**2)` across output files, initializing used_bytes from existing campaign files on restart. A 64 KiB compressor-close reserve is protected. Exceeding the quota stops explicitly and retains a marked incomplete file; it never discards fields/events, changes sample size, or pretends the run completed. Concurrent writers require controller-assigned disjoint quotas, not independent 2-GiB allowances.
- At the median and maximum large-probe rates, primary data project to **0.142–0.208 GiB**, plus the 64 MiB reserve. These are measured-rate scenarios, not a guarantee that future entropy repeats.
- A structural check independent of observed compression gives **1.695 GiB** of primary raw records plus headers: two-byte flags, at most two diagnostics when Z=0 and three when Z=1, each float64, and at most one destination byte in the half of primary cells with nonzero migration. This assumes the canonical O20/M2 primary layout, keyed-empty initial states, and all 500 rounds retained. Gzip overhead and metadata still count toward the hard runtime byte budget; no compression claim bypasses that guard.
- For the earlier conditional 234-million-opportunity primary+secondary total, the maximum large-probe rate suggests 0.609 GiB of data. This is **not certified**: organizational-reset/pulse stresses and all secondary entropy distributions remain unimplemented/unbenchmarked. Their required events must be added and validated, not silently omitted. If that complete scope cannot fit, further lossless coding or an explicit storage-budget revision is required; reducing the experiment is not an option.

## Limitations and remaining work

The original archive runner is deliberately retained. Only the streaming API eliminates realized archive retention; requesting explicit full archive materialization still consumes history-proportional RAM. Source count indexes are private realized state; hypothetical planning receives only immutable statistics. Storage-budget accounting is serial, not multi-process transactional. Partial files are marked incomplete; automatic crash recovery and parent-linked checkpoint deduplication are not implemented. Organizational-reset and simultaneous all-worker-pulse stresses remain deferred. Compression at 500 rounds and full secondary settings is a projection, not a production execution. No sample sizes are frozen.

## Artifacts

- `manifest.json`, `preflight.txt`, `jobs.jsonl`, `summary.json`: fixed design, validation and raw measurements.
- `references/*.json.gz`: original outcome archives, checked against the saved mandatory pilot.
- `jobs/*-stream/events.agn.gz`: directly streamed, lossless compact transcripts.
- `source_snapshot/`: initial benchmark source; `source_snapshot_validated/`: final streaming-validation revision, with hashes in the manifest.
- `analysis.json` and `production_storage_proposal.json`: machine-readable aggregates and unfrozen storage proposal.
