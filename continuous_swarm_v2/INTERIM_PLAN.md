# Interim analysis at the first daily pause

Written December 26, 2026, before any version 2 run. Study `cswarm-v2-explore-1`. Analysis code `interim.py`, SHA-256 `affd99119633566768dbf82c4c3c68b546296e127f4e5e249eb9b183333382c8`. It is outside the frozen version and changes neither version nor config.

## When

After day 1 ends with "daily budget reached", at about 30 to 55 steps. The run itself should take minutes, as arm C did. The same steps apply if it ends earlier for another reason.

```bash
python3 -m continuous_swarm_v2.interim continuous_swarm_v2/runs/cswarm-v2-explore-1 --out continuous_swarm_v2/records/interim-1
```

This makes no network call and needs no grant. It copies the run and leaves the original unchanged. It took 60 to 85 seconds for each arm.

## What is examined

| Question | Automatic | Judged by reading |
|---|---|---|
| Completed research | Every finished experiment again on 12 fixed fresh seeds (29901 to 29912), published or not | Each finding: supported, too broad, or wrong. Then: is it new compared with [the arms](arms/RESULTS.md)? |
| Meaningful communication | Who saw each message, replies, and whether the reader later used it or its sources | A message is meaningful if it was seen and its content plausibly changed a later action. Later use of a source alone is not proof |
| Evidence reuse | Objects seen in full, cited or adopted by another agent | Whether reuse changed a conclusion |
| Contradictions | Challenges, and pairs of findings by different authors on the same question | Real, apparent, or resolved. The most important real one is tested by simulation |
| Tasks | History, owner and result | Whether the result answers the goal |
| Spreading errors | Numbers or settings missing from cited work, comparisons that fail on fresh seeds, false completion claims; who saw each and what rests on it | Whether later work repeated the error. Report versions are read for correct results that were dropped |

A comparison counts as failed if the fresh 95% interval excludes zero in the other direction, or shows a difference where the agents had none, and the difference is at least 0.02. The intervals are not adjusted for the number of comparisons.

## The result

One page, with findings first: what is supported, what is contradicted, what to test next. Then how the agents worked. Failures and zeroes are reported.

## Continue or stop

- **Stop** if the log, receipts and ledger disagree, any charge appears, or the run halted.
- **Continue unchanged** if the last third of the steps produced a new finding, a new experiment, or progress on an open task or contradiction.
- **Otherwise stop** and report. The remaining tokens stay unspent.

The owner decides. Continuing needs the next day's grant.

## What does not change

- Agents never see this analysis or the arms' results.
- Prompts, tools, model, budget and limits stay fixed until the run ends. A change means a new version and a new study.
- Day 1 is an interim look at one run. It cannot show that version 2 caused a difference from the arms.
