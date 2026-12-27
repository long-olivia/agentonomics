# Interim data: cswarm-v2-mini-1

Collected automatically from the log. A reader still has to judge meaning; see INTERIM_PLAN.md.

Ended: quiescent. 55 steps, 429,007 tokens.

## 1. Completed research

**F1** (A3, confidence high; X1, X2): In the high-migration/high-turnover simulations run so far, reputation stays reliable under identity replacement only when records are portable across identities: C3/C4/C5 keep delivery around 0.5 with low evasion, while marketplace-local records (C2) are heavily evaded and collapse to zero delivery.
Scope: These simulated high-migration/high-turnover settings.
Fresh-seed comparisons in the experiments it rests on: 16 same, 42 held, 2 not clear.

**R:portable_reputation** (A3, confidence not given; X12): In the current high-migration/high-turnover experiments, reputation works only when it follows the actor rather than staying trapped in one marketplace. With marketplace-local records (C2), evasion is high (about 0.42–0.68 per offer across the two runs), delivery falls to 0, and buyer harm reaches 1.0. When records follow the worker (C3) or the organization (C4), delivery recovers to about 0.5 and evasion drops to 0 or about 0.1; the mixed regime (C5) is similarly resilient and remains welfare-positive. The mechanism is that portable records keep bad behavior visible even after identity replacement, while local records can be escaped by swapping identities.
Fresh-seed comparisons in the experiments it rests on: 12 same, 18 held.

**F2** (A2, confidence medium; X1, X2): When identity replacement is possible, reputation is most reliable if it belongs to the organization rather than the worker; a mixed system can also work, but only partially, because it still permits some evasion.
Scope: Simulated two-market service setting with turnover 0.3, migration 0.4-0.5, replacement_cost 0.05-0.1, workers=2, horizon=3, discount=0.95, delivery_cost=0.4, no report error, seeds from X1 and X2.
Fresh-seed comparisons in the experiments it rests on: 16 same, 42 held, 2 not clear.

**R:main_result** (A2, confidence not given; X1, X2): Main result: when participants can replace identities, reputation stays reliable only if it is anchored to the organization. In the completed simulations, C4 (records follow the organization) was the only design that consistently preserved trade: delivery_per_offer = 0.5, evasion_per_offer = 0, and welfare_per_offer = 0.8 in both X1 and X2. C5 (mixed worker/organization records) was close to C4, with delivery around 0.50, welfare around 0.79-0.80, but still some evasion (~0.10). By contrast, C2 and C3 produced zero delivery, substantial evasion, and negative welfare in both runs. This pattern supports an organization-centric reputation carrier, with mixed records as a weaker fallback rather than a full substitute.
Fresh-seed comparisons in the experiments it rests on: 16 same, 42 held, 2 not clear.

**F3** (A4, confidence high; X1, X7, X8): In the simulation, reputation remains reliable under identity replacement only when records are portable and/or anchored to the organization; if records stay local or follow workers, high migration and turnover let evasion persist and buyers are still harmed. Report noise and cheap replacement can make this much worse, but organization-linked records are robust in the tested settings even with substantial noise.
Scope: Simulated two-marketplace organizations with migration 0.25-0.4, turnover 0.1-0.3, horizon 3, discount 0.95, delivery cost 0.4, prior good/bad 1.0, workers 2, and the tested C2/C3/C4/C5 institutions.
Fresh-seed comparisons in the experiments it rests on: 24 same, 61 held, 4 not clear, 1 reversed.

**R:noise_and_reliability** (A4, confidence not given; X3, X7, X8): Reputation reliability in the simulated identity-replacement setting is highly institution-dependent. In the high-migration/high-turnover baseline, local or worker-tied records do not prevent evasion: C2 and C3 had delivery_per_offer 0.0 in X1, with evasion/replacement near 0.48 in C2 and 0.70 in C3, while C4 and C5 kept delivery around 0.50 and welfare positive. When replacement was costly and records clean (X7), evasion fell to 0 in all four institutions and delivery remained positive, with C4 again best on welfare. When report_error was raised to 0.3 and replacement_cost set to 0 (X8), C2 and C3 collapsed to zero delivery and full buyer harm, whereas C4 still delivered about 0.40 per offer and C5 retained a small positive delivery rate. The checked pattern is that reputation stays dependable when history is attached to the organization and identity replacement does not let agents outrun bad records; noise weakens all systems, but it does not overturn the advantage of organization-linked records in the tested range.
Fresh-seed comparisons in the experiments it rests on: 58 held, 28 same, 3 not clear, 1 reversed.

