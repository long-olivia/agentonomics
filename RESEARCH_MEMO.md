# Accountability under replaceable identities

Internal research memorandum · 24 December 2026

## Executive summary

Agentonomics asks whether portable reputation sustains cooperation across marketplaces and organizational identity protects accountability when workers are replaceable. Across 23,400 new trajectories, the answer is conditional. Portable reputation shows no supported primary improvement. Organizational records resist cheap worker-level evasion, but individual reputation sometimes performs better; free organizational replacement destroys that advantage. These are model results, not observations of AI behavior.

Accountability may need to survive whichever identity layer can cheaply be abandoned. This establishes neither institutional novelty nor commercial value. The next question concerns honest organizations making incompatible commitments against shared resources before information or intervention catches up. Conventional automation must be the baseline; neither AI-specific risk nor institutional effectiveness should be presumed.

## Motivation and completed experiment

What infrastructure would make an economy of autonomous intelligence cooperative, comprehensible, and governable? Cheap, scalable, replaceable intelligence is a future assumption, not an experimental finding. Trustworthy actors could still make collectively infeasible commitments. This experiment examines bilateral incentives, not that systemic proposition.

Twenty organizations each control two workers across two marketplaces, receiving one offer per round and allocating workers round-robin. Fresh buyers cannot switch sellers. Organizations maximize profit using exact rolling three-opportunity optimization, discounting at .95, without future realized randomness; workers have no independent preferences. Buyers see authorized reputation, never hidden affiliation or replacement history. Competition, capacity constraints, bankruptcy, and interorganizational dependencies are absent.[^model]

Funding transfers price 1; delivery benefits the buyer by 2 and costs the organization .4. With funding indicator x, delivery d, and voluntary worker replacement z, buyer payoff is x(2d−1), organizational payoff x(1−.4d)−.1z, and welfare 1.6xd−.1z. Replacement costs apply even after refusal. Migration precedes involuntary turnover, voluntary replacement, funding, delivery, and round-end feedback commitment. Baseline feedback is truthful. Buyers interpret score (1+successes)/(2+successes+failures) as delivery probability, funding at scores ≥.5 and otherwise with experimentation probability ε∈{0,.05}.

C1 reveals no reputation; C2 uses marketplace-specific agent records; C3 portable agent records; C4 portable organizational records; C5 averages agent and organizational scores equally. Agent replacement starts fresh records while archiving evidence; baseline organizational identity persists. Voluntary evasion requires prior negative feedback and a score-improving reset; costless involuntary turnover is recorded separately.

The primary factorial crosses five institutions, migration μ∈{0,.25}, turnover r∈{0,.1}, voluntary replacement availability Z∈{0,1}, and ε: 80 cells, each with 100 paired seeds and 500 rounds, measuring rounds 101–500. Event-keyed randomness supports paired comparisons despite divergent decisions. Throughput Q is successful delivery per offered opportunity; welfare, funded nondelivery harm, and evasion remain distinct outcomes.

| Campaign | New trajectories | Matched baseline references |
|---|---:|---:|
| Primary | 8,000 | 0 |
| Supported sensitivities | 12,400 | 1,000 |
| Organizational replacement | 2,000 | 1,000 |
| Worker pulse | 1,000 | 1,000 |
| Total | 23,400 | 3,000 |

Baseline references and overlapping sensitivity panels are not independent replications. Counts exclude pilots, validation fixtures, and replays.[^execution]

## Findings and their evidential status

**Primary inference.** All 26 two-sided tests share Holm correction; intervals below are 95% pointwise paired Student-t intervals over 100 replications, not simultaneous intervals or real-market uncertainty estimates. At μ=.25, portability C3−C2 without voluntary replacement is −.00001375 [−.00012096185,.00009346185]; with replacement it is zero. Neither supports improvement or proves general equivalence.[^primary]

Only four primary tests reject, all negative: the turnover difference-in-differences, comparing r=.1 versus 0 without voluntary replacement, is −.02638375 [−.02663760261,−.02612989739] for C4 relative to C3, and −.00529875 [−.00547238312,−.00512511688] for C5. Holm p-values are 8.55837×10⁻¹³¹ and 1.17280×10⁻⁷⁸, respectively; each result repeats at both ε levels. This is a smaller turnover-induced gain under organizational scoring, not declining C4 throughput: fresh worker records increase C3 delivery.

