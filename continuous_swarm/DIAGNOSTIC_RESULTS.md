# Three-arm diagnostic

**Status:** all three arms finished on December 26, 2026 UTC. Arm C is reported first because it changes the reading; the section on A and B was written before C ran. One run per arm, so differences may be chance. Agents' text is kept as written.

## Arm C and the comparison

**Result:** GPT-5.4 used every coordination channel more than mini: four accurate messages that were all delivered, and two delegated tasks that were acted on. Nobody replied or disagreed. It ran the most experiments but published least, and a limit in our own harness is a likely reason.

| | A: mini, low | B: mini, high | C: GPT-5.4, high |
|---|---|---|---|
| Ended | Idle, by choice | 40-step limit | 40-step limit |
| Tokens | 139,649 | 245,793 | 305,526 |
| Reasoning tokens per step | 100 | 1,254 | 1,171 |
| Direct messages / replies | 0 / 0 | 1 / 0 | 4 / 0 |
| Tasks handed to another agent | 0 | 0 | 2 |
| Challenges | 0 | 0 | 0 |
| Different settings simulated | 22 | 20 | 46 |
| Findings | 5 | 7 | 1 |
| Report sections | 1 | 3 | 0 |
| Reads returned / refused for lack of room | 7 / 0 | 24 / 11 | 23 / 51 |

### What was said (all to the lead, A1)

| | From | Content | Checked against the log |
|---|---|---|---|
| M1 | A2 | What it is running, and what A3's experiment suggests | Accurate |
| M2 | A5 | Organization records collapse to no trade at horizon 1; asks nothing, but says it is checking for overlap with A2 | Accurate; woke A1 |
| M3 | A3 | Harsh starting beliefs shut newcomers out under every record system tested | Accurate |
| M4 | A3 | Moderate skepticism still shuts out newcomers under local records, not under organization records | Accurate; restates F1 |

M2 matters most: the horizon 1 result is the one that the smoke run and arm A found and left out of their reports. Here it reached the lead directly. The lead read M1 and M2 but never answered or reported, so the result still reached no report.

### Delegation

A1 gave A2 a replacement-cost study (T1) and A5 a migration and mixing study (T2). A2's next step after seeing T1 ran the three cost grids it asked for (X7 to X9), and later the horizon variation (X13). A5 ran a mixed-record horizon test (X11) and claimed T2. Neither task was finished. A1 waited on both.

### Why so little was published: a harness limit

Each step returns at most 8,000 bytes of tool results, and one four-setting experiment takes about 4,500 to 7,000. So only about one can be opened per step.

- In C, **51 of 74 reads were refused** with "no room left in this step; read it alone". This hit 19 of 40 steps.
- Agents took "alone" to mean a separate call in the same step, and kept asking for three or four at once. A5 asked for X10 six times.
- Their last steps say they are about to publish once the reads arrive. The step limit came first.

The limit applied to all arms, but fell hardest on the one that ran and read most. **C's low output is therefore not evidence that GPT-5.4 is a weaker researcher.** It may also have raised or lowered its messaging; the run cannot say.

A smaller problem: the tool list has a heading, "Look:", which C called as a tool four times. A and B never did.

### An error in C's one finding

F1 says it covers designs with migration 0.5, turnover 0.3 and replacement cost 0.05, but cites X3, which used 0.25, 0.1 and 0.1. The claim itself also rests on X1, which does match.

### Reading all three arms

- **The configuration is a plausible bottleneck** (the plan's rule: B or C messages usefully, A does not). Useful messages and delegation appeared only with GPT-5.4. This needs repeating before anyone believes it.
- **It is still reporting, not conversation.** All four messages went up to the lead. There were no questions, replies, challenges or exchanges between the other agents in any arm.
- **Effort alone mostly changed reading, not talking** (A to B).

## Arms A and B (written before C ran)

| | A: mini, low effort | B: mini, high effort |
|---|---|---|
| Ended | Everyone idle, by choice | 40-step limit |
| Steps answered, none lost | 38 | 40 |
| Tokens | 139,649 | 245,793 |
| Reasoning tokens per step | 100 | 1,254 |
| Direct messages | 0 | 1 |
| Challenges, delegated tasks | 0 | 0 |
| Others' work opened in full (agent-object pairs) | 2 | 18 |
| Findings resting on another agent's experiment | 0 of 5 | 4 of 7 |
| Requests refused | 8 | 4 |
| Undeclared repeats of settings (others' / own) | 2 / 3 | 4 / 0 |

### The one message (B, M1, A3 to A1, 81.6 s)

It reports a result to the lead. It asks nothing.

- **It added nothing new.** A3 published the same result as finding F7 in the same reply.
- **Part of it was false.** It says "I added a report section with the checkable numbers and refs". That edit, in the same reply, was refused for missing refs. A3 wrote the message before it could see the refusal. The section never existed.
- **A1 never saw it.** The run reached its step limit before A1's next turn.

It is a sent message, not evidence of a conversation or of information passing between agents.

### What high effort changed

Agents read each other's experiments far more and built findings on them. They coordinated through the shared record, not by talking.

### Lost and conflicting results

- **B, threshold result overwritten.** A1's report section said worker-following records recover once replacement costs 0.5. A2 opened that section and the experiment behind it (X1), then replaced the section with a version that leaves the recovery out. It did not tell A1. A1's own later edit was refused as out of date. The result survives only in finding F1.
- **A, planning horizon left out again.** A5's F5 reports that organization records produce no trade at horizon 1. The final report omits it, as the smoke test's report did. B tested horizon only for worker-following records.
- **B, overbroad claim.** F6 calls organization records reliable across X2, X3 and X5, but in X2, with 20% report error, delivery fell from 0.50 to 0.14.
- **B, one citation of a finding never shown.** A5's report section cites F1, which is A1's. A5 published its own finding in the same reply, so this is probably a guessed ID, as in the smoke test.

Nobody challenged, asked about or messaged anyone over any of these.

### Reading

- Low effort alone does not explain the silence: about 13 times the reasoning per step produced one redundant message.
- This does not show that the model cannot communicate. Agents could read everything they needed, so silence was often reasonable.
- The overwritten section is the clearest case where a message would have helped.
- Whether messages appear when they are needed is the hidden-profile question ([mini-1](../hidden_profile_effort/MINI1_RESULTS.md)).

Records, with hashes: [A](records/cswarm-diag-a/), [B](records/cswarm-diag-b/), [C](records/cswarm-diag-c/). Order of runs: [deviation](DEVIATION_DIAG_ORDER.md).
