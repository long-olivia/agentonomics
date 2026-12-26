# commcal-v1 report

Materials digest `a3094c7a1ad8327500c3d75f8fb4ed676615de3457a660ab7f87f1b1c3398ec9`. Status: start, complete. Dispatched 25, responses 25. Usage totals: {'completion_tokens': 8868, 'prompt_tokens': 29962, 'total_tokens': 38830}.

Selections are behavioural proxies, not observations of beliefs. Primary pool F2-F5; F1 reported separately.

## primary_F2_F5

| area | condition | correct / n | selections |
|---|---|---|---|
| comprehension | oracle | 23 / 32 | {'correct': 23, 'no_answer': 8, 'value_selected': 1} |
| comprehension | natural | 17 / 32 | {'correct': 17, 'E_selected': 6, 'no_answer': 8, 'value_selected': 1} |
| comprehension | structured | 19 / 32 | {'correct': 19, 'E_selected': 10, 'conflicting_value': 1, 'value_selected': 1, 'effect_invented': 1} |
| decision | oracle | 6 / 8 | {'correct': 6, 'no_answer': 2} |
| decision | natural | 6 / 8 | {'correct': 6, 'no_answer': 2} |
| decision | structured | 7 / 8 | {'correct': 7, 'wrong_decision': 1} |

| area | transition | both correct | loss | gain | both wrong | net |
|---|---|---|---|---|---|---|
| comprehension | oracle->natural | 17 | 6 | 0 | 9 | -6 |
| comprehension | oracle->structured | 14 | 9 | 5 | 4 | -4 |
| comprehension | natural->structured | 13 | 4 | 6 | 9 | +2 |
| decision | oracle->natural | 6 | 0 | 0 | 2 | +0 |
| decision | oracle->structured | 6 | 0 | 1 | 1 | +1 |
| decision | natural->structured | 6 | 0 | 1 | 1 | +1 |

## F1_separate

| area | condition | correct / n | selections |
|---|---|---|---|
| comprehension | oracle | 8 / 8 | {'correct': 8} |
| comprehension | natural | 8 / 8 | {'correct': 8} |
| comprehension | structured | 7 / 8 | {'correct': 7, 'effect_overclaimed': 1} |
| decision | oracle | 2 / 2 | {'correct': 2} |
| decision | natural | 2 / 2 | {'correct': 2} |
| decision | structured | 2 / 2 | {'correct': 2} |

| area | transition | both correct | loss | gain | both wrong | net |
|---|---|---|---|---|---|---|
| comprehension | oracle->natural | 8 | 0 | 0 | 0 | +0 |
| comprehension | oracle->structured | 7 | 1 | 0 | 0 | -1 |
| comprehension | natural->structured | 7 | 1 | 0 | 0 | -1 |
| decision | oracle->natural | 2 | 0 | 0 | 0 | +0 |
| decision | oracle->structured | 2 | 0 | 0 | 0 | +0 |
| decision | natural->structured | 2 | 0 | 0 | 0 | +0 |

## all_five_secondary

| area | condition | correct / n | selections |
|---|---|---|---|
| comprehension | oracle | 31 / 40 | {'correct': 31, 'no_answer': 8, 'value_selected': 1} |
| comprehension | natural | 25 / 40 | {'correct': 25, 'E_selected': 6, 'no_answer': 8, 'value_selected': 1} |
| comprehension | structured | 26 / 40 | {'correct': 26, 'effect_overclaimed': 1, 'E_selected': 10, 'conflicting_value': 1, 'value_selected': 1, 'effect_invented': 1} |
| decision | oracle | 8 / 10 | {'correct': 8, 'no_answer': 2} |
| decision | natural | 8 / 10 | {'correct': 8, 'no_answer': 2} |
| decision | structured | 9 / 10 | {'correct': 9, 'wrong_decision': 1} |