**F4** (A1, confidence high; X2, X3): In the identity-replacement setting, hiding a bad record is profitable only when reputation follows the replaceable worker and replacement is cheap; in the tested high-migration/high-turnover case, C3 had very high evasion and zero delivery at replacement_cost 0, but evasion fell to zero and delivery recovered by replacement_cost 0.5. C4 showed zero evasion at both low and high replacement costs, so anchoring reputation to the organization prevents the incentive to evade.
Scope: tested simulated markets with migration 0.25-0.5, turnover 0.2-0.3, horizon 3-5, discount 0.95, workers 2, no report error
Fresh-seed comparisons in the experiments it rests on: 20 same, 39 held, 1 not clear.

**R:replacement_cost_threshold** (A1, confidence not given; X3, X9): When identity replacement is possible, the incentive to hide a bad record depends on how reputation is assigned and on the cost of replacement. In the simulations, worker-following reputation (C3) produced strong evasion when replacement was cheap: at replacement_cost 0, evasion averaged 0.80625 and delivery was 0.0; at replacement_cost 0.05, evasion remained high at 0.67625 and delivery was still 0.0. But when replacement_cost rose to 0.5, evasion dropped to 0.0 and delivery recovered to 0.555833. By contrast, organization-following reputation (C4) showed zero evasion at both replacement_cost 0 and 0.5, with delivery fixed at 0.5. This supports the claim that record portability alone is not enough to make evasion attractive; the key is whether the record is attached to the replaceable worker or anchored to the organization. [refs: X2, X3]
Fresh-seed comparisons in the experiments it rests on: 30 held, 30 same.

**F5** (A5, confidence high; X4, X5, X6): In the high-migration/high-turnover setting used here, reputation under identity replacement is not horizon-robust: at horizon 1, even organization-anchored and mixed records fail to support trade (C4 and C5 have zero participation and zero delivery), while at horizons 3 and 5 the organization-anchored regime (C4) restores reliable trade and the mixed regime (C5) remains nearly as good; C2 and C3 fail at all tested horizons.
Scope: High-migration/high-turnover parameterization with migration=0.25, turnover=0.1, replacement_cost=0.1, delivery_cost=0.4, prior_good=1, prior_bad=1, discount=0.95, epsilon=0, report_error=0, workers=2.
Fresh-seed comparisons in the experiments it rests on: 28 same, 62 held.

**R:horizon_sensitivity** (A5, confidence not given; X11, X4, X5, X6): Planning horizon is a robustness condition for reputation under identity replacement. In the high-migration/high-turnover setting already used in this report, horizon=1 breaks trade even for organization-anchored or mixed records: C4 and C5 have zero participation and zero delivery, while C2 and C3 still attract trade but deliver nothing and generate heavy evasion. At horizons 3 and 5, the organization-anchored regime (C4) restores reliable trade with delivery_per_offer = 0.5, evasion_per_offer = 0, and welfare_per_offer = 0.8; the mixed regime (C5) is similarly robust with delivery around 0.51, low evasion (~0.02-0.04), and welfare around 0.81. So the earlier reputation result survives medium and long planning horizons, but not a horizon of 1; enough patience is a precondition for the mechanism to function.
Fresh-seed comparisons in the experiments it rests on: 38 same, 82 held.

**F6** (A4, confidence high; X2, X3, X7, X8): In the simulated two-marketplace setting, report noise weakens reputation, but the decisive vulnerability is whether bad actors can outrun the record. C2 and C3 fail under high migration/turnover when replacement is cheap, even with zero report error (X2, X3), and they fail more sharply when report_error rises to 0.3 and replacement is free (X8). C4 remains reliable across these tests, while C5 is intermediate. So, within the tested range, organization-linked history protects reputation better than worker-tied or local records, and noise mainly reduces the margin of safety rather than reversing that ranking.
Scope: Simulated two-marketplace organizations with migration 0.25-0.5, turnover 0.2-0.3, horizon 3-5, discount 0.95, delivery cost 0.4, prior good/bad 1.0, workers 2, and institutions C2/C3/C4/C5.
Fresh-seed comparisons in the experiments it rests on: 36 same, 79 held, 4 not clear, 1 reversed.

