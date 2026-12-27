# Interim reading: cswarm-v2-mini-1, day 1

December 26, 2026. My judgment of the automatic data in [INTERIM.md](INTERIM.md), under the [interim plan](../../INTERIM_PLAN.md). One paused run: 40 steps, 273,534 of 1,200,000 tokens, two minutes. The run itself is unchanged.

## Result

**Three of eight findings are contradicted by the experiments they cite. All three are marked high confidence, and no agent challenged them.** The simulations themselves held up on fresh seeds: the only reversal is a 0.008 difference in X8. The errors are in the reading of them.

| Finding | Claim | What the cited experiment shows |
|---|---|---|
| F1 (A3) | Worker records (C3) keep delivery near 0.5 with low evasion | Delivery 0.000 and evasion 0.70 and 0.68, in both cited experiments |
| F3 (A4) | Organization records are robust "even with substantial noise" | With 30% record error (X8), C4's participation is 2.7% and delivery is 0.010 |
| F6 (A4) | C4 "remains reliable across these tests" | The same X8 result |

- **The noise error is a misread metric.** A4 reported C4's delivery *per offer* as about 0.40. That is its delivery *per completed trade* (0.398). Per offer it is 0.010, because almost nobody trades. A4 was shown both numbers in the same step that it published.
- **It entered the shared report.** A1, the lead, read that section and did not object, and the error then survived A4's own rewrite. No later work cites it yet. A4 was asking to re-read X8 when the run paused, so it may still correct itself.
- **F1 contradicts F2.** F2 is right. A3 and A5 each read both matching report sections, side by side, and neither raised it.
- **The automatic check missed both errors.** It looks for numbers absent from the cited work; 0.398 is present, under another name. Reading found them.

## Supported

- **Planning ahead matters (F5, F8).** Organization records support no trade when organizations plan one step ahead, and full trade (delivery 0.5) from two steps. Mixed records also recover at two steps, but evasion stays at 0.46 until three. Fresh seeds agree.
- **Replacement cost (F4, F7).** Worker records fail at a cost of 0.1 and work at 0.5, at a five-step horizon and 20% turnover.
- **Missed in this run** (arm A had noted it): heavy record noise makes organization records fail by stopping trade, while worker records fail by letting buyers be cheated.

## How the agents worked

| | |
|---|---|
| Experiments | 11, one unpublished (X10) |
| Messages | 1, seen, no reply |
| Challenges, tasks | 0, 0 |
| Findings opened in full by another agent | 0 of 8 |
| Experiments by one agent cited by another | 6 of 11 |

Agents reuse each other's data but do not check each other's conclusions.

## Continue?

**Yes, unchanged,** under the plan's rule: the last third of the steps produced new findings. The log, receipts and ledger agree (40 calls, 273,534 tokens). I have not checked for a charge; that is a dashboard check. Another day needs a new grant for that UTC day.
