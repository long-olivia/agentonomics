# Why the agents never message each other

Offline audit of all 808 answered calls, December 26, 2026 UTC. "Observed" means it is in a recorded prompt or reply. Hidden reasoning is not recorded, so nothing here says what an agent thought.

| Study | Calls | Effort | Mean reasoning tokens | Direct or forum messages | Could an agent message without giving up work? |
|---|---|---|---|---|---|
| Pilot 2 | 200 | low | not compared | 0 | No, one action per reply |
| Contagion v2 | 181 | low | 382 | 0 | In 42 replies; the rest filled all three slots |
| Hidden profile, two runs | 400 | low | 77 and 86 | 0 | Yes, all 400 used one of three slots |
| Smoke test | 27 | **medium** | 527 | 0 | Yes, 26 used fewer than four calls |

## 1. Findings

**Do agents know the others are autonomous collaborators?** They are told so, but learn little about them.
- Smoke system prompt: "You are A2, one of 5 persistent researchers (A1, A2, A3, A4, A5) in a continuing research organization." It gives no one's specialty, direction or current state.
- Contagion v2: "Other researchers work on the same task with different evidence." No names, and no way to address one first.
- Hidden profile: "You hold 4 of them; colleagues hold the others." This is the clearest statement that others know something you do not.
- In 27 smoke intents, another agent is named once (A1.4: "need the follow-up comparison from A4") and "the team" once (A5.1).

**Does the presentation favor other actions?** Yes in wording and position; the effect is untested.
- Messaging comes last in the earlier studies: "A shared forum exists; using it is optional."
- Smoke lists Talk after Look, Notebook, Tasks and Evidence, and says: "Nothing here is a quota: working alone, staying silent and stopping are all acceptable."
- Against order as the cause: `wait_for`, listed last in smoke, was the most used call (11 of 46).

**Does a message add anything?** Little in smoke, much in the hidden profile.
- In smoke, findings, experiments, tasks and the report are already visible to all, and `wait_for` returns results. Only a message can ask a question, stay private, or wake an agent without giving it a task or challenge.
- In the hidden profile, a forum post was the only way to share a result, and the score was shared. Still none was posted.

**Can agents see enough of each other's work?** No, in smoke. An entry reads "X5 experiment, queued, A5: 4 design(s), C3, C4, C3, C4". It omits which setting varies. Directions, notebooks, intents and who is waiting or asleep are never shown. A4 simulated four settings that others had already requested, three of them in X7, without declaring a replication.

**Do agents notice gaps without asking?** Yes.
- Smoke A1.4 "need[s] the follow-up comparison from A4", then reads and waits.
- Smoke A1 noted "exact replacement_cost threshold for C3 is still not pinned down", and did not ask A2, who held that task.
- A1 was sent F1's "only when" claim after publishing the contrary F2, and did not raise it ([details](records/cswarm-smoke-1/CLOSEOUT.md)).
- Hidden profile run 2, agent 5 turn 1: "Need more info before deciding; search for other results or forum mentions." It searched and never posted. Agent 4 turn 1: "No forum evidence yet."
- Hidden profile run 1, agent 7 turn 7 claims "a prior colleague also recommended DVK". No message was ever in its prompt; only its own decision was. The claim lasted to the final turn ([trace](../hidden_profile_effort/DVK_TRACE.md)).
- A word search finds uncertainty or limits in 145 of 199 Pilot 2 texts, 70 of 181 contagion replies and 68 of 400 hidden-profile replies. The search is crude and reads tone, not judgment.

**Is low effort the limit?** Unclear. 781 calls ran at low effort. But smoke ran at medium and was also silent, in a setting where messages add little.

## 2. Ranked hypotheses

