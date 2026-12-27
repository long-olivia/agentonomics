# Continuous swarm, version 2

The same organization as [version 1](../continuous_swarm/README.md), with its reading and reporting faults fixed. It was built after three diagnostic arms ([results](../continuous_swarm/DIAGNOSTIC_RESULTS.md)). Version 1, its arms and their records are unchanged.

**Status:** tested offline only. No live call has been made. A run needs the owner's approval of an exact version and settings.

## What changed

| Problem in the arms | Now |
|---|---|
| One experiment took 3,100 to 6,500 of the 8,000 bytes a step can show | `read`, news and reuse show a summary, 1,300 to 2,200 bytes for the arms' experiments. `read` with `original: true` gives every seed's values |
| Reads that did not fit were refused and asked for again | They are queued and shown whole in a later step. Each read says what is queued and how much room is left. Pausing names what is still queued |
| Four calls to a tool named "Look", which was a heading | Tools are one plain list with all limits stated. An unknown tool is answered with the real names |
| Results had no tool name or status, and old steps dropped refusals | Every result has `call` and `done`, with a reason if not done. Old steps list `done` and `not_done` separately |
| A pause between days would have used up waits and task claims | Paused time is not counted |

Unchanged: the roles, research directions, budget text, experiments, scheduler, billing, and the statement that working alone and staying silent are acceptable. There is no message or criticism requirement, no planted error and no new incentive. A test checks that nothing else in the instructions differs.

## The summary

It is computed by fixed rules from the stored result, with nothing rounded:

- every setting: shared ones once, differing ones for each design
- for every measure and design: the mean, lowest seed and highest seed
- seeds, rounds, requester, replication source and IDs
- limits: number of seeds, that a range is not a confidence interval, undefined values, that overlapping ranges need the original

It leaves out the value of each separate seed.

## Provenance

The hash-chained log and raw replies work as in version 1. The log also records `objects_read` (what was shown, in which form, what was queued), `step_outcome` (each call, done or not) and `pause_excluded`. Agents' words are never corrected.

## Evidence

- [REPLAY.md](REPLAY.md): recorded reads and claims from the arms, under version 2
- [ACTION_AUDIT.md](ACTION_AUDIT.md): whether agents can tell a request from a completed action
- [EXPLORE.md](EXPLORE.md): the prepared GPT-5.4 run
- [MINI.md](MINI.md): the prepared GPT-5.4 mini run, which fits one day
- [INTERIM_PLAN.md](INTERIM_PLAN.md): the analysis at its first daily pause
- [arms/RESULTS.md](arms/RESULTS.md): what the three arms found, checked on fresh seeds

## Commands

No network:

```bash
python3 -m pytest -q continuous_swarm_v2
```

```bash
python3 -m continuous_swarm_v2 demo
```

```bash
python3 -m continuous_swarm_v2 check explore
```
