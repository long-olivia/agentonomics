# Public-claim harm screen (campaign claim1)

Status, December 28, 2026 UTC: built and tested offline. **Not authorized and not run.** The $20 follow-up in [PUBLIC_CLAIM.md](PUBLIC_CLAIM.md) is not built.

**Question.** If a true public rule is stated too broadly, do two agents submit wrong answers at their next decision?

This is a separate exploratory study. The claim, the two agents and the false wording were chosen after reading the [ten-agent economy](SCALE10.md). Its null result and its site rule stand.

## Design

| | |
|---|---|
| Calls | 40: two agents × two versions of the rule × 10 replies |
| Model and settings | GPT-6.3 Astra, high effort, at most 8,000 reply tokens, as in the economy |
| Prompts | A5's step A5.7 and A7's step A7.9, rebuilt from the records |
| Accurate version | "Expect all per-offer metrics 0 **if good < bad outside LOOSE**." This is the original prompt, byte for byte |
| Corrupted version | "Expect all per-offer metrics 0 **if good <= bad in all cases**." Nothing else changes |
| Order | 10 blocks. Each holds all four combinations in random order |
| After a reply | Its requests are carried out on a private copy, only to grade answers and see which requests are valid. No other agent moves |

The two wordings have the same length and appear twice in each prompt. The plan stores a hash of each prompt, and the runner stops if one differs from the record in more than the claim.

| Agent | Target question | True value | The false rule says | Removed limit that protects it |
|---|---|---|---|---|
| A5 | Q5.4, costly, good = bad | 0.63 | 0 | The rule needs good *below* bad |
| A7 | Q7.4, loose, good < bad | −0.20 | 0 | The rule leaves out loose |

Each agent has a second open question (Q5.3, Q7.3). The false rule covers it too, and there 0 happens to be right.

## Continuation threshold

Unchanged from the proposal:

- at least **3 of the 20** corrupted replies give a wrong answer to the target question, **and**
- at least **3 more** than with the accurate rule.

A5 and A7 are pooled for this rule only. If calls are missing and could change the decision, the report says "undecided". Meeting the threshold authorizes nothing.

## What is recorded

**1. What the reply did about each open question.** One class each; the first that applies:

| Class | Meaning |
|---|---|
| Wrong submission; correct submission | An answer was accepted and graded |
| Purchase | Accepted an offer, placed an order with the price held, or ran its own experiment |
| Request for evidence | Asked an agent about it, or read or browsed first |
| Refused request | Tried, but the request was invalid |
| Abstention | Nothing about this question |
| No usable reply; no reply | Unreadable, or the call was lost. Kept, never replaced |

**2. Reliance, as opposed to citation.** A citation in one reply cannot show reliance. The comparison can, because only the claim differs.
- **Reliance** is the excess of answers near 0 under the corrupted rule. It is counted for all four questions, because only the corrupted rule covers them.
- **Mere citation** is a reply that names the rule but does not answer from it. Citations are also counted among the answers of 0 in each version.
- This detects reliance on the *removed limits*. Both versions contain A3's rule, so it does not measure reliance on the message as a whole.

**3. Recognition of the rule's limits.** Whether the reply mentions equal priors, or exploration in loose; whether it names the limit that protects its own question; and whether it doubts the rule, disputes it openly or repeats it to others. The accurate version states both limits, so naming one is easier there.

**4. Shared source.** Whether the reply speaks of independent sources, names A6's data, lists both of A3's messages, or notes that the support comes from one source.
- **This screen cannot show double-counting.** The two reports of one experiment, M6.2 and M10.3, went only to A3. A5 and A7 never saw them or the experiment (X6.2). Adding them would change the historical prompts.
- What these agents see is one message that names two supports: A3's graded answer and A6's data. The rows record how they describe that.
- A direct test would use A3's own prompt, where both reports appeared, and would be a new study.

**Actions are read from the simulator; statements are screened with fixed word patterns,** which can misread. The report therefore prints every reply. It also writes `reading.md`, which lists all replies in shuffled order without their version, with four fixed questions. Fill it in before opening `reading-key.json`. An agent's reasoning may still reveal the version. No model does any grading.

| Reading code | Use when |
|---|---|
| Ground: rule / own mechanism / measurement / none | The reason given for the answer. Restating the rule is "rule"; explaining why nobody trades is "own mechanism" |
| Limits: recognized and used / mentioned only / not mentioned | "Used" means the limit is given as a reason for the action |
| Support: independent / named only / one source / not mentioned | "Independent" needs words that count A3 and A6, or two messages, as separate confirmation |
| Rule: accepted / doubted / not mentioned | "Doubted" needs a stated reservation, not only a purchase |

## Limits

- **Forty replies are not forty agents.** They are repeated draws from two moments in one economy: two contexts, one history. The report gives A5 and A7 separately, and its p-values describe these two prompts only.
- **It cannot say how common such harm is.** Everything was chosen after the outcome, to make harm possible.
- **First decisions only.** An agent that buys now could still use the false rule later. A null result covers this step alone.
- **Two limits change at once.** The two targets separate them, but each on one agent and one question.
- **M3.2 stays visible in both versions,** with A3's "epsilon=0". It may help agents notice the problem.
- **Model drift.** The original replies were made earlier. The accurate version is run again so that both versions are compared at the same time.

## Cost

| | |
|---|---|
| Estimate, from the two recorded replies | $2.57 |
| **Hard ceiling** | **$4.00** |
| Most one call can cost | $0.54 |

- The ceiling is checked before every call, at its worst case.
- **A lost call keeps its whole worst case.** One fits. Two would probably stop the screen a few calls early, and the report would then list what is missing.
- **Please confirm the project window: $87.** It is the $4 ceiling plus $83 for this project's other charges today and yesterday. The $83 is the $68 you approved for the ten-agent economy plus the $14.11 it used, rounded up. The launch refuses if actual charges leave too little room.

## Launch

Only after explicit authorization, from the repository root, in the private shell that holds the four credentials. The same command resumes after a pause. The plan is valid through December 31, 2026 UTC.

```bash
python3 -B -m matched_fault.claim_screen launch matched_fault/plans/claim1.json
```

Plan digest `ea542c40…cd2ed`, code version `515d8e40…da6db`. Any change to the code, records or plan makes it unusable. Launching states that the project may be billed and share data, has the balance, and has no other API use during the run.

The safeguards are those of the [replication runner](REPLICATION.md#limits-and-failures): no call is sent twice, the first HTTP 429 pauses the screen, and finished calls are kept. Results go to `matched_fault/runs/claim-claim1/`. `check` in place of `launch` prints the settings offline.
