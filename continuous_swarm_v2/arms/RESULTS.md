# What arms A, B and C found, checked on fresh seeds

Offline, December 26, 2026. Every finished experiment in the three arms was run again on 12 seeds the agents never used, with the same simulator. The follow-up at the end was chosen after reading the arms, so it is exploratory. All results describe one simulated market.

Systems: **local** (C2, records stay in one marketplace), **worker** (C3, records follow the worker), **organization** (C4, records follow the organization), **mixed** (C5).

> **Correction, December 26, 2026.** The first version of this report said that organizations "change identity" and advised organization records for that case. That was wrong. In this simulator an organization replaces its **worker's** identity. Its own identity never changes. The numbers are unaffected.

**What "replacement" means here.** An organization can give a worker a new identity, by choice at the replacement cost or by forced turnover at no cost. A worker's record is then left behind; the organization's record is not. So zero evasion under organization records is built into the model, not something the agents discovered. No arm tested an organization that replaces itself.

## Main result

**The agents' experiments were sound; their headline was too broad.** All 393 differences of 0.02 or more between designs kept their direction on fresh seeds, with 95% intervals excluding zero. But "records should follow the organization" holds only when replacing a **worker's** identity is cheap, the organization's own identity cannot be replaced, record errors are very rare, and organizations plan ahead.

## Findings that hold

| Finding | Agents | Fresh seeds |
|---|---|---|
| Cheap worker replacement (0.1), worker records: nothing is delivered | delivery 0, evasion 0.89 | 0, 0.90 |
| Same settings, organization records: half the paid offers are delivered, no evasion | 0.50, 0 | 0.50, 0 |
| Mixed records come close to organization records, with a little evasion | 0.50, 0.05 | 0.50, 0.05 |
| Organization records with horizon 1: no trade at all | participation 0 | 0 |
| Local records with skeptical buyers (prior bad 1.5 or 2): the market nearly closes | participation 0.02 | 0.02 |

## What the agents missed

1. **Organization records leave buyers at break-even.** Half of paid offers are never delivered, and mean buyer payoff is exactly 0. The agents called this "reliable".
2. **When replacing a worker's identity is expensive, worker records do better.** Under high turnover and migration, delivery is 0.589 against 0.500, and buyer payoff 0.178 against 0. The switch lies between worker replacement costs 0.6 and 0.7, for worker and mixed records alike. Arm C ran the needed cost grids (X8, X9, X12) and never published them. At the default turnover and migration, arm B's F1 puts the worker-record switch between 0.1 and 0.5.

## Contradictions, now tested

**Do record errors break organization records?** Arm A said a 20% error rate "collapses" them. Arm B called them "much more robust". Both measured correctly. The difference is the chance that buyers try a poorly rated seller (epsilon):

| Participation at 20% error | 50 rounds | 100 rounds | 200 rounds |
|---|---|---|---|
| Epsilon 0 (arm A) | 0.077 | 0.031 | 0.014 |
| Epsilon 0.05 (arm B) | 0.324 | 0.279 | 0.219 |

Turnover made no difference. Participation is lower in longer runs, so both arms' figures depend on run length. Arm A's reading is the safer one.

**Which system tolerates errors?** With epsilon 0 and 100 rounds, small errors are enough to change the ranking:

| Record error | Organization records: participation, delivery | Worker records with worker replacement cost 1: participation, delivery |
|---|---|---|
| 0 | 1.00, 0.50 | 1.00, 0.53 |
| 2% | 0.52, 0.26 | 1.00, 0.52 |
| 5% | 0.24, 0.12 | 1.00, 0.52 |
| 10% | 0.10, 0.05 | 1.00, 0.51 |
| 20% | 0.03, 0.01 | 1.00, 0.48 |

Organization records here use worker replacement cost 0.1, but no worker was replaced to escape a record. The agents never tested costly replacement and record errors together.

## How the agents worked

- **Communication:** five messages in all. The four in C were delivered and accurate; none was answered. The one in B was never seen.
- **Reuse:** B cited others' experiments most (8 agent and experiment pairs), C 3 and A 0. In A, one agent cited two findings by others after seeing only their one-line entries. No agent opened another's finding in full.
- **Tasks:** two were delegated, both in C. Neither was completed.
- **Unpublished work:** 9 of C's 13 experiments appear in no finding or report.
- **Shared memory lost a correct result.** In B, A1's report section "answer" gave the replacement-cost threshold. A2 replaced it with a new version that left the threshold out. A1 tried to edit it again and was refused for using an old version number. Only F1 kept the result.
- **Spreading errors:** no flawed statement was cited later. With so little reuse, that is weak evidence that errors do not spread.

## Practical reading

- If organizations can cheaply replace **workers'** identities but not their own, organization records stop the evasion. Buyers still only break even.
- If organizations can cheaply replace **their own** identity, organization records do not help. The project's earlier [stress test](../../RESEARCH_MEMO.md) found that free organization replacement ends delivery under organization and mixed records. At a cost of 1, no organization replaced itself.
- If replacing workers' identities can be made expensive, worker records did more for buyers than organization records.
- Keep record errors very low, or keep buyers trying poorly rated sellers, before relying on organization records.

Data: [a.md](a.md), [b.md](b.md), [c.md](c.md) and their `.json` files; follow-up in [followup.json](followup.json), produced by [followup.py](followup.py).
