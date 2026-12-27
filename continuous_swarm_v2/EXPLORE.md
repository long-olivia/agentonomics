# Prepared run: GPT-5.4, high effort

**Not authorized.** This describes a configuration, not permission to start it.

| Setting | Value |
|---|---|
| Study | `cswarm-v2-explore-1`, version `68081fe4b1d22c41b89ca12f8205e8a9cf2b3dd9982423bbae4d3de2e09e3686` |
| Config | `649296911c8870da1445eb41caccdf9598bb2b1c7a17aed3a11671b8d6673417` |
| Model | `gpt-5.4-2026-03-05`, high effort, 8,000 output tokens and 300 seconds per reply (as in arm C) |
| Organization | 5 agents, A1 leads, 4 calls at once, no step limit (as in arm C, without its 40-step limit) |
| Budget | 1,200,000 tokens over its lifetime, at most 35% for one agent |
| Time | 2 hours per start |

## What a day allows

GPT-5.4 has its own complimentary allowance: 1,000,000 tokens a UTC day at the usage tier attested for arm C, and 250,000 on the lowest tier, where this run must not start. The study stops at 950,000, and tokens count twice once the provider reports them.

| | Tokens |
|---|---|
| Certain to fit in an unused UTC day | 390,734 |
| Most that can fit when monitoring is up to date | about 455,000 |
| Hard limit if monitoring lags | 950,000 |

Fewer calls at once would raise the certain figure only to 432,867 (two) or 453,933 (one). The shared 5,000,000 limit is not the constraint.

## Expected size

Arm C averaged 7,638 tokens a step, but its steps grew from about 2,900 in the first quarter to 10,900 in the last as history built up. A longer run will spend most of its time near the higher figure, and more successful reading may add to it. Planning range: 8,000 to 13,000.

| | Estimate |
|---|---|
| Steps in total | 90 to 150 (arm C: 40) |
| Steps a day | 30 to 55 |
| UTC days | 3 or 4 |
| Running time | arm C took under 4 minutes for 40 steps, so minutes a day, not hours |
| Cost if nothing were complimentary | about $5.50 at arm C's average price. This is an estimate |

A budget of 2,000,000 would take 5 or 6 days. 1,200,000 gives about three times arm C's steps with fewer daily starts. The run may also end earlier, if the agents have nothing more to do. That is a result, not a fault.

## Constraints

- **One GPT-5.4 study a day.** The hidden-profile run `gpt54-1` can need up to 948,912 tokens under the same limit, so it needs a day of its own.
- **Not on December 26 UTC.** 305,526 GPT-5.4 tokens are already used, which leaves 69,936 certain to fit. The next unused day starts at 00:00 UTC on December 27.
- **Every day needs** a dashboard check, a preflight, a new grant and the same `run` command. A grant ends with its UTC day.
- **The code and settings must not change** between days, in this package or in version 1. Otherwise the run cannot continue.
- Start at least one hour before the UTC day ends.
- No other API use in the project while it runs. Any charge stops it.
- Several days add a difference from the arms: the provider may behave differently from day to day.
- One run is one observation. Differences from arm C cannot be credited to the new version, because budget and length also changed.

## Commands, operator only and after approval

Preflight makes billing requests, so it needs authorization too.

```bash
python3 -m continuous_swarm_v2 preflight explore
```

```bash
python3 -m continuous_swarm_v2.install_grant explore --approved-version VERSION --approved-config CONFIG --eligibility-verified --sharing-verified --balance-verified --no-other-api-use --large-group-allowance-verified
```

```bash
python3 -m continuous_swarm_v2 run explore --live
```

"daily budget reached" is a normal pause. Repeat the three commands on the next UTC day. After a halt, stop and inspect first.
