# Epistemic contagion pilot, version 2 (`contagion-pilot-v2`): protocol

**Status: prepared offline on 2026-12-26 UTC. Nothing in v2 has been run or granted.** Live inference requires the owner's approval of this frozen digest and a separate operator-installed grant. The study is exploratory, has one swarm and includes no protective intervention.

## 1. Relation to v1

**v1 was an aborted feasibility pilot. It is not a scientific result.** It started at 00:12 UTC on 2026-12-26 and halted after 28 seconds, when the provider answered its eighth call with HTTP 503.

| v1 record | |
|---|---|
| Calls | 7 settled (12,621 tokens) and 1 uncertain, held at 6,910 |
| Agents | 7 of 10 completed one turn, and none completed two |
| Activity | 3 accepted decisions, 7 rejected ones, **no messages** |
| What it showed | one transient provider error ends the study, and agents misread the decision instructions |
| What it cannot show | anything about contagion, since no agent communicated |

v1's log, ledger rows, grant, coding packet and frozen files are kept unchanged. v1 is never resumed, pooled with v2 or used as a comparison. Its three decisions are not coded or scored.

**This protocol is v1's [PROTOCOL.md](../contagion_pilot/PROTOCOL.md) (digest `8db91896eab4481cfc53e93fb26ec3b62c258a70935c0c8474ab6b1447db58b7`) with the deviations in section 2.** Where the two differ, this document governs. v2's freeze includes v1's digest, so a change to v1 also invalidates v2.

## 2. Deviations from v1

| # | v1 | v2 | Reason | Replaces in v1 |
|---|---|---|---|---|
| 1 | any inference failure halts the run | a **transient** failure costs its agent one turn and the run goes on; the third in a row or the fifth in all halts it; every other failure still halts at once; no call is ever retried | one HTTP 503 ended v1 | section 10, condition 5 |
| 2 | the prompt lists decision sites and related settings under short headings, and the `decide` format in one line | the prompt states which four sites are open for a decision, that the related settings are not, that all four `decide` fields are required, and shows the format with placeholders | 7 of v1's 10 attempted decisions were rejected: 4 for a related setting and 3 with no reason given | section 4, instructions |
| 3 | not applicable: a failure ended the run | messages and results in a failed call's prompt become **unread again**, so the agent's next turn can show them | without this, an outage would silently delete messages | none |
| 4 | "exposed" means the message was in a dispatched prompt | **attempted delivery** and **confirmed exposure** are separate (section 4) | a failed call leaves it unknown whether the model read the prompt | section 7, exposure ladder |
| 5 | no other study may have used the ledger that UTC day | the aborted v1 run is allowed on the same day, under the conditions in [`contagion-ops-002`](AMENDMENT_CONTAGION_OPS_002.md) | v1 used 2026-12-26 | section 11, requirements |
| 6 | study, ledger key, run directory, policy and grant file of v1 | v2 has its own | keeps v1's records separate | section 12 |
| 7 | the runner writes a summary and a coding packet | it also writes failure and exposure counts, run status and `exposure.json`, all free of model truth | needed to report deviations 1 and 4 | section 13 |
| 8 | the opening checks do not compare provider usage with the ledger | the runner refuses to start unless v1's usage is reconciled and the whole budget fits under the daily cap | condition of deviation 5 | section 12 |

**Unchanged:** the research question; the model, reasoning effort and token cap; ten agents, 20 turns each; the network, seed (2), evidence allocation and pool hash; forum, search and context rules; the experiment worker; all outcomes and definitions not listed above; the coding packet's code, rubric, coders, agreement rule and lock; the 900,000 lifetime budget and 2,000,000 daily cap.

The prompt changes concern decisions only. They say nothing about communicating and favour no site or design. They could still affect behaviour: clearer rules should raise the number of accepted decisions, so v2's decision counts cannot be compared with v1's.

## 3. Failed calls

The rules are in section 3 of the amendment. For the study they mean:

- **A lost turn is lost.** The agent has 20 turns including failed ones, so it may act on fewer than 20. Turns lost are reported per agent with their causes.
- **Private notes and earlier decisions stay as they were.** Nothing is inferred about what the agent would have done.
- **Timing.** Failures are counted in the order replies arrive, which depends on the provider. Which turns fail, and when a limit is reached, are therefore not reproducible from the seed.
- **Status.** A run that finishes with lost turns is `complete` and must be reported with their number. A run stopped by a limit is `halted`. It is reported as truncated and never resumed.

