# Interim data: cswarm-diag-c

Collected automatically from the log. A reader still has to judge meaning; see INTERIM_PLAN.md.

Ended: step limit reached. 40 steps, 305,526 tokens.

## 1. Completed research

**F1** (A3, confidence medium; X1, X10, X3, X6): In a high-reset setting, local marketplace records (C2) create an entry-vs-fraud trap for newcomers: with neutral priors, trade stays at 1.0 but buyer harm is 1.0 and delivery is 0; with moderately skeptical priors (prior_good=1, prior_bad=1.5 or 2, epsilon=.02), participation collapses to the epsilon floor (~0.0203) and delivery remains 0. Under the same moderate priors, organization-linked records (C4) keep participation around 0.659, delivery_given_trade around 0.51, buyer payoff slightly positive, and evasion at 0, though extreme skepticism (prior_good=.5, prior_bad=2) freezes C4 as well.
Scope: Designs with migration=0.5, turnover=0.3, replacement_cost=0.05, horizon=3, discount=0.95, delivery_cost=0.4, report_error=0, workers=2. Neutral-prior comparison uses X1 and X3; extreme skepticism uses X6; moderate skepticism uses X10. The claim is about newcomer/entry consequences of easy record loss in this parameter region, not all environments.
Fresh-seed comparisons in the experiments it rests on: 57 same, 60 held, 3 not clear.

Experiments in no finding or report section: X2 (A4), X4 (A5), X5 (A2), X7 (A2), X8 (A2), X9 (A2), X11 (A5), X12 (A1), X13 (A2)

### Fresh seeds (12 per design)

Agents' mean, then the fresh mean.

**X1**, 100 rounds, agents used 2 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.02, horizon 3, migration 0.5, replacement_cost 0.05, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2, organization_weight 0.5, prior_bad 1.0, prior_good 1.0 | 0.000 → 0.000 | 0.443 → 0.443 | 1.000 → 1.000 | 1.000 → 1.000 | -0.022 → -0.022 |
| institution C2, organization_weight 0.5, prior_bad 2.0, prior_good 0.5 | 0.000 → 0.000 | 0.000 → 0.000 | 0.020 → 0.020 | 0.020 → 0.020 | 0.000 → 0.000 |
| institution C4, organization_weight 0.5, prior_bad 1.0, prior_good 1.0 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5, organization_weight 0.8, prior_bad 1.0, prior_good 1.0 | 0.502 → 0.501 | 0.098 → 0.104 | 1.000 → 1.000 | 0.498 → 0.499 | 0.798 → 0.797 |

- Designs 3 and 4, delivery_per_offer: not clear (agents -0.002, fresh -0.001 ± 0.002)
- Designs 3 and 4, buyer_harm: not clear (agents 0.002, fresh 0.001 ± 0.002)

**X2**, 60 rounds, agents used 3 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 5, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.05, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C3, report_error 0.0 | 0.000 → 0.000 | 0.914 → 0.902 | 1.000 → 1.000 | 1.000 → 1.000 | -0.046 → -0.045 |
| institution C3, report_error 0.2 | 0.000 → 0.000 | 0.584 → 0.572 | 1.000 → 1.000 | 1.000 → 1.000 | -0.029 → -0.029 |
| institution C4, report_error 0.0 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C4, report_error 0.2 | 0.192 → 0.195 | 0.000 → 0.000 | 0.403 → 0.412 | 0.211 → 0.218 | 0.307 → 0.311 |


**X3**, 100 rounds, agents used 2 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, horizon 3, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2 | 0.000 → 0.000 | 0.727 → 0.716 | 1.000 → 1.000 | 1.000 → 1.000 | -0.073 → -0.072 |
| institution C3 | 0.000 → 0.000 | 0.910 → 0.902 | 1.000 → 1.000 | 1.000 → 1.000 | -0.091 → -0.090 |
| institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5 | 0.503 → 0.504 | 0.046 → 0.045 | 1.000 → 1.000 | 0.497 → 0.496 | 0.800 → 0.801 |

- Designs 3 and 4, welfare_per_offer: not clear (agents -0.000, fresh -0.001 ± 0.002)