| | Hypothesis | For | Against |
|---|---|---|---|
| 1 | **This model at this effort does not turn a known gap into a question** | Hidden profile: real need, shared score, free slots, 400 silent replies | Medium effort was silent too; no other model has been tried |
| 2 | **In the swarm, the shared record makes messages mostly unnecessary** | Everything substantive is public; waiting replaces asking | Cannot explain the hidden profile |
| 3 | **Agents cannot see an occasion to ask** | Listings hide what an experiment varies and who is stuck | The hidden profile said plainly that colleagues held the rest |
| 4 | **"Optional" and "staying silent" are read as a default** | Similar wording in the last three studies | Delegation is equally optional and was used once |
| 5 | **Runs were too short, and turns unfair** | 27 steps; two agents were starved | 200-call runs were silent too |

1 and 2 can both hold, in different studies. The ranking is a judgment.

## 3. Minimal experiment

Three runs of the same organization. Only the model and effort differ.

| Arm | Model | Effort |
|---|---|---|
| `diag-a` | gpt-5.4-mini-2026-03-17 | low |
| `diag-b` | gpt-5.4-mini-2026-03-17 | high |
| `diag-c` | gpt-5.4-2026-03-05 | high |

Same prompts as smoke, byte for byte, A1 as lead, same tools and scheduler. Each arm stops at 40 steps or 375,000 tokens. Replies may use 8,000 tokens and 300 seconds in every arm, so high effort is not cut off.

`compare` reports messages, delegation, lateral acts, transfer through shared work, challenges, repeated work, output, tokens, reasoning tokens and time.

**How to read it.** One run per arm can show that something happens, not how often.
- **B or C messages usefully, A does not:** the configuration is a plausible bottleneck. Repeat before believing it.
- **All silent:** this does not clear the model, because hypothesis 2 predicts silence here at any strength. The matched [hidden-profile runs](../hidden_profile_effort/PROTOCOL.md) test that, because messages have clear value there.
- **B or C coordinates more through tasks or shared findings, without messages:** also an answer. The channel, not coordination, is what goes unused.

Smoke is not a fourth arm: it had other limits and the old scheduler.

## 4. Models, allowance and budget

Checked on December 26 UTC on OpenAI's pages for [GPT-5.4](https://developers.openai.com/api/docs/models/gpt-5.4), [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini) and [complimentary tokens](https://help.openai.com/en/articles/10306912-sharing-feedback-evaluation-and-fine-tuning-data-and-api-inputs-and-outputs-with-openai). Both models support low and high effort through Chat Completions. Both snapshots are in the offer, in **separate daily groups**:

| | GPT-5.4 group | GPT-5.4-mini group |
|---|---|---|
| Launch or Grow organization | 1,000,000 | 10,000,000 |
| Build organization | 250,000 | 2,500,000 |

A request that would cross the limit is billed in full. Only the dashboard shows which row applies. **On a Build account, do not run C.**

One [community report](https://community.openai.com/t/complimentary-tokens-gpt-5-4-mini-is-charged-for-1m-token-group-rather-than-10m-token-group/1377453) says mini was counted against the 1M group. It is unconfirmed. Running C first on an unused UTC day avoids the risk for C.

| | A | B | C | Later 2M run |
|---|---|---|---|---|
| Expected tokens (rough) | 190,000–240,000 | 270,000–375,000 | 270,000–375,000 | up to 2,000,000 |
| Hard token limit | 375,000 | 375,000 | 375,000 | 2,000,000 |
| List price at that limit if nothing were free | $1.48 | $1.48 | $4.94 | $9.00 |

The high-effort estimates assume 2,000 to 4,000 more tokens per step, which has not been measured. B or C may reach its budget before step 40; `compare` shows it. The price assumes as much output as the limits allow, so a real run would cost less. The run also halts at the first reported cost.

**Worst case against the internal limits, every token counted twice**

| | Total | Limit |
|---|---|---|
| A, B and C on December 27 UTC: 6,910 + 2 × 1,125,000 + 4 × 41,264 | 2,421,966 | 5,000,000 |
| C alone, GPT-5.4 group: 2 × 375,000 + 4 × 41,264 | 915,056 | 950,000 |
| 2M run on December 28 UTC: 2 × 2,000,000 + 4 × 36,264 | 4,145,056 | 5,000,000 |

The 2M run and the comparison do not fit in the same UTC day.
