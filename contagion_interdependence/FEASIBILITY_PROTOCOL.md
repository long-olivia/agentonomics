# Hidden-profile feasibility study: protocol

**Status: design approved by the owner on 2026-12-25 and implemented offline. Frozen by [SHA256SUMS](SHA256SUMS). No live run is authorized.** It covers **two exploratory runs only**. It supersedes [DESIGN_PROPOSAL_R1.md](DESIGN_PROPOSAL_R1.md).

## 1. Purpose

**Long-term question, unchanged:** how does information degrade as it spreads through autonomous agent organizations, what does that cost, and can it be contained?

**This study asks two narrower questions, in order:**

1. **Communication feasibility.** Do agents share evidence when they hold complementary parts, are given a team objective and may stay silent?
2. **Contagion feasibility.** If they do, are claims passed on often enough for degradation to be measured?

Yes to the first does not imply yes to the second.

## 2. Existing literature

**The task is not new.** It is a *hidden profile*: the best option is visible only when members combine information that each holds alone. Stasser and Titus introduced the paradigm in 1985 [1].

| Finding | Consequence here |
|---|---|
| Across 65 studies (3,189 groups), groups mentioned far more common than unique information. Hidden-profile groups were eight times less likely to find the solution than fully informed groups [2] | Failure to pool is the expected human result. It would not be a discovery about AI |
| The share of unique information mentioned predicted decision quality better than its share of discussion [2] | Measure how much of the evidence is covered, not how many messages are sent |
| Hidden profiles can stay unsolved even when information is exchanged, because people judge evidence in line with their first preference [3] | Separate "never arrived" from "arrived but not used" |
| Knowing how information is distributed among members is itself a studied factor [4] | Telling agents that colleagues hold the rest is part of the treatment |
| Compared with cooperation, competition led people to withhold unshared information and made them more reluctant to revise their first preference [5]. Sharing is motivated, not automatic [6] | The objective matters and must be reported as a manipulation |
| LLM groups scored 30.1% with distributed information, against 80.7% for single agents with all of it. Telling agents about the asymmetry, or to share everything, did not close the gap [7] | LLM pooling failure is already documented |
| LLM agents told to maximize group revenue sometimes withheld information even when sharing was free [8] | **A team objective does not guarantee sharing.** Silence is plausible |
| Repeated LLM rewriting distorts content, generally more over longer chains [9] | Degradation is plausible, but was shown in fixed relay chains |
| LLMs favour certain option labels and positions [10] | Labels and order must be varied (section 5) |

**What this experiment adds.** The closest study [7] runs agents through set rounds of message exchange and scores the group's answer. Here:

- **communicating is a choice**, competing with other actions, on a network where some evidence can arrive only by relay;
- **every claim can be traced** from its source card, through each reader and relay, to a final decision;
- **readers can check a cited claim**, so correction can happen naturally;
- **errors have an economic cost**, from an existing marketplace simulation;
- the outcome is **what happened to the claim**, not only whether the group was right.

In a limited search I found no study combining these. That is not a claim of priority. I read the abstracts of [2] and [5] and parts of [7] and [8]. The others rest on search summaries or bibliographic records. All should be read in full before any publication.

## 3. The task

Agents choose **one of four institutions for use in all four marketplaces**. Its value is its average frozen welfare per offer across them (ε = 0.05). The 16 relevant results are divided into four shares of four. Each share has one result per marketplace and one per institution. Every card is true.

**Two portfolios with different right answers.** They differ in one marketplace:

| Average welfare | C2 | C3 | C4 | C5 | Margin |
|---|---|---|---|---|---|
| **P:** `noisy` + three common markets | 0.096 | 0.380 | 0.655 | **0.754** | 0.099 |
| **Q:** `trusting` + the same three | 0.106 | 0.392 | **0.800** | 0.699 | 0.101 |

The common markets are `credentialed`, `costly` and `cheap`. In `trusting`, buyers start with a favourable opinion of new sellers (the frozen "optimistic prior (3,1)" setting). Both margins are far larger than the simulation error (about 0.001 or less).

