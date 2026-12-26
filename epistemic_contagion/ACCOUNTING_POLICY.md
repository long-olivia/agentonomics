# Accounting for future contagion experiments

Status: **proposal `contagion-accounting-v1`, 2026-12-25. Not in force and not implemented.** It changes no existing safeguard, ledger, cap or frozen study. Putting it into force needs the owner's approval, a separate implementation and its own review.

## How admission works today

`research_swarm.store.reserve` admits a call only if

> local charges today + open reservations + organization usage reported by the provider + this reservation ≤ daily cap

Three features make this conservative:

1. **Double counting.** A settled call is in the local charges. Once the provider reports it, it is in the organization total too. When reporting has caught up, each token counts twice, so about half the cap is usable. With reporting lag, the usable amount lies between half and all of it.
2. **Large reservations.** Each open call reserves its prompt *bytes*, plus 512, plus the output cap. That is several times its real cost until it settles. Eight open calls hold about 76,000 tokens.
3. **Two ceilings.** Existing studies pass a 1M cap. The code refuses any cap above `MAX_DAILY`, 7M. A 10M allowance therefore cannot be used under current code.

The double counting is a safe default and should stay for coord200 and `commcal-v1`.

## Feasibility per UTC day

These figures use the prose baseline, 30 fixed cards, six cards per agent, concurrency 8, and prompts measured from the mock policy. "Typical" assumes 4 bytes per token and 325 completion tokens. "Worst" assumes 3 bytes per token and all 768. Other usage that day is assumed to be zero.

| Rule | Usable tokens per day |
|---|---|
| 1M cap, current rule | about 0.46M |
| 7M `MAX_DAILY`, current rule | about 3.46M |
| 10M allowance, 8M cap, current rule | about 3.96M |
| 10M allowance, 8M cap, each token counted once (proposed) | about 7.92M |

Turns per agent that fit in one day, typical (worst):

| Agents | 20 turns each needs | 1M, current rule | 7M, current rule | 8M, current rule | 8M, counted once |
|---|---|---|---|---|---|
| 5 | 0.20M | 47 (31) | 343 (229) | 392 (262) | 785 (524) |
| 10 | 0.41M | 22 (15) | 168 (112) | 193 (129) | 386 (258) |
| 25 | 1.03M | 8 (5) | 67 (44) | 76 (51) | 153 (102) |
| 50 | 2.08M | 4 (2) | 33 (22) | 38 (25) | 76 (50) |
| 100 | 4.19M | 2 (1) | 16 (11) | 18 (12) | 37 (25) |

- **Under the 1M cap,** 20 turns fit in a day at 5 agents, and at 10 agents only in the typical case. At 100 agents they would take about nine days.
- **Under the current rule with a 7M cap,** 50 agents fit with 20 turns even in the worst case. 100 agents do not.
- **Only counting once at 8M** fits 100 agents at 20 turns in one day, including in the worst case.
- These are single swarms. A comparison of two conditions with five swarms each needs ten times as much: about 42M tokens and ten days at 100 agents, since only one such swarm fits per day. At 25 agents it is about 10M tokens over two days.

The 10M allowance is **potential**. I have not verified its size, the models it covers, its reset time or this project's eligibility. The operator must confirm all four in the dashboard on the day of use.

The size may depend on the account. The drafted calibration amendment (`communication_calibration/AMENDMENT_001_DAILY_CAP.md`) reports a published limit of 10M tokens for Launch and Grow organizations but 2.5M for Build. At 2.5M, rule 4 below gives a cap of 2M, or about 1.92M usable when counted once. That fits 25 agents at 20 turns in a day, but not 50 (2.08M) or 100.

## Proposed policy

**Scope.** Studies whose ledger key starts with `contagion/`, run by a new versioned gate in this package. The gate uses the shared `live.sqlite` ledger and controller lock, so no two studies are admitted at once. `live.py`, `store.py`, `MAX_DAILY` and the coord200 and commcal runners stay as they are.

**1. Count each token once, but only when that can be proved.** Usage must be read by project. Let

- `L` = today's local charges for this project, across every study in the shared ledger, including calls that crossed midnight
- `H` = open and uncertain reservations
- `P` = usage the provider reports for this project
- `O` = usage it reports for all other projects and for requests with no project

Then admit a call only if

> max(L + H, P) + O + lag allowance + this reservation ≤ study cap

This is valid only if the project is **dedicated**: every request in it goes through the shared ledger. The operator attests to that, and the gate tests it at each reading. If `P > L + H`, something else is using the project. The study halts and is not resumed automatically.

**2. Fall back to today's rule** (sum everything) whenever the project is not dedicated, a reading has no project breakdown, or the reconciliation in step 6 has not passed.

**3. Lag allowance.** Other projects' recent usage may not be reported yet. Reserve the larger of 250,000 tokens and the highest hourly usage seen in other projects that day. If other projects must be idle, the operator attests to it and any increase in `O` halts the study.

**4. Caps.** Study cap = the smallest of:
- 80% of the allowance the operator verified that day
- a hard ceiling of 8M written into the policy version
- the grant's own cap

The 20% margin covers late reports, tokenizer differences and disagreement about the day boundary. If the allowance is not verified, the cap is 1M under the current rule.

**5. Unchanged protections.** Reserve before dispatch. Hold uncertain calls at full reservation. Never retry a paid call. Halt on any unexpected cost, stale reading or changed grant. Stop before midnight UTC. Never clear a ledger. A swarm must be able to finish within one UTC day at worst-case size, or it is not started, because a pause of several hours would become part of the treatment.

**6. Reconcile daily.** Before the next study day, compare settled local tokens with the provider's final figure for the project. A difference above 0.5% or 10,000 tokens, whichever is larger, returns the policy to today's rule until explained.

**7. Version it.** The grant names the policy version and the hash of its code. Every admission decision logs `L`, `H`, `P`, `O`, the lag allowance and which rule applied. Any change is a new version.

**Introduction, one step at a time:** (a) build and test it offline with a fake provider, including lagging, missing and inconsistent reports; (b) run it in shadow mode beside today's rule on a small approved study, logging both answers while today's rule decides; (c) let it decide at 1M; (d) raise the cap only after three clean daily reconciliations. Steps b to d are live and each needs separate authorization.

**Remaining risk.** A local ledger cannot guarantee free billing. If the allowance is smaller, excludes the model, or is used elsewhere through a route the monitor does not report, charges can occur before the cost check sees them.
