# Production-length computational benchmark

Validation only; no institutional effect estimates, outcome comparisons, or production runs.

Namespace `validation-production-length-2026-12-24-v1`; seeds 0,1,2. All probes O=20, A=2, M=2, T=500. The design was fixed before execution: all five institutions at H3, both epsilon/Z levels, mu=.25/r=.1, three seeds (60); C2/C5 H5 at both epsilon levels, Z=1, three seeds (12); all institutions at H3, mu=r=0, Z=0, both epsilon levels, seed0 (10). All other economic settings are unchanged. No settings were selected using outcomes.

Completed 82/82 configurations, each independently rerun: 820,000 opportunities per pass. All 82 replays are byte-identical, all transcripts fully audited; independent accounting identities passed on every decoded opportunity. All five raw uniforms agree across every configuration for each seed; the three seed fingerprints differ. Tests: `563 passed in 1.40s`.

Elapsed 219.23s, including cold processes, both simulation passes and audits. Sampled controller+worker peak RSS 77.8 MiB, footprint 65.6 MiB. Guards: 20 minutes and 2 GiB aggregate memory, 2 GiB output quota with 64 MiB reserve. Incomplete: []; stop: None.

## Measurements

Cold fresh-process streaming execution includes gzip I/O. Replay uses a new planner with empty cache. RSS is OS high-water through the first execution; process/controller peaks also cover audits and replay. Means include all fixed seeds; largest-cache figures include retained entries and repeated expansions after eviction. Storage includes full header/footer and all events/diagnostics. No history archive is materialized.

| Institution | H | mu/r | Z | epsilon | n | Run mean s | Run max s | Replay mean s | Audit mean s | Peak RSS MiB | gzip KiB | MiB/million | Cache misses mean | Max entries | Hit rate |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C1 | 3 | 0/0 | 0 | 0 | 1 | 0.385 | 0.385 | 0.402 | 0.361 | 29.5 | 1.25 | 0.122 | 3 | 3 | 100.0% |
| C1 | 3 | 0/0 | 0 | 0.05 | 1 | 0.400 | 0.400 | 0.396 | 0.345 | 29.6 | 1.25 | 0.123 | 3 | 3 | 100.0% |
| C1 | 3 | 0.25/0.1 | 0 | 0 | 3 | 0.422 | 0.426 | 0.426 | 0.388 | 29.9 | 5.06 | 0.494 | 3 | 3 | 100.0% |
| C1 | 3 | 0.25/0.1 | 0 | 0.05 | 3 | 0.437 | 0.453 | 0.421 | 0.399 | 29.8 | 5.06 | 0.494 | 3 | 3 | 100.0% |
| C1 | 3 | 0.25/0.1 | 1 | 0 | 3 | 0.435 | 0.438 | 0.445 | 0.394 | 29.9 | 5.17 | 0.505 | 3 | 3 | 100.0% |
| C1 | 3 | 0.25/0.1 | 1 | 0.05 | 3 | 0.441 | 0.447 | 0.457 | 0.403 | 29.9 | 5.17 | 0.505 | 3 | 3 | 100.0% |
| C2 | 3 | 0/0 | 0 | 0 | 1 | 0.471 | 0.471 | 0.489 | 0.350 | 38.1 | 1.52 | 0.148 | 14000 | 14000 | 36.4% |
| C2 | 3 | 0/0 | 0 | 0.05 | 1 | 0.487 | 0.487 | 0.480 | 0.348 | 38.2 | 1.53 | 0.149 | 14000 | 14000 | 36.4% |
| C2 | 3 | 0.25/0.1 | 0 | 0 | 3 | 1.281 | 1.302 | 1.327 | 0.379 | 54.2 | 7.39 | 0.722 | 221264 | 32768 | 46.7% |
| C2 | 3 | 0.25/0.1 | 0 | 0.05 | 3 | 1.296 | 1.343 | 1.303 | 0.380 | 54.4 | 7.39 | 0.721 | 221264 | 32768 | 46.7% |
| C2 | 3 | 0.25/0.1 | 1 | 0 | 3 | 0.513 | 0.518 | 0.545 | 0.442 | 31.3 | 9.46 | 0.924 | 228 | 228 | 98.0% |
| C2 | 3 | 0.25/0.1 | 1 | 0.05 | 3 | 0.505 | 0.509 | 0.517 | 0.434 | 31.7 | 9.46 | 0.924 | 676 | 676 | 94.6% |
| C2 | 5 | 0.25/0.1 | 1 | 0 | 3 | 0.556 | 0.663 | 0.519 | 0.434 | 32.1 | 9.39 | 0.917 | 1228 | 1228 | 92.9% |
| C2 | 5 | 0.25/0.1 | 1 | 0.05 | 3 | 0.562 | 0.572 | 0.578 | 0.431 | 36.6 | 9.39 | 0.917 | 7060 | 7060 | 86.5% |
| C3 | 3 | 0/0 | 0 | 0 | 1 | 0.426 | 0.426 | 0.470 | 0.360 | 31.6 | 1.52 | 0.148 | 3500 | 3500 | 73.1% |
| C3 | 3 | 0/0 | 0 | 0.05 | 1 | 0.437 | 0.437 | 0.437 | 0.365 | 31.7 | 1.53 | 0.149 | 3500 | 3500 | 73.1% |
| C3 | 3 | 0.25/0.1 | 0 | 0 | 3 | 0.508 | 0.523 | 0.505 | 0.394 | 35.2 | 7.39 | 0.722 | 9524 | 10336 | 63.3% |
| C3 | 3 | 0.25/0.1 | 0 | 0.05 | 3 | 0.503 | 0.513 | 0.505 | 0.392 | 35.3 | 7.40 | 0.722 | 9524 | 10336 | 63.3% |
| C3 | 3 | 0.25/0.1 | 1 | 0 | 3 | 0.500 | 0.513 | 0.508 | 0.448 | 31.4 | 5.44 | 0.531 | 13 | 13 | 99.9% |
| C3 | 3 | 0.25/0.1 | 1 | 0.05 | 3 | 0.511 | 0.518 | 0.516 | 0.490 | 31.5 | 5.43 | 0.531 | 31 | 31 | 99.7% |
| C4 | 3 | 0/0 | 0 | 0 | 1 | 0.416 | 0.416 | 0.410 | 0.350 | 31.0 | 1.64 | 0.160 | 2751 | 2751 | 78.4% |
| C4 | 3 | 0/0 | 0 | 0.05 | 1 | 0.410 | 0.410 | 0.411 | 0.348 | 31.2 | 1.65 | 0.161 | 3001 | 3001 | 77.4% |
| C4 | 3 | 0.25/0.1 | 0 | 0 | 3 | 0.485 | 0.553 | 0.473 | 0.410 | 31.3 | 6.09 | 0.595 | 2751 | 2751 | 78.4% |
| C4 | 3 | 0.25/0.1 | 0 | 0.05 | 3 | 0.459 | 0.460 | 0.453 | 0.388 | 31.5 | 6.09 | 0.595 | 3001 | 3001 | 77.4% |
| C4 | 3 | 0.25/0.1 | 1 | 0 | 3 | 0.465 | 0.495 | 0.460 | 0.398 | 31.8 | 6.37 | 0.622 | 2751 | 2751 | 78.4% |
| C4 | 3 | 0.25/0.1 | 1 | 0.05 | 3 | 0.441 | 0.450 | 0.448 | 0.384 | 31.9 | 6.37 | 0.622 | 3001 | 3001 | 77.4% |
| C5 | 3 | 0/0 | 0 | 0 | 1 | 0.454 | 0.454 | 0.444 | 0.360 | 31.4 | 1.73 | 0.169 | 3375 | 3375 | 73.8% |
| C5 | 3 | 0/0 | 0 | 0.05 | 1 | 0.443 | 0.443 | 0.445 | 0.362 | 31.8 | 1.74 | 0.170 | 3625 | 3625 | 72.4% |
| C5 | 3 | 0.25/0.1 | 0 | 0 | 3 | 1.049 | 1.113 | 1.005 | 0.401 | 53.1 | 8.86 | 0.866 | 158990 | 32768 | 18.8% |
| C5 | 3 | 0.25/0.1 | 0 | 0.05 | 3 | 1.026 | 1.057 | 1.017 | 0.391 | 53.4 | 8.87 | 0.866 | 160369 | 32768 | 18.7% |
| C5 | 3 | 0.25/0.1 | 1 | 0 | 3 | 1.395 | 1.450 | 1.364 | 0.400 | 58.2 | 10.88 | 1.063 | 145422 | 32768 | 55.9% |
| C5 | 3 | 0.25/0.1 | 1 | 0.05 | 3 | 1.519 | 1.556 | 1.534 | 0.417 | 59.0 | 10.94 | 1.068 | 166513 | 32768 | 56.0% |
| C5 | 5 | 0.25/0.1 | 1 | 0 | 3 | 5.507 | 5.683 | 5.432 | 0.411 | 58.5 | 11.81 | 1.153 | 694758 | 32768 | 70.4% |
| C5 | 5 | 0.25/0.1 | 1 | 0.05 | 3 | 6.967 | 7.046 | 6.822 | 0.406 | 59.0 | 11.82 | 1.154 | 893188 | 32768 | 71.3% |

