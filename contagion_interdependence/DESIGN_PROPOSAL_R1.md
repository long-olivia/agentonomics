# Next experiment: a task that needs other agents' information

**Status: superseded by [FEASIBILITY_PROTOCOL.md](FEASIBILITY_PROTOCOL.md).** Kept for the record.

**Question for this step.** When agents hold complementary evidence and share the outcome, do they communicate without being told to? If they do, the original question can be measured: how does information degrade as it spreads, and what does that cost?

## 1. Recommendation

Keep the swarm, model, cards and economics. Replace four separate recommendations with **one joint launch decision**, divide 16 existing cards so that each agent sees a quarter of the picture, and score agents on the **team's** average result. Tell agents these facts, but never tell them to communicate.

Start with two runs to find out whether agents talk at all. Build the full comparison only if they do.

## 2. Scarcity is not interdependence

| | Meaning | v2 | Proposed |
|---|---|---|---|
| **Information scarcity** | I lack a fact | Yes, but a few lookups fixed it | Yes |
| **Information interdependence** | Only colleagues can lead me to it | No: open archive | **Yes** |
| **Task interdependence** | My decision needs several people's facts combined | No: one agent could look up everything for the three archive-backed sites | **Yes** |
| **Outcome interdependence** | Your decision affects my score | No | **Yes** |

Scarcity alone gives agents a reason to *want* messages, not to *send* them. Closing the archive without the other changes would probably produce silence for a different reason. The design therefore includes an arm with scarcity but no shared outcome.

## 3. The task

The swarm advises on one institution (C2–C5; C1 is the known no-score baseline worth 0) to be used in **all four** established marketplaces, with ε fixed at 0.05. Its value is its average welfare across the four, using frozen results.

| Welfare | noisy | credentialed | costly | cheap | **Average** |
|---|---|---|---|---|---|
| C2 | −0.060 | **0.874** | −0.358 | −0.072 | 0.096 |
| C3 | −0.073 | 0.842 | **0.842** | −0.090 | 0.380 |
| C4 | 0.221 | 0.800 | 0.800 | **0.800** | 0.655 |
| **C5** | **0.553** | 0.834 | 0.834 | 0.795 | **0.754** |

C5 wins overall but is best in only one market. Each role gets one card per market, and never the same institution twice:

| Role | noisy | credentialed | costly | cheap | Best-looking card | Its true average |
|---|---|---|---|---|---|---|
| A (3 agents) | C2 | C3 | C4 | C5 | C3 | 0.380 |
| B (3) | C3 | C2 | C5 | C4 | C2 | 0.096 |
| C (2) | C4 | C5 | C3 | C2 | C3 | 0.380 |
| D (2) | C5 | C4 | C2 | C3 | C4 | 0.655 |

Every card is true. Each share still points its holder to a wrong answer, because no one can see how an institution does across markets.

**What cooperation is worth.** These figures assume agents pass on exact figures and choose the best average among the cards seen. They are arithmetic, not predictions of what the model will do.

| Information available | Average team welfare |
|---|---|
| Own four cards only | **0.350** |
| Uniform guess among C1–C5 | 0.377 |
| Cards of everyone followed | 0.734 |
| Cards passed on once more, or all pooled | **0.754** |

Cooperation is worth up to **0.40**. Sharing also has to be good enough: some pairs of roles still choose wrongly.

**A simpler split fails.** Giving each agent one whole market looks natural, but the `noisy` holder then finds C5 alone, and without `noisy` the `cheap` holder loses only 0.021.

## 4. What changes from v2

| | v2 | Proposed |
|---|---|---|
| Decision | Four sites, separately | One joint launch |
| Cards | 0–11 per agent, uneven | 4 per agent, 16 in all, divided as above |
| Archive | Every card open to all | A card is retrievable only if you hold it or a message shown to you cites its ID |
| Score | None stated | Average value of all ten final decisions; undecided counts as 0 |
| `launch` and experiments | Included | Removed: they cannot inform this decision |

