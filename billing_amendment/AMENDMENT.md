# Operational amendment: accounting policy `count-once-v2`

December 26, 2026. Requested by the owner. **Built and tested offline. It authorizes no live run.** It has never been used live.

Policy hash: `4fb668ca5eb2a988f8b5a6e0c32f4f9572123093601171ecd1ea9d0107044eeb`

## The change

| | A call is admitted only if |
|---|---|
| Frozen rule, `current-rule-v1` | `L + H + P + r ≤ 5,000,000` |
| This policy | `max(L, P) + H + r ≤ 5,000,000` |

`L` settled calls today, from the provider's own receipts. `H` open, uncertain and overrun calls today, and yesterday's unresolved ones. `P` what the provider reports today for the whole organization. `r` this reservation.

`L` and `P` describe the same tokens. The frozen rule counts them twice once reporting catches up. This one counts reported tokens once, adds what is settled here but not yet reported, and always adds every held reservation. It is stricter than the inactive draft `count-once-v1`, which used `max(L + H, P)` and a cap of 8,000,000.

**The cap is not raised.** It is the lowest of the study's approved 5,000,000, `live.MAX_DAILY`, and the allowance of 10,000,000 less a buffer of 2,000,000.

## Scope

- Only `cswarm-econ-trade-1` and `cswarm-v2-mini-1`. Other models are refused.
- All tokens in the ledger count toward the cap, GPT-5.4 included, although it has its own allowance.

## Operational and scientific hashes

| Hash | Covers | Changed? |
|---|---|---|
| Version and config of each study | Prompts, tools, engine, settings, and the frozen billing files | No |
| Policy hash | `policy.py`, `__main__.py`, `pair.py`, `unattended_pair/run_pair.py`, the allowance and the buffer | New |

No frozen file is edited. The frozen code runs with one function replaced, the daily reservation. A grant must name the version, the config and the policy hash. A grant for one policy is refused under the other.

**One thing to disclose with results:** the frozen version also hashes the old reservation code, which these runs do not use. The version alone therefore does not describe how calls were admitted. Report the policy hash beside it. Each `dispatch` event in the ledger also names the policy.

## Migration of the paused swarm

Before continuing, under the study lock, the code checks that:

1. the stored version and config are the frozen ones
2. the hash-chained log verifies
3. the tokens in the log equal the settled tokens in the ledger
4. the lifetime budget is still 1,200,000

It then backs up the run, its receipts and the ledger to `records/`, and adds one `accounting_policy` event to the ledger. Nothing already recorded is changed.

Read-only check on the real run, December 26: 272 events, log head `e346c166…e5d2d`, 273,534 tokens spent, 926,466 left. It can continue.

**Scientific integrity.** Agents are never told the daily cap or shown billing. The cap decides only when the run pauses. Paused time is already excluded from waits and claims. The remaining difference is when the run continues, which the frozen protocol already leaves open.

## What stays the same

Reserve before sending; full reservation kept for lost calls; no paid retry; lifetime budgets; operator grants that end with the UTC day; the cost check for today and yesterday; readings no older than 60 seconds; the stop before midnight UTC; one study at a time.

## Added checks, before each start

- The provider reports no more than the ledger explains.
- Calls settled over an hour ago appear in the provider's report, within 10,000 tokens or 0.5%.
- Yesterday's provider total and ledger agree within the same tolerance.
- The operator confirms a complimentary mini allowance of 10,000,000.

A failure stops the study before anything is created. The policy never switches rules by itself.

## Risks

- **A lost margin.** Double counting also hid mistakes, such as a call missing from the ledger. Now the added checks must catch them.
- **Outside use is seen late.** Until the provider reports it, use elsewhere in the organization is invisible. The distance from 5,000,000 to the allowance absorbs up to 5,000,000 of it.
- **The allowance cannot be verified from here.** It comes only from the dashboard. With 2,500,000 a day, this policy must not be used.
- **No shadow run.** The `count-once-v1` draft asked for a logged comparison and a day at 3,000,000 first. This amendment skips both and keeps the cap at 5,000,000 instead.

## Evidence

- 35 offline tests: late reporting (none, half and all), 40 simultaneous reservations, charges and outside use before and during a run, a lost reply, the study lock, grants across policies, UTC rollover, and migration with its history compared row by row.
- The rollover test widens the midnight margin so the fake clock can reach it in small steps. The margin code is the frozen code.
- Real totals agree: the dashboard's 2,947,119 tokens for December 20 to 26 equal the ledger's settled 334,697 (December 25) plus 2,612,422 (December 26). This was read from a screenshot, not the API.

## Room on December 26 UTC, read from the real ledger

| | Tokens |
|---|---|
| Settled, and held | 2,612,422 and 6,910 |
| Both studies, worst case for the day | 4,923,336 of 5,000,000 |

Under the frozen rule, neither could start that day. On a fresh UTC day both fit under either rule.

## Launch window

The pair must be launched before 22:30 UTC. The frozen code starts no study after 23:00 UTC.