## Production recommendation

Recommend the original primary candidate, subject to human manifest freeze: n=100 paired replications, all 80 cells, O20/A2/M2, 500 rounds, H3, transient 1–100 and primary 101–500. Keep both epsilon levels, Z availability levels, mobility/turnover levels, all five institutions, all 26 contrasts and one joint Holm family. Namespace production, seeds 0–99; validation data excluded. The accompanying inert JSON enumerates every cell and contrast term. It does not authorize or launch runs.

At the maximum observed H3 per-run time, 8,000 primary runs project to 3.46 serial hours before audit/controller overhead. Using the maximum H3 bytes/opportunity gives 0.084 GiB primary data, plus 0.0625 GiB reserved metadata/filesystem slack. This uses 500-round measured files, not extrapolation from 50 rounds. It is a conservative measured-rate scenario, not a bound for unmeasured corners or secondaries.

Use one gzip9 AGNS1 stream/run, serial workers, 32,768-entry cache, full float64 diagnostics, all 500 rounds, source/environment/decoder saved once, and no final archive copies. Enforce a shared 2 GiB minus 64 MiB serial quota; count all existing/partial files at restart. Check disk allocated bytes as well as logical bytes. A 4 KiB allocation unit wastes at most 31.25 MiB for 8,000 files, within the reserve. The prior raw-record structural ceiling remains about 1.695 GiB plus metadata before gzip, under the unchanged canonical primary layout. Unexpected quota exhaustion must stop explicitly, without dropping evidence, seeds, rounds or conditions.

These representative checks do not exhaust all 80 cells, prove a global runtime bound, establish precision/power, or certify all secondary storage. No horizon/sample-size changes are recommended. Retain every §10 sweep and both pulse windows (101–110, 101–150). Organizational-reset optimization and simultaneous all-worker pulse remain unsupported and require implementation/validation plus a resource appendix before full-scope production approval. Do not silently omit them to fit 2 GiB. Runtime/storage margins for the primary design do not certify those additional mechanisms. No primary manifest is frozen by this computational recommendation.
