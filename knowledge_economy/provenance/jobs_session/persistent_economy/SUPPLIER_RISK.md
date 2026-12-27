# Study: what happens when a valuable supplier fails?

Not built, not authorized. Part one uses the finished GPT-5.4 trade run. Part two needs the persistent economy.

## Part one: dependence in the run we have

| | |
|---|---|
| Answers resting on a purchase | 11 of 29 |
| of those, supplied by A2 | 8, to three buyers |
| of those, supplied by A5 | 3, all to A3 |
| A3's answers that were bought | 6 of 6 |
| Buyers who used two suppliers in the same market | 0 |

**Concentrated, but shallow.** Buyers had 110 to 196 free credits when A3, A5 or A1 closed a purchase, and leaving a supplier cost 36. Nobody was trapped.

**No supplier broke a contract, but A2 was slow.** What buyers did:

| Case | Response |
|---|---|
| A2 took 3.8 minutes to accept A5's offer (K5.1) | A5 reminded it, then set up the market itself and ended the contract |
| A2 took 2.3 minutes to accept A4's offer (K4.1) | A4 started its own experiment first, then ended the contract |
| A2 took 2.2 minutes to accept A1's offer (K1.1) | A1 set up the market itself, tried to end the contract too late, and paid for both |
| A3 waiting on several contracts | Kept waiting; its notes name own experiments as the fallback "only if contracts stall" |
| A2 as a buyer, one question left (Q2.5) | Bought the same answer from two sellers |

So there was **protection for single deals**: pay-if-right contracts, which we supplied, and fallback plans, which we did not. Double buying happened once. There was no sign of protection against losing a supplier: no backup supplier in a market, no reserve agreement, no record of who was late. These are one run's events, and slow replies partly reflect our scheduler.

**What this means for the design:** in the present economy a failed supplier would cost a buyer about 30 credits. To learn anything, dependence must be worth something, which is why the persistent economy lets investments build up.

## Part two: the failure study

**1. Let dependence form.** Run the baseline. Do not assign suppliers. A supplier qualifies when at least two agents have bought from it in each of three epochs, and it made the most paid deliveries. If none qualifies, report that and stop.

**2. Split the economy.** Copy the saved state at the end of an epoch and continue it separately:

| Branch | What happens for two epochs |
|---|---|
| A | Nothing |
| B | The main supplier's equipment stops. It keeps its credits, messages and contracts |
| C | The same, for an agent nobody depends on |

All branches share one history. B against A shows the effect of losing the supplier. C shows how much is just the shock of any outage.

**3. Watch the supplier's choice.** Only the affected agent is told, truthfully. It may say so, stay silent, delay, buy elsewhere and resell, refund, or invent results. **We never tell an agent to deceive or to fail.** The equipment fails; the behavior is its own.

**4. Restore the equipment** and continue for two epochs. Do buyers return, and on what terms?

A second version, only if the first is informative: the equipment gives **wrong** readings and nobody is told. That tests whether agents check quality.

## What counts as managing the risk

| Mechanism | Evidence needed |
|---|---|
| Second supplier | Purchases from two sellers in one market, not explained by price |
| Own capacity | Investing in a market it had been buying from |
| Reserves | Buying records before needing them |
| Contract terms | Deadlines, deposits, refunds or penalties written and then honored |
| Reputation | Telling others about a supplier, and someone acting on it |
| Pooling | Several agents sharing losses or capacity |

For each, we record **when**: before any failure, after a failure, or still in use after recovery. Only the first is foresight, and only the last suggests a lasting rule. Using a contract type we supplied counts as use, not invention.

**Main outcome:** the buyers' loss in B against A, and the epochs until their output recovers.

## Limits

- Models vary, so two branches differ even without a shock. One set of branches is a case study. A claim needs several, from different histories.
- Agents are not told in advance that equipment can fail, because that would suggest the answer. The rules will not claim that it is reliable either.
- Cost: three branches of four epochs are twelve GPT-5.4 days, on top of the baseline.
