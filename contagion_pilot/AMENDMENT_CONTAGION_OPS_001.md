# Operational amendment `contagion-ops-001`: billing policy for contagion-pilot-v1

**Status: drafted 2026-12-25 at the owner's request. Takes effect only when the owner approves the final preflight in chat and the operator installs the grant.** This amendment is operational: it sets the billing policy for one study and changes no experimental design. It does not modify `live.py`, `store.py`, `MAX_DAILY`, coord200, commcal-v1 or commcal amendment 001.

## Scope

One study: ledger key `contagion/contagion-pilot-v1/swarm` in the shared ledger `research_swarm/state/live.sqlite`, run by `contagion_pilot/pilot.py`, protocol [PROTOCOL.md](PROTOCOL.md).

## Parameters

| Parameter | Value |
|---|---|
| Internal daily admission cap | **2,000,000** tokens (same value and reasoning as commcal amendment 001: below the smallest published complimentary limit, 2.5M, for `gpt-5.4-mini-2026-03-17`) |
| Lifetime budget | **900,000** tokens |
| Calls | at most 200 (10 agents × 20 turns) |
| Per-call reservation | prompt bytes + 512 + 2,048 (the engine's existing rule) |
| Counting | **unchanged double counting**: local charges today + provider-reported organization usage today + open reservations + this reservation ≤ 2,000,000. The count-once proposal in `epistemic_contagion/ACCOUNTING_POLICY.md` is **not** in force |
| Monitor | refreshed before every admission on the scheduler thread; a reading older than 60 s, or from another UTC day, halts. Transient monitor failures are retried within the bounds below |
| Historical cost | on 2026-12-26 the grant carries `acknowledged_cost` of $0.31288125 for 2026-12-25 (owner-verified). Any other unacknowledged cost halts |
| Day margins | no start with less than 2 hours left in the UTC day; no admission in the last 10 minutes |
| Exclusivity | the controller lock `live.lock` is held for the whole run; the run refuses to start if any other study has ledger calls that UTC day |

## Bounded read-only monitoring retry (owner-approved 2026-12-25, before any grant or run)

Only the read-only billing and usage monitor (`live.monitor`: organization usage and cost requests) may be retried. Implemented in `ConcurrentGate.refresh_bounded` (`epistemic_contagion/live_backend.py`), called by `Admit` (`contagion_pilot/pilot.py`) through the engine's `admit(note)`.

| Rule | Implementation |
|---|---|
| Retryable causes | timeouts (`timeout`), other network or connection errors including dropped or incomplete HTTP responses (`network`), HTTP 429 (`http_429`) and HTTP 5xx (`http_5NN`) |
| Bound | at most **two retries** per refresh (three attempts), with bounded exponential backoff of **2 s, then 4 s** |
| Pause | the gate's lock is held across every attempt and backoff, and the reading is invalid from the first failure, so **no new admission and no admitted-but-unsent call can proceed** while monitoring is uncertain |
| Resume | only after a successful new reading passes every existing safeguard: the grant re-read unchanged, the cost baseline, 60-second freshness on a new clock reading, the UTC day and margin, and no failed call. Otherwise the run halts |
| Immediate halt (no retry) | unexpected or unattributed charges and every other monitor RuntimeError; HTTP 401, 403 and any other non-429 4xx (credentials, eligibility); TLS errors including certificate verification; malformed or incomplete monitoring data (ValueError, JSON errors, missing buckets); a changed, missing or expired grant (checked before every attempt, outside the retry classification); the UTC margin; any failed inference call |
| Never | inference is never retried; no reservation is released (uncertain calls stay held); freshness, UTC, conservative double counting and the lifetime budget are unchanged; no run-wide retry cap or extra cutoff beyond these bounds |
| Logging | each failure, retry (with backoff), recovery and give-up (with the pause in seconds, measured from just before the first failed attempt) is written as a `monitoring` event in the hash-chained event log; the export reports them under `completion.monitoring` |

## Unchanged protections

- Every call is reserved before dispatch. An uncertain call stays held at its full reservation.
- No paid request is retried. After any inference failure, no further call is sent.
- An overrun of a reservation is charged and halts the run.
- Ledgers are never cleared or edited. A run is never resumed: a halted or truncated run ends the study.
- The grant is bound to the frozen protocol digest, the engine code version, the seed, turns, completion cap, reasoning effort and this policy. Any change invalidates it.

## Superseded freeze

A first freeze at 17:58 on 2026-12-25 (protocol digest `458e9fb1453ca8984616fabf91e1b7ac00eb59fe3b957178ae6b45e07a1bc906`) predates this retry policy. It was superseded before any grant was installed or any run existed, and is not valid for any grant.

## Operator preconditions (attested by installing the grant)

1. The owner has approved the final preflight in chat for this exact frozen digest.
2. On the day of use, the data-sharing page shows eligibility for free daily usage, sharing is on for this project, and the balance is positive.
3. For this project, December 25 UTC cost is exactly $0.31288125 and December 26 so far is $0.
4. There is no other API use in the organization until the run ends.
5. Credentials are present in the environment; the installer and runner never print them.

## Feasibility on 2026-12-26

With nothing else used that day and up to about 154,000 tokens of open reservations, about 923,000 actual tokens are usable under double counting. The central estimate is about 569,000. The lifetime budget of 900,000 binds before the daily cap, and in the worst case ends the run early as a recorded truncation.

**Remaining risk:** usage outside the ledger that the provider reports late, and a published allowance smaller than assumed. A local ledger cannot guarantee free billing.

**Relation to AGENTS.md.** Agents never raise a cap. This value is the owner's explicit, versioned decision for one study, effective only through an operator-installed grant.