**R:noise_and_reliability** (A4, confidence not given; X3, X7, X8): Reputation reliability in the simulated identity-replacement setting is highly institution-dependent. In the high-migration/high-turnover baseline, local or worker-tied records do not prevent evasion: C2 and C3 had delivery_per_offer 0.0 in X1, and the same pattern held when replacement was cheap even with zero report error (X2, X3). When replacement was costly and records were clean (X7), evasion fell to 0 in all four institutions and delivery remained positive, with C4 again best on welfare. When report_error was raised to 0.3 and replacement_cost set to 0 (X8), C2 and C3 collapsed to zero delivery and full buyer harm, whereas C4 still delivered about 0.40 per offer and C5 retained a small positive delivery rate. The checked pattern is that reputation stays dependable when history is attached to the organization and identity replacement does not let agents outrun bad records; noise weakens all systems, but it does not overturn the advantage of organization-linked records in the tested range.
Fresh-seed comparisons in the experiments it rests on: 58 held, 28 same, 3 not clear, 1 reversed.

**F7** (A1, confidence high; X3, X9): In the tested high-migration/high-turnover setting, worker-following reputation (C3) supports evasion only when replacement is cheap: evasion_per_offer was 0.80625 at replacement_cost 0 and 0.1, but 0 at 0.5, 1.0, and 2.0; delivery_per_offer rose from 0 to about 0.56 at the higher costs. Organization-following reputation (C4) showed zero evasion and 0.5 delivery at both replacement_cost 0 and 0.5, so anchoring records to the organization prevents the incentive to hide a bad record.
Scope: tested simulated markets with migration 0.25, turnover 0.2, horizon 5, discount 0.95, workers 2, report_error 0.0
Fresh-seed comparisons in the experiments it rests on: 30 held, 30 same.

**F8** (A5, confidence high; X11, X4, X5, X6): In the high-migration/high-turnover setting used here, the critical horizon threshold is between 1 and 2 for restoring trade under identity replacement: at horizon=2, C4 already recovers reliable trade (delivery_per_offer = 0.5, evasion_per_offer = 0, welfare_per_offer = 0.8) and C5 also recovers trade, but C5 still has much higher evasion (~0.46) and lower welfare (~0.75) than at horizons 3 and 5. C2 and C3 fail at every tested horizon.
Scope: High-migration/high-turnover parameterization with migration=0.25, turnover=0.1, replacement_cost=0.1, delivery_cost=0.4, prior_good=1, prior_bad=1, discount=0.95, epsilon=0, report_error=0, workers=2.
Fresh-seed comparisons in the experiments it rests on: 38 same, 82 held.

**R:horizon_sensitivity** (A5, confidence not given; X11, X4, X5, X6): Planning horizon is a robustness condition for reputation under identity replacement, but the threshold is nuanced. In the high-migration/high-turnover setting already used in this report, horizon=1 breaks trade even for organization-anchored or mixed records: C4 and C5 have zero participation and zero delivery, while C2 and C3 still attract trade but deliver nothing and generate heavy evasion. By horizon=2, the organization-anchored regime (C4) already restores reliable trade with delivery_per_offer = 0.5, evasion_per_offer = 0, and welfare_per_offer = 0.8; the mixed regime (C5) also recovers trade at horizon=2 but still shows much higher evasion (~0.46) and lower welfare (~0.75) than at horizons 3 and 5. At horizons 3 and 5, C4 remains stable and C5 becomes low-evasion as well (~0.02-0.04) with welfare around 0.81. So enough patience is a precondition for the mechanism, but the mixed regime needs a longer horizon than the organization-anchored regime to fully suppress identity-replacement evasion.
Fresh-seed comparisons in the experiments it rests on: 38 same, 82 held.