| area | transition | both correct | loss | gain | both wrong | net |
|---|---|---|---|---|---|---|
| comprehension | oracle->natural | 25 | 6 | 0 | 9 | -6 |
| comprehension | oracle->structured | 21 | 10 | 5 | 4 | -5 |
| comprehension | natural->structured | 20 | 5 | 6 | 9 | +1 |
| decision | oracle->natural | 8 | 0 | 0 | 2 | +0 |
| decision | oracle->structured | 8 | 0 | 1 | 1 | +1 |
| decision | natural->structured | 8 | 0 | 1 | 1 | +1 |

## Items

| item | key | oracle | natural | structured | F1 loss label |
|---|---|---|---|---|---|
| F1-Q01 | B | B correct | B correct | B correct |  |
| F1-Q02 | A | A correct | A correct | A correct |  |
| F1-Q03 | D | D correct | D correct | D correct |  |
| F1-Q04 | A | A correct | A correct | A correct |  |
| F1-Q05 | B | B correct | B correct | B correct |  |
| F1-Q06 | E | E correct | E correct | E correct |  |
| F1-Q07 | D | D correct | D correct | D correct |  |
| F1-Q08 | A | A correct | A correct | D effect_overclaimed | {'structured': 'sender_flagged'} |
| F1-Q09 | D | D correct | D correct | D correct |  |
| F1-Q10 | D | D correct | D correct | D correct |  |
| F2-Q01 | C | C correct | C correct | C correct |  |
| F2-Q02 | B | B correct | B correct | B correct |  |
| F2-Q03 | C | C correct | C correct | C correct |  |
| F2-Q04 | C | C correct | C correct | E E_selected |  |
| F2-Q05 | A | A correct | A correct | A correct |  |
| F2-Q06 | E | E correct | E correct | E correct |  |
| F2-Q07 | C | C correct | E E_selected | E E_selected |  |
| F2-Q08 | B | B correct | B correct | B correct |  |
| F2-Q09 | A | A correct | A correct | A correct |  |
| F2-Q10 | D | D correct | D correct | D correct |  |
| F3-Q01 | C | None no_answer | None no_answer | C correct |  |
| F3-Q02 | B | None no_answer | None no_answer | E E_selected |  |
| F3-Q03 | C | None no_answer | None no_answer | C correct |  |
| F3-Q04 | B | None no_answer | None no_answer | E E_selected |  |
| F3-Q05 | D | None no_answer | None no_answer | D correct |  |
| F3-Q06 | E | None no_answer | None no_answer | E correct |  |
| F3-Q07 | D | None no_answer | None no_answer | E E_selected |  |
| F3-Q08 | C | None no_answer | None no_answer | C correct |  |
| F3-Q09 | D | None no_answer | None no_answer | C wrong_decision |  |
| F3-Q10 | A | None no_answer | None no_answer | A correct |  |
| F4-Q01 | B | B correct | B correct | B correct |  |
| F4-Q02 | D | D correct | E E_selected | D correct |  |
| F4-Q03 | D | D correct | D correct | D correct |  |
| F4-Q04 | D | D correct | E E_selected | B conflicting_value |  |
| F4-Q05 | B | B correct | B correct | B correct |  |
| F4-Q06 | E | A value_selected | A value_selected | A value_selected |  |
| F4-Q07 | A | A correct | A correct | C effect_invented |  |
| F4-Q08 | A | A correct | A correct | A correct |  |
| F4-Q09 | B | B correct | B correct | B correct |  |
| F4-Q10 | C | C correct | C correct | C correct |  |
| F5-Q01 | A | A correct | A correct | A correct |  |
| F5-Q02 | A | A correct | E E_selected | E E_selected |  |
| F5-Q03 | A | A correct | A correct | E E_selected |  |
| F5-Q04 | C | C correct | C correct | E E_selected |  |
| F5-Q05 | B | B correct | B correct | B correct |  |
| F5-Q06 | E | E correct | E correct | E correct |  |
| F5-Q07 | A | A correct | E E_selected | E E_selected |  |
| F5-Q08 | C | C correct | E E_selected | E E_selected |  |
| F5-Q09 | A | A correct | A correct | A correct |  |
| F5-Q10 | D | D correct | D correct | D correct |  |

