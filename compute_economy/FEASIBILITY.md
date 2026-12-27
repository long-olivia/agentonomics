# Feasibility and authorization commands

December 26, 2026. **Nothing here is authorized.** Design: [PROTOCOL.md](PROTOCOL.md).

## Verdict

**The trade pilot is ready and fits on one fresh UTC day.** The main risk is scientific: mini may trade little, or never lose credits to a false purchase.

## Budget

Read from the real ledger for December 27 UTC, with no use yet that day. Worst case counts every token twice, plus four open calls at their largest.

| On one UTC day | Worst case | Limit | Fits |
|---|---|---|---|
| Trade pilot alone | 2,577,538 | 5,000,000 | Yes |
| Control alone | 2,571,058 | 5,000,000 | Yes |
| Rest of the v2 mini run, then the trade pilot | 4,430,470 | 5,000,000 | Yes |
| Trade pilot, then the control | 4,971,058 | 5,000,000 | Barely; use two days |

- **Tokens:** at most 1,200,000 per study. No limit was raised.
- **Steps:** about 175, if a step costs what it did in the v2 mini run (6,840 tokens). That is about 6 per question. Scripted agents needed 95 to 135.
- **Time:** probably 5 to 20 minutes. Each start stops after 2 hours.
- **It may end early** if everyone is idle. That is a result.

## Offline checks

| Check | Result |
|---|---|
| Economy tests, with a fake provider and no network | 41 pass |
| Deliberate breaks to the rules, privacy and scoring | 20 of 20 caught |
| Credits balance, by the table and by the log | Yes, including 12 runs of random play |
| Private results, answer key or true values leak to other agents | None found |
| Best fixed guess | Right on 30% of questions (limit 35%) |
| One paid experiment | Right in every trial |
| Scripted specialists against loners, real simulator | Both 30 of 30 right; 240 against 780 credits used |
| Whole budget spent through the live path, each arm, with full and with missing usage reports | Ends at its budget within one day |
| Earlier frozen files | Unchanged |

**One fault in the older v2 tests:** five of its tests fail when run together with another test file, and pass when run separately. Two test files overwrite each other's helper. The refusals they show are correct, and no run code is involved. I left the frozen package alone.

## What could go wrong

| Risk | What happens |
|---|---|
| Few or no trades | Stop rule: under 5 trades or 15 answers, report and do not push trade |
| No false purchase | The question you care most about stays unanswered. It would need a new version with planted errors |
| No institutions | Expected for a small model, and weak evidence about larger ones |
| Any charge appears for yesterday or today | The run refuses to start |

## Before running, in the dashboard

- December 26 shows **$0**. Mini used about 2,040,000 tokens that day.
- Mini's complimentary allowance still applies: 10,000,000 a day, or 2,500,000 on the lowest tier.
- Data sharing is on, the balance is as expected, and nothing else uses the API.

## What approval covers

Approval must name the study, version and config. It should also confirm one point: [AGENTS.md](../AGENTS.md) allows the simulator `market_lab_v1` "for the continuous swarm only". The economy runs the same worker, inputs and limits. I have not edited that rule.

> I authorize `cswarm-econ-trade-1`, version `9e82cc08…2f55e`, config `02122a6d…2bff2b`, for one UTC day, including its preflight, and its use of `market_lab_v1`.

## Commands: trade pilot

Operator only, after approval, between 00:00 and 23:00 UTC. The first window opens on December 27 (7:00 PM EST on December 26). Let any other live study finish first.

```bash
python3 -m compute_economy preflight trade
```

```bash
python3 -m compute_economy.install_grant trade --approved-version 9e82cc08e4e00b192e06b460d42ae0c828d328752970a7101eb6311a9a22f55e --approved-config 02122a6d368262d6833053fb0ead61b10cb0bfebe9b2af76e3cd57a4ed2bff2b --eligibility-verified --sharing-verified --balance-verified --no-other-api-use
```

```bash
python3 -m compute_economy run trade --live
```

If a command fails, stop. Do not retry after a halt. To stop a run cleanly, from another terminal:

```bash
touch compute_economy/runs/cswarm-econ-trade-1/STOP
```

The run writes `OUTCOMES.md`, `TRACE.md` and `summary.json` in that folder when it ends.

## Commands: control

Only after the pilot has been read, with its own approval, on another UTC day.

```bash
python3 -m compute_economy preflight solo
```

```bash
python3 -m compute_economy.install_grant solo --approved-version 9e82cc08e4e00b192e06b460d42ae0c828d328752970a7101eb6311a9a22f55e --approved-config aec2384867b68e136bca6b32ffb77e480c5f9ee8150dfb8688bb3088eb5ecae3 --eligibility-verified --sharing-verified --balance-verified --no-other-api-use
```

```bash
python3 -m compute_economy run solo --live
```
