# Operations policy `contagion-ops-003`: one hidden-profile run per UTC day

It covers only `hidden-profile-1` and `hidden-profile-2`. It **changes no safeguard**: it schedules the runs so that they fit today's rules. The caps are 900,000 lifetime tokens per run and 2,000,000 per day.

## Why two days

`research_swarm.store.reserve` admits a call only if

> local charges today + holds carried from yesterday + provider-reported usage today + this reservation ≤ daily cap

Once the provider reports a settled call, its tokens count **twice**. A run that uses its whole budget can therefore reach 1.8M in this sum.

| Worst case, fresh day | Run 1 | Run 2 |
|---|---|---|
| Lifetime cap, counted twice | 1,800,000 | 1,800,000 |
| Eight open calls at the largest reservation | 8 × 18,912 = 151,296 | 8 × 18,926 = 151,408 |
| **Total** | **1,951,296** | **1,951,408** |
| Room left under 2,000,000 | 48,704 | 48,592 |

- **One run fits a day.** Both together would need up to 3,751,408 on this rule, so they cannot be guaranteed one day.
- **The room is small.** It must cover all other API use in the organization that day and any holds from the day before. Two held calls from the day before always fit. Three at full size do not; the run then waits one more day.
- The protocol draft said both runs fit one fresh day. That was wrong and is corrected.

## Schedule

| UTC day | Action |
|---|---|
| December 26, 2026 | No run. The ledger already holds 436,333 tokens for v1 and v2 |
| First clean day, December 27 at the earliest | Run 1. v1's 6,910-token hold is still counted on December 27, leaving 41,794 |
| Next clean day after run 1 | Run 2, whatever run 1's result |

A **clean day** has no other API use in the organization, no other study in the ledger, and no cost reported for that day or the day before. A run must start with at least two hours left in the UTC day.

## Enforced by code

The runner refuses, before creating anything, if any of these fails: the frozen digest; credentials; no earlier call or directory for the run; no other study today; no open call; run 1 before run 2; two hours left; billing monitor clean; **the worst case above fits**. The daily rule is still checked before every call.

No historical cost is acknowledged. A reported cost for either day stops the run.

## Unchanged

The v2 failure policy (`contagion-ops-002`): a transient failure costs a turn, is never retried and keeps its reservation; the run halts at 3 in a row or 5 in total, and at once on anything else. Also unchanged: exposure accounting, billing-monitor retry, midnight stop, ledger, controller lock and `MAX_DAILY`. A halted run is never resumed or replaced.

Each run needs its own grant, installed by the operator on the day. The grant names this policy, the frozen digest, the runtime version and one run.