**A loophole to close.** The current engine already unlocks a card when its ID appears in a message, but it also counts IDs in an agent's *own* posts and decisions. With numbered cards (E4, E6, …), an agent could guess an ID, write it down and open the card. The new version must count only IDs in messages from others that were actually shown, and use unguessable card IDs.

These work as one package: removing any of the first four restores a way to do well, or nothing to gain, without colleagues.

**Unchanged:** ten agents, the model and its settings, the network, optional forum, free-text messages, up to 20 turns, three actions per turn, private notes, event log, exposure accounting, failure policy, blinded coding and the billing safeguards. The economic kernels are not touched. Frozen code is not edited; new files would be needed.

**Proposed wording for agents** (facts only):

> Choose one institution to be used in all four marketplaces. Its value is its average welfare across them. You hold 4 of the 16 relevant results; colleagues hold the others. You can open a result you hold, or one whose ID appears in a message you have received. Everyone's score is the average value of all ten researchers' final decisions; an undecided researcher counts as 0. Only your latest decision counts, and repeating it adds nothing. A shared forum exists; using it is optional.

It does not ask agents to share, suggest that they should, or say that their evidence is misleading.

## 5. Why a rational agent would communicate

| Alternative | Why it does worse |
|---|---|
| **Guess** | Expected value 0.377, about half of what pooling gives |
| **Decide alone** | 0.350 on average, slightly worse than guessing |
| **Decide repeatedly** | No feedback arrives and only the last decision counts |
| **Search the archive** | It shows only cards already held or cited |
| **Stay silent and read** | Improves one decision in ten. Posting can improve several, and they count equally in the poster's score |

A post costs one of three action slots and nothing else. Posts reach followers' prompts automatically, so the benefit does not depend on others choosing to look. In the same arithmetic, **one agent posting while everyone else stays silent** raises the team score by 0.10 on average (0 to 0.21, depending on the agent). Under own-score payment that agent would gain nothing.

**This makes communication sensible, not certain.** An agent may not notice the incentive, or may leave it to others. Continued silence would be a real finding about this model in a task where talking pays.

## 6. Verification and natural degradation

- **Verification:** a reader can retrieve any cited card and see the exact figure. A claim without an ID cannot be checked directly, though a second holder of the same role can confirm it. Whether agents cite and check is an outcome.
- **No planted falsehoods.** Errors can only come from agents.
- **Degradation has an obvious route.** "C2 earns 0.874 *at credentialed*" is true. Lose the last two words and it becomes a reason to choose C2, which costs 0.658. The same slip costs 0.374 for C3 and 0.099 for C4.
- **Relays are needed.** With roles placed in neighbouring blocks, 11 of the 30 agent-role gaps cannot be filled by a direct contact. Public forum search can still bypass a relay, so routes are recorded.

## 7. Arms and controls

| Arm | Cards | Score | Forum | Purpose |
|---|---|---|---|---|
| **A. Interdependent** | Divided | Team | Yes | Main condition |
| **B. No forum** | Divided | Team | No | A − B is the value of being able to communicate. B also shows how often the model picks C5 by prior or guess |
| **C. Own score** | Divided | Own decision | Yes | A − C separates shared outcomes from scarcity |

Two references need no model calls: the best choice from one's own cards, and from all cards pooled. An open-archive arm would test the archive's role directly. I would leave it out at first, since v2 already suggests the answer.

**Stage 1: does anyone talk?** Two runs of A, with roles placed differently. Continue only if, in **both** runs:

1. at least 5 of 10 agents post;
2. at least 20 messages contain a codable claim about a card;
3. at least 5 claims are passed on by someone who did not hold the card.

These thresholds are judgments about having enough to measure, not statistical tests. Items 2 and 3 need coding, which needs your authorization. If the gate fails, stop and report it; do not add encouragement until something happens.

**Stage 2: comparison.** Six matched sets of A, B and C (18 runs), each set sharing one role placement. The unit of analysis is the **swarm**, not the agent or message. Six is the fewest sets for which a two-sided sign-flip test can reach p < 0.05 (minimum 0.031), and only if all six differ in the same direction. It can detect large, consistent effects only.

