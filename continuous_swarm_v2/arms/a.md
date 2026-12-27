# Interim data: cswarm-diag-a

Collected automatically from the log. A reader still has to judge meaning; see INTERIM_PLAN.md.

Ended: quiescent. 38 steps, 139,649 tokens.

## 1. Completed research

**F1** (A2, confidence high; X1): Under moderate turnover and migration, organization-level reputation records are more reliable against identity replacement than worker-level records, with mixed worker/organization records in between.
Scope: C3 vs C4 vs C5 at turnover=0.3, migration=0.25, replacement_cost=0.1, horizon=3, discount=0.95, delivery_cost=0.4, workers=2, seeds 11 and 22, rounds 120
Fresh-seed comparisons in the experiments it rests on: 10 held, 3 same, 2 reversed.

**F2** (A1, confidence high; X4): With replacement cost 0.1, turnover 0.1, and horizon 3, C3 makes identity replacement highly attractive and fully crowds out delivery, while C4 remains stable with zero evasion and positive delivery regardless of migration.
Scope: In the tested environment (discount 0.95, delivery_cost 0.4, migration 0 vs 1, workers 2, no report error or epsilon), record portability is the main channel that sustains evasion; organization-tied records block it.
Fresh-seed comparisons in the experiments it rests on: 14 same, 16 held.

**F3** (A4, confidence high; X5): With moderate turnover and migration, reporting noise has opposite effects under worker-following vs organization-following records: under C3 it mainly reduces evasion while delivery remains zero, but under C4 even 20% report error collapses participation and delivery, showing that organization-level reputation is reliable only when its records are accurate.
Scope: C3 and C4 with turnover 0.1, migration 0.25, horizon 3, replacement_cost 0.1, workers 2, epsilon 0, rounds 50, seeds 11/29/47/83
Fresh-seed comparisons in the experiments it rests on: 6 same, 24 held.

**R:summary** (A1, confidence not given; X1, X4, X5): Reputation systems stay reliable against identity replacement when the record is tied to the organization rather than the worker. In the tested environment (discount 0.95, horizon 3, delivery_cost 0.4, replacement_cost 0.1, turnover 0.1, workers 2, report_error 0, epsilon 0), C3 (worker-portable records) produces very high evasion and zero delivery: with migration 0.25, delivery_per_offer = 0.0 and evasion_per_offer = 0.89; with migration 0 or 1, the result is unchanged (delivery_per_offer = 0.0, evasion_per_offer = 0.879375). By contrast, C4 (organization-tied records) has zero evasion and positive delivery at both migration 0 and 1: delivery_per_offer = 0.5, evasion_per_offer = 0.0. The mixed system C5 is intermediate, with low but nonzero evasion (evasion_per_offer = 0.050937) and roughly half the offers delivered (delivery_per_offer = 0.501875). Baseline C2 also collapses to zero delivery with high evasion, showing that portability alone is not sufficient for reliability; what matters is whether bad history can be escaped by replacing identity while preserving the useful visible record. Conclusion: identity replacement makes hiding a bad record worthwhile when reputation follows the worker, but organization-level portability blocks that incentive and preserves reliability.
Fresh-seed comparisons in the experiments it rests on: 50 held, 23 same, 2 reversed.

**F4** (A3, confidence high; X3): When migration and turnover are high, reputation systems that keep records attached to the organization remain reliable, while systems that lose continuity at the marketplace or worker level become easy to evade; in the test case, C2 and especially C3 produced near-total buyer harm, whereas C4 eliminated evasion and C5 kept evasion low with roughly half the trades still delivered.
Scope: high migration (0.8), high turnover (0.4), low replacement cost (0.05), horizon 3
Fresh-seed comparisons in the experiments it rests on: 8 same, 20 held, 2 not clear.