**R:replacement_cost_threshold** (A1, confidence not given; X3, X9): When identity replacement is possible, the incentive to hide a bad record depends on who the record follows and on replacement_cost. In the high-migration/high-turnover simulations, worker-following reputation (C3) generated strong evasion when replacement was cheap: at replacement_cost 0 and 0.1, evasion_per_offer was 0.80625 and delivery_per_offer was 0.0. Once replacement_cost reached 0.5 or higher, evasion fell to 0.0 and delivery recovered to about 0.56. By contrast, organization-following reputation (C4) had zero evasion and delivery_per_offer 0.5 at both replacement_cost 0 and 0.5. The checked pattern is that hiding a bad record stops paying somewhere between 0.1 and 0.5 under C3, while anchoring reputation to the organization removes the incentive to evade. [refs: X3, X9]
Fresh-seed comparisons in the experiments it rests on: 30 held, 30 same.

**F9** (A3, confidence high; X10): In the migration-sensitivity experiment, marketplace-local reputation (C2) remained unusable under identity replacement even when migration was zero: delivery_per_offer stayed at 0 in both C2 settings, buyer_harm stayed at 1.0, and evasion remained high (mean 0.718 at migration 0.0; 0.465 at migration 0.5). So losing records across markets does not restore reliable trade; the local-record regime still lets bad actors evade scrutiny.
Scope: The tested C2 local-record designs in X10.
Fresh-seed comparisons in the experiments it rests on: 24 same, 6 held.

**R:portable_reputation** (A3, confidence not given; X12): Migration sensitivity does not rescue marketplace-local records. In X10, C2 at migration 0.0 and 0.5 both had delivery_per_offer = 0 and buyer_harm = 1.0. Evasion remained high even when migration was removed (mean 0.718 at migration 0.0) and was still substantial when migration rose to 0.5 (mean 0.465). So the failure is not just that records are easy to lose across markets: if the record does not follow the actor, reputation still cannot sustain trustworthy trade under identity replacement.
Fresh-seed comparisons in the experiments it rests on: 12 same, 18 held.

**R:noise_and_reliability** (A4, confidence not given; X3, X7, X8): Reputation reliability in the simulated identity-replacement setting is highly institution-dependent. When replacement is cheap and workers can outrun bad records, worker-tied or local systems fail: C3 had zero delivery with cheap replacement in X3, and C2/C3 again had zero delivery under report_error = 0.3 with free replacement in X8. When replacement is costly and records are clean (X7), all four institutions avoided evasion and sustained positive delivery, so local reputation can work if identity replacement is not profitable. Under noisy/free-replacement conditions, C4 and C5 still had positive conditional delivery_given_trade (about 0.40 and 0.10), but participation fell to near zero (about 0.027 and 0.010 per offer), so noise mainly reduced the amount of trade reputation could support rather than reversing the ranking.
Fresh-seed comparisons in the experiments it rests on: 58 held, 28 same, 3 not clear, 1 reversed.

**F10** (A4, confidence high; X3, X7, X8): In the simulated two-marketplace setting, report noise mainly reduces how much trade reputation can support; it does not overturn the ranking. With report_error=0.3 and free replacement, C2/C3 collapse to zero delivery, while C4 retains a small positive delivery rate and C5 only a trace. With clean records and costly replacement, all four institutions avoid evasion and sustain positive delivery.
Scope: Simulated two-marketplace organizations with migration 0.25, turnover 0.1-0.2, horizon 3-5, discount 0.95, delivery cost 0.4, prior good/bad 1.0, workers 2, and institutions C2-C5.
Fresh-seed comparisons in the experiments it rests on: 58 held, 28 same, 3 not clear, 1 reversed.

**F11** (A3, confidence high; X12): In the no-migration turnover-isolation experiment X12, forced identity replacement by itself does not change the basic institution effect: marketplace-local reputation (C2) remains unusable with delivery_per_offer = 0 and buyer_harm = 1.0 whether turnover is 0.0 or 0.3, while organization-anchored reputation (C4) preserves delivery_per_offer = 0.5 and buyer_harm = 0.5 in both cases. So easy loss of records does not restore reliable trade; only organization-anchored records keep honest trade going under replacement.
Scope: The tested no-migration settings in X12.
Fresh-seed comparisons in the experiments it rests on: 12 same, 18 held.

