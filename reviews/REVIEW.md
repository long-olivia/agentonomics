# Review: the trade control and the knowledge economy

**Part 2 and the update describe drafts. For the frozen design, read [FINAL_REVIEW.md](FINAL_REVIEW.md).** `knowledge_check.py` works only on those drafts.

December 27, 2026 UTC. Written by the session that built `persistent_economy/`, so not by a neutral party: that is a rival design. No live calls. Nothing in `economy_gpt54/` or `knowledge_economy/` was edited.

**Rerun the numbers:** `python3 reviews/control_check.py` and `python3 reviews/knowledge_check.py 5`. Outputs are kept by version in `knowledge_check_*.txt`

## Summary

1. **The control is sound and ready offline.** Keep it unchanged. Fix how it will be read before it runs.
2. **Its result is mostly known already.** Without free sharing, agents can hardly end above 1,170. The open question is whether they share for free.
3. **It is a weak gate for the knowledge economy.** It cannot tell us whether trade will matter there.
4. **The knowledge economy is not ready for a pilot, but is improving fast.** In the draft I first tested, an agent that never measured could earn the most. The next version largely fixed that; see the update below.

## Update: the next version, `254299323043`

Its author changed the forecast, the prices and the number of systems (now three) while this was being written. Same checks, 160 designs, five worlds each. **Part 2 below describes the earlier version, `8ea8a2c3152a`.**

| Mean credits at the end | Earlier | Now |
|---|---|---|
| Do nothing | 175 | 175 |
| Work alone on one system | 109 | **242** |
| Work alone on several systems | 78 | 177 |
| Specialists who pool records | 477 | 555 |
| One copier among four who measure | 624 | 176 |

1. **Copying: mostly fixed.** A copier now does no better than an idle agent. A copied claim still earns 1 to 9 credits. Past about 80 public designs it pays more than measuring every system without better equipment.
2. **Working alone: partly fixed.** One system now beats idling clearly. Several systems only match it.
3. **Bonus for wide claims: still there.** The same runs earn 96 credits together and 58 one by one.

Item 4 (free sharing) still applies. Items 5 to 7 were not checked again.

**The aim is not to punish inference.** A prediction from public evidence that beats the best simple public prediction adds knowledge, and should pay with no experiment behind it.

## Part 1: the GPT-5.4 trade control

### What holds up

- Only the study name and the trade switch differ in the settings. The frozen version is unchanged.
- In the instructions, only passages about paying and contracts differ.
- Every trade tool is refused, and no call can take the day past 900,000 tokens (tested with a fake provider).
- `control.py` and `compare.py` match the checksums in `CONTROL.md`.

### What the result can be

One sample gave a right answer every time, on all 20 questions, with fresh seeds. So luck in sampling plays almost no part, and the outcome is close to arithmetic:

| If agents in the control… | Group credits at the end |
|---|---|
| work alone, one sample per question | 1,170 |
| work alone, and sample everything twice | 990 |
| get one answer wrong, or leave one open | 1,090 or 1,136 |
| share for free, saving a setup and a run each time | +36 each time |
| **Trade run, for comparison** | **1,312** |

- **Ending above 1,170 takes free sharing,** or right answers without an experiment, which neither finished run had. Matching 1,312 takes about four useful free shares.
- Free sharing is possible, because messages stay on. In the trade run, all 11 answers that rested on someone else's result came through contracts.
- The mini run is a warning: trade was on, nobody traded, and it ended at 1,122.

### How to read it (proposed addition, to settle before the run)

| Control ends at | Says | Does not say |
|---|---|---|
| 1,170 or less | Without payments, agents did not share enough to gain | That trade would help elsewhere |
| 1,171 to 1,311 | Free sharing gave part of the gain | How much is chance |
| 1,312 or more | Payments were not needed for a gain this size | That trade is useless |

**Compare the control with 1,312, not only with 1,170.** Report these beside it:

- **Free shares:** answers that rest on a number another agent gave away, and setups avoided that way.
- **Extra samples:** the trade run paid for 37 runs on 30 questions. A control that buys fewer looks better for a reason unrelated to trade.
- **Tokens:** compare credits at equal tokens as well. The trade run used 1,084,952.

### Limits to state with the result