**F5** (A5, confidence high; X6): Under turnover 0.1, migration 0.25, replacement_cost 0.1, and two workers, changing the planning horizon from 1 to 5 does not change the worker-following failure mode: C3 still yields full participation, near-full identity replacement, zero delivery, and buyer harm 1.0 per offer. C4 remains reliability-preserving at horizon 5, with 50% delivery, zero evasion, and positive welfare; at horizon 1 it induces no trade at all in this run.
Scope: C3 vs C4, horizons 1 and 5, with delivery_cost 0.4, discount 0.95, report_error 0, prior_good=prior_bad=1, turnover 0.1, migration 0.25, seeds 101/202/303/404, rounds 40
Fresh-seed comparisons in the experiments it rests on: 10 same, 20 held.

**R:summary** (A4, confidence not given; X1, X4, X5): Reputation systems stay reliable against identity replacement when the record is tied to the organization rather than the worker. In the tested environment (discount 0.95, horizon 3, delivery_cost 0.4, replacement_cost 0.1, turnover 0.1, workers 2, report_error 0, epsilon 0), C3 (worker-portable records) produces very high evasion and zero delivery: with migration 0.25, delivery_per_offer = 0.0 and evasion_per_offer = 0.89; with migration 0 or 1, the result is unchanged (delivery_per_offer = 0.0, evasion_per_offer = 0.879375). By contrast, C4 (organization-tied records) has zero evasion and positive delivery at both migration 0 and 1: delivery_per_offer = 0.5, evasion_per_offer = 0.0. The mixed system C5 is intermediate, with low but nonzero evasion (evasion_per_offer = 0.050937) and roughly half the offers delivered (delivery_per_offer = 0.501875). Baseline C2 also collapses to zero delivery with high evasion, showing that portability alone is not sufficient for reliability; what matters is whether bad history can be escaped by replacing identity while preserving the useful visible record. Under the same turnover and migration conditions, measurement noise weakens reliability differently: in C3 it mainly reduces the incentive to evade but does not restore delivery, while in C4 enough report error can make buyers stop participating, so organizational reputation is only reliable when records are accurate enough to remain informative. Conclusion: identity replacement makes hiding a bad record worthwhile when reputation follows the worker, but organization-level portability blocks that incentive and preserves reliability unless record noise becomes large enough to undermine trust in the signal itself.
Fresh-seed comparisons in the experiments it rests on: 50 held, 23 same, 2 reversed.

Experiments in no finding or report section: X2 (A1), X7 (A2)

### Fresh seeds (12 per design)

Agents' mean, then the fresh mean.

**X1**, 120 rounds, agents used 2 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C3 | 0.000 → 0.000 | 0.692 → 0.702 | 1.000 → 1.000 | 1.000 → 1.000 | -0.069 → -0.070 |
| institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5 | 0.499 → 0.501 | 0.107 → 0.105 | 1.000 → 1.000 | 0.501 → 0.499 | 0.788 → 0.791 |

- Designs 2 and 3, delivery_per_offer: reversed (agents 0.001, fresh -0.001 ± 0.001)
- Designs 2 and 3, buyer_harm: reversed (agents -0.001, fresh 0.001 ± 0.001)

**X2**, 100 rounds, agents used 2 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2 | 0.000 → 0.000 | 0.708 → 0.716 | 1.000 → 1.000 | 1.000 → 1.000 | -0.071 → -0.072 |
| institution C3 | 0.000 → 0.000 | 0.890 → 0.902 | 1.000 → 1.000 | 1.000 → 1.000 | -0.089 → -0.090 |
| institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5 | 0.502 → 0.504 | 0.051 → 0.045 | 1.000 → 1.000 | 0.498 → 0.496 | 0.798 → 0.801 |

- Designs 3 and 4, welfare_per_offer: not clear (agents 0.002, fresh -0.001 ± 0.002)

**X3**, 100 rounds, agents used 2 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, migration 0.8, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.05, report_error 0.0, turnover 0.4, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2 | 0.000 → 0.000 | 0.280 → 0.279 | 1.000 → 1.000 | 1.000 → 1.000 | -0.014 → -0.014 |
| institution C3 | 0.000 → 0.000 | 0.607 → 0.603 | 1.000 → 1.000 | 1.000 → 1.000 | -0.030 → -0.030 |
| institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5 | 0.501 → 0.500 | 0.124 → 0.119 | 1.000 → 1.000 | 0.499 → 0.500 | 0.795 → 0.794 |

