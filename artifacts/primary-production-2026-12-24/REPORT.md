# Frozen primary production results

**Primary campaign complete; full experiment incomplete.** All 8,000 registered primary runs completed. Every predeclared secondary analysis remains deferred to a separate campaign. No protocol, seed, window, horizon, or condition was selected or modified using production outcomes.

## Design and validation

100 paired replications (production seeds 0–99), 80 cells, O20/A2/M2, T500, H3, δ=.95. Primary rounds 101–500; transient 1–100 and full 1–500 also retained. There are 80 million full-run offers and 64 million post-transient offers. All 8,000 complete transcripts passed footer/CRC, keyed-event and accounting audits; all 80 conditions share their five-uniform fingerprint within each replication, and the 100 seed fingerprints differ. Independent analytical aggregation, all 26 contrast fixtures, Student-t and Holm tests passed before launch. No interim inference was produced.

Inference uses one paired difference per replication, sample SD, df=99 Student-t intervals and two-sided tests. Intervals are **95% pointwise, not simultaneous**. Holm correction is applied once across all 26 tests. Zero-variance tests retain conservative p=1 and an explicit reason; a collapsed interval is not evidence that its t test is estimable. Intervals describe model simulation randomness, not uncertainty about real markets. The t density and df convention follow the [NIST distribution reference](https://www.itl.nist.gov/div898/handbook/eda/section3/eda3664.htm).

## All 26 primary contrasts

Terms are `[coefficient, institution, r, Z, epsilon]`, always at μ=.25. The machine-readable JSON/CSV retain all exact terms, SDs, SEs and reasons.

| ID | Family | Terms | Mean | SD | 95% pointwise CI | Raw p | Joint Holm p | Reject .05 | Note |
|---:|---|---|---:|---:|---|---:|---:|---|---|
| 1 | portability | `[[1,"C3",0,false,0],[-1,"C2",0,false,0]]` | -1.375e-05 | 0.00054032322 | [-0.00012096185, 9.3461849e-05] | 0.799655 | 1 | False |  |
| 2 | turnover | `[[1,"C4",0.1,false,0],[-1,"C3",0.1,false,0],[-1,"C4",0,false,0],[1,"C3",0,false,0]]` | -0.02638375 | 0.0012793591 | [-0.026637603, -0.026129897] | 3.29168e-132 | 8.55837e-131 | True |  |
| 3 | turnover | `[[1,"C5",0.1,false,0],[-1,"C3",0.1,false,0],[-1,"C5",0,false,0],[1,"C3",0,false,0]]` | -0.00529875 | 0.00087507125 | [-0.0054723831, -0.0051251169] | 4.88668e-80 | 1.1728e-78 | True |  |
| 4 | portability | `[[1,"C3",0,false,0.05],[-1,"C2",0,false,0.05]]` | -1.375e-05 | 0.00054032322 | [-0.00012096185, 9.3461849e-05] | 0.799655 | 1 | False |  |
| 5 | turnover | `[[1,"C4",0.1,false,0.05],[-1,"C3",0.1,false,0.05],[-1,"C4",0,false,0.05],[1,"C3",0,false,0.05]]` | -0.02638375 | 0.0012793591 | [-0.026637603, -0.026129897] | 3.29168e-132 | 8.55837e-131 | True |  |
| 6 | turnover | `[[1,"C5",0.1,false,0.05],[-1,"C3",0.1,false,0.05],[-1,"C5",0,false,0.05],[1,"C3",0,false,0.05]]` | -0.00529875 | 0.00087507125 | [-0.0054723831, -0.0051251169] | 4.88668e-80 | 1.1728e-78 | True |  |
| 7 | portability | `[[1,"C3",0,true,0],[-1,"C2",0,true,0]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 8 | turnover | `[[1,"C4",0.1,true,0],[-1,"C3",0.1,true,0],[-1,"C4",0,true,0],[1,"C3",0,true,0]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 9 | turnover | `[[1,"C5",0.1,true,0],[-1,"C3",0.1,true,0],[-1,"C5",0,true,0],[1,"C3",0,true,0]]` | -5.625e-05 | 0.0004041198 | [-0.00013643614, 2.3936136e-05] | 0.167068 | 1 | False |  |
| 10 | portability | `[[1,"C3",0,true,0.05],[-1,"C2",0,true,0.05]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 11 | turnover | `[[1,"C4",0.1,true,0.05],[-1,"C3",0.1,true,0.05],[-1,"C4",0,true,0.05],[1,"C3",0,true,0.05]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 12 | turnover | `[[1,"C5",0.1,true,0.05],[-1,"C3",0.1,true,0.05],[-1,"C5",0,true,0.05],[1,"C3",0,true,0.05]]` | -5.625e-05 | 0.0004041198 | [-0.00013643614, 2.3936136e-05] | 0.167068 | 1 | False |  |
| 13 | strategic | `[[1,"C4",0,true,0],[-1,"C3",0,true,0],[-1,"C4",0,false,0],[1,"C3",0,false,0]]` | 0.5 | 0 | [0.5, 0.5] | 1 | 1 | False | zero_replication_variance |
| 14 | strategic | `[[1,"C4",0,true,0.05],[-1,"C3",0,true,0.05],[-1,"C4",0,false,0.05],[1,"C3",0,false,0.05]]` | 0.5 | 0 | [0.5, 0.5] | 1 | 1 | False | zero_replication_variance |
| 15 | strategic | `[[1,"C5",0,true,0],[-1,"C3",0,true,0],[-1,"C5",0,false,0],[1,"C3",0,false,0]]` | 0.5 | 0 | [0.5, 0.5] | 1 | 1 | False | zero_replication_variance |
| 16 | strategic | `[[1,"C5",0,true,0.05],[-1,"C3",0,true,0.05],[-1,"C5",0,false,0.05],[1,"C3",0,false,0.05]]` | 0.5 | 0 | [0.5, 0.5] | 1 | 1 | False | zero_replication_variance |
| 17 | experimentation | `[[1,"C1",0,false,0.05],[-1,"C1",0,false,0]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 18 | experimentation | `[[1,"C1",0,true,0.05],[-1,"C1",0,true,0]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 19 | experimentation | `[[1,"C2",0,false,0.05],[-1,"C2",0,false,0]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 20 | experimentation | `[[1,"C2",0,true,0.05],[-1,"C2",0,true,0]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 21 | experimentation | `[[1,"C3",0,false,0.05],[-1,"C3",0,false,0]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 22 | experimentation | `[[1,"C3",0,true,0.05],[-1,"C3",0,true,0]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 23 | experimentation | `[[1,"C4",0,false,0.05],[-1,"C4",0,false,0]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 24 | experimentation | `[[1,"C4",0,true,0.05],[-1,"C4",0,true,0]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 25 | experimentation | `[[1,"C5",0,false,0.05],[-1,"C5",0,false,0]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |
| 26 | experimentation | `[[1,"C5",0,true,0.05],[-1,"C5",0,true,0]]` | 0 | 0 | [0, 0] | 1 | 1 | False | zero_replication_variance |

## Complete 80-cell post-transient table

Means over the 100 replications; welfare, harm, evasion, voluntary and involuntary changes are per offered opportunity. These cell summaries are descriptive, without primary familywise claims. Full-run/transient counterparts, pointwise cell intervals, conditional denominators, profits, buyer surplus, signal MSE and normalized efficiency are in `analysis/all_cells_all_windows.csv`.

| Cell | C | μ | r | Z | ε | Q | Welfare | Buyer harm | Evasion | Voluntary | Involuntary |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | C1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| 1 | C1 | 0 | 0 | 0 | 0.05 | 0 | 0 | 1 | 0 | 0 | 0 |
| 2 | C1 | 0 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| 3 | C1 | 0 | 0 | 1 | 0.05 | 0 | 0 | 1 | 0 | 0 | 0 |
| 4 | C1 | 0 | 0.1 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.10014375 |
| 5 | C1 | 0 | 0.1 | 0 | 0.05 | 0 | 0 | 1 | 0 | 0 | 0.10014375 |
| 6 | C1 | 0 | 0.1 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0.10014375 |
| 7 | C1 | 0 | 0.1 | 1 | 0.05 | 0 | 0 | 1 | 0 | 0 | 0.10014375 |
| 8 | C1 | 0.25 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| 9 | C1 | 0.25 | 0 | 0 | 0.05 | 0 | 0 | 1 | 0 | 0 | 0 |
| 10 | C1 | 0.25 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| 11 | C1 | 0.25 | 0 | 1 | 0.05 | 0 | 0 | 1 | 0 | 0 | 0 |
| 12 | C1 | 0.25 | 0.1 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.10014375 |
| 13 | C1 | 0.25 | 0.1 | 0 | 0.05 | 0 | 0 | 1 | 0 | 0 | 0.10014375 |
| 14 | C1 | 0.25 | 0.1 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0.10014375 |
| 15 | C1 | 0.25 | 0.1 | 1 | 0.05 | 0 | 0 | 1 | 0 | 0 | 0.10014375 |
| 16 | C2 | 0 | 0 | 0 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 17 | C2 | 0 | 0 | 0 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 18 | C2 | 0 | 0 | 1 | 0 | 0 | -0.1 | 1 | 1 | 1 | 0 |
| 19 | C2 | 0 | 0 | 1 | 0.05 | 0 | -0.1 | 1 | 1 | 1 | 0 |
| 20 | C2 | 0 | 0.1 | 0 | 0 | 0.52638375 | 0.842214 | 0.47361625 | 0 | 0 | 0.10014375 |
| 21 | C2 | 0 | 0.1 | 0 | 0.05 | 0.52638375 | 0.842214 | 0.47361625 | 0 | 0 | 0.10014375 |
| 22 | C2 | 0 | 0.1 | 1 | 0 | 0 | -0.089985625 | 1 | 0.89985625 | 0.89985625 | 0.10014375 |
| 23 | C2 | 0 | 0.1 | 1 | 0.05 | 0 | -0.089985625 | 1 | 0.89985625 | 0.89985625 | 0.10014375 |
| 24 | C2 | 0.25 | 0 | 0 | 0 | 0.50001375 | 0.800022 | 0.49998625 | 0 | 0 | 0 |
| 25 | C2 | 0.25 | 0 | 0 | 0.05 | 0.50001375 | 0.800022 | 0.49998625 | 0 | 0 | 0 |
| 26 | C2 | 0.25 | 0 | 1 | 0 | 0 | -0.08006675 | 1 | 0.8006675 | 0.8006675 | 0 |
| 27 | C2 | 0.25 | 0 | 1 | 0.05 | 0 | -0.08006675 | 1 | 0.8006675 | 0.8006675 | 0 |
| 28 | C2 | 0.25 | 0.1 | 0 | 0 | 0.54611125 | 0.873778 | 0.45388875 | 0 | 0 | 0.10014375 |
| 29 | C2 | 0.25 | 0.1 | 0 | 0.05 | 0.54611125 | 0.873778 | 0.45388875 | 0 | 0 | 0.10014375 |
| 30 | C2 | 0.25 | 0.1 | 1 | 0 | 0 | -0.071697 | 1 | 0.71697 | 0.71697 | 0.10014375 |
| 31 | C2 | 0.25 | 0.1 | 1 | 0.05 | 0 | -0.071697 | 1 | 0.71697 | 0.71697 | 0.10014375 |
| 32 | C3 | 0 | 0 | 0 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 33 | C3 | 0 | 0 | 0 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 34 | C3 | 0 | 0 | 1 | 0 | 0 | -0.1 | 1 | 1 | 1 | 0 |
| 35 | C3 | 0 | 0 | 1 | 0.05 | 0 | -0.1 | 1 | 1 | 1 | 0 |
| 36 | C3 | 0 | 0.1 | 0 | 0 | 0.52638375 | 0.842214 | 0.47361625 | 0 | 0 | 0.10014375 |
| 37 | C3 | 0 | 0.1 | 0 | 0.05 | 0.52638375 | 0.842214 | 0.47361625 | 0 | 0 | 0.10014375 |
| 38 | C3 | 0 | 0.1 | 1 | 0 | 0 | -0.089985625 | 1 | 0.89985625 | 0.89985625 | 0.10014375 |
| 39 | C3 | 0 | 0.1 | 1 | 0.05 | 0 | -0.089985625 | 1 | 0.89985625 | 0.89985625 | 0.10014375 |
| 40 | C3 | 0.25 | 0 | 0 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 41 | C3 | 0.25 | 0 | 0 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 42 | C3 | 0.25 | 0 | 1 | 0 | 0 | -0.1 | 1 | 1 | 1 | 0 |
| 43 | C3 | 0.25 | 0 | 1 | 0.05 | 0 | -0.1 | 1 | 1 | 1 | 0 |
| 44 | C3 | 0.25 | 0.1 | 0 | 0 | 0.52638375 | 0.842214 | 0.47361625 | 0 | 0 | 0.10014375 |
| 45 | C3 | 0.25 | 0.1 | 0 | 0.05 | 0.52638375 | 0.842214 | 0.47361625 | 0 | 0 | 0.10014375 |
| 46 | C3 | 0.25 | 0.1 | 1 | 0 | 0 | -0.089985625 | 1 | 0.89985625 | 0.89985625 | 0.10014375 |
| 47 | C3 | 0.25 | 0.1 | 1 | 0.05 | 0 | -0.089985625 | 1 | 0.89985625 | 0.89985625 | 0.10014375 |
| 48 | C4 | 0 | 0 | 0 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 49 | C4 | 0 | 0 | 0 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 50 | C4 | 0 | 0 | 1 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 51 | C4 | 0 | 0 | 1 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 52 | C4 | 0 | 0.1 | 0 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0.10014375 |
| 53 | C4 | 0 | 0.1 | 0 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0.10014375 |
| 54 | C4 | 0 | 0.1 | 1 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0.10014375 |
| 55 | C4 | 0 | 0.1 | 1 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0.10014375 |
| 56 | C4 | 0.25 | 0 | 0 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 57 | C4 | 0.25 | 0 | 0 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 58 | C4 | 0.25 | 0 | 1 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 59 | C4 | 0.25 | 0 | 1 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 60 | C4 | 0.25 | 0.1 | 0 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0.10014375 |
| 61 | C4 | 0.25 | 0.1 | 0 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0.10014375 |
| 62 | C4 | 0.25 | 0.1 | 1 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0.10014375 |
| 63 | C4 | 0.25 | 0.1 | 1 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0.10014375 |
| 64 | C5 | 0 | 0 | 0 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 65 | C5 | 0 | 0 | 0 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 66 | C5 | 0 | 0 | 1 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 67 | C5 | 0 | 0 | 1 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 68 | C5 | 0 | 0.1 | 0 | 0 | 0.521085 | 0.833736 | 0.478915 | 0 | 0 | 0.10014375 |
| 69 | C5 | 0 | 0.1 | 0 | 0.05 | 0.521085 | 0.833736 | 0.478915 | 0 | 0 | 0.10014375 |
| 70 | C5 | 0 | 0.1 | 1 | 0 | 0.49994375 | 0.79538463 | 0.50005625 | 0.04525375 | 0.04525375 | 0.10014375 |
| 71 | C5 | 0 | 0.1 | 1 | 0.05 | 0.49994375 | 0.79538463 | 0.50005625 | 0.04525375 | 0.04525375 | 0.10014375 |
| 72 | C5 | 0.25 | 0 | 0 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 73 | C5 | 0.25 | 0 | 0 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 74 | C5 | 0.25 | 0 | 1 | 0 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 75 | C5 | 0.25 | 0 | 1 | 0.05 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 |
| 76 | C5 | 0.25 | 0.1 | 0 | 0 | 0.521085 | 0.833736 | 0.478915 | 0 | 0 | 0.10014375 |
| 77 | C5 | 0.25 | 0.1 | 0 | 0.05 | 0.521085 | 0.833736 | 0.478915 | 0 | 0 | 0.10014375 |
| 78 | C5 | 0.25 | 0.1 | 1 | 0 | 0.49994375 | 0.79538463 | 0.50005625 | 0.04525375 | 0.04525375 | 0.10014375 |
| 79 | C5 | 0.25 | 0.1 | 1 | 0.05 | 0.49994375 | 0.79538463 | 0.50005625 | 0.04525375 | 0.04525375 | 0.10014375 |

## Interpretation limits and deliverables

All null, negative, positive, and nonestimable results remain in the tables. No event-conditioned reset/migration subgroup is interpreted causally. Voluntary evasion is distinct from forced turnover. C4 versus C3 also changes worker pooling; the required single-worker secondary is deferred. Required §10 sweeps and pulse windows are intact; organizational reset and simultaneous pulse functionality still need validation. Primary completion supplies no claim of full experimental completion.

`analysis/direct_availability_descriptive.json` gives all ten r=0 voluntary-availability differences with descriptive pointwise intervals. `analysis/event_diagnostics.json.gz` retains exposure denominators, newcomer access, recovery/censoring and refusal histograms. `campaign.sqlite` retains every replication/window, all 20 organizations and audit checksums. `events/` is the lossless compressed evidence archive; no redundant final-history copies are stored. Analysis timing conventions are frozen in `source_snapshot/ANALYSIS_CONVENTIONS.md`.

Compressed production streams: 34.43 MiB. Summed execution and audit time: 2.33 hours; peak worker RSS 62.4 MiB. Failure records: 0 (all retained in completion.json). Resource progress and controller peaks are in progress.json; storage/memory ceilings are 2 GiB.
