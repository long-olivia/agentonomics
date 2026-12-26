# Design notes for a future protocol

Status: proposals, 2026-12-25. Nothing here is frozen, and no intervention is chosen. That waits for the dyadic calibration results.

## 1. Evidence allocation with constant total evidence

Drawing cards separately for each agent makes larger swarms better informed as a group. The two fixed-pool schemes remove that confound.

- **Pool.** `unique_evidence` cards (default 30 of 60), balanced across the six settings. It depends on the study seed only. For a given seed, every population size starts with the same cards, and so with the same pooled ability to solve the task.
- **Coverage.** Every pool card has at least one holder. Copies per card differ by at most one.
- **Unevenness.** Each agent has a seeded weight that does not change with population size. `evidence_skew` controls concentration; 0 is even.

With total unique evidence U fixed, population N, cards per agent a and holders per card r are tied: **r = aN / U**. Only one of a and r can also be held constant, so there are two regimes, and they answer different questions.

| Regime | Holds constant | Changes with N | Question |
|---|---|---|---|
| `per_agent` (a = 6) | unique evidence, cards per agent | redundancy | Does a larger group with the same private information share it better? |
| `redundancy` (r = 2) | unique evidence, holders per card | cards per agent | Does spreading the same evidence more thinly make a group more dependent on communication? |

Seed 0, U = 30:

| Agents | `per_agent`: holders per card | cards per agent (median, max) | without evidence | `redundancy`: cards per agent (mean, median, max) | without evidence |
|---|---|---|---|---|---|
| 5 | 1 | 5, 11 | 0 | 12, 10, 25 | 0 |
| 10 | 2 | 5, 13 | 1 | 6, 5, 13 | 1 |
| 25 | 5 | 4, 18 | 2 | 2.4, 2, 9 | 6 |
| 50 | 10 | 4, 17 | 5 | 1.2, 1, 5 | 21 |
| 100 | 20 | 5, 18 | 10 | 0.6, 0, 3 | 56 |

In both regimes the pool contains the best cell for 0.67 of the three frozen sites at every size. The share of sites an agent could solve alone stays near 0.18 under `per_agent` and falls from 0.33 to 0.02 under `redundancy`.

**Suggestion:** make `per_agent` the main comparison, because it changes only group size and redundancy, and use `redundancy` as a check. At five agents, `per_agent` requires a ≥ U/5.

**Tracked.** `python3 -m epistemic_contagion allocation …` reports, for each size, unique cards, a hash of the pool, holders per card, cards per agent (with Gini coefficient), agents without evidence, unique cards within one hop, and sites solvable alone and pooled. Each run also records, for every agent, initial cards, retrievals, experiments and distinct cards read.

**Still true.** The archive holds all 60 cards and stays searchable, so only *initial* evidence is constant. More agents also means more retrieval and more experiments. Restricting the archive to the pool would close that gap but would limit independent discovery.

## 2. Natural baseline without structured claims

`--claims prose` is the natural baseline. Agents can post, reply, search, retrieve, experiment, decide or wait. They are never shown claim objects, confidence fields, citation relations, stances or typed corrections, and replies using them are rejected. An evidence ID written in prose can be looked up by its readers.

`--claims structured` keeps the fields as options. It is useful for testing instruments, and possibly as an intervention.

**Retrospective assessment.** Every raw reply, message and prompt is stored. `coding DIR` writes a packet of messages and decision rationales under pseudonyms, with no truth values or outcomes. A coder returns claims (quoted exactly) and relations. `replay DIR --codes FILE` checks the quotes and order, then adds the coded claims as *assessed* records naming the coder. Delivery and exposure remain observed facts.

```json
{"coder": "initials-or-model",
 "claims": [{"id": "K1", "message": "M3", "quote": "exact text",
             "about": {"site": "noisy", "design": {"institution": "C4", "epsilon": 0}, "metric": "welfare", "value": 0.8}}],
 "relations": [{"item": "M7", "claim": "K1", "relation": "repeats"}, {"item": "D2", "claim": "K1", "relation": "uses"}]}
```

`about` is optional. Relations are `mentions`, `repeats`, `endorses`, `disputes`, `corrects`, `retracts` and, for decisions, `uses`. A protocol still needs a coding rubric, two blinded coders and an agreement measure.

Claim IDs are now `S#`. The earlier `C#` could not be told apart from institutions C1–C5 in prose.

## 3. Economic interdependence (later extension, not implemented)

Today each agent's decision is scored alone. A bad decision harms no one else, so contagion has epistemic but not economic spillovers. Three stages would add them, in rising cost:

| Stage | Mechanism | New requirement |
|---|---|---|
| A. Common deployment | Each site adopts one design chosen from all agents' decisions; everyone receives its welfare | an aggregation rule fixed in advance; no new simulation |
| B. Outcomes as evidence | The deployed design produces noisy results that agents then see | a feedback process; separates error correction by messages from correction by experience |
| C. Shared commitments | Agents commit against shared capacity using possibly stale reports, as in the research memo's supplier and two customers | a new economic kernel with independently derived hand cases and its own tests |

**Questions it would open.** Does a false claim cost more when payoffs are shared? Do agents verify more, or free-ride on others' checking? Do correlated errors cause losses that independent errors of the same size do not?

**Before building it:**
- Keep the independent-payoff version as the control, so information spillovers can be separated from payoff spillovers.
- Compare with a deterministic aggregator given the same evidence. If it does as well, the effect is about pooling information, not about agents.
- Record private and shared welfare separately, and always report how many agents a loss reached.
- Tell agents the payoff rule. It changes incentives, so it is an experimental factor and never a background setting.
- Leave `agentonomics/` untouched. Stage C belongs in a new versioned module.