The strategic difference-in-differences—replacement enabled versus disabled, organizational scoring relative to C3, at r=0—is +.5 for C4/C5 at both ε values. Every replication agrees: interval [.5,.5], but the frozen zero-variance convention assigns nonestimable t tests p=1. This substantial path regularity is not an estimable significance claim or universal theorem. With replacement enabled, C3 has Q=0, welfare −.1, harm 1; C4/C5 have Q=.5, welfare .8, harm .5. Histories show C3 resetting score 1/3 to newcomer .5, obtaining funding, then withholding. Worker resets cannot erase C4's record. All ten primary experimentation contrasts are zero; below-threshold access was inactive on these primary post-transient paths.[^mechanisms]

**Exploratory sensitivities.** Eight one-factor sweeps fix μ=.25,r=.1,Z=1; they do not re-estimate the primary strategic difference-in-differences. Cheap resets preserve the organizational separation, including with one worker, but k=.5 removes C3 evasion: C3 Q=.52638375 exceeds C4 .5 and C5 .521085; welfare is .842214, .8, and .833736 respectively. The paired throughput differences and intervals equal the negative values above, now exploratory. H=1 or discount zero yields Q=0 everywhere; so does pessimistic prior (1,3), even with experimentation. At 10% feedback error, C4 Q=.00009625 [.00003469785,.00015780215] without experimentation, versus .1381675 with ε=.05. Persistent records can preserve erroneous penalties. Optimistic priors leave C5 Q=.25 while its evasion exceeds C3's: throughput and evasion need not improve together. C5's agent-only weight endpoint matches C3 structurally.[^sensitivity]

**Organizational replacement.** Resetting the organization retires every worker identity while preserving the latent controller and opportunity budget. With K=0, C4/C5 reset every measured offer: Q=0, welfare 0, harm 1. Relative to disabled reset, C4 ΔQ=−.5 [−.5,−.5], nonestimable p=1; C5 ΔQ=−.49994375 [−.50002393614,−.49986356386], exploratory. Newcomer funding restores exploitation at the higher identity layer. C2/C3 save replacement costs without improving cooperation. At K=1 no organizational reset is chosen and measured outcomes equal baseline; this is an observed result, not universal invariance.[^stress]

**Worker pulse.** Unannounced costless replacement of all workers after round 100 preserves organizational evidence. C2 ΔQ is +.0993 [.09594515508,.10265484492] in rounds 101–110 and +.01986 [.01918903102,.02053096898] in 101–150, at both ε values. C1/C3/C4/C5 throughput differences and all refusal differences are zero. C4's worker-history invariance is structural; C3/C5's nulls reflect the sampled cycle alignment. Worker resilience therefore cannot establish universal identity-evasion resilience.[^stress]

## Interpretation and objections

Persistence of accountability rather than actor identity is a defensible conditional interpretation. Evasion can migrate between layers. Preserved organizational evidence and newcomer funding at .5 are stipulated; their incentive consequences, reversals, and noise sensitivity are informative. Cost, foresight, and entry beliefs qualify stronger claims.

An economist could object that fixed prices, exogenous matching, heuristic buyer beliefs, and truncated optimization exclude equilibrium adaptation. A distributed systems researcher could challenge assumed authentic affiliation and perfect evidence transfer. An AI safety researcher could reject equating profit-maximizing controllers with aligned organizations. These limit interpretation.

The experiment establishes neither that AI economies require novel institutions nor that existing legal, financial, identity, or contractual mechanisms are insufficient. Commercial value, generalization beyond finite-horizon planning, systemic failures among trustworthy organizations, and independent infrastructure's ability to detect or prevent them remain untested.

## Next question: coordination before commitments become irreversible

Start with three honest organizations: a shared supplier and two customers, one owing a downstream deliverable to the other. Customers commit against advertised capacity before obtaining reservations; this acceptance rule is a modeling assumption, not an implication of trustworthiness. Each reports truthfully and checks feasibility using current information. Stale observations can produce incompatible resource claims; missed supply can propagate downstream.

