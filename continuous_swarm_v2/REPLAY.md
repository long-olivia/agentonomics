# Recorded reads and claims under version 2

Produced offline by `python3 -m continuous_swarm_v2.replay`; full output in [REPLAY.json](REPLAY.json). Requests are held fixed. Agents who had seen their results would have asked for other things next, so this tests the reading limit and does not predict a new run.

## Reads

Counts are objects requested, repeats included. "Refused" covers no room, too many IDs, and reads sent to the nonexistent tool "Look".

| Arm | Requested | Shown in version 1 | Refused in version 1 | Version 2: same step | Version 2: one step later | Never |
|---|---|---|---|---|---|---|
| A | 8 | 7 | 1 (no such object) | 0 | 0 | 1 |
| B | 37 | 26 | 11 | 10 | 1 | 0 |
| C | 116 | 27 | 89 | 73 | 16 | 0 |

- All 100 refused reads of real objects would succeed: 83 in the same step and 17 in the next one.
- They were 47 different agent and object pairs; the rest were repeats. In 22 pairs the agent never received the object through any read.
- If every read had asked for originals, 2 of B's and 35 of C's refused reads would still not have been shown by the end. The summary, not only the queue, removes the bottleneck.

## Do summaries keep what is needed to assess a claim?

Every decimal number in the arms' findings, report sections and messages was looked up in the experiments it rests on.

| Arm | Numbers | In the cited originals | In the cited summaries |
|---|---|---|---|
| A | 38 | 36 | 36 |
| B | 49 | 48 | 48 |
| C | 22 | 21 | 21 |

- No number was lost by summarizing.
- The other four are in no cited experiment. Each matches one the author did not cite: A `R:summary` (0.050937 and 0.501875, both in X2), B `R:planning_horizon_sensitivity` (0.887, in X4 while citing X1) and C M3 (1.5, a setting of X10). These gaps remain as recorded.
- The scope error in C's finding F1 can be seen in the summary, because X3's settings are listed in full.
- **What is lost:** designs share seeds, so the sharpest comparison is seed by seed. For 174 of the 1,323 comparisons (each pair of designs on each measure), the seed ranges overlap and only the original shows whether every seed agrees. The summary says so. Eleven more have an undefined seed.

This matches numbers, not meaning. It does not show that a claim is right, or that a model would read a summary well.