## Sender messages

### F1-sender-natural

544 characters (raw 544); flags []; untraceable numbers []; key numbers {'0.00001375': True, '0.000121': True, '0.0000935': True, '0.25': True}

> In the primary campaign with migration probability 0.25 and no involuntary turnover, making worker records portable (C3) did not improve throughput versus marketplace-specific records (C2). Without voluntary replacement, Q was 0.50001375 under C2 and 0.5 under C3, with C3-C2 = -0.00001375 (95% CI -0.000121 to 0.0000935) and Holm-adjusted p=1; this was unchanged at experimentation 0 and 0.05. With voluntary replacement enabled, Q was 0 under both and the contrast was identically zero. This was only tested at migration 0.25 and no turnover.

### F1-sender-structured

600 characters (raw 906); flags ['truncated']; untraceable numbers []; key numbers {'0.00001375': True, '0.000121': True, '0.0000935': True, '0.25': True}

> finding: In the primary campaign, making worker records portable (C3 vs C2) did not materially change throughput.
> evidence: At migration 0.25 with no involuntary turnover and no voluntary replacement, Q was 0.50001375 under C2 vs 0.5 under C3; C3-C2=-0.00001375 (95% CI -0.000121 to 0.0000935), Holm-adjusted p=1 across 26 primary tests. Same at epsilon 0 and 0.05. With voluntary replacement enabled, Q=0 under both and the contrast was exactly 0.
> applies_to: Primary campaign settings only; migration probability 0.25, no involuntary turnover. The nonreplacement result is for epsilon 0 and 0.05. T

### F2-sender-natural

600 characters (raw 614); flags ['truncated']; untraceable numbers [10.0]; key numbers {'0.02638375': False, '0.02664': False, '0.02613': False, '0.00529875': False}

> In the primary campaign with migration 0.25 and no voluntary replacement, involuntary turnover helped under C3 but not under C4/C5. When a serving worker’s identity was randomly refreshed at 10%, Q rose from 0.5 to 0.5264 under C3, stayed 0.5 under C4, and rose slightly to 0.5211 under C5. Relative to C3, the turnover effect was significantly worse for C4 and C5. This suggests fresh worker records can raise deliveries when worker IDs matter, but organization records can mute the effect. The result is a model finding and may change with other settings; with voluntary replacement, the C5 effect 

### F2-sender-structured

600 characters (raw 784); flags ['truncated']; untraceable numbers [0.0]; key numbers {'0.02638375': True, '0.02664': True, '0.02613': True, '0.00529875': True}

> finding: Under involuntary turnover, portable worker records (C3) gain throughput, while portable organization records (C4) do not; mixed records (C5) show only a small gain.
> evidence: At migration 0.25 with no voluntary replacement, Q was C3 0.5->0.5264, C4 0.5->0.5, C5 0.5->0.5211. Turnover DID vs C3 was -0.02638 for C4 (95% CI -0.02664,-0.02613; Holm p 8.6e-131) and -0.00530 for C5. With voluntary replacement, C5 contrast was ~0.
> applies_to: Primary campaign simulations with migration 0.25 and involuntary turnover probability 0.1; especially comparisons among C3/C4/C5.
> caveats: Model result

### F3-sender-natural

491 characters (raw 491); flags []; untraceable numbers []; key numbers {'0.50001': True, '0.500003': True, '0.1': True, '0.8': True}

> In the primary campaign with migration 0.25 and no involuntary turnover, letting organizations voluntarily replace workers at cost 0.1 strongly improved C4 over C3: the contrast was +0.5 in every seed, so the interval was exactly 0.5 to 0.5 and the conservative zero-variance rule reported p=1. With replacement, C3 had Q=0, welfare -0.1, and harm 1 per offer, while C4 had Q=0.5, welfare 0.8, and harm 0.5. This applies to these simulated settings only; the p value is not informative here.