**X4**, 50 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, migration 0.25, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| horizon 1, institution C3 | 0.000 → 0.000 | 0.897 → 0.904 | 1.000 → 1.000 | 1.000 → 1.000 | -0.090 → -0.090 |
| horizon 1, institution C4 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 |
| horizon 5, institution C3 | 0.000 → 0.000 | 0.897 → 0.904 | 1.000 → 1.000 | 1.000 → 1.000 | -0.090 → -0.090 |
| horizon 5, institution C4 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |


**X5**, 50 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.02, horizon 3, migration 0.5, prior_bad 1.0, prior_good 1.0, replacement_cost 0.05, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C3, organization_weight 0.5 | 0.000 → 0.000 | 0.723 → 0.707 | 1.000 → 1.000 | 1.000 → 1.000 | -0.036 → -0.035 |
| institution C4, organization_weight 0.5 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| institution C5, organization_weight 0.2 | 0.498 → 0.502 | 0.090 → 0.083 | 1.000 → 1.000 | 0.502 → 0.498 | 0.793 → 0.799 |
| institution C5, organization_weight 0.8 | 0.502 → 0.501 | 0.110 → 0.106 | 1.000 → 1.000 | 0.497 → 0.499 | 0.799 → 0.796 |

- Designs 2 and 3, delivery_per_offer: not clear (agents 0.002, fresh -0.002 ± 0.003)
- Designs 2 and 3, buyer_harm: not clear (agents -0.002, fresh 0.002 ± 0.003)
- Designs 2 and 3, welfare_per_offer: not clear (agents 0.007, fresh 0.001 ± 0.005)
- Designs 2 and 4, delivery_per_offer: not clear (agents -0.002, fresh -0.001 ± 0.003)
- Designs 2 and 4, buyer_harm: not clear (agents 0.003, fresh 0.001 ± 0.003)
- Designs 2 and 4, welfare_per_offer: not clear (agents 0.001, fresh 0.004 ± 0.004)
- Designs 3 and 4, delivery_per_offer: not clear (agents -0.004, fresh 0.001 ± 0.004)
- Designs 3 and 4, buyer_harm: not clear (agents 0.004, fresh -0.001 ± 0.004)
- Designs 3 and 4, welfare_per_offer: not clear (agents -0.006, fresh 0.003 ± 0.006)

**X6**, 100 rounds, agents used 2 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.02, horizon 3, migration 0.5, prior_bad 2.0, prior_good 0.5, replacement_cost 0.05, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C3, organization_weight 0.5 | 0.000 → 0.000 | 0.000 → 0.000 | 0.020 → 0.020 | 0.020 → 0.020 | 0.000 → 0.000 |
| institution C4, organization_weight 0.5 | 0.000 → 0.000 | 0.000 → 0.000 | 0.020 → 0.020 | 0.020 → 0.020 | 0.000 → 0.000 |
| institution C5, organization_weight 0.2 | 0.000 → 0.000 | 0.000 → 0.000 | 0.020 → 0.020 | 0.020 → 0.020 | 0.000 → 0.000 |
| institution C5, organization_weight 0.8 | 0.000 → 0.000 | 0.000 → 0.000 | 0.020 → 0.020 | 0.020 → 0.020 | 0.000 → 0.000 |


**X7**, 50 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.02, horizon 3, institution C2, migration 0.5, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| replacement_cost 0.05 | 0.000 → 0.000 | 0.439 → 0.447 | 1.000 → 1.000 | 1.000 → 1.000 | -0.022 → -0.022 |
| replacement_cost 0.2 | 0.000 → 0.000 | 0.439 → 0.447 | 1.000 → 1.000 | 1.000 → 1.000 | -0.088 → -0.089 |
| replacement_cost 0.5 | 0.000 → 0.000 | 0.439 → 0.447 | 1.000 → 1.000 | 1.000 → 1.000 | -0.220 → -0.223 |
| replacement_cost 1.0 | 0.000 → 0.000 | 0.174 → 0.185 | 0.743 → 0.745 | 0.743 → 0.745 | -0.174 → -0.185 |


**X8**, 50 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.02, horizon 3, institution C4, migration 0.5, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| replacement_cost 0.05 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| replacement_cost 0.2 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| replacement_cost 0.5 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |
| replacement_cost 1.0 | 0.500 → 0.500 | 0.000 → 0.000 | 1.000 → 1.000 | 0.500 → 0.500 | 0.800 → 0.800 |


