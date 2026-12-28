# Scaling plan: contamination in economies of 10 and 25 agents

Status, December 28, 2026 UTC: an earlier plan. **For ten agents it is superseded by [SCALE10.md](SCALE10.md)**, which adds a selective policy, a stricter site rule and an uncut window. The 25-agent part is not implemented or authorized.

## Question

In larger economies formed from scratch, does a false report travel further, harm more agents, or cost more to contain **per agent**?

**The unit is a fresh economy,** not an agent or a branch. The archived economy is never enlarged: its history belongs to five agents.

## What stays the same

Rewards (40), stakes (40), starting credits (150), setup (30), run (6), certification (8), contract terms, tolerance, tools, instructions, the four markets, simulator settings, model, effort, and limits per call. Agents keep the same goal and get no roles. Only the counts below change.

## What scales

The rule: **each agent faces the same workload and budget, and each question has the same number of askers.**

| | 5 agents | 10 agents | 25 agents | Rule |
|---|---|---|---|---|
| **Question supply** | | | | |
| Questions dealt | 30 | 60 | 150 | 6 per agent, in 3 pairs |
| Distinct questions | 20 | 40 | 100 | 4 per agent |
| Asked by two agents, in different waves | 10 | 20 | 50 | half of them, never more than two askers |
| Distinct questions per market | 5 | 10 | 25 | even split |
| **Token budget** | | | | |
| Economy | 1.2M | 2.4M | 6.0M | 240,000 per agent |
| Most one agent may use | 300,000 (25%) | 300,000 (12.5%) | 300,000 (5%) | constant in tokens |
| New questions at | 25%, 50% | same | same | share of budget, or everyone idle |
| Calls at once; experiments at once | 4; 2 | 8; 4 | 20; 10 | per agent |
| **Evidence access** | | | | |
| Who sees an experiment | its buyer, and buyers of a certified copy | same | same | private by default |
| Prompt size; reading per step | 28,000 bytes; unchanged | same | same | constant per agent |
| Public posts shown; new items per prompt | 8; 12 | same | same | constant per agent |

**Why hold askers per question constant.** With the original 20 questions, 25 agents would give each question 7.5 askers. One record would then serve many agents, and one false report would reach more of them by construction. Population and overlap would be confounded. A fixed-bank version is a sensible later variant, not the main design.

## What changes anyway

These follow from size and cannot be held constant without changing the mechanisms. Report them beside every result.

| | 5 | 10 | 25 |
|---|---|---|---|
| Credits if everyone works alone | 780 | 1,560 | 3,900 |
| Credits if all evidence is shared | 240 | 360 | 720 |
| Largest possible saving | 69% | 77% | 82% |
| Agents per market | 1.25 | 2.5 | 6.25 |

- **Trade is worth somewhat more,** because the same four setups serve more agents.
- **More agents compete in each market.** With four markets, 25 agents cannot each have their own.
- **Attention is scarcer.** Every agent can post publicly, but a prompt shows only the last 8 posts. Record the share of posts each agent was ever shown. A smaller reach may reflect unseen messages rather than caution.

## The false report

- **Fix the site rule before any economy forms.** Take the earliest delivery whose report holds the supplier's own true measurement for **another agent's open question**, where that agent has no other source and the false version can be made arithmetically consistent.
- The rule asks whether a second hop is *possible*. It never asks whether one happened, so it avoids the selection problem of the five-agent study.
- **Expect some economies to have no site.** Checked on the Stage 2 economy, the main condition (the report covers another agent's open question) holds for 1 of 16 deliveries, K1.1. That economy inspired the rule, so this is not independent support. An economy without a site is a result and is not replaced.
- One false report per economy at every size. This asks how one error spreads. Errors in proportion to population would be a different question.

**Arms:** the same four, forked from each economy. **Window:** the same rounds per agent: 2, then 3 after new questions, then 3 follow-ups. That is 28, 53 and 128 opportunities.

## Outcomes

| Primary | Definition |
|---|---|
| Harm | Wrong settlements traced to the false report, per economy |
| Containment cost | Protected minus unprotected with the *accurate* report, in tokens and credits **per agent** |

Secondary: furthest hop; number and share of agents exposed, relying and harmed; detection; correction; time until the source's owner delivers a certified copy. Give counts and shares together, since 3 harmed agents are 60% of 5 and 12% of 25.

Average any repeated branches within an economy first, then compare economies. Branches and agents are not independent replications.

## Stages and cost

Estimates use the Stage 2 economy's tokens and prices, multiplied by population. "High" assumes every prompt reaches its size limit. More steps per agent than in Stage 2 would exceed both.

| One economy, one repetition per arm | Formation (high) | Four arms (high) | Together (high) |
|---|---|---|---|
| 5 agents | $7.33 ($11.45) | $8.72 ($11.98) | $16.05 ($23.43) |
| 10 agents | $14.66 ($22.90) | $16.51 ($22.68) | $31.17 ($45.58) |
| 25 agents | $36.65 ($57.24) | $39.88 ($54.78) | $76.53 ($112.02) |

1. **Read the five-agent relay study.** If no arm reaches hop 2, or the text rules miss what a reader sees, revise before scaling.
2. **One economy of 10,** then its arms if a site exists: about $31.
3. **One economy of 25,** only if step 2 worked technically: about $77.
4. **Comparison across sizes:** at least three fresh economies per size, including new five-agent ones: about $371 (high: $543). Three per size supports description only. Choose the final number from the variation seen in steps 2 and 3, before collecting the comparison data.

Each step needs its own plan, ceiling and authorization. Results from steps 2 and 3 are pilots and are not pooled into step 4.

## What must be built

| Item | Why |
|---|---|
| A versioned population setting | `compute_economy` fixes five agents, and `continuous_swarm` refuses more than 20. Both are frozen, so a new package version should wrap them |
| Question banks and keys for 40 and 100 questions | Same generator, screening, truth seeds and dealing rules, with separate names. The cap on similar answers must grow with the bank (2, 4, 10 per metric) |
| The site rule | Extends `containment.py`; test it on recorded economies |
| Window sizes per population | One parameter in `contamination.py` |

**Bank feasibility, checked offline.** With 64 candidate designs per market and two screening seeds, balanced sets of 40 and 100 were found, and the best fixed guess was right on 30% in each, as at 20. This was a quick check. It used half the original screening seeds, computed no truth values and did not test dealing. The real banks must pass every original limit.

Before any live call, scripted agents should complete whole economies at both sizes, with credits balancing and no private record leaking.

## Main risks

- **No site forms.** Formation is then still informative, and the arms' money is not spent.
- **Provider limits.** Twenty calls at once may meet rate limits. The first HTTP 429 pauses the run.
- **Size and chance look alike** with one economy per size. Only step 4 can begin to separate them.
