# GPT-5.4 no-trade control

Written December 27, 2026 UTC, after the trade run and before any control call. Prepared, **not authorized**.

**On hold (owner, December 27, 2026 UTC):** no live run until billing is reconciled, meaning the amount and date of the charge that stopped the trade run are known from the dashboard and the owner has said so in chat. The code does not enforce this, and its preflight could pass from December 29 UTC.

**Question:** in this environment, what is the ability to pay and contract worth?

| | Trade run | Control |
|---|---|---|
| Study | `cswarm-econ-trade-gpt54-1` | `cswarm-econ-solo-gpt54-1` |
| Payments and contracts | on | off |
| Version | `9e82cc08e4e00b192e06b460d42ae0c828d328752970a7101eb6311a9a22f55e` | the same |
| Config | `2052205e75fba4d8e791ce9e88411a391e0419d95e3caa4c5c18ca7b0e210b89` | `4eaa493a9261e0cd030e12f5278310ac053d264bd1f7c3a0b2beafaa430ba649` |

**Matched:** model, effort, questions, deals, prices, starting credits, token budget, agent count, scheduling, messages. **Differs:** the trade tools and the passages that describe them; experiment seeds, which follow the study name; when it pauses for the day.

**What it isolates:** payments and contracts together, not all exchange. Agents can still message and share for free. If they do, the control measures what enforceable trade adds over free sharing.

## Outcomes, set before running

1. **Primary:** credits used per right answer, and the group's credits at the end. Trade run: 20.6 and 1,312.
2. **Benchmarks:** alone with one sample per question, 780 credits used and 1,170 at the end. Full pooling, 240 and 1,710.
3. **Secondary:** accuracy, setups, tokens per right answer, free sharing in messages, and spread between agents.
4. **Reading:** a control near 1,170 supports a gain from trade. A control near or above 1,312 means the gain in the trade run was not from trade. One run each cannot rule out chance.
5. The trade run's unanswered question stays unanswered in the main table. A second line may show it as right (+40), marked hypothetical: its owner held two purchased answers within tolerance and had used its token share.

`python3 -m economy_gpt54.control compare` makes the table. `control.py` SHA-256 `c8a0c3a255cdfe5a4480c78aa0d8e3d5d062a1129f3a1f922866d222a9ff9f5b`; `compare.py` `76dcd3599108274772ad3a4cdf994042da7654c6dea5a669cd60d4fe417a15a6`.

## Billing

- **Daily limit restored:** each token counts once, and no call starts if it could take the day past 900,000 of the 1,000,000 free GPT-5.4 tokens. Open calls count at their maximum size.
- **Any charge still stops it**, today's or yesterday's.
- "Daily budget reached" is a pause, to continue on the next UTC day with a new check, preflight and grant.
- A halt is final. No retry, no changes based on results.