Analytically enumerate two competing commitments before expanding the model. Vary commitment rate λ, information latency τI, intervention latency τA, and the presence of the downstream obligation. Candidate exposure measures are λτI and λτA. Hold utilization, resource buffers, and initial exposure fixed when changing speed, separating latency from ordinary overload; compare linked and disconnected obligations to identify propagation. Measure unmet commitments, cascade size, losses, and the fraction reversible before deadlines.

Unresolved commitments might increase failures, but batching, adaptation, and conditional contracts could reverse that relationship. Match conventional automated firms on rules, rates, resources, and information: identical outcomes indicate a generic coordination problem. Novelty requires separate literature assessment.

Compare shared commitment visibility, authoritative resource reservation, and circuit breakers, charging information, delay, and foregone-trade costs. Reservation prevents modeled double allocation by construction; that alone cannot establish broad institutional effectiveness. Support would require a fixed-load latency effect and consequential propagation beyond isolated allocation failures. Null or reversed effects would falsify monotonicity in the specified model. The direction becomes uninteresting if it merely reproduces queue saturation or a stale-read race cheaply resolved by conventional reservation. No large campaign is yet warranted.

## Evidence-audit qualification

Protocol headers and `production_executed:false` retain pre-execution status; secondary reports retain then-deferred tasks. Final completion records supersede these historical statuses, not economic assumptions. Constant-effect intervals and p=1 follow the explicit convention.[^execution]

[^model]: [Specification §§3–10](/Users/olivialong/Documents/GitHub/agentonomics/SPECIFICATION.md); [assumptions A02–A25](/Users/olivialong/Documents/GitHub/agentonomics/ASSUMPTIONS.md).
[^execution]: Completion records: [primary](/Users/olivialong/Documents/GitHub/agentonomics/artifacts/primary-production-2026-12-24/analysis/completion.json), [sensitivities](/Users/olivialong/Documents/GitHub/agentonomics/artifacts/supported-secondary-2026-12-24/analysis/completion.json), [final stresses](/Users/olivialong/Documents/GitHub/agentonomics/artifacts/final-deferred-2026-12-24/analysis/completion.json). Each campaign retains `frozen_manifest.json`, SQLite counts, and `REPORT.md` alongside these records.
[^primary]: [Primary contrasts, IDs 1–26](/Users/olivialong/Documents/GitHub/agentonomics/artifacts/primary-production-2026-12-24/analysis/primary_contrasts.csv); [complete primary report](/Users/olivialong/Documents/GitHub/agentonomics/artifacts/primary-production-2026-12-24/REPORT.md).
[^mechanisms]: [Existing-history mechanism audit, μ=.25](/Users/olivialong/Documents/GitHub/agentonomics/artifacts/secondary-mechanisms-2026-12-24/MECHANISMS.md).
[^sensitivity]: [All sensitivity cells/windows](/Users/olivialong/Documents/GitHub/agentonomics/artifacts/supported-secondary-2026-12-24/analysis/all_sweeps_all_windows.csv); [paired institutional differences](/Users/olivialong/Documents/GitHub/agentonomics/artifacts/supported-secondary-2026-12-24/analysis/paired_institutional_differences.json). Select `primary` window and the stated sweep, institution, and ε.
[^stress]: [All stress paired comparisons](/Users/olivialong/Documents/GitHub/agentonomics/artifacts/final-deferred-2026-12-24/analysis/all_paired_comparisons.csv); [complete stress report](/Users/olivialong/Documents/GitHub/agentonomics/artifacts/final-deferred-2026-12-24/REPORT.md). Organization results use `measurement`; pulse results use `pulse10`/`pulse50`.

## Conclusion

- **Known:** Persistent organizational records can resist worker-level evasion under specified incentives; free organizational replacement defeats that mechanism.
- **Unknown:** Whether these institutions generalize, add value beyond existing mechanisms, or address systemic coordination failures.
- **Next:** Derive the smallest shared-resource commitment model separating latency, overload, propagation, and conventional automation.
