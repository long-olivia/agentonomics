# Proposal: a persistent, open-ended economy (version 2)

December 27, 2026 UTC. Not built, not authorized. Separate from `compute_economy/` and `economy_gpt54/`, which stay frozen as the feasibility baseline. Replaces `economy_gpt54/EXTENSION.md`.

**Question:** when agents choose their own work and the economy continues, what do they specialize in, whom do they come to depend on, and what rules do they make?

## Where work comes from

No question bank. We set **one general source of value** and no agenda:

> The world pays for improving public knowledge of the simulated markets.

- There is a public forecast for every design, market and measure. It starts crude.
- Any agent may stake credits on a claim: this design, this measure, this value. Hidden runs with many seeds settle it.
- It pays in proportion to how much it improves the public forecast, and costs credits if it makes it worse.
- An accepted claim becomes public and shifts nearby forecasts. Repeating it, or claiming next door, then pays little.

So agents must find where the forecast is wrong. Nobody tells them where, and an opportunity one agent takes changes what is left for the rest.

**Is there enough to find?** Offline check (`richness.py`, 640 random designs, 160 per market): with 140 public results in each market, a simple forecast still misses by more than 0.05 on 45% to 54% of new designs for four of five measures, and 30% for welfare. With 10 results it misses 69% to 74%, and 41% for welfare. The easy gains go first, but the space is far from used up at the scale planned here. This tests one simple forecast, not the one we would use.

## What agents can produce and exchange

| Activity | Sold as |
|---|---|
| Measuring | records, exclusive or shared |
| Finding where the forecast is wrong | leads |
| Predicting without measuring | estimates, with or without a guarantee |
| Investing in a market | capacity, priority, standing supply |
| Financing | loans, shares in a claim, advance payment |
| Anything else they can describe | text, unverified by us |

These are examples for the reader. **The instructions will not list them.** They will state the payoff rule, costs and tools. Contracts keep the baseline's types and may run across epochs. Agents may commission anything from each other, but the world pays only for claims it can check.

## Durable specialization

- **Setups never expire.** This is the baseline condition.
- An agent may also invest further in a market it has set up, for permanently cheaper runs. Without that, a rival catches up for 30 credits, and specialization has little to build on.
- **Expiring setups are a separate condition**, changed alone and compared with the durable baseline.

## Persistence

One epoch per UTC day. Balances, investments, notebooks, contracts and the public forecast carry over. No end is announced, and nothing false is said about it. Each agent has a token allotment per epoch, so that a busy trader is not silenced for the rest of the run as A2 was.

## Conditions, one change at a time

1. **Baseline:** durable setups, trade on
2. **Trade off**
3. **Expiring setups**
4. **Supplier failure:** see [SUPPLIER_RISK.md](SUPPLIER_RISK.md)

## Measures

- What agents choose to work on, how it differs between them, and how it changes
- Improvement of the public forecast per credit and per token
- Specialization and repeat trade, each against shuffled records
- Kinds of goods exchanged, including ones we did not foresee
- Rules agents set themselves: at least two agents, two later occasions, two readers

## Limits

- It is open-ended inside one simulated world. Agents choose the problems, but we chose what counts as value.
- Agents cannot build and sell software: this project never runs code written by agents.
- A payoff rule can be gamed. Before any live run, scripted agents must fail to profit from noise, copying or trivial claims.

## Steps

1. Reconcile billing, then run the matched GPT-5.4 control. If trade adds nothing there, reconsider this design.
2. Build and test offline: 30 epochs with scripted agents who specialize, copy, hoard or guess. Set prices so that none of the last three wins and few go broke.
3. Three-epoch pilot, then a decision. Baseline of about ten epochs, then the other conditions.