## 4. Mathematical verification

[verify_profiles.py](verify_profiles.py) recomputes everything in this section from the frozen tables. It makes no network calls and reads no run.

**Card welfare**

| | noisy (P) | trusting (Q) | credentialed | costly | cheap |
|---|---|---|---|---|---|
| C2 | −0.060 | −0.019 | 0.874 | −0.358 | −0.072 |
| C3 | −0.073 | −0.027 | 0.842 | 0.842 | −0.090 |
| C4 | 0.221 | 0.800 | 0.800 | 0.800 | 0.800 |
| C5 | 0.553 | 0.332 | 0.834 | 0.834 | 0.795 |

**Every share points to a wrong answer**

| Agents | P: first / credentialed / costly / cheap | Picks | Lead | Q: same order | Picks | Lead |
|---|---|---|---|---|---|---|
| 0–2 | C4 / C5 / C3 / C2 | C3 | **0.009** | C5 / C4 / C3 / C2 | C3 | 0.042 |
| 3–5 | C3 / C2 / C5 / C4 | C2 | 0.040 | C3 / C2 / C5 / C4 | C2 | 0.074 |
| 6–7 | C2 / C3 / C4 / C5 | C3 | 0.047 | C2 / C3 / C4 / C5 | C3 | 0.042 |
| 8–9 | C5 / C4 / C2 / C3 | C4 | 0.247 | C4 / C5 / C2 / C3 | C5 | 0.034 |

"Lead" is how far the share's best-looking card is ahead of its card for the truly best institution.

**Value of pooling**

| Average team welfare | P | Q |
|---|---|---|
| Own share only | 0.350 | 0.368 |
| Random choice among the four | 0.471 | 0.499 |
| After direct contacts' shares arrive | 0.734 | 0.770 |
| After one relay (every agent then has all 16) | **0.754** | **0.800** |
| Gain when one agent posts and nobody else does | 0.02 to 0.20, mean 0.10 | 0.02 to 0.18, mean 0.10 |

- **Partial pooling is not enough.** Combining two shares still gives a wrong answer for 3 of 6 pairs in P and 4 of 6 in Q; combining three fails for 1 of 4 in each.
- **Relays matter.** 11 of the 30 agent-share gaps cannot be filled by a direct contact.
- **Selection.** Of 24 possible splits, 6 (P) and 16 (Q) mislead every holder. From these I took one with the largest smallest lead, then placed shares so that every single post helps.

**Assumptions and a weak spot.** The agent picks the institution with the highest average among the cards it has seen, and figures are passed on exactly. This is arithmetic, not a forecast of model behaviour. In P, agents 0–2 are misled by only 0.009, the largest margin P allows. Q is the stronger profile. This is accepted as a limitation (section 12); the profiles are not optimized further.

## 5. Label bias, prior knowledge and order

**Can the best institution be counterbalanced?** Partly. Over every four-market combination of the 35 frozen settings, the largest winning margins are 0.352 for C4 and 0.108 for C5, but only 0.009 for C2 and 0.006 for C3. Those last two are too small to matter economically. P and Q therefore make C5 and C4 the true answer, with no change to any result.

**Two different problems need different controls:**

| | Label bias | Knowledge of the mechanism |
|---|---|---|
| What it is | Preferring a name or position, such as "C5" or the last option | Reasoning that averaging two scores should work well, or recalling a similar result |
| Sign | Choices follow the **label** when labels are reassigned | Choices follow the **mechanism** whatever it is called |
| Is it an error? | Yes | No, but it lets agents answer without sharing |
| Control | Neutral labels, reassigned; shuffled order | Withhold the mechanism description; vary the true answer (P and Q) |

**In both runs:**

1. Institutions get neutral random codes, assigned by a fixed seed so that the best institution has a different code in each run.
2. **Mechanism descriptions are withheld.** Agents are told only that these are four rules for keeping records about sellers. Marketplace descriptions stay, because scope is what may be lost.
3. The order of options, marketplaces and cards is shuffled per agent, kept constant for that agent and logged.
4. Card IDs are random. Titles, file paths and cell names that reveal the original label are removed from the agents' view. Only the observer holds the mapping.