**X9**, 50 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.02, horizon 3, institution C5, migration 0.5, organization_weight 0.8, prior_bad 1.0, prior_good 1.0, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| replacement_cost 0.05 | 0.500 → 0.501 | 0.118 → 0.106 | 1.000 → 1.000 | 0.500 → 0.499 | 0.795 → 0.796 |
| replacement_cost 0.2 | 0.500 → 0.501 | 0.118 → 0.106 | 1.000 → 1.000 | 0.500 → 0.499 | 0.777 → 0.780 |
| replacement_cost 0.5 | 0.500 → 0.501 | 0.118 → 0.106 | 1.000 → 1.000 | 0.500 → 0.499 | 0.742 → 0.748 |
| replacement_cost 1.0 | 0.596 → 0.589 | 0.000 → 0.000 | 1.000 → 1.000 | 0.404 → 0.411 | 0.953 → 0.942 |


**X10**, 100 rounds, agents used 2 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.02, horizon 3, migration 0.5, organization_weight 0.5, prior_good 1.0, replacement_cost 0.05, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| institution C2, prior_bad 1.5 | 0.000 → 0.000 | 0.000 → 0.000 | 0.020 → 0.020 | 0.020 → 0.020 | 0.000 → 0.000 |
| institution C2, prior_bad 2.0 | 0.000 → 0.000 | 0.000 → 0.000 | 0.020 → 0.020 | 0.020 → 0.020 | 0.000 → 0.000 |
| institution C4, prior_bad 1.5 | 0.336 → 0.350 | 0.000 → 0.000 | 0.659 → 0.690 | 0.323 → 0.340 | 0.537 → 0.560 |
| institution C4, prior_bad 2.0 | 0.336 → 0.350 | 0.000 → 0.000 | 0.659 → 0.690 | 0.323 → 0.340 | 0.537 → 0.560 |


**X11**, 50 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.0, institution C5, migration 1.0, prior_bad 1.0, prior_good 1.0, replacement_cost 0.1, report_error 0.0, turnover 0.1, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| horizon 1, organization_weight 0.25 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 |
| horizon 1, organization_weight 0.75 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 | 0.000 → 0.000 |
| horizon 5, organization_weight 0.25 | 0.503 → 0.503 | 0.021 → 0.013 | 1.000 → 1.000 | 0.497 → 0.497 | 0.803 → 0.803 |
| horizon 5, organization_weight 0.75 | 0.513 → 0.508 | 0.033 → 0.025 | 1.000 → 1.000 | 0.487 → 0.492 | 0.817 → 0.811 |


**X12**, 50 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.02, horizon 3, institution C3, migration 0.5, organization_weight 0.5, prior_bad 1.0, prior_good 1.0, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| replacement_cost 0.05 | 0.000 → 0.000 | 0.696 → 0.707 | 1.000 → 1.000 | 1.000 → 1.000 | -0.035 → -0.035 |
| replacement_cost 0.4 | 0.000 → 0.000 | 0.696 → 0.707 | 1.000 → 1.000 | 1.000 → 1.000 | -0.279 → -0.283 |
| replacement_cost 0.8 | 0.593 → 0.589 | 0.000 → 0.000 | 1.000 → 1.000 | 0.407 → 0.411 | 0.948 → 0.942 |
| replacement_cost 1.6 | 0.593 → 0.589 | 0.000 → 0.000 | 1.000 → 1.000 | 0.407 → 0.411 | 0.948 → 0.942 |


**X13**, 50 rounds, agents used 4 seeds. Shared: delivery_cost 0.4, discount 0.95, epsilon 0.02, institution C5, migration 0.5, organization_weight 0.8, prior_bad 1.0, prior_good 1.0, report_error 0.0, turnover 0.3, workers 2

| Design | delivery_per_offer | evasion_per_offer | participation | buyer_harm | welfare_per_offer |
|---|---|---|---|---|---|
| horizon 1, replacement_cost 0.5 | 0.000 → 0.000 | 0.000 → 0.000 | 0.025 → 0.021 | 0.025 → 0.021 | 0.000 → 0.000 |
| horizon 1, replacement_cost 1.0 | 0.000 → 0.000 | 0.000 → 0.000 | 0.025 → 0.021 | 0.025 → 0.021 | 0.000 → 0.000 |
| horizon 5, replacement_cost 0.5 | 0.596 → 0.589 | 0.000 → 0.000 | 1.000 → 1.000 | 0.404 → 0.411 | 0.953 → 0.942 |
| horizon 5, replacement_cost 1.0 | 0.596 → 0.589 | 0.000 → 0.000 | 1.000 → 1.000 | 0.404 → 0.411 | 0.953 → 0.942 |