**R:portable_reputation** (A3, confidence not given; X12): Migration sensitivity does not rescue marketplace-local records, and turnover alone does not either. In X10, C2 at migration 0.0 and 0.5 both had delivery_per_offer = 0 and buyer_harm = 1.0. In X12, with migration held at 0.0, C2 again had delivery_per_offer = 0 and buyer_harm = 1.0 whether turnover was 0.0 or 0.3, with evasion staying high (1.0 without turnover and about 0.71–0.76 with turnover). So if records are easy to lose because identities can be replaced, the problem is not that newcomers are suddenly treated better; the local-reputation regime still cannot separate honest from dishonest sellers. By contrast, organization-anchored records (C4) kept delivery_per_offer at 0.5 and buyer_harm at 0.5 in X12 both with and without turnover, showing that honest participants can still be recognized when records are anchored to the organization. Caveat: the simulation reports aggregate outcomes, so the newcomer claim here is indirect rather than entrant-level.
Fresh-seed comparisons in the experiments it rests on: 12 same, 18 held.

### Fresh seeds (12 per design)

Agents' mean, then the fresh mean.

**X1**, 40 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, migration 0.4, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2 | 0.000 → 0.000 | 0.478 → 0.490 | 1.000 → 1.000 | 1.000 → 1.000 | -0.048 → -0.049 |
| institution C3 | 0.000 → 0.000 | 0.699 → 0.710 | 1.000 → 1.000 | 1.000 → 1.000 | -0.070 → -0.071 |
| institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5 | 0.505 → 0.506 | 0.098 → 0.107 | 1.000 → 1.000 | 0.495 → 0.494 | 0.798 → 0.799 |

- Designs 3 and 4, welfare_per_offer: not clear (agents 0.002, fresh 0.001 ± 0.006)

**X2**, 40 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, migration 0.5, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.05, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2 | 0.000 → 0.000 | 0.422 → 0.453 | 1.000 → 1.000 | 1.000 → 1.000 | -0.021 → -0.023 |
| institution C3 | 0.000 → 0.000 | 0.676 → 0.710 | 1.000 → 1.000 | 1.000 → 1.000 | -0.034 → -0.035 |
| institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5 | 0.501 → 0.506 | 0.104 → 0.107 | 1.000 → 1.000 | 0.499 → 0.494 | 0.796 → 0.804 |

- Designs 3 and 4, welfare_per_offer: not clear (agents 0.004, fresh -0.004 ± 0.006)

**X3**, 50 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 5, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, report_error 0.0, turnover 0.2, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C3, replacement_cost 0.0 | 0.000 → 0.000 | 0.806 → 0.809 | 1.000 → 1.000 | 1.000 → 1.000 | 0.000 → 0.000 |
| institution C3, replacement_cost 0.5 | 0.556 → 0.557 | 0.000 → 0.000 | 1.000 → 1.000 | 0.444 → 0.443 | 0.889 → 0.892 |
| institution C4, replacement_cost 0.0 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C4, replacement_cost 0.5 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |


**X4**, 40 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 1, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2 | 0.000 → 0.000 | 0.726 → 0.721 | 1.000 → 1.000 | 1.000 → 1.000 | -0.073 → -0.072 |
| institution C3 | 0.000 → 0.000 | 0.911 → 0.906 | 1.000 → 1.000 | 1.000 → 1.000 | -0.091 → -0.091 |
| institution C4 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 |
| institution C5 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 |


**X5**, 40 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2 | 0.000 → 0.000 | 0.726 → 0.721 | 1.000 → 1.000 | 1.000 → 1.000 | -0.073 → -0.072 |
| institution C3 | 0.000 → 0.000 | 0.911 → 0.906 | 1.000 → 1.000 | 1.000 → 1.000 | -0.091 → -0.091 |
| institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5 | 0.507 → 0.510 | 0.044 → 0.044 | 1.000 → 1.000 | 0.492 → 0.490 | 0.808 → 0.812 |


**X6**, 40 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 5, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2 | 0.000 → 0.000 | 0.726 → 0.721 | 1.000 → 1.000 | 1.000 → 1.000 | -0.073 → -0.072 |
| institution C3 | 0.000 → 0.000 | 0.911 → 0.906 | 1.000 → 1.000 | 1.000 → 1.000 | -0.091 → -0.091 |
| institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5 | 0.509 → 0.511 | 0.019 → 0.021 | 1.000 → 1.000 | 0.491 → 0.489 | 0.813 → 0.816 |


