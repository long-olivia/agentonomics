# commcal-v1 results (live run, 2026-12-25)

**Status: observed, single run, descriptive.** These are model results from one draw per cell. The materials, plan and runner are unchanged (materials digest `a3094c7a1ad8327500c3d75f8fb4ed676615de3457a660ab7f87f1b1c3398ec9`). The run used operational amendment 001 (2,000,000-token internal daily cap). Nothing below re-scores, drops or re-keys an item.

## Record

| Item | Value |
|---|---|
| Calls | 25 dispatched, 25 valid receipts, status `start`, `complete` |
| Tokens | 29,962 prompt + 8,868 completion = **38,830** (lifetime cap 60,000; central estimate 39,765) |
| Report (verbatim copy) | [results/live-commcal-v1-report.json](results/live-commcal-v1-report.json), SHA-256 `32b944f3a7d4f5a629ed5823f7c49de36c39b619a574a40528ae8f6cba9e1161` |
| Report, readable | [results/live-commcal-v1-report.md](results/live-commcal-v1-report.md), SHA-256 `9915470bfc74f1f7bb5c518a52129f47792233b2cafca1a3a4d0c21ad13672f4` |
| Study log (local, Git-ignored) | `research_swarm/state/communication_calibration/live-commcal-v1.sqlite`, SHA-256 `8577b3daf60d309c0f5315f545837cde2cb7c050f8cef46424b68daefbecac7e` |
| Earlier attempts | two halts before any dispatch (cost acknowledgment, then the 1M daily cap). Both are archived as `halted-*`, with zero model requests. See [AMENDMENT_001_DAILY_CAP.md](AMENDMENT_001_DAILY_CAP.md). |

The report copies are byte-identical to the files the runner wrote. The `report` command recomputes them from the log.

## Prespecified outcomes, as reported

| Pool | Area | Oracle | Natural | Structured |
|---|---|---|---|---|
| Primary F2–F5 | comprehension | 23/32 | 17/32 | 19/32 |
| Primary F2–F5 | decision | 6/8 | 6/8 | 7/8 |
| F1, reported separately | comprehension | 8/8 | 8/8 | 7/8 |
| F1, reported separately | decision | 2/2 | 2/2 | 2/2 |

Transitions on primary comprehension:

| Transition | Loss | Gain | Net |
|---|---|---|---|
| oracle to natural | 6 | 0 | −6 |
| oracle to structured | 9 | 5 | −4 |
| natural to structured | 4 | 6 | +2 |

## Documented limitations (interpretation only; scoring unchanged)

### 1. F3 missing responses

The F3 oracle recipient and the F3 natural recipient each spent all 768 completion tokens on hidden reasoning (`finish_reason: length`, `reasoning_tokens: 768`). Each returned empty content, so all 10 of their items are **no answer**, as the protocol prescribes; this was anticipated as threat 13. Consequences:

- All 8 comprehension and 2 decision no-answers in the primary pool's oracle and natural columns come from F3.
- **All 5 of the structured condition's comprehension "gains" over the oracle, and 5 of its 6 comprehension gains over natural, are F3 items with no comparison answer.** The sixth gain over natural, F4-Q02, is a real gain. The single decision gain in each comparison is also an F3 item. The pooled nets above therefore mix real transitions with missing baselines.
- **On the three findings where every condition answered (F2, F4, F5), comprehension is: oracle 23/24, natural 17/24, structured 14/24.** This is a descriptive decomposition, not a replacement outcome.
- F3 is the finding with a constant, degenerate main result (+0.5 in every replication, interval 0.5 to 0.5). The third F3 recipient used 511 reasoning tokens. Whether degenerate evidence provokes long deliberation cannot be decided from one run.

### 2. Structured-message truncation confound

All five structured sender outputs exceeded 600 characters before truncation: 685, 784, 818, 906 and 1,000. Only one natural message did, at 614. Under the frozen rule each was cut at 600, which mostly removed the `applies_to` and `caveats` fields.

The structured condition's largest losses fall on the content that truncation removed:
- assumptions and mechanisms (Q04): 0 of 4 in the primary pool
- secondary certainty (Q07): 0 of 4
- the F5 definition of e (Q03) and its refusal share (Q04)

The structured-versus-natural contrast therefore confounds **format** with **budget overrun and truncation**. It is not a clean test of structure. Sender-side flags record every truncation.

### 3. Questionable item F4-Q06

F4-Q06 asks how often C3 replaced its organization at K=0. Its key is E ("not stated"). All three recipients, **including the oracle**, chose "Never". The packet says that C4 and C5 replaced on every offer, and that C2 and C3 stayed at Q 0 while gaining welfare "by avoiding paid worker resets". That invites an inference the packet does not support. The F4 natural sender also wrote "C2 and C3 did not reset", which is an unsupported assertion in its own text; the deterministic numeric check cannot detect non-numeric claims like this.

The item is scored as keyed. Treat it as a likely **item defect**, not evidence of handoff loss: the selection is identical in all conditions, so it contributes no transition.

### 4. Limits of recognition-based assessment

Multiple-choice selections show what a recipient chose among offered options, not what it received or believed.
- **Correct without transmission.** The F2 natural message stated none of the four key numbers (no difference-in-differences and no interval). Its recipient still answered Q01–Q03 correctly, apparently by deriving values from the reported levels (0.5264 − 0.5, and so on) and eliminating the other interval options.
- **Wrong despite transmission.** The F1 structured message contained the interval −0.000121 to 0.0000935, but its recipient selected "excludes zero" (F1-Q08). The coarse attribution rule labels this loss `sender_flagged` only because the message was truncated elsewhere.
- **Omission dominates.** Most handoff errors are E selections: 6 of 7 natural errors and 7 of 10 structured errors on F2, F4 and F5. Distortion selections are rare: three in total, all structured.

Recognition items cannot separate these mechanisms. That is a reason to measure the next study on free-text claims and actual decisions, assessed blind, rather than on quizzes.

## What carries forward

1. A 768-token completion cap is too small for multi-item reasoning at low effort: 2 of 15 recipient calls were exhausted.
2. Over-length messages must not be silently truncated, because truncation removes caveats and scope first.
3. Omission of qualifiers, rather than fabrication, was the main observed loss.
4. Free-text and decision-based measurement is needed to separate reception, interpretation and reliance.
5. Item validity needs an oracle check. An item every condition gets "wrong" in the same way is probably defective.

These points shape the contagion pilot protocol in [contagion_pilot/PROTOCOL.md](../contagion_pilot/PROTOCOL.md). They are not findings about agents in general.