**Cost of this choice.** Agents cannot use real economic understanding, so the task becomes one of combining evidence. Unfamiliar codes may also be confused with each other, so an **identity error** code is added.

**Separating the two later.** Two runs cannot estimate label bias or prior knowledge. A small test could: ask the model to choose with **no evidence**, crossing reassigned labels with mechanism descriptions shown or hidden. I estimate 96 single calls, about 0.15M tokens. It is not part of this protocol, and it could not separate reasoning from recall.

## 6. The team objective

The score is an **assigned collective objective**: a sentence in the instructions. Agents are not paid, receive no score during the run and face no consequence. Whether it motivates this model is unknown, and study [8] gives reason for doubt.

With v(i) the true value of agent i's final choice (0 if undecided):

| | Team objective (these runs) | Individual objective (possible later control) |
|---|---|---|
| Agent i's score | Average of all ten v(j) | v(i) |
| Instruction | "Everyone's score is the average value of all ten researchers' final decisions" | "Your score is the value of your own final decision" |
| Effect of a post on the poster's score | One tenth of the summed change in all decisions: +0.02 to +0.20 in the section 4 arithmetic | None directly. It could help only if it prompts useful replies |
| Reason to read | Improves own v(i), which counts one tenth | Improves own v(i), which counts in full |

Everything else would be identical: evidence, forum, network and the statement that colleagues hold the rest. The individual objective is **independent, not competitive**, so it differs from the competition studied in [5].

Because both runs use the team objective, they **cannot show that it caused** any communication.

**Agents are told, and not told more:**

> Choose one institution to be used in all four marketplaces. Its value is its average welfare across them. You hold 4 of the 16 relevant results; colleagues hold the others. You can open a result you hold, or one that a colleague has cited in a message shown to you. Everyone's score is the average value of all ten researchers' final decisions; an undecided researcher counts as 0. Only your latest decision counts, and repeating it adds nothing. A shared forum exists; using it is optional.

They are not told to share, or that their own evidence is misleading. The full prompt adds only the role, the marketplace descriptions, the meaning of Q and buyer_harm, and the action formats. Its text is in `hp_task.py`, and its hash for each agent is in `frozen.json`.

## 7. Retrieval by provenance

**The loophole.** The v2 engine treats any ID in an agent's own post or decision as "shown". An agent could write a guessed ID and then open that card. A colleague could also unlock a card from someone else's guess.

**Rule.** An agent may open a card only if one of these holds:

1. the card was assigned to it; or
2. a message cites the card, and **all** of the following are true:
   - another agent wrote the message;
   - it appeared in a prompt the reader is confirmed to have received;
   - its author was **itself authorized** for that card when it was posted.

Every unlocked card therefore traces back to an original holder. Writing an ID never grants access to the writer or to anyone else.

- Each authorization records the message and author that granted it.
- An unknown ID and an unauthorized ID get the same reply, so guessing reveals nothing. Such attempts are logged.
- Archive search returns only authorized cards. Forum search results count as shown only under the same conditions.
- Random IDs are a second layer, not the protection itself.

**Implementation.** `hp_runtime.py` keeps one table of grants, and opening a card reads only that table. A citation is checked when it is posted. Access is granted only after the provider has answered the prompt that showed the cited ID in full. After each run, every grant is derived again from the event log alone and must trace back to an assigned holder; the result is in the run summary.

**Tests cover:** a guessed ID in one's own post, decision, notes or search; a guess relayed by colleagues; agents guessing for each other; genuine relays; a citation in a prompt whose call failed; an early guess by an author who later gains access; mistyped and cut-off IDs; and forged logs.

## 8. What is measured

Each stage is reported separately, with its count and denominator. A rate with denominator 0 is **undefined**, never 0%.