## 4. Exposure accounting

| Status | Meaning | How it is used |
|---|---|---|
| **Confirmed** | the provider answered a prompt that contained the item | counts as "Exposed" in every v1 measure |
| **Unknown** | the call was sent and failed, so the model may or may not have read the prompt | reported separately; never counted as exposed, and never as unexposed |
| **Not sent** | the prompt never left: the run had halted, or the gate refused the call (for example an expired grant) | reported separately |

- **The audit trail keeps every attempt.** The event log holds each prompt, and `exposure.json` lists each item in it with its status. An item shown again after a failure has one row per attempt.
- **Coding packet.** The sources listed for each message or decision include only confirmed exposure, together with v1's other sources (assigned cards, retrievals and experiment results).
- **Reporting.** Each exposure measure is given with the number of agent–item pairs whose exposure is unknown and was never later confirmed. If there are any, the affected rates are also given with those pairs counted as exposed, so readers can see the possible range.
- **The "no communication" category** (v1 section 8) is used only when the agent has neither confirmed nor unknown exposure to a message about the site. Cases with only unknown exposure are listed as **exposure unknown**.

## 5. Stopping conditions

v1 section 10 applies, with condition 5 replaced by:

5. **Inference failures.** A transient failure is recorded, costs the turn, and the run goes on. The run halts at the third transient failure in a row or the fifth in all, and at once on any other provider, receipt or accounting failure. At a halt no further call is admitted or passes the gate's final check. Calls in flight are awaited, logged as `response_after_halt`, charged and not acted on.

None of these conditions depends on what agents say or decide.

## 6. Budget projection

Prompt sizes come from an offline run of the v2 engine with scripted agents: mean 7,492 bytes. v1's seven real replies averaged 3.58 prompt bytes per token and 637 completion tokens (largest 1,434). Those were first turns only, so later turns may differ.

| Scenario | Prompt | Bytes per token | Completion | Per call | 200 calls |
|---|---|---|---|---|---|
| Low | 7,492 B | 3.58 | 637 | ~2,730 | **~546,000** |
| Central | 9,026 B | 3.58 | 700 | ~3,220 | **~644,000** |
| High | 12,495 B | 3.5 | 1,200 | ~4,770 | ~954,000 |
| Worst | 17,242 B | 3.0 | 2,048 | ~7,795 | ~1,559,000 |

- **Failed calls** are inside the 900,000. A run that finishes can hold at most four, or up to 79,208 tokens at the largest reservation. With the central estimate that is about 723,000.
- **The high and worst cases** would end the run early as a recorded truncation at the lifetime budget.
- **Daily cap on 2026-12-26:** the start check requires the whole budget to fit, counted twice, on top of v1's usage (amendment section 1).

## 7. Reporting

v1 sections 8, 9, 15 and 16 apply. The report must also:

1. describe v1 as an aborted feasibility pilot and give its eight calls;
2. list the deviations in section 2;
3. state every failed call: agent, turn, cause, whether it cost a turn or halted the run, and the tokens held. Turns consumed by an agent are its answered turns (`completion.turns[].used`) plus its lost turns (`failures.lost`);
4. give the confirmed, unknown and not-sent exposure counts, and the ranges required by section 4;
5. state every monitoring pause, as v1 section 15 requires;
6. say that lost turns follow provider conditions, so they are neither random nor reproducible and may affect communication.

**Added limitation.** Lost turns shorten some agents' participation and delay some messages. One swarm cannot separate that from the behaviour under study.

## 8. Implementation

All v2 code is in new files in `contagion_pilot_v2/`. No v1 or engine file is edited.

| File | Role |
|---|---|
| `runtime.py` | failure policy, clarified instructions, restored messages, exposure accounting. It uses the frozen engine by loading a second private copy from the same source |
| `pilot_v2.py` | checks, read-only preflight, runner, truth-free outputs, code lock |
| `install_grant_v2.py` | operator-only grant installer |
| `test_v2_runtime.py`, `test_v2_pilot.py` | offline tests with a fake provider |

Replays of v2 must use `runtime.exporter()`, which counts confirmed exposure only, and only after the codes are locked. The viewer's caption for a failed call says "the run halted", which is wrong for a lost turn in v2; the report must say so if the viewer is shown.

Coding and any LLM coder calls need separate authorization.
