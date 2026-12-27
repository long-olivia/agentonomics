# Prepared run: GPT-5.4 mini, high effort

**Not authorized.** Study `cswarm-v2-mini-1`. Written December 26, 2026.

| | |
|---|---|
| Version | `68081fe4b1d22c41b89ca12f8205e8a9cf2b3dd9982423bbae4d3de2e09e3686` (the frozen version 2) |
| Config | `a3a4206679ebaaa11023d74b53e4a2b45a124ca9b402252b8d6e84b0848f7c73` |
| Settings | Those of the [GPT-5.4 study](EXPLORE.md), except the model (`gpt-5.4-mini-2026-03-17`) and name |
| Budget | 1,200,000 tokens, at most 35% for one agent, no step limit, 2 hours per start |

The settings are in `mini.py`, outside the frozen version. The grant names them through the config digest.

## Does it fit one day?

**Yes, on a fresh UTC day.** The real ledger, read for December 27 with no use that day, gives a worst case of 2,575,442 against the 5,000,000 limit. That counts every token twice, four open calls at their largest, and one unresolved call from December 26. In a full rehearsal with a fake provider, the run ended at its own budget within one day (about 1,166,000 tokens, 147 calls), both with current and with missing monitoring.

It does not fit on December 26 UTC: only 69,936 tokens are certain to fit.

- **Steps:** about 110 to 160. Arm B's average was 6,145 tokens a step, rising to about 10,200 in its last quarter.
- **Time:** about 5 to 15 minutes. Arm B took under 2 minutes for 40 steps.
- **It may end early.** If every agent has nothing more to do, the run stops. Arm A, mini at low effort, did so after 38 steps; arm B, at high effort, was still working at 40. That would be a result, not a fault.

## Check in the dashboard first

- Mini's complimentary allowance: 10,000,000 tokens a day, or 2,500,000 on the lowest tier. Either is enough.
- **December 26 shows $0.** Mini used about 2,040,000 tokens that day. One unconfirmed report says mini counts against GPT-5.4's allowance of 1,000,000. If so, December 26 would show a charge and this run could cost money. The run also refuses to start if it sees any charge for yesterday or today.
- Data sharing is on, the balance is as expected, and nothing else uses the API.

## Commands, operator only, after approval

From 00:00 UTC on December 27 (7:00 PM EST on December 26) until 23:00 UTC.

```bash
python3 -m continuous_swarm_v2.mini preflight
```

```bash
python3 -m continuous_swarm_v2.mini grant --approved-version 68081fe4b1d22c41b89ca12f8205e8a9cf2b3dd9982423bbae4d3de2e09e3686 --approved-config a3a4206679ebaaa11023d74b53e4a2b45a124ca9b402252b8d6e84b0848f7c73 --eligibility-verified --sharing-verified --balance-verified --no-other-api-use
```

```bash
python3 -m continuous_swarm_v2.mini run --live
```

If any command fails, stop. Do not retry after a halt.

## Analysis

The same [interim analysis and rules](INTERIM_PLAN.md), unchanged. This run should reach its lifetime budget, so it is done once at the end. No network and no grant:

```bash
python3 -m continuous_swarm_v2.interim continuous_swarm_v2/runs/cswarm-v2-mini-1 --out continuous_swarm_v2/records/cswarm-v2-mini-1
```

It is one run. Compared with arm B, the version, budget and length all differ, so a difference cannot be credited to one of them.
