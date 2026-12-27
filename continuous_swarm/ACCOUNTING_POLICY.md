# Accounting policy `count-once-v1`: for the owner's review

**Not active.** The code is in `accounting.py`. Nothing calls it, and its reservation function refuses to run. The current rule still governs every study. This replaces the two earlier proposals.

## The change

| | A call is admitted only if |
|---|---|
| Current | `L + H + P + O + r ≤ cap` |
| Proposed | `max(L + H, P) + O + r ≤ 8,000,000` |

`L` settled calls today, from the provider's own receipts. `H` open and uncertain reservations. `P` what the provider reports for this project. `O` what it reports for everything else. `r` this reservation.

`L` and `P` describe the same tokens, so the current rule counts them twice once reporting catches up. Taking the larger never counts less than either record shows. Reporting delay for this project does no harm, because the ledger already holds those tokens.

## Effect

| Rule | Usable tokens per UTC day |
|---|---|
| Current, 2M cap | about 0.9M |
| Current, 5M cap | about 2.4M |
| Current, 7M (the code's ceiling) | about 3.4M |
| **Proposed, 8M cap** | **about 7.9M** |

These assume the provider has reported everything and four calls are open.

## Conditions

The run halts if any of these fails. It never switches rules by itself.

1. **Verified allowance.** The operator confirms the day's complimentary allowance for this model. The cap is the smallest of 8M, the allowance minus 2M, and the owner's grant.
2. **Dedicated project.** Every request in the project goes through the shared ledger. If `P > L + H`, something else is using it.
3. **Idle organization.** Nothing else uses the allowance that day. Any change in `O` halts the run.
4. **Usage split by project.** Usage without a project ID is refused.
5. **The previous study day added up,** within 0.5% or 10,000 tokens, whichever is larger.

## What stays the same

Reserve before sending. Uncertain calls keep their full reservation. No paid call is retried. Lifetime budgets, the operator's grant, the cost check for today and yesterday, reading freshness, the stop before midnight UTC, and one study at a time.

## Risks found in review

- **Outside use is seen late.** Until the provider reports it, use elsewhere is invisible. The 2M buffer absorbs up to 2M of it. Beyond that, charges are possible before the run halts.
- **A lost safety margin.** Double counting also hides mistakes, such as a call missing from the ledger. After the change, conditions 2 and 5 are what would catch them.
- **A wrong allowance is not detectable from here.** Its size, the models it covers and its reset time come only from the dashboard.
- **8M is above the code's 7M ceiling** (`live.MAX_DAILY`), and `AGENTS.md` forbids raising that. Activation needs an explicit exception for this policy, and the ceiling would stay for every other study.

## Before activation

1. The owner approves this policy, the 8M figure and the exception.
2. Connect it to the runner and test it again. That changes the code version, so any existing run approval lapses.
3. Shadow test on one approved run: the current rule decides, and both answers are logged.
4. Use it at a cap of 3M for one day, check that the day reconciles, then raise it to 8M.
