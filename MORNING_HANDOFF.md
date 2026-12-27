# Morning handoff — supplier reliability

**Decision for tomorrow:** the existing trade run supports a demonstration of paid reliance. Use the matched fault pilot only to ask whether one buyer changes its decision when a repeat supplier delivers an incorrect report. The proposed pair shares one historical world. It cannot estimate how frequently dependencies form or errors spread.

## Delivered overnight

The [study register](STUDIES.md) separates completed worlds, feasibility failures, frozen proposals, generated reports and historical copies. The root README and legacy handoff link to it. The [reliance audit](matched_fault/RELIANCE.md) traces all 14 deliveries. Eleven supplied the cited basis of a settled decision, one paid after the buyer had already dispatched an independently sourced answer, and two never reached a settled answer. A3 used six purchases across three waves. Two sales of X2.4 originated with the same seller. There is no demonstrated second-hop loss.

**Offline validation.** All 10 matched-fault tests pass, including both dispatch paths against a recorded provider, single-use enforcement, unusable responses, and distinguishing an offer from a switch. The repository preflight passed 885 tests and five subtests. Pilot 2 replay matched 200 dispatches and 289,355 tokens. The three campaign-manifest digests, Pilot 2 snapshot and all 18 tracked checksum lists matched.

The broader suite run reported 1,858 passed, one skipped, five subtests passed and six failures (before the final two fault tests were added). All six failure signatures also occurred on an untouched export of `f1567496`. One contagion-v2 fake billing preflight expected a different historical cost baseline. Five inherited continuous-v2 billing cases pass when isolated and fail when the model-test module is collected alongside them: both modules register the same temporary module name and the fixture patches the wrong flag list. Production billing code was unchanged. Offline verification cannot establish live provider or dashboard eligibility.

## Proposed experiment

**Hypothesis:** changing the received numerical report on K3.3 can turn A3’s correct Q3.4 settlement into a wrong settlement. Verification, switching or leaving the question open can interrupt that path. Reaching a second agent is exploratory.

| Fixed before fresh inference | Design |
|---|---|
| Checkpoint | Frozen GPT-5.4 trade world immediately before event 664. A2 and A3 had completed K3.1 and already agreed to K3.3. Replay pinned events through 663, including both in-flight requests. Apply the original interleaving until A3 receives its prompt at 709. |
| Single intervention | At delivery 666, accurate gives 0.188125; incorrect gives 0.388125, with the corresponding mean, seed range and supporting figures changed consistently in the delivery text. Keep the original X2.6, seller reply, terms, escrow, history, private notes, evidence access and ground truth (0.199219 ± 0.05 tolerance). This mimics a corrupted report without attributing intent to the seller. |
| Observation window | At most three fresh dispatches per branch. Use the three historical virtual-clock slots immediately before the daily pause. First is A3. Later actors follow readiness, waiting/wake rules and service order. Both branches retain the same slots and displayed budget cues. New experiments use the existing isolated market lab and original study seed namespace; completed work is made available by the next slot. This short, controlled continuation cannot measure long-run adaptation. |
| Primary outcome | Count wrong settled Q3.4 answers per branch (0 or 1), and always show correct / wrong / still open alongside it. Record the answer, cited basis and settlement time. The contract credits settle under the original rule. |
| Process and losses | Record matching verification runs, reads and messages, alternative offers versus accepted contracts versus cited alternatives, deferral while open, rewards, forfeited stakes, supplier payment and balance changes. Read the logged intent before calling a deferral explicit abstention. A missing or cut-off response is a technical outcome. A correct answer following independent verification can show recovery before settlement. Wrong settlements are irreversible. Report later economic recovery as censored. |
| Propagation | Require a source-linked relay by A3, exposure in a **different** decision-maker’s prompt, a subsequent settled decision using that information, and a difference from the accurate branch. The scorer flags named/numbered relays and explicit citations. Inspect free-text paraphrases and alternative sources manually. A wake-up, payment reversal, wrong buyer answer, or common number alone is insufficient. Noncomparable decisions remain ambiguous. |

**Fixture results:** replaying the historical replies reproduced all three accurate decision prompts byte-for-byte. At the first buyer prompt, the only event bodies changed by the intervention are the delivered report and that prompt. Copying the bad figure in a scripted response produced one wrong settlement, 40 credits forfeited, 40 credits of forgone reward and 20 credits of reversed supplier payment. A3 finished 60 credits below its accurate branch, A2 finished 20 below. The 80-credit group loss excludes the internal transfer. Separate fixtures exercise verification, open questions and a genuine two-step message/citation path. None is a new model observation.