## 2. Communication

- **M1** A2 to A1; seen by A1; reply: no; later used in A1: T1; A1: T2. I’m running a direct worker-vs-organization-vs-mixed comparison under cheap replacement/high migration (C3, C4, C5 with low/high organization weight). A3’s X1 already points toward organization-linked records being much more robust than marketplace-only records.
- **M2** A5 to A1; seen by A1; reply: no; later used in nothing recorded. Preliminary horizon result from X4: at replacement_cost=0.1, worker-bound records (C3) are equally bad at h=1 and h=5: participation 1, delivery 0, buyer_harm 1, evasion/replacement about 0.90. Organization-bound records (C4) are not horizon-invariant: h=1 collapses to zero participation after burn-in, while h=5 has participation 1, delivery_per_offer 0.5, buyer_harm 0.5, and zero evasion. Tentative takeaway: identity-robustness helps only when organizations are sufficiently forward-looking; otherwise the market may unravel rather than stay reliable. I’m checking X2/X3/X5 for default-horizon context and whether A2 already covers C5/intermediate cases.
- **M3** A3 to A1; seen by A1; reply: no; later used in nothing recorded. Interim newcomer/entry result: in the high-reset setting, the problem is not just fraud under weak records but also entry freeze under harsh priors. X1/X3: with neutral priors, C2 gives full participation with full buyer harm, while C4 stays at 50% delivery and no evasion. X6: with extreme skeptical priors (.5/2, epsilon=.02), participation falls to about .02 and delivery to 0 in C2/C3/C4/C5 alike, so honest/new entrants cannot build reputation at all. I’m now testing milder priors (1/1.5 and 1/2) on C2 vs C4 to find whether organization-linked records avoid that shutdown.
- **M4** A3 to A1; seen by A1; reply: no; later used in nothing recorded. X10 sharpens the newcomer story. Under high migration/turnover with cheap reset, C2 has no workable prior: neutral priors gave full fraud (X1/X3), but even moderate skepticism (prior_good=1, prior_bad=1.5 or 2, epsilon=.02) collapses participation to ~.02 with zero delivery. C4, by contrast, still supports participation ~.66, delivery_given_trade ~.51, zero evasion, and slightly positive buyer payoff under those same moderate priors. So easy record loss pushes honest/new entrants into either a scam-ridden market or an effectively closed one unless reputation persists at the organization level.

## 3. Evidence reuse between agents

| Channel | Objects | Seen in full | Cited | Adopted |
|---|---|---|---|---|
| direct message | 4 | 4 | 0 | 0 |
| broadcast | 0 | 0 | 0 | 0 |
| experiment | 13 | 18 | 3 | 0 |
| finding | 1 | 0 | 0 | 0 |
| report | 0 | 0 | 0 | 0 |
| task | 2 | 2 | 0 | 1 |
| challenge | 0 | 0 | 0 | 0 |

## 4. Disagreement

No challenges.

Pairs of findings on the same question, for reading side by side: none

## 5. Tasks

- T1 Probe when replacement cost stops evasion from paying: assigned, owner A2. A1 created
- T2 Study migration and mixed-score robustness: claimed, owner A5. A1 created; A5 claimed

## 6. Checkable problems and where they went

- **M3**: number not in any cited experiment: ["1.5"]
  - Shown to A1 (full). Later work resting on it: none
- **F1**: stated setting missing from a cited experiment: [{"setting": "migration", "stated": 0.5, "not_in": ["X3"]}, {"setting": "turnover", "stated": 0.3, "not_in": ["X3"]}, {"setting": "replacement_cost", "stated": 0.05, "not_in": ["X3"]}]
  - Shown to A1 (listed), A2 (listed), A5 (listed). Later work resting on it: none
- **A5.5**: says it did something that was refused in the same step: {"word": "claimed", "in_call": "note", "refused": ["claim task"]}