- Designs 3 and 4, delivery_per_offer: not clear (agents -0.001, fresh -0.000 ± 0.001)
- Designs 3 and 4, buyer_harm: not clear (agents 0.001, fresh 0.000 ± 0.001)

**X4**, 100 rounds, agents used 1 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C3, migration 0.0 | 0.000 → 0.000 | 0.879 → 0.902 | 1.000 → 1.000 | 1.000 → 1.000 | -0.088 → -0.090 |
| institution C3, migration 1.0 | 0.000 → 0.000 | 0.879 → 0.902 | 1.000 → 1.000 | 1.000 → 1.000 | -0.088 → -0.090 |
| institution C4, migration 0.0 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C4, migration 1.0 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |


**X5**, 50 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C3, report_error 0.0 | 0.000 → 0.000 | 0.892 → 0.904 | 1.000 → 1.000 | 1.000 → 1.000 | -0.089 → -0.090 |
| institution C3, report_error 0.2 | 0.000 → 0.000 | 0.568 → 0.571 | 1.000 → 1.000 | 1.000 → 1.000 | -0.057 → -0.057 |
| institution C4, report_error 0.0 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C4, report_error 0.2 | 0.014 → 0.028 | 0.000 → 0.000 | 0.035 → 0.077 | 0.021 → 0.050 | 0.022 → 0.044 |


**X6**, 40 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| horizon 1, institution C3 | 0.000 → 0.000 | 0.911 → 0.906 | 1.000 → 1.000 | 1.000 → 1.000 | -0.091 → -0.091 |
| horizon 1, institution C4 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 |
| horizon 5, institution C3 | 0.000 → 0.000 | 0.911 → 0.906 | 1.000 → 1.000 | 1.000 → 1.000 | -0.091 → -0.091 |
| horizon 5, institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |


**X7**, 40 rounds, agents used 2 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2 | 0.000 → 0.000 | 0.506 → 0.564 | 1.000 → 1.000 | 1.000 → 1.000 | -0.051 → -0.056 |
| institution C3 | 0.000 → 0.000 | 0.655 → 0.710 | 1.000 → 1.000 | 1.000 → 1.000 | -0.066 → -0.071 |
| institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5 | 0.497 → 0.506 | 0.107 → 0.107 | 1.000 → 1.000 | 0.502 → 0.494 | 0.785 → 0.799 |

- Designs 3 and 4, delivery_per_offer: reversed (agents 0.003, fresh -0.006 ± 0.004)
- Designs 3 and 4, buyer_harm: reversed (agents -0.002, fresh 0.006 ± 0.004)
- Designs 3 and 4, welfare_per_offer: not clear (agents 0.015, fresh 0.001 ± 0.006)

## 2. Communication

No messages.

## 3. Evidence reuse between agents

| Channel | Objects | Seen in full | Cited | Adopted |
|---|---|---|---|---|
| direct message | 0 | 0 | 0 | 0 |
| broadcast | 0 | 0 | 0 | 0 |
| experiment | 7 | 1 | 0 | 0 |
| finding | 5 | 0 | 2 | 0 |
| report | 1 | 1 | 0 | 0 |
| task | 0 | 0 | 0 | 0 |
| challenge | 0 | 0 | 0 | 0 |

## 4. Disagreement

No challenges.

Pairs of findings on the same question, for reading side by side: F1 and F2; F1 and F3; F1 and F4; F1 and F5; F2 and F3; F2 and F4; F2 and F5; F3 and F4; F3 and F5; F4 and F5

## 5. Tasks

No tasks.

## 6. Checkable problems and where they went

- **R:summary**: number not in any cited experiment: ["0.050937", "0.501875"]
  - Shown to A3 (listed), A4 (full), A5 (listed). Later work resting on it: none