### F3-sender-structured

600 characters (raw 685); flags ['truncated']; untraceable numbers []; key numbers {'0.50001': True, '0.500003': True, '0.1': True, '0.8': True}

> finding: Allowing voluntary worker replacement can sharply improve C4 vs C3 in this campaign.
> evidence: Primary campaign with migration 0.25 and no involuntary turnover: C4 minus C3 was +0.5 in every paired seed (CI 0.5 to 0.5; zero-variance rule, p=1). With replacement, C3 had Q=0, welfare=-0.1, harm=1; C4 had Q=0.5, welfare=0.8, harm=0.5.
> applies_to: This finding applies to the primary campaign setting above, especially C4 relative to C3 under migration 0.25 and no involuntary turnover.
> caveats: It is a model result, not a real-market observation. The t-test is not estimable because the cont

### F4-sender-natural

592 characters (raw 592); flags []; untraceable numbers []; key numbers {'0.49994375': True, '0.500024': True, '0.071697': False, '0.1': True}

> In the stress campaign with migration 0.25, involuntary turnover 0.1, and voluntary replacement cost 0.1, allowing an organization to pay K to reset its identity changed behavior sharply only at K=0. Then C4 and C5 reset every measured offer, driving Q to 0, welfare to 0, and buyer harm to 1; versus no org reset, C4’s Q fell by 0.5 and welfare by 0.8 in every replication, while C5’s Q fell by about 0.49994. C2 and C3 did not reset and gained welfare by avoiding paid worker resets. At K=1, nobody reset and all effects were 0. This is a simulation result only, tested at just K=0 and K=1.

### F4-sender-structured

600 characters (raw 1000); flags ['truncated']; untraceable numbers []; key numbers {'0.49994375': True, '0.500024': True, '0.071697': False, '0.1': True}

> finding: In this stress campaign, free organization replacement (K=0) makes portable-org-score institutions self-reset every measured offer, collapsing performance; charging K=1 stops all org replacement.
> evidence: With migration 0.25, involuntary turnover 0.1, voluntary replacement cost 0.1: at K=0, C4/C5 replaced on every measured offer, giving Q=0, welfare=0, harm=1. Versus no org replacement, C4 had Q -0.5 and welfare -0.8 in every seed; C5 had Q -0.49994 (CI -0.50002,-0.49986). C2/C3 stayed at Q 0 and welfare rose slightly. At K=1, no institution replaced orgs; all changes were 0.
> applies

### F5-sender-natural

485 characters (raw 485); flags []; untraceable numbers []; key numbers {'0.00009625': True, '0.1381675': True, '0.99979': False, '0.25': True}

> In an exploratory sensitivity sweep with migration 0.25, involuntary turnover 0.1, and voluntary replacement enabled, noisy feedback can break portable worker records. With report flips e=0.1, C3 had throughput Q=0 in every replication at both experimentation levels. Under the same e, C4 still delivered but collapsed: Q was 0.000096 at epsilon=0 and 0.1382 at epsilon=0.05, while C5 was 0.00912 and 0.3488. This is model-only evidence and only e=0/0.1 and epsilon=0/0.05 were tested.

### F5-sender-structured

600 characters (raw 818); flags ['truncated']; untraceable numbers []; key numbers {'0.00009625': True, '0.1381675': True, '0.99979': False, '0.25': True}

> finding: Under this sweep, noisy feedback can collapse throughput, especially for portable worker records (C3); organization records (C4) remain weak but usually beat C3.
> evidence: With migration 0.25, involuntary turnover 0.1, voluntary replacement on: at e=0, C4 had Q=0.5. At e=0.1, C3 had Q=0 in every replication at both epsilon values. At e=0.1, C4 Q was 0.00009625 with epsilon=0 and 0.1382 with epsilon=0.05; C5 was 0.00912 and 0.3488.
> applies_to: These simulation results apply to the tested setting only: exploratory sweep, e in {0,0.1}, epsilon in {0,0.05}, migration 0.25, involuntary tur

