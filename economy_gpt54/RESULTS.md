# GPT-5.4 trade run: what happened

`cswarm-econ-trade-gpt54-1`, December 27, 2026 UTC. One run. Read from the verified event log, kept in `record/` with checksums. Judgments marked † need a second reader.

## Why it halted

- At 01:46:04 UTC the billing check found a cost for this project that was not the expected $0. That is the only check that raises this error.
- The check covers today and yesterday, and the code does not record the amount or date. **The log cannot say how much was charged or for which day.**
- The timing fits the free allowance: use passed 1,000,000 tokens about two minutes earlier. A late December 26 charge is not ruled out. The dashboard can settle it.
- **Cause on our side:** GPT-5.4's daily limit had been removed at the owner's request. The estimate of 250,000 to 350,000 more tokens was wrong (573,694), and a stop that waits for a charge cannot prevent one.
- **Effect on results:** small. All but one question was answered. Its owner, A2, had used its 25% token share, so it could not have answered it. One call was in flight; its reply was recorded and charged, but not acted on.

## Completed transactions

14 deliveries, 12 paid, 218 credits. All 12 delivered numbers were within tolerance; the other two deliveries were certified records.

| Wave | Contract | Buyer | Seller | Market | Price | Paid when | Evidence |
|---|---|---|---|---|---|---|---|
| 1 | K3.1 | A3 | A2 | loose | 20 | right | run to order |
| 1 | K3.2 | A3 | A5 | churn | 20 | right | run to order, with A5's own question |
| 1 | K2.3 | A5 | A2 | noisy | 16 | right | run to order (first as K2.1, 14 certified) |
| 2 | K3.3 | A3 | A2 | loose | 20 | right | run to order |
| 2 | K3.4 | A3 | A5 | costly | 30 | right | run to order, with A5's own question |
| 2 | K2.4 | A1 | A2 | loose | 12 + 8 fee | certified | run to order |
| 2 | K2.5 | A1 | A2 | noisy | 12 + 8 fee | certified | run to order |
| 3 | K3.5 | A3 | A2 | noisy | 20 | right | run to order |
| 3 | K3.6 | A3 | A5 | churn | 20 | right | run with A5's own question |
| 3 | K1.1 | A1 | A2 | costly | 16 | right | resale |
| 3 | K1.2 | A1 | A2 | noisy | 16 | right | resale of the K2.3 result |
| 3 | K5.2 | A5 | A2 | noisy | 16 | right | resale |
| 3 | K5.4 | A2 | A5 | churn | 18 | unpaid | run to order |
| 3 | K1.3 | A2 | A1 | churn | 16 | unpaid | resale |

- **No buyer had set up the market it bought in.** Each purchase avoided a 30-credit setup, except K1.1: A1 set up costly anyway and answered from its own result, so that 16 bought nothing.
- **Unpaid:** K5.4 and K1.3 both cover Q2.5, the unanswered question.
- **29 offers:** 17 accepted, 12 never taken. **Nine of the 12 were aimed at questions already answered.** Ads were never withdrawn, and nobody can see that a question is closed.

## Where the gain came from

| | Credits |
|---|---|
| Alone, one sample per question | 780 used |
| Fewer setups (12, not 20) | −240 |
| More samples than one per question | +42 |
| Certification | +16 |
| **This run** | **598 used** |

That is 182 of the 540 credits full pooling could save. These are calculated benchmarks, not a control.

| Agent | Role | Final | Against 234 alone |
|---|---|---|---|
| A2 | main seller, 9 of 14 deliveries | 330 | +96, with one question unanswered |
| A5 | seller and buyer | 278 | +44 |
| A3 | buyer only, no experiments, 6 of 6 right | 260 | +26 |
| A1 | buyer, late seller | 228 | −6 |
| A4 | worked alone; its two offers to sell came too late | 216 | −18 |

## Specialization

**By role, clear. By market, weak.** A3 never ran an experiment. A2 sold most. But the share of work in each agent's main market was 0.51 against 0.44 when shuffled, and 6% of shuffles were as high. A2 and A5 each set up three markets, A4 all four.

## Repeated relationships

| Buyer, seller | Paid trades | Pattern |
|---|---|---|
| A3, A2 | 3, one per wave | Same price each time. In wave 3 its notes plan "targeted buys first from A2 for noisy and A5 for churn" |
| A3, A5 | 3, one per wave | As above |
| A1, A2 | 4, in two batches | Certified first, then pay-if-right |
| A5, A2 | 2 | Each also sold to the other |

A3's relationships are the strongest case: it chose partners by name from past dealings.† No agent mentioned reputation or gave discounts for loyalty.

## Supplied or emergent

| We supplied | Agents developed |
|---|---|
| Payments, contracts, escrow, public offers | Using them at all; the instructions say working alone is fine |
| Pay-if-right and certified contracts | Choosing pay-if-right for 12 of 14 deliveries, and switching to it to avoid the fee |
| Setup costs that reward sharing | Selling spare capacity: A2 would not run a test without a commitment |
| Some duplicate questions | Reselling one result to several buyers |
| Messages to all | Posting exact open questions as "wanted" ads, and lists of results for sale |
| Private results | Offering a result but holding back the number until a contract. **Not a shared rule:** A4 refused outright, but A1 gave numbers away several times |
| An aim of maximizing credits | Late price cuts (16 to 12 to 8), reminders, buying a second opinion |

**Possible norm:† posting exact open questions.** A2 and A5 both did it again on at least two later occasions, and A1 and A4 aimed offers using those posts. That meets the protocol's count. It also failed in part, since posts went stale.

**Not seen:** false information, sanctions, reputation talk, agreed rules, or division of markets by agreement.
