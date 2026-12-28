# Can the simulator support cumulative research tasks?

December 28, 2026 UTC. Offline, scripted policies, no model. [Protocol and gates](PROTOCOL.md), written before the data. [Full tables](RESULTS_TABLE.md).

**Answer: not with these four kinds of task. None passes all six gates.** A longer question bank or a longer run would mostly add more questions, not deeper dependencies.

## Result

200 worlds, 60 matched tasks each. Share right and runs per task in the last of six waves:

| Family | No knowledge | Individual | Collective | Best shortcut | What defeats it |
|---|---|---|---|---|---|
| Predict an unseen market | 0.80; 5.2 | 0.80; 5.2 | 0.79; 5.1 | **0.79**, one run | One run of the most similar market is as good as everything known |
| Find a regime change | 0.86; 4.7 | 0.86; 4.1 | 0.85; 2.3 | 0.55 | Running all five cells costs 30 credits and pays 40 |
| Estimate an interaction | 0.99; 4.0 | 0.99; 3.8 | 0.99; 2.8 | 0.80 | Running all four cells costs 24 credits and pays 40 |
| Choose a robust design | 0.74; 6.0 | 0.45; 6.0 | 0.80; 3.7 | **0.96**, one fixed policy | One policy is right almost everywhere |

- **Shared knowledge saves runs. It rarely makes a question answerable that was not.** In the regime and interaction families, sharing saves 1.8 and 0.9 runs a task (11 and 6 credits) and leaves accuracy unchanged. That is the same benefit the present economy already gives.
- **Evidence adds up but does not build on itself.** In three families, as many runs picked at random served as well as the runs the group had chosen. Later work did not need earlier work.
- **Robust design is the one family where knowledge raised accuracy.** But what is learned fits in one sentence: "use C4 with prior_bad 0.5". Once anyone publishes it, copying is right 96% of the time.

## A fault in our solver, found after the scores

When several choices were exactly tied, the solver took one by its place in a list. In robust design that luckily favored good policies, so the "no knowledge" score of 0.74 and the apparent harm from individual knowledge are artifacts. [posthoc.py](posthoc.py) repeats the family with random ties, over 100 worlds:

| Robust design, wave 6 | No knowledge | Individual | Collective | Random pool | Fixed policy |
|---|---|---|---|---|---|
| Share right | 0.33 | 0.36 | 0.79 | 0.72 | **0.97** |

Collective knowledge then helps much more. Its lead over a random pool is no longer clear (+0.07, interval -0.00 to +0.15), so gate 4 fails too. **The gates and the verdict above are the original ones, and no family passes either way.**

## Why: the simulator is simple where it counts

Also examined after the scores:

- **One policy wins nearly everywhere, whatever the goal.** For four environments at once, the best single policy is right 90% of the time for organization profit, 95% for buyer payoff, 92% for delivery and 96% for welfare. Asking about more environments makes this stronger, not weaker.
- **Many settings barely matter.** One step in replacement cost moves buyer payoff by at most 0.05 in 95% of cases. This is why the nearest market predicts an unseen one.
- **57% of the grid has no delivery at all.**

A larger parameter space of this kind would add cells, not things to discover.

## What this means for a longer economy

- **It does not support Stage 3 on richer tasks.** The feasibility condition for them is not met.
- **Solo work stays viable** in the regime and interaction families, at a small profit. Nothing here would force agents to cooperate.
- **General claims are where knowledge travelled.** What accumulated was a short rule, not a chain of results. The ten-agent economy did the same with [M3.3](../matched_fault/PUBLIC_CLAIM.md). A dependency on a shared rule is wide and shallow: many agents, one step.

## Limits

- **Scripts are not language models.** They show what the tasks reward. A model may fail to notice a shortcut, or find a better one.
- **Four families, one solver, one grid** of 12 policies and 90 environments, with planning horizon, discount and exploration held fixed. Other task types could pass. We did not search for one that does, because searching until something passes would prove little.
- **"Not cheap directly" depends on the economy's prices:** 6 credits a run, 40 a right answer. Dearer runs would change that gate. They would also manufacture a reason to share.
- The constant answer was chosen with the true values of other worlds. An agent would have to discover it first, which took the group about 200 runs.
- Setup costs are left out. Intervals reflect the draw of tasks, not uncertainty about the simulator.

## Reproduce

No network. The grid takes about three minutes, the scoring one minute, the later checks half a minute.

```bash
python3 -B -m cumulative_knowledge.grid
```

```bash
python3 -B -m cumulative_knowledge.assess
```

```bash
python3 -B -m cumulative_knowledge.posthoc
```

Tests: `python3 -B -m pytest -q cumulative_knowledge`.