- **One run each.** The mini and GPT-5.4 runs show that trading itself can happen or not. With four runs per arm, the smallest possible two-sided p-value is 0.029; with three it is 0.10.
- **Text differs, not only tools.** The control's instructions are 26% shorter.
- **Questions may arrive at different times.** Wave 2 came when 25% of the token budget was used. Agents who use fewer tokens will probably get it when everyone is idle instead.
- **The daily stop may add a pause** that the trade run took at another point.

### Before it can run

1. Reconcile the billing: amount and date of the charge. The code does not enforce this hold, so **do not install a grant until then**.
2. Settle the reading table above.
3. Get your approval for the exact version and settings in `CONTROL.md`, then a new check, preflight and grant.

## Part 2: the knowledge economy

Reviewed while it was being written, at code version `8ea8a2c3152a` with 125 designs of stored results. Later edits may fix some of this.

### What is good

- Agents choose what to study, and hidden runs settle claims. That is more open than my fixed list of jobs.
- Rules are checked against behavior before and after they were stated, so a "rule" that describes existing practice does not count.
- The agent whose equipment fails is chosen by a rule fixed beforehand, with a comparison agent.
- During this review its author dropped a redundant measure and changed the four markets to four record systems. Before that, one run could be claimed profitably in all four.

### Must fix before a pilot

**1. Copying beats measuring.** The public forecast is worse than simply copying the nearest public result. Anyone can do that with the free `look` tool.

| Credits per four-system claim, after run costs | First 10 designs | 11 to 20 | 21 to 40 | 41 to 80 |
|---|---|---|---|---|
| Measure all four systems | 22.7 | 15.3 | 15.4 | 15.3 |
| Copy the nearest public result, no runs | 10.4 | 13.7 | 17.4 | 23.2 |

In five scripted worlds of 12 days, one such copier among four agents who measure ends with **624 credits; the others average 68**. The author's own freeloader script (`modeler`) predicts in another way and never makes a claim, so the current tests miss this.

*Possible repair, tested:* pay only for beating both the forecast and the nearest public result. Copying then loses about 10 credits a claim. Measuring still earns 15, but less than its four runs cost, so prices need resetting. A sharper forecast alone narrows the gap but does not close it.

**2. Working alone loses to doing nothing.** Scripted agents end with, on average:

| Script | Credits at the end |
|---|---|
| Do nothing | 175 |
| Work alone on one system | 109 |
| Work alone on several systems | 78 |
| Four specialists who pool records, one buyer | 477 |

You asked us not to manufacture cooperation through scarcity. If only pooling pays, trade will appear because we priced it in. These are simple scripts, and a model may do better alone. Still, **a solo worker should clearly beat an idle one** before a pilot.

**3. The bonus for wide claims builds in cooperation.** The same four runs earn 82 credits claimed together and 47 claimed one by one. That bonus alone gives agents a reason to combine systems. Remove it, or make it a separate condition, before calling specialization emergent.

### Change before the baseline

4. **"Trade off" removes free sharing too.** The switch also blocks handing over a record. In the GPT-5.4 control, free sharing stays on. The two controls therefore answer different questions. Keep free record sharing in both conditions, and switch off only credits and offers.
5. **Dependence is undercounted.** Only handed-over records are traced. An agent can type the same four numbers in a message, and the measure shows no supplier. Count numbers in messages that match a record, as the frozen economy's scoring does.
6. **Equipment supplies specialization.** Lasting, ever-cheaper runs reward it by design. Report it as a response to our prices, and compare it with the expiring-equipment condition. Only *who* serves *whom*, and on what terms, can be emergent.
7. **The supplier-failure study needs several histories.** Branches of one world share one past. Treat one set as a case study, as the plan already says.

### The go/no-go rule

The plan says: *if trade adds nothing in the control, reconsider this design*. I would drop that rule:

- **A pass means little.** The control's setup costs nearly guarantee a gap unless agents share for free.
- **A fail means little.** Free sharing in a one-hour world of assigned questions does not predict a lasting one.

**Better gate, offline and free:** in scripted worlds, measuring alone beats idling, no shortcut beats measuring, and pooling helps without being the only way to profit. Then use the trade-off condition of the knowledge economy itself.

## Order I recommend

1. Reconcile billing.
2. Fix items 1 to 3 offline, and add the copier to the scripted tests.
3. Run the control once, read with the table above.
4. Decide on a pilot from the offline gate, not from the control.

`persistent_economy/` stays frozen and unlaunched. It would make a useful comparison later, because its payments do not depend on a forecast that can be copied. Its own limits are in its `FEASIBILITY.md`.