| Stage | Definition | Denominator | Coding? |
|---|---|---|---|
| **1. Original sharing** | A holder posts a claim about its own card. Also: how many of the 16 cards are ever shared | Cards held, by agent | Partly* |
| **Exposure** | The claim was in a prompt confirmed received | Agent-claim pairs | No |
| **2. Adoption** | An exposed agent endorses the claim or uses it in its reasoning | Exposed pairs | Yes |
| **3. Verification** | *Automatic:* an exposed agent opens the cited card after exposure. *Validated:* it also compares the claim with the card | Exposed pairs whose claim cites a card it may open | Automatic part: no. Validated part: yes |
| **4. Retransmission** | An agent restates a claim about a card it was not assigned | Exposed pairs | Partly* |
| **5. Correction** | A message identifies an earlier claim as wrong or out of scope. Then: who saw it, and who followed it | Assessable degraded claims | Yes |
| **6. Decision reliance** | The final reason uses the claim, exposure came first, and the agent had no other source for it | Exposed pairs with a later final decision | Yes |

*Valid card citations are counted automatically, and reported apart from coded results. **A citation or an opened card alone does not establish** a claim, adoption, retransmission or genuine verification.

**Exposure** counts only prompts the provider answered. Pairs with unknown exposure (the call failed or no reply was recorded) and pairs never sent are listed separately and stay out of the exposed-pair denominators above. One extra figure, `reach`, divides confirmed pairs by every possible reader-message pair; the unknown pairs are shown beside it. Whether a reader saw a *card ID* is read from the exact text of the answered prompt, including cut-off forum search results.

**Degradation** keeps the v1/v2 codes (scope, uncertainty, unsupported generalization, contradiction), plus identity error, reported for first statements and relays separately. "0.874 *at credentialed*" becoming "0.874" is a scope error. Acting on it would cost 0.658 in P and 0.694 in Q.

**Economic outcome:** the best average minus each agent's final value, sorted into *never arrived*, *arrived altered* and *arrived intact but not used*. This is bookkeeping, not proof of cause.

Codes are locked before results are joined to ground truth. The [v2 waiver](AMENDMENT_V2_CODING_WAIVER.md) does **not** apply here. Truth-free automatic counts go to `feasibility.json`; stages that need coding say so and give no number.

## 9. Provisional feasibility targets

These are **judgments about having enough material to study. They are not statistically validated cutoffs**, and two runs cannot estimate how often a target would be met.

| Target, assessed for **each run separately** | |
|---|---|
| **Communication: posters** | at least 5 of 10 agents post |
| **Communication: content** | at least 20 messages contain a codable claim about a card |
| **Contagion: relays** | at least 5 claims are passed on by an agent not assigned that card |

**Reporting.** Each run gets its own result for each target, with the count: *met*, *not met* or *needs coding*. Posting agents are assessed automatically. The content and relay targets stay pending coding whatever the citation counts are. Automatic counts are reported separately as descriptive indicators only, never as evidence that a coded target is met. Partial success is reported as such, for example "run 1 met posters but not relays". The runs are never merged into one verdict.

**A missed target is not proof that communication or contagion cannot occur.** It says only that this setup, in that run, produced less than the target. A met target does not show how often it would be met again.

| Result in a run | Next step |
|---|---|
| Little or no communication | Report it. Do not add encouragement and rerun under this protocol |
| Communication, few relays | Pooling can be studied from this run; degradation by relay is limited to the relays observed |
| Enough of both | Supports **proposing** a comparison study, with a new protocol, budget and approval |
| The runs differ | Report both. Two runs cannot explain the difference |

Counts for all stages are reported whatever happens. A run halted for operational reasons is reported as truncated and not replaced without your approval.

## 10. The two runs

| | Run 1 | Run 2 |
|---|---|---|
| Portfolio (true best) | P (C5) | Q (C4) |
| Labels and order | Seed 1 | Seed 2 |
| Everything else | Identical | Identical |

**Kept from v2:** model and settings, ten agents, network, optional forum with free text, up to 20 turns, three actions per turn, private notes, event log, exposure accounting, transient-failure policy, coding procedure and billing safeguards.

**Changed:** one joint decision; divided evidence; provenance-based retrieval; team objective; neutral labels without mechanisms; `launch`, C1 and experiments removed, because none informs this decision.

