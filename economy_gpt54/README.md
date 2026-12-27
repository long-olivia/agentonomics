# Trade economy with GPT-5.4: matched replication

Written December 27, 2026 UTC, before any live call. Prepared, **not authorized**.

**Question:** does a stronger model recognize and use opportunities for mutually beneficial trade without being asked to?

| | Baseline | Replication |
|---|---|---|
| Study | `cswarm-econ-trade-1` | `cswarm-econ-trade-gpt54-1` |
| Model, high effort | `gpt-5.4-mini-2026-03-17` | `gpt-5.4-2026-03-05` |
| Version | `9e82cc08e4e00b192e06b460d42ae0c828d328752970a7101eb6311a9a22f55e` | the same |
| Config | `02122a6d368262d6833053fb0ead61b10cb0bfebe9b2af76e3cd57a4ed2bff2b` | `2052205e75fba4d8e791ce9e88411a391e0419d95e3caa4c5c18ca7b0e210b89` |

A test checks that only the model and the study name differ, and that the instructions are identical. `compute_economy/` was not edited. The baseline database, receipts and reports are copied to `baseline/` with `SHA256SUMS`.

## Not matched

- **Experiment seeds.** The frozen code derives them from the study name, so sampling noise differs. The true answers do not.
- **Daily limit.** GPT-5.4 may have to pause until another UTC day. The mini run did not. Agents see a long gap in `minutes_since_your_last_step`; waits are extended by the pause.
- **Compute.** The token budget is the same, but a step may cost more, so steps may differ. Questions are released by share of budget used, or when all are idle.

## Audit: could agents find profitable trades?

**Yes, by inference from their own rules and balances. Nothing points it out.**

- They are told: setup costs 30 per market per agent, a design costs 6, results are private, agents may pay and contract, and some questions may be shared.
- An agent without a market pays 36 for a number. An agent with it pays 6. Any price from 7 to 35 helps both (to 27 with a certified record, which costs the buyer 8).
- One sample per question costs the group 780 credits alone and 240 pooled. That leaves 540 to share, about 108 per agent, against a solo gain of 84 over the starting 150.
- Without planning ahead in wave 1, 300 credits of setups in waves 2 and 3 are in markets another agent already has.

**What stands in the way, unchanged from the baseline:**

- Agents cannot see who has set up a market, or anyone else's questions. They must ask, or make an offer.
- An offer to "any" and a message to "all" do not wake a sleeping agent. A direct message or offer does.
- Working alone is profitable and nearly free of risk. The instructions say it is acceptable.
- In wave 1 nobody has a market yet, so trade needs planning. Later waves come when all are idle, so a seller may be asleep, though a direct offer wakes it.

So an absence of trade would mean the agents did not look for or act on a gain that is available but not displayed. It would not show that they cannot trade.

## Outcomes

`compare.py` (SHA-256 `76dcd3599108274772ad3a4cdf994042da7654c6dea5a669cd60d4fe417a15a6`) reports completed trades, attempted negotiation, specialization, duplicated spending, accuracy, net credits, the source of each answer, steps and compute. Scoring is the frozen `score.py`. Norms are judged by a reader under the original protocol's test for institutions: a rule the agents set themselves, acted on by at least two of them on two later occasions.

Attempts count even if no trade completes. Zero trades is a result.

## Rules

1. One run. No retry, no added prompt, no change based on results. A halt is final.
2. "Daily budget reached" is a pause. It may continue on the next UTC day with a new check, preflight and grant. Do not analyze trade before the run ends.
3. No control run without a separate approval.
4. If the run stops on its token budget with questions open, report those as unanswered and say that compute, not choice, may have cut trade short.
5. One run per model cannot separate a model difference from chance. Report it as exploratory.

## Change on December 27, 2026 UTC, after the first session

The first session paused at 511,258 tokens because GPT-5.4's daily limit counts tokens twice. The owner asked for that limit to be removed and will watch token use. `live.py` does this under the policy name `owner-monitored-v1`, which a new grant must carry.

- **Unchanged:** version, config, instructions, questions, token budget, and the stops on any charge or on unexplained API use.
- **Effect on the comparison:** none on what agents see, apart from the length of the pause. The change was made after partial results had been seen, for billing reasons only.
- **Risk:** the full budget could pass the 1,000,000 free tokens by up to 200,000 on December 27. A charge may be reported late, so the stop may come after it.

## Outcome

The run ended on December 27, 2026 UTC when the billing check found a charge. It is final and must not be continued. Record: `record/`. Findings: [RESULTS.md](RESULTS.md). Control: [CONTROL.md](CONTROL.md). Next: [EXTENSION.md](EXTENSION.md).