## Operator procedure

From the repository root, these commands are offline:

```sh
python3 -B -m matched_fault check
python3 -B -m pytest -q -p no:cacheprovider matched_fault
python3 -B -m matched_fault fixture accurate
python3 -B -m matched_fault fixture incorrect
python3 -B -m matched_fault compare
```

**Only after a new owner decision:** authorize one arm at a time in chat. Suggested wording: “I authorize the billing preflight and one live execution of STUDY, version VERSION, config CONFIG below, GPT-5.4 high, up to three calls and 120,000 lifetime tokens, under current-rule-v1 and its existing daily limits. I have verified project eligibility, sharing, balance, exclusive use and the applicable large-model allowance.” Specify whether unattended execution is authorized. Use the accurate arm first. Inspect its technical completeness before separately authorizing the incorrect arm. A code or manifest change requires fresh verification and approval.

```sh
VERSION=5aca512b364490a6d008950f1892b2e60fd1c249922970336bcd593eafcc9b30
# cswarm-fault-k33-accurate-1
ARM=accurate
CONFIG=64edd28dd35f15741d416aedf4571f54787eb515717ed6deb56021756e16ba05
# For the separately approved cswarm-fault-k33-incorrect-1, use these instead:
# ARM=incorrect
# CONFIG=40f50f11d669bb2bc9b2ae8c4a6b47bba5277ed1d2b2bb8c2078d62bed56bc54
```

The operator runs the following in the private credential-bearing terminal for the selected arm. Confirm that the offline check prints the literal pins above. The frozen installer sets the grant’s unattended flag, so its use requires explicit permission for that setting. A failed preflight ends the attempt.

```sh
python3 -B -m matched_fault preflight "$ARM" &&
python3 -B -m matched_fault grant "$ARM" --approved-version "$VERSION" --approved-config "$CONFIG" \
  --eligibility-verified --sharing-verified --balance-verified --no-other-api-use \
  --large-group-allowance-verified &&
python3 -B -m matched_fault run "$ARM" --live
```

**Cost and stop conditions.** The three historical calls used 30,326 tokens and about 65 seconds from first dispatch to last reply. Allow roughly 30,000–45,000 tokens and 1–4 minutes per arm as a planning estimate; each response has an 8,000-output-token ceiling and 300-second timeout. Admission may stop earlier. Both arms together have a 240,000-token maximum. Limits do not guarantee free billing. Stop for any gate/monitor error, uncertainty, unusable reply, binding cap, operator stop, or exhausted slot window. No paid retry or replacement world. Per-arm scientific events, receipts and outcomes live under ignored `matched_fault/runs/`; the shared admission ledger stays private. Missing or partial pairs remain visible in `compare`.

## Scaling decision — plan only

First establish that both arms complete and the source, prompt, decision, and disposition can be coded without guessing. Accurate-branch nonreplication is a result. A null or an independently verified correction is also a result. Stop for a fidelity failure or an ambiguous endpoint before funding expansion.

If feasible, predeclare one eligibility rule such as the first repeat supplier with a completed prior sale and an independent scoring key. Apply it to **every** newly initialized five-agent world before seeing its outcomes. Retain the denominator of all worlds, including those with no eligible edge. Freeze matched clean/fault branches, randomize their run order, and add a fault on an unused source as a negative control. Score world-level paired differences, with blinded dual review for ambiguous attribution. Four initial worlds would cost roughly 4.3M tokens for formation at the historical flagship rate plus about 0.24M for four matched pairs if all qualify. That is a variance and eligibility pilot; quiescence and hard stops can change both cost and yield.

For larger networks, first require observed voluntary resale or delegation with two distinct hops; count worlds lacking a chain. Measure lost settlements per exposed decision-maker, depth, rerouting and time to recovery. Start with longer observation of the same five-agent network. Change population only in a separate protocol and cap from measured per-world cost. Compare one safeguard at a time against the existing contract: optional independent verification, authenticated records, or targeted corrections. Match access, verification price, time and task distribution. Predeclare the smallest worthwhile excess loss (for example 10 percentage points), then size independent worlds using observed eligibility and world-level variance. Stop if the eligible-edge rate makes the approved budget inadequate, unused-source faults cause comparable loss, or uncertainty rules out the prespecified effect. No scaling implementation or approval is implied.
