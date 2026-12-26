# Operational amendment `contagion-ops-002`: contagion-pilot-v2

**Status: proposed 2026-12-26 UTC at the owner's request. It takes effect only when the owner approves the frozen v2 digest in chat and the operator then installs the v2 grant.** It covers one study, ledger key `contagion/contagion-pilot-v2/swarm`, and changes no cap, ledger rule or file belonging to any other study. Amendment [`contagion-ops-001`](../contagion_pilot/AMENDMENT_CONTAGION_OPS_001.md) stays frozen and governs v1 only. Its rules carry over to v2, including the bounded read-only monitoring retry, except where this document says otherwise.

## 1. Same-day exception

v1's runner refuses to start if any other study used the ledger that UTC day. v2 allows exactly one exception: **the aborted v1 run on 2026-12-26 UTC.** All of the following must hold, and the runner checks each one before it creates anything.

| Condition | Check |
|---|---|
| v1's record is untouched | v1's ledger rows are exactly the eight recorded: calls 234–240 settled (12,621 tokens) and call 241 uncertain, held at 6,910. Any added, removed or changed row refuses |
| No other study that day | any other ledger key with a call that UTC day refuses |
| v1's usage stays counted | `store.reserve` is unchanged. v1's **19,531** tokens, including the uncertain call in full, count against v2's daily cap. If v2 runs the next UTC day, the uncertain 6,910 still counts, as the ledger already requires |
| Billing is reconciled | the monitor finds no cost beyond the December 25 acknowledgment. On the same day, provider-reported usage must be between **12,621** (v1's settled tokens) and **19,531** (adding the uncertain call in full). Less means v1 is not fully reported yet; more means something else used the API. Both refuse. The operator also attests to the reconciliation |
| Enough allowance remains | today's ledger total + provider-reported usage + twice the 900,000 lifetime budget + eight calls at the largest possible reservation (19,802 each) must not exceed 2,000,000. On the same day this comes to between 1,990,568 and **1,997,478**, so any other API use that day blocks the start |

A refusal at this stage uses up nothing: no call, no run directory. The operator may start again once the cause has cleared. After the first call is reserved, the study can never be restarted or resumed.

No cost on or after December 26 is acknowledged. If v1's calls turn out to have been charged, v2 halts or refuses to start.

## 2. Parameters

| Parameter | Value | Compared with v1 |
|---|---|---|
| Daily admission cap | 2,000,000 tokens | same |
| Lifetime budget | **900,000 tokens, including failed calls.** A failed call's full reservation is part of this total, not extra | same |
| Calls | at most 200, including failed ones | same |
| Reservation per call | prompt bytes + 512 + 2,048; at most 19,802 | same rule; the prompt is 495 bytes longer |
| Counting | provider-reported usage today + local charges today + open and uncertain reservations + this reservation | same (conservative double counting) |
| Billing monitor | before every admission; readings valid for 60 seconds within one UTC day; at most two retries of the read-only check | same |
| Day margins | no start in the last two hours of a UTC day; no admission in the last ten minutes | same |
| Grant | `research_swarm/state/contagion-v2/authorization.json`, at most 12 hours and never past the UTC day | separate file; v1's grant is not touched |

## 3. Transient inference failures

| Rule | Implementation (`runtime.py`) |
|---|---|
| What counts | an error raised by the inference request itself: timeout, network or connection error, HTTP 429, HTTP 5xx |
| Consequence | the agent loses that turn, the failure is recorded, and the run continues |
| Never retried | the failed call is not sent again. The agent's next turn is a new call with a new prompt and its own reservation |
| Reservation | marked uncertain at once and held in full for good |
| Limits | the **third in a row** or the **fifth in all** halts the run. Failures are counted across all agents, in the order replies arrive. A valid reply resets the first count, never the second |
| At a halt | no call is admitted, and no admitted call passes the gate's final check. A call that passed that check a moment earlier may still leave and counts as in flight. Replies in flight are logged, charged and not acted on |
| Everything else | halts at once: other HTTP errors, TLS errors, malformed or oversized replies, bad token receipts, reservation overruns, any grant, billing or clock problem |

An exhausted quota can also appear as HTTP 429, and the status alone cannot tell the two apart. The limits bound that case.

The billing monitor's own retries are separate and do not count toward these limits.

## 4. Unchanged protections

- Every call is reserved before it is sent, in one transaction with the lifetime and daily checks.
- Ledgers are never cleared or edited. No reservation is released without a valid receipt.
- The controller lock is held for the whole run.
- The grant is bound to the v2 protocol digest, the v2 code version, the seed, turns, completion cap, reasoning effort, failure limits and this policy. Any change invalidates it.

## 5. Operator preconditions on the day of use

1. The owner has approved the exact v2 digest in chat.
2. `pilot_v2.py preflight` ends with `ALL AUTOMATED CHECKS PASS`.
3. The dashboard shows that the project is eligible for free daily usage, sharing is on and the balance is positive.
4. The dashboard shows the December 25 UTC project cost as exactly $0.31288125 and no cost since. This is what `--v1-billing-reconciled` attests.
5. Nothing else uses the organization's API until the run ends.

A local ledger cannot guarantee free billing. Late usage reports and a smaller allowance than published remain risks.