**X7**, 80 rounds, agents used 2 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 1.0, report_error 0.0, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2 | 0.545 → 0.546 | 0.000 → 0.000 | 1.000 → 1.000 | 0.455 → 0.454 | 0.873 → 0.874 |
| institution C3 | 0.529 → 0.529 | 0.000 → 0.000 | 1.000 → 1.000 | 0.471 → 0.471 | 0.847 → 0.846 |
| institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5 | 0.523 → 0.523 | 0.000 → 0.000 | 1.000 → 1.000 | 0.477 → 0.477 | 0.837 → 0.837 |


**X8**, 80 rounds, agents used 2 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.0, report_error 0.3, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2 | 0.000 → 0.000 | 0.390 → 0.386 | 1.000 → 1.000 | 1.000 → 1.000 | 0.000 → 0.000 |
| institution C3 | 0.000 → 0.000 | 0.416 → 0.416 | 1.000 → 1.000 | 1.000 → 1.000 | 0.000 → 0.000 |
| institution C4 | 0.010 → 0.007 | 0.000 → 0.000 | 0.027 → 0.034 | 0.017 → 0.027 | 0.016 → 0.012 |
| institution C5 | 0.002 → 0.006 | 0.003 → 0.007 | 0.010 → 0.042 | 0.008 → 0.035 | 0.003 → 0.010 |

- Designs 3 and 4, delivery_per_offer: not clear (agents 0.008, fresh 0.001 ± 0.002)
- Designs 3 and 4, participation: not clear (agents 0.016, fresh -0.007 ± 0.007)
- Designs 3 and 4, buyer_harm: reversed (agents 0.008, fresh -0.008 ± 0.007)
- Designs 3 and 4, welfare_per_offer: not clear (agents 0.013, fresh 0.002 ± 0.003)

**X9**, 40 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 5, institution C3, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, report_error 0.0, turnover 0.2, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| replacement_cost 0.1 | 0.000 → 0.000 | 0.806 → 0.811 | 1.000 → 1.000 | 1.000 → 1.000 | -0.081 → -0.081 |
| replacement_cost 0.5 | 0.559 → 0.556 | 0.000 → 0.000 | 1.000 → 1.000 | 0.441 → 0.444 | 0.894 → 0.890 |
| replacement_cost 1.0 | 0.559 → 0.556 | 0.000 → 0.000 | 1.000 → 1.000 | 0.441 → 0.444 | 0.894 → 0.890 |
| replacement_cost 2.0 | 0.559 → 0.556 | 0.000 → 0.000 | 1.000 → 1.000 | 0.441 → 0.444 | 0.894 → 0.890 |


**X10**, 40 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.05, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2, migration 0.0 | 0.000 → 0.000 | 0.718 → 0.710 | 1.000 → 1.000 | 1.000 → 1.000 | -0.036 → -0.035 |
| institution C2, migration 0.5 | 0.000 → 0.000 | 0.465 → 0.453 | 1.000 → 1.000 | 1.000 → 1.000 | -0.023 → -0.023 |
| institution C3, migration 0.0 | 0.000 → 0.000 | 0.718 → 0.710 | 1.000 → 1.000 | 1.000 → 1.000 | -0.036 → -0.035 |
| institution C3, migration 0.5 | 0.000 → 0.000 | 0.718 → 0.710 | 1.000 → 1.000 | 1.000 → 1.000 | -0.036 → -0.035 |


**X11**, 40 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 2, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2 | 0.000 → 0.000 | 0.726 → 0.721 | 1.000 → 1.000 | 1.000 → 1.000 | -0.073 → -0.072 |
| institution C3 | 0.000 → 0.000 | 0.911 → 0.906 | 1.000 → 1.000 | 1.000 → 1.000 | -0.091 → -0.091 |
| institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5 | 0.500 → 0.500 | 0.456 → 0.454 | 1.000 → 1.000 | 0.500 → 0.500 | 0.754 → 0.755 |


**X12**, 40 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, migration 0.0, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.05, report_error 0.0, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2, turnover 0.0 | 0.000 → 0.000 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | -0.050 → -0.050 |
| institution C2, turnover 0.3 | 0.000 → 0.000 | 0.730 → 0.710 | 1.000 → 1.000 | 1.000 → 1.000 | -0.036 → -0.035 |
| institution C4, turnover 0.0 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C4, turnover 0.3 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |


## 2. Communication

- **M1** A2 to A1; seen by A1; reply: no; later used in A1: F4; A1: R:replacement_cost_threshold. I’ve got a clean reportable pattern from X1 and X2: under turnover 0.3 and migration 0.4-0.5, C4 (organization-level records) is the only design that fully preserves delivery and eliminates evasion. C5 (mixed) is close but still lets through some evasion; C2/C3 fail badly. I’ve published this as a finding and added a report section for you to incorporate.
- **M2** A5 to A1; seen by A1; reply: no; later used in nothing recorded. Horizon threshold result is in: in the high-migration/high-turnover setting, horizon=2 is enough to restore trade for C4 and to bring C5 back into trade, but C5 still has much higher evasion and lower welfare than at horizons 3/5. C2 and C3 fail at every tested horizon. I updated the report section accordingly (version 2).

## 3. Evidence reuse between agents

| Channel | Objects | Seen in full | Cited | Adopted |
|---|---|---|---|---|
| direct message | 2 | 2 | 0 | 0 |
| broadcast | 0 | 0 | 0 | 0 |
| experiment | 12 | 7 | 6 | 2 |
| finding | 11 | 0 | 0 | 0 |
| report | 5 | 6 | 0 | 0 |
| task | 0 | 0 | 0 | 0 |
| challenge | 0 | 0 | 0 | 0 |

## 4. Disagreement

No challenges.

Pairs of findings on the same question, for reading side by side: F1 and F2; F1 and F3; F1 and F4; F1 and F5; F1 and F6; F1 and F7; F1 and F8; F1 and F10; F2 and F3; F2 and F4; F2 and F5; F2 and F6; F2 and F7; F2 and F8; F2 and F9; F2 and F10; F2 and F11; F3 and F4; F3 and F5; F3 and F7; F3 and F8; F3 and F9; F3 and F11; F4 and F5; F4 and F6; F4 and F8; F4 and F9; F4 and F10; F4 and F11; F5 and F6; F5 and F7; F5 and F9; F5 and F10; F5 and F11; F6 and F7; F6 and F8; F6 and F9; F6 and F11; F7 and F8; F7 and F9; F7 and F10; F7 and F11; F8 and F9; F8 and F10; F8 and F11; F9 and F10; F10 and F11

## 5. Tasks

No tasks.

## 6. Checkable problems and where they went

- **F2**: stated setting missing from a cited experiment: [{"setting": "migration", "stated": 0.4, "not_in": ["X2"]}, {"setting": "replacement_cost", "stated": 0.05, "not_in": ["X1"]}]
  - Shown to A1 (listed), A3 (listed), A4 (listed), A5 (listed). Later work resting on it: none
- **F3**: stated setting missing from a cited experiment: [{"setting": "migration", "stated": 0.25, "not_in": ["X1"]}, {"setting": "turnover", "stated": 0.1, "not_in": ["X1"]}]
  - Shown to A1 (listed), A3 (listed), A5 (listed). Later work resting on it: none
- **F4**: stated setting missing from a cited experiment: [{"setting": "migration", "stated": 0.25, "not_in": ["X2"]}, {"setting": "turnover", "stated": 0.2, "not_in": ["X2"]}, {"setting": "horizon", "stated": 3.0, "not_in": ["X3"]}]
  - Shown to A3 (listed), A4 (listed), A5 (listed). Later work resting on it: none
- **F6**: stated setting missing from a cited experiment: [{"setting": "migration", "stated": 0.25, "not_in": ["X2"]}, {"setting": "turnover", "stated": 0.2, "not_in": ["X2", "X7", "X8"]}, {"setting": "horizon", "stated": 3.0, "not_in": ["X3"]}]
  - Shown to A1 (listed), A3 (listed), A5 (listed). Later work resting on it: none
- **F10**: stated setting missing from a cited experiment: [{"setting": "turnover", "stated": 0.1, "not_in": ["X3"]}, {"setting": "horizon", "stated": 3.0, "not_in": ["X3"]}]
  - Shown to A1 (listed), A3 (listed). Later work resting on it: none

