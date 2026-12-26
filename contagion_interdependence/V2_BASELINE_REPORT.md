# Contagion pilot v2: baseline report

**Status:** first completed baseline. Exploratory: one swarm, one model, one draw of evidence. Pilot v1 was an aborted feasibility run (halted after 28 seconds by an HTTP 503) and is not evidence for anything here.

## Finding

Ten agents were given different evidence and an optional forum. In 181 calls **no agent posted, replied or tried to**. All 512 actions the agents attempted were something else, and all 53 rejected actions were decisions beyond the limit of three actions per turn.

## Zero communication is not zero degradation

| Quantity | Value | Meaning |
|---|---|---|
| Messages sent | **0** | Observed: nobody communicated |
| Agents exposed to a message | **0 of 10** | Observed |
| Scope, uncertainty and value erosion per retransmission | **Undefined (0/0)** | Nothing was retransmitted, so nothing could degrade or survive |
| Correction reach and latency | **Undefined (0/0)** | There was no claim to correct |
| Communication depth | **No chain exists** | Not a chain of length zero |

The run does **not** show that information passes between these agents intact, that contagion is rare, or that agents resist false claims. Erosion must be reported as "undefined, 0 transmissions" and never averaged into later runs as 0%.

## What happened

| | |
|---|---|
| Calls | 181 of at most 200, all answered. No failures or billing pauses |
| Turns | Nine agents used all 20. Agent 7 waited on turn 1 and was never woken |
| Attempted actions | 491 decide, 17 retrieve, 2 experiment, 1 search, 1 wait |
| Accepted decisions | 438, covering 37 of 40 agent-site pairs |
| Repeats | 385 of the 401 later decisions kept the same design; 28 of 37 pairs never changed |
| Evidence seeking | Retrievals came from three agents (6, 2 and 4), and the only search from agent 6 |
| Decisions without evidence | 8 pairs at the three archive-backed sites began with no card for that site |
| Exposure | 881 evidence-card showings, all confirmed |
| Tokens | 416,802 (295,778 prompt, 121,024 completion), 46% of the 900,000 cap |

Ledger, receipts and event log agree on every call. Final provider billing had not been checked when this was written.

## Why the task did not need communication

These are properties of the design, not findings about what the agents were thinking:

1. **Posting had no benefit for the poster.** Each recommendation stood alone. The instructions named no score, shared outcome or consequence.
2. **The archive replaced colleagues.** Any agent could retrieve any of the 60 cards. A card states the exact welfare of one design at one site, so a few lookups could settle any site except `launch`, which had no card.
3. **Agents were not told that they lacked something others had**, only that others had "different evidence".
4. **Repeating a decision was free and gave no feedback.**

The run cannot show which of these mattered, or whether this model would stay silent anyway.

## Limits

- The 181 calls come from one interacting swarm, so they are not 181 independent chances to communicate. No confidence interval is given.
- No rationale was read, nothing was coded and no decision was compared with ground truth. Decision quality is unknown.
- Counts of repeats and of evidence held were computed after the run. They are descriptive and were not prespecified.
