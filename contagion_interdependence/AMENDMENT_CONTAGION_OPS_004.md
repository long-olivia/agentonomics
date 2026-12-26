# Operations policy `contagion-ops-004`: 5M daily cap, both hidden-profile runs on one UTC day

**Authorized by the owner in chat on December 25, 2026 (December 26 UTC).** It replaces [contagion-ops-003](AMENDMENT_CONTAGION_OPS_003.md) before any run. It covers only `hidden-profile-1` and `hidden-profile-2`, and is written for December 26, 2026 UTC.

The owner reports checking the dashboard: 10M complimentary tokens a day for GPT-5.4-mini, with input/output sharing on for all projects. This is an attestation. The code cannot verify it, and a local ledger cannot guarantee free billing.

## What changes

1. **Daily cap:** 5,000,000 accounted tokens instead of 2,000,000, for these two runs only. The code's own ceiling, `MAX_DAILY` (7,000,000), is unchanged.
2. **Same day:** both runs may use one UTC day, one after the other. Run 2 may start only after run 1 has ended and recorded its end, no call is open, and a new preflight passes.
3. **Earlier use on December 26:** v1 and v2 may already be in that day's ledger, exactly as recorded: v1 with 19,531 tokens (12,621 settled and 6,910 held) and v2 with 416,802. Anything else that day refuses the start.

## Worst case on December 26 UTC

Each token still counts twice: once in the ledger and once when the provider reports it.

| | Run 1 starts | Run 2 starts |
|---|---|---|
| v1 and v2 in the ledger | 436,333 | 436,333 |
| The same usage reported by the provider, at most | 436,333 | 436,333 |
| Run 1, whole budget counted twice | 1,800,000 | 1,800,000 |
| Run 2, whole budget counted twice | – | 1,800,000 |
| Eight open calls at the largest reservation | 151,296 | 151,408 |
| **Total** | **2,823,962** | **4,624,074** |
| Room under 5,000,000 | 2,176,038 | **375,926** |

Actual tokens for the whole day, v1 and v2 included, cannot exceed 436,333 + 1,800,000 = **2,236,333**.

## Start check

- **Outside use.** With a larger cap, use outside these studies would no longer be caught by lack of room. So a run refuses to start if the provider reports more tokens today than the ledger holds for today.
- **Reporting lag.** If the provider reports less than the ledger holds, the check uses the ledger figure in its place.

## The December 25 cost

The billing monitor checks today and the day before. On December 26 it therefore needs the acknowledged December 25 cost, **$0.31288125**, the figure the owner verified for v2. The operator confirms it again with an installer flag. Any other amount for December 25, or any cost on December 26, stops the run.

## Unchanged

Double counting; organization-wide usage monitoring; cost checks before calls; reservation before dispatch; holds at full size; no retries; the failure limits (3 in a row, 5 in total); billing-monitor retry; two hours left at the start; midnight stop; controller lock; one grant per run; no resumption. Also the 900,000-token lifetime cap per run, 200 possible calls per run and the whole scientific protocol.
