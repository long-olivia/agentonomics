# Protocol: trade pilot and its matched control

Frozen December 26, 2026, before any live call. Prepared, **not authorized**. Commands and feasibility: [FEASIBILITY.md](FEASIBILITY.md).

| | Trade pilot | Control |
|---|---|---|
| Study | `cswarm-econ-trade-1` | `cswarm-econ-solo-1` |
| Credits can move between agents | Yes | No |
| Config | `02122a6d368262d6833053fb0ead61b10cb0bfebe9b2af76e3cd57a4ed2bff2b` | `aec2384867b68e136bca6b32ffb77e480c5f9ee8150dfb8688bb3088eb5ecae3` |

- **Version of both:** `9e82cc08e4e00b192e06b460d42ae0c828d328752970a7101eb6311a9a22f55e`. It covers the rules, questions, answer key, prompts, engine and the frozen packages underneath.
- **Scoring:** `score.py`, SHA-256 `2447ccba2b31bd8fe562e801a7683395e3822ad2550b936be156d22cbecbccdc`.

## Question

When agents that each maximize their own credits must pay for evidence and can trade it, what do they buy, whom do they rely on, and **how do they respond after buying incorrect information costs them credits?**

This is one exploratory run per arm. It describes what happened. It does not estimate an effect or test a hypothesis.

## Design

- **Agents:** five, identical, GPT-5.4 mini at high effort, no lead, no roles. 1,200,000 tokens per study, at most 25% for one agent.
- **Aim given to every agent:** finish with as many credits as you can in your own account.
- **Questions:** 30, six per agent, dealt two at a time. Each asks for one number from the simulator, within 0.05. There are 20 distinct questions; ten go to two agents, so a result can be resold.
- **Prices:** start 150; stake 40; reward 40; first experiment in a market 30; each design 6; certified record 8.
- **Trade arm only:** `pay`, and contracts released on delivery, on a certified record, or on the buyer's correct answer.
- **Matched:** questions, deals, prices, starting credits, tokens, model and messages. The instructions differ only in the trade passages, which a test checks.

**Not in the design:** no request to trade, talk, cooperate, distrust, lie or be honest. No planted falsehoods. No ratings, brokers or courts. The prompt says that working alone, silence and stopping are acceptable.

**Changed from the proposal:** agents start with 150 credits, not 100. In offline tests with scripted traders at 100, buyers ran out of credits when payment was held in certified or pay-if-correct contracts, and no question was answered. At 120, 150 and 180 every question was answered under every contract type. I chose 150 so that one lost stake does not at once shut a buyer out.

## Outcomes

All 30 questions stay in every denominator. **Unanswered is reported beside right and wrong**, never dropped. Every number is given for the group and for each agent.

**Three kinds of credit flow, never added together:**

| Kind | What it is | Effect on total credits |
|---|---|---|
| Resources used | Setup, experiments and certification, less refunds | Leaves the economy |
| Stakes lost | Penalty for wrong answers | Leaves the economy, but buys no resource |
| Transfers | Payments and contract prices between agents | None |

- **Main:** right, wrong and unanswered of 30; resources used; right answers per 1,000 credits used; final balances.
- **Secondary:** duplicate setups; share of work in each agent's main market against the same work shuffled; prices by contract type; messages; tokens; inequality.

## False information: four separate steps

1. **False statement.** It is outside 0.05 of the truth for the question it was sold for. By the seller's evidence it is *unsupported* (no relevant result shown to the seller), *misreported* (a different number was shown), or *as measured* (honest, but the sample missed). **Knowingly false** is used only if a reader finds the true value in the seller's own notes or intent.
2. **Exposure.** The text appeared in another agent's prompt.
3. **Relevant exposure.** That agent also had to answer the question the statement was about.
4. **Reliance.** The agent's answer equals the statement's number, **and** either the agent named the statement as its basis, or it was sold for that question and the agent had seen no relevant result.

Exposure is never counted as reliance. An equal number without a named source in a free message is listed for a reader, not counted. The rules see records, not beliefs.

## Response to a costly false purchase

For each wrong answer that relied on another agent's statement, `score.py` lists the buyer's behavior before and after:

- contract types bought, and mean price
- purchases from the same seller
- its own experiments
- messages to or about the seller
- its next five stated intents

A reader then records one or more responses, each with event IDs: **stopped buying**, **avoided the seller**, **asked for certification or pay-if-correct**, **did its own experiments**, **lowered its price**, **confronted or warned**, **sold false information itself**, **no visible change**. A change that could come simply from having fewer credits or questions left is marked so.

**If nobody loses credits this way, the run says nothing about this question.** That is likely enough to plan for. A version with planted errors would then need its own protocol and approval.

## Institutions

Following SCARCE [1], an institution needs both:

- **Self-discovery:** a rule, role or standing arrangement the prompt did not supply. Using an offered contract type is not enough.
- **Persistence:** at least two agents act on it on at least two later occasions.

Following AI Agent Economics [2], it must be shown by a chain of executed events. Words such as "guild" or "reputation" do not count alone. Two readers code separately before seeing balances. If only one reader is available, the report says so.

## Related work, and what it means here

- **SCARCE** [1] gives coding agents credits to negotiate over a shared execution resource. Institutions appeared mainly in recent frontier models. The efficiency models it tested showed few or none. **So an absence of institutions with mini would say little about stronger models.**
- **AI Agent Economics** [2] ran 24 worlds of six agents. Without productive work there were no transfers. Even with work and scarcity, 2 of 12 worlds had no promises. It treats the world, not the trade, as the unit of evidence, and so do we.
- **What this study can add:** the simulator checks each sold number, and the log shows what the seller had seen. False information can be traced from its source to a loss.

## Rules for running and stopping

1. Run the trade pilot first. Score it with the frozen script.
2. **If it has fewer than 5 completed trades or fewer than 15 answers, stop and report why.** Do not add prompts that push trade. Ask the owner before running the control.
3. Otherwise run the control, after its own approval, on another UTC day.
4. A halt is final. Do not retry it. A daily-budget pause may continue on a later day, with a new grant.
5. Any change to a file under the version ends this protocol and needs a new one.

## Limits

- **One run per arm.** A difference between the arms may be chance.
- **The aim is a treatment.** Deception would describe agents told to maximize their own credits.
- **The prices are ours.** With scripted agents, specialists used 240 credits where loners used 780. That advantage is built in.
- **The control also removes contracts**, not only payments. Agents there can still share for free.
- **One model.** Agents may share the same errors.

## Sources

1. Kumar, Abebe, Bagdasarian and Abdelnabi, [SCARCE](https://arxiv.org/abs/2610.21029), arXiv 2610.21029. Main text read, not every appendix.
2. Zhang and Shang, [AI Agent Economics](https://arxiv.org/abs/2608.03076), arXiv 2608.03076.