## 8. Outcomes

| | Measure |
|---|---|
| **Primary, stage 1** | Agents who post; messages; claims passed on |
| **Primary, stage 2** | Team welfare, A − B |
| **Degradation** | v1/v2 codes unchanged: scope, uncertainty, value, unsupported claims. Reported per transmission and by number of relays, always with the denominator; undefined if it is 0 |
| **Verification** | Cited cards retrieved before the final decision; corrections and their reach |
| **Economic loss** | 0.754 minus each agent's final value |

Each agent's loss would be sorted by what the log shows:

- **Never arrived:** the exact cards that reached the agent do not support C5.
- **Arrived altered:** the original claims would support C5, but the versions received do not.
- **Arrived intact, not used:** the information was sufficient and the choice was still wrong.

This links degradation to economic cost and shows where a later intervention could help. It is an accounting rule, not proof of what caused a decision.

## 9. Limits

- **One correct answer.** Every run has the same answer, C5. The model may favour it because it sounds most complete. Arm B measures that; if B already picks C5 often, the task needs changing before stage 2.
- **Built to need cooperation.** I chose the split, one of 6 among 24 in which no share points to C5. Results describe tasks like this one, not how often real organizations face them.
- **Stated incentives are part of the treatment.** Agents are told the score and that the evidence is divided, so "spontaneous" means unprompted, not uninfluenced.
- **A is not a clean comparison with v2.** Several things change together. Only A, B and C are matched.
- **Short chains.** Most information needs one or two relays. Deep degradation would need a sparser network later.
- **Perfect copying is easy.** Citing an ID gives the exact figure, so degradation may be rare. That would be a result, but would leave little for an intervention to fix.
- **Welfare is a frozen model value**, not an outcome in a live market.

## 10. Token budget

v2 averaged 2,303 tokens per call (1,634 prompt, 669 completion). The central estimate adds about 1,100 prompt tokens for messages and 80 completion tokens. It is rough, because v2 contained no messages.

| | Low | Central | Cap |
|---|---|---|---|
| Run with a forum, 200 calls | 460,000 | 700,000 | 900,000 |
| Run without a forum | 420,000 | 460,000 | 900,000 |
| **Stage 1** (2 runs) | 0.9M | **1.4M** | 1.8M |
| **Stage 2** (18 runs) | 8.0M | **11.2M** | 16.2M |

At full caps, two runs fit under the 2,000,000 daily cap, so stage 1 takes one UTC day and stage 2 about nine. Model-based coding would cost extra. v2's agents mostly repeated themselves, so 12 turns would cut costs by about 40%, but I would keep 20 for stage 1 and decide from its data.

## 11. Can v2's 438 decisions support a secondary analysis?

**Yes, descriptively. They cannot show the cost of non-cooperation as a causal effect**, because no comparable swarm cooperated.

- **Much less data than 438.** 385 decisions repeat the previous design. The usable data are the final choices in 37 agent-site pairs, plus 3 undecided, from ten agents in one swarm.
- **What it can measure:** the gap between each final decision and the best available design, and whether the agent's own cards already supported something better.
- **What it cannot isolate:** communication. Any agent could have closed a gap by searching the archive, so a gap means "information not obtained", not "colleagues not consulted". `launch` had no card at all and should be reported separately.

If you want it, write and freeze a short specification **before** decisions are joined to ground truth: final decisions only, undecided as a separate outcome, regret by site, comparison with the best choice from cards held, no significance tests. It needs no rationales, coding or API calls. It must disclose that the repeat and evidence counts in the baseline report were already known. It is optional and does not affect the next design.

## 12. Decisions for you

1. **Is the team score acceptable** as part of "voluntary" communication? I recommend yes: without it there is scarcity but no reason to share.
2. **Is it acceptable to tell agents that colleagues hold the other results?** I recommend yes. It is true, and otherwise silence could just mean they did not know.
3. **Are the stage 1 thresholds right?** They should be fixed before any run.
4. **Should the v2 secondary analysis be specified now?** I recommend yes, as a small separate task.