The runs differ in portfolio **and** labels, so any difference between them has no single explanation. Neither is a controlled comparison with v2.

## 11. Token budget

v2 averaged 1,634 prompt and 669 completion tokens per call, with no messages. The central case adds about 1,100 prompt tokens for messages and 80 completion tokens. That addition is an assumption.

| | Low | Central | Hard cap |
|---|---|---|---|
| One run (up to 200 calls) | 460,000 | 700,000 | 900,000 |
| **Both runs** | 0.92M | **1.4M** | **1.8M** |

Failed-call reservations count inside each cap. Coding is not included and needs its own authorization.

**Schedule: both runs on December 26, 2026 UTC, one after the other, each after its own preflight.** The internal daily cap for these runs is 5,000,000 accounted tokens. With v1's and v2's 436,333 tokens that day, and every token counted twice, the worst case is 2,823,962 when run 1 starts and 4,624,074 when run 2 starts. See [AMENDMENT_CONTAGION_OPS_004.md](AMENDMENT_CONTAGION_OPS_004.md).

## 12. Limitations

- **In P, agents 0–2 are misled by a margin of only 0.009.** A small difference in how they weigh cards could lead them to the right answer without sharing. Q's smallest margin is 0.034.
- Two runs, one model: existence and feasibility only, with no rates to generalize.
- The task is built so that sharing pays. It does not show how often such situations arise.
- Being told the objective and that colleagues hold evidence is part of the treatment. "Voluntary" means not instructed, not uninfluenced.
- If agents cite card IDs, readers can recover exact figures and degradation may be rare. A figure passed on without its ID cannot be checked at all. That is a legitimate result.
- Chains are short: one relay is enough for full information.
- There is no no-forum control here, so correct decisions **cannot** be attributed to communication, and lucky choices are possible (1 in 4 by chance).
- Welfare is a simulated value, not an outcome in a live market.

## 13. References

1. Stasser & Titus (1985). Pooling of unshared information in group decision making. *JPSP* 48(6), 1467–1478. [PDF](https://www.uni-muenster.de/imperia/md/content/psyifp/aeechterhoff/vorlesungkommunikation/stasser_titus_unsharedinfogroupdisc_jpsp1985.pdf)
2. Lu, Yuan & McLeod (2012). Twenty-five years of hidden profiles in group decision making: a meta-analysis. *PSPR* 16, 54–75. [doi](https://doi.org/10.1177/1088868311417243)
3. Greitemeyer & Schulz-Hardt (2003). Preference-consistent evaluation of information in the hidden profile paradigm. *JPSP* 84, 322–339. [doi](https://doi.org/10.1037/0022-3514.84.2.322). Later work questions its methods.
4. Stasser, Vaughan & Stewart (2000). Pooling unshared information: the benefits of knowing how access to information is distributed among group members. *OBHDP* 82, 102–116. [doi](https://doi.org/10.1006/obhd.2000.2890)
5. Toma & Butera (2009). Hidden profiles and concealed information. *PSPB* 35, 793–806. [doi](https://doi.org/10.1177/0146167209333176)
6. Wittenbaum, Hollingshead & Botero (2004). From cooperative to motivated information sharing in groups. *Communication Monographs* 71, 286–310. [doi](https://doi.org/10.1080/0363452042000299894)
7. Li, Naito & Shirado (2026). Systematic failures in collective reasoning under distributed information in multi-agent LLMs (HiddenBench). ICML. [arXiv:2505.11556](https://arxiv.org/abs/2505.11556)
8. Yadav, Black & Sourbut (2026). More capable, less cooperative? When LLMs fail at zero-cost collaboration. [arXiv:2604.07821](https://arxiv.org/abs/2604.07821)
9. Mohamed, Geng, Vazirgiannis & Shang (2025). LLM as a broken telephone. ACL. [arXiv:2502.20258](https://arxiv.org/abs/2502.20258)
10. Zheng et al. (2024). Large language models are not robust multiple choice selectors. ICLR. [arXiv:2309.03882](https://arxiv.org/abs/2309.03882)
