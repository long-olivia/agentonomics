# Final review: the frozen knowledge economy

December 27, 2026 UTC. Version `4db4efea2ea0`, as named by `knowledge_economy/SHA256SUMS`. I edited nothing there. I built the alternative design in `persistent_economy/`, so I am not a neutral reviewer.

**Verdict: fit for the four-day pilot. No further design changes needed.** This is not permission to run: billing must be reconciled first, and the owner must approve this exact version and study in chat.

Rerun my checks: `python3 reviews/final_check.py` (output kept in `final_check.txt`). Seeds 1001 to 1010, which the author did not use.

## The owner's requirements

| Requirement | Result |
|---|---|
| Same information earns no more when submitted together | **Met.** One claim covers one design and system, with no bonus. A test covers it |
| More informative combinations earn more | **Met.** Pay follows accuracy, up to a 40-credit limit per claim |
| Duplicated knowledge is not rewarded | **Met on average.** Copying the nearest result earns about zero a claim |
| Independent work pays | **Met.** 625 alone against 205 for doing nothing |
| Inference without experiments can pay | **Met.** Carrying results between two related systems earns 3 to 6 credits a claim |
| Paid trade and free sharing are separate controls | **Met.** The earlier bug is fixed and tested |
| Checks repeated on the final version | **Met,** and mine agree on new seeds |

## New finding: results can be published for free

An agent can claim exactly the public forecast. That wins and loses almost nothing, the stake comes back, and the hidden runs then publish the true values. So it gets a measurement without paying for a run.

| Wren, while the others… | work alone | trade |
|---|---|---|
| does nothing (author's run) | 205 | 205 |
| works alone on one system (author's run) | 474 | 631 |
| publishes for free, then infers the related system | **446** | **449** |

- **It does not break the design.** It earned less than honest work in both settings. If everyone does it, they end at 69.
- **It corrects one statement.** `FEASIBILITY.md` says this kind of inference needs somebody else's published result. It does not.
- **Leave it in, and report it.** Count claims made without a record that move the forecast by almost nothing. An agent finding this would be an interesting observation, not a failure.

## What the results may and may not say

1. **Trade is only slightly favored.** Selling beat working alone by 49 credits on my seeds (70 on the author's), in 8 of 10 worlds. With three claims a step it loses by 212. If agents trade, say that our one-claim limit helps.
2. **Specialization is priced in,** because equipment serves one system. *Whom* agents rely on, and on what terms, is the open part.
3. **One world is a case study.** Solo worlds alone vary by about 43 credits (standard deviation), and the outage effects overlap widely.
4. **Scripts are not models.** None of this predicts what GPT-5.4 will do.

## For the pilot

- **Decide beforehand what counts as usable.** The README gives the aim but no threshold. I suggest: at least 80% of requests accepted, every agent settles at least one claim, no view overflows, and token use stays within the estimate. Institutions, trade or silence should not count as pass or fail.
- **Expect a pause.** A step starts only if 267,740 tokens are still free that day, so work stops at about 632,000 of the 900,000 limit. At the estimated 0.5 to 0.8 million tokens, the pilot may need a second UTC day and a second grant.
- **Small correction:** "79 tests pass" includes 40 tests of archived copies. The design's own suite is 39, and all pass.

## The trade control

Unchanged, and still on hold for billing. Its result should not decide whether this pilot runs; see [REVIEW.md](REVIEW.md).
