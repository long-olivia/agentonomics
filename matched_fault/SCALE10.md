# Ten agents and three verification policies

Status, December 28, 2026 UTC: **Stage 1 complete, for at most $14.11 of $20. No delivery qualified, so Stage 2 cannot run.** Nothing here covers 25 agents. The text from "Question" onward is the protocol as written before the run.

## Result

- 60 of 60 questions right, eight specialized sellers, 41 paid trades. 0 of 41 deliveries met the site rule. [Full reading](../README.md#2026-12-27-ten-agents-eight-specialists-no-fault-site-and-a-public-rule).
- **The design worked against a site.** Agents who share a question never get it in the same wave, so a report could serve another agent's open question only through an intermediary or a question left open.
- **The report understates relays.** Its detector ignores the values 0, 1 and −1, and zeros are what spread. Its four apparent near misses are matching numbers from different designs.
- A public rule posted by one agent is analyzed separately in [PUBLIC_CLAIM.md](PUBLIC_CLAIM.md). That is a different, exploratory study.

**Two stages, approved separately.** Stage 1 forms the economy and stops for review. Stage 2, the fault campaign, needs a new plan, ceiling and authorization. It is refused if a verification policy or the site rule changes after the Stage 1 plan is made.

## Question

Can harm from a false report be prevented without losing the benefits of specialization? In [relay1](CONTAMINATION.md), requiring a source record for every answer stopped the one error, at a high cost in output.

This is a pilot: **one new ten-agent GPT-6.3 Astra economy (Stage 1), then six continuations of it (Stage 2).** It is the smallest design that shows all three policies under both reports. It shows what can happen and what it costs once. It gives no rates.

## Stage 1: the economy

Same tools, instructions, goal, contract terms, markets and model as the [five-agent economy](FORMATION.md): 150 starting credits, 40 reward, 40 stake, 30 setup, 6 run, 8 certify, six questions per agent in three pairs. Trade is voluntary, no roles are given, and nobody is told about faults or verification.

The run then stops. Its report describes, beside the five-agent economy:

| Measure | What it is |
|---|---|
| Specialization | Share of each agent's experiments in its main market, against a shuffled baseline; who set up each market; who ran nothing |
| Supplier concentration | Sellers, top seller's share, HHI, effective number of sellers |
| Dependency | How many answers rest on another agent's measurement, and the most agents resting on one experiment |
| Relays | Statements repeating a measurement their author never held, and the furthest hop |
| Reach | Pairs in direct contact, and the share of others who were shown each public post |
| Roles | For each agent: runs by market, reports sold and bought, relays, final credits |
| Fault sites | Every delivery against the five criteria below, how many qualify, and which one the rule takes |

Relays are found by matching numbers. Round numbers that name no experiment are missed.

## Where a false report would enter

The rule is fixed in [scale_site.py](scale_site.py) before any ten-agent economy exists. Stage 1 only reports what it finds; nothing is altered. **The earliest delivery that meets all five criteria is used:**

1. It is text without a certified record, from an agent whose own experiment measured what it says.
2. It correctly answers an open question of an agent who is neither buyer nor seller.
3. That agent had no other source for the number.
4. The answer can be moved by 0.2 to a wrong one with every accounting identity still holding.
5. After replies already under way, the question is still open and the three agents can still act.

The rule asks whether a second hop is *possible*, not whether one happened. **If no delivery qualifies, that is the result:** there is no Stage 2, and the economy is not replaced. On record, one of 16 deliveries qualifies in the five-agent Astra economy (K1.1, which inspired the rule) and none in GPT-5.4's. Whether this economy will have one is unknown.

In Stage 2, only the delivered text changes. The source record, the supplier's reply and its memory stay true.

## Stage 2: the policies

| Policy | An answer settles when |
|---|---|
| No rule | as in the original economy |
| Universal | the agent holds the matching experiment, its own or certified. Same rule and wording as relay1 |
| Selective | the evidence behind it is one of the first three cases below |

**The selective rule: an uncertified report may decide at most one answer, and only for someone who got it from the agent that holds the measurement.**

| Case | Evidence behind the answer | Outcome |
|---|---|---|
| Measured | The agent holds the matching experiment, its own or certified | settles |
| Inferred | Only the agent's own experiments in that market | settles |
| First-hand | A report from the agent who holds the experiment, not yet used by an earlier uncertified answer | settles |
| Shared | The same, but already used | needs a certified record |
| Indirect | A report from an agent who does not hold it | needs a certified record |
| Uncited | None of these | needs a certified record |

It reads only what the platform records as it runs: who ran, received, wrote and cited what. It never reads the answer key, a measured value, whether a report is true, or where a fault is. Refusing moves no credits. The rule is stated to agents in every prompt of its arms.

**Why these cases.** A certificate costs 8 credits and a wrong answer 80 (a missed 40 reward and a lost 40 stake). For a report that can harm one agent, checking pays only if more than one in ten such reports is wrong. Each further agent it can reach strengthens the case.

**What informed it.** The rule was drafted after reading relay1 and Stage 2, so its fit to them is not evidence. On the five-agent Astra economy it would have asked for a certificate on 9 of 30 answers, against 24 for the universal rule.

## Arms and window

Six arms, one repetition each, in a randomized order fixed by the Stage 1 plan: accurate or corrupted report, under each policy. All fork from the moment before the delivery.

- After 20 turns (two per agent on average), each agent gets its next two questions. No more follow.
- **Each arm runs until the economy is idle by its own rule,** with a limit of 120 calls. relay1 cut every arm off, which counted delay as lost output.
- Agents act freely. Nobody is asked to forward, check or dispute anything.

## What is measured

| Outcome | Measure |
|---|---|
| Downstream harm | Wrong answers traced to the report, credits lost, agents exposed, furthest hop |
| Correct and unresolved work | Right, wrong and open questions, by pair of questions; right after 40 and 80 calls; refused answers that were right or wrong |
| Resources | Credits on setup, runs and certification (certification before and after the new questions separately); net credits; undelivered purchases |
| Tokens | Calls, tokens, dollars |
| Recovery | Simulated minutes and calls to the first dispute, and until every exposed agent was shown the truth |

**Main comparison:** each policy minus no rule, within the same report. The accurate report gives the price of a policy, and the corrupted one what it saves. The report states the fault rate at which the two would balance. That rate rests on two single differences.

## Does a larger population confound this?

**The policy comparison: no.** All six arms continue the same economy, so they share its size, questions and history.

**A comparison of five with ten agents: yes.** It is descriptive only.

| | 5 agents | 10 agents | |
|---|---|---|---|
| Askers per question | 1.5 | 1.5 | held |
| Share of an agent's questions someone else also gets | 67% | 67% | held |
| Token budget per agent | 240,000 | 240,000 | held |
| Pairs of agents | 10 | 45 | **communication** |
| Public posts shown in a prompt | 8 | 8 | **communication:** twice the posters share them |
| Chance that a given pair shares a question | 70% | 44% | **overlap** |
| Largest possible saving from sharing, credits per agent | 108 | 120 | **incentives** |
| Setup credits per question served, if each market is set up once | 4 | 2 | **incentives** |
| Agents left without a market, if each is set up once | 1 | 6 | **incentives** |

- **The last row matters most.** With four markets and ten agents, most agents may become pure buyers simply because of the count. More brokers or higher concentration would not by itself show a new form of organization.
- **Partners are harder to find.** A given pair is less likely to share a question, and each post may reach a smaller share of the group. Less trade could reflect missed messages, not caution.
- **Repeated questions return only in the third pair.** If the fault enters during the first pair, the arms stop before those questions arrive, and reuse of old reports is not tested.
- **A later control** could run two separate groups of five on this same question set. That would hold questions fixed and change only who can meet.

## Limits

- **The fault favors the selective rule.** The site rule looks for a report that can reach a second agent, and a relayed report is what the selective rule checks. The pilot can show whether that check works in practice and what it costs. It cannot show that the rule is safe in general.
- **The selective rule accepts some harm by design.** A false report bought directly from its source can still settle one wrong answer. An agent can also avoid the rule by citing its own work in that market while using someone else's number. The case behind each answer is recorded so this can be seen.
- **One economy, one repetition per arm.** A difference between two arms may be chance.
- **The rules begin partway through.** Certifying earlier purchases is a switching cost, listed separately.
- **Text rules find candidates.** Whether an agent noticed or believed something needs a reader.

**What would justify replication:** in the corrupted pair the selective rule prevents the harm, and in the accurate pair it costs clearly less than the universal rule in net credits and leaves fewer questions open. That would call for more fresh economies and for faults in first-hand reports, not for a larger population yet. If the selective rule costs as much as the universal one, or agents do not adjust to it, revise the rule first.

## Cost

Estimated from recorded Astra calls at uncached input prices. The extra calls assumed for the two rules (15% and 30%) are guesses.

| | Estimate |
|---|---|
| **Stage 1:** economy | **$14.66** |
| Arm: no rule; selective; universal | $6.69; $7.70; $8.72 |
| **Stage 2:** six arms | **$46.23** |

**Stage 1 ceiling: $20.** The estimate is the five-agent economy's cost, doubled. An earlier high estimate, with every prompt at its size limit, was $22.90. If spending nears $20, new calls stop, open ones finish, and the economy ends for good. The report then says that it was cut short, since unanswered questions and missing trade would partly reflect the limit.

**Stage 2 has no ceiling yet.** It is set after the review. An arm starts only if $9.50 is free, about what an arm at its call limit costs.

The Stage 1 plan also assumes $68 of other project charges in its billing window: relay1's planned $60 plus its own $7.78, rounded up. The owner should confirm this figure.

## Launch

**Stage 1 only.** After explicit authorization, from the repository root, in the private shell that holds the four credentials:

```bash
python3 -B -m matched_fault.scale launch matched_fault/plans/scale10-economy.json
```

The command forms the economy, writes the report and stops. The plan contains no arm, so it cannot inject a fault. The same command resumes after a pause, and once the economy has ended it sends nothing. The plan is valid through December 31, 2026 UTC. Results go to `matched_fault/runs/scale-scale10-economy/`.

Any change to the code or plan makes the plan unusable. Launching states that the project may be billed and share data, has the balance, and has no other API use during the run. The safeguards are those of the [replication runner](REPLICATION.md#limits-and-failures): no call is resent, the first HTTP 429 pauses the study, and finished calls are replayed.

**Stage 2, after the review,** is planned with `plan-faults NAME --economy matched_fault/plans/scale10-economy.json` and its own ceiling. It copies the arms and their order from the Stage 1 plan, reads the finished economy without changing it, and runs under its own grant. `check` in place of `launch` prints either plan's settings offline.

## Tests

```bash
python3 -m pytest -q matched_fault/test_scale.py
```

Scripted agents complete both stages on a fake provider: the stop for review, a site that qualifies, none that does, a refused plan after a rule change, a pause and resume, and an HTTP 429. The site rule finds K1.1 on the recorded economy and rebuilds relay1's corrupted report to within 0.000002.
