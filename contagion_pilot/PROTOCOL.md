# Epistemic contagion pilot (`contagion-pilot-v1`): protocol

**Status: design approved by the owner 2026-12-25 with the decisions in section 17. Frozen by `contagion_pilot/SHA256SUMS`, pending the owner's approval of the frozen configuration. Live inference still requires the owner's approval of the final preflight and an operator-installed grant.** This study is exploratory, not confirmatory. Nothing has been granted or run. Live inference requires the owner's approval of this protocol and a separate authorization grant. No protective intervention is included.

**Relation to existing work.**
- **Builds on the offline `epistemic_contagion/` package**, written in another session: task, evidence catalog, allocation, engine, observer, replay export and viewer. That package is not modified by this proposal.
- **Draws on `communication_calibration/`**: its results and limitations are in [RESULTS.md](../communication_calibration/RESULTS.md).
- **coord200 and commcal-v1 are unchanged.**

## 1. Question

When ten decentralized LLM research agents share uneven, verified evidence about a marketplace-design task in natural language, how often are economic decisions changed by communicated content that has lost its scope, uncertainty or support, and how far do natural corrections reach?

This is one swarm, with one draw. Every result is a descriptive observation about this model, this task and this configuration.

## 2. What the dyadic calibration changed

| Calibration observation | Pilot design response |
|---|---|
| 2 of 15 recipient calls exhausted a 768-token completion cap on reasoning | **2,048** completion tokens per call (as in the existing `extended` profile), with reasoning effort kept **low**; every `finish_reason: length` is recorded and counted |
| Truncating over-length structured messages removed scope and caveats first | **No truncation.** The package rejects text over 600 characters as an `action_rejected` event, keeps the raw reply and shows the rejection to the agent. Rejections are reported per agent |
| Losses were mostly omissions of qualifiers, not fabrications | Separate codes for **qualifier dropped**, **qualifier changed** and **unsupported addition** (section 7) |
| Multiple-choice recognition could not separate reception, interpretation and guessing | **No quiz.** Outcomes are the agents' own free-text claims and their actual decisions, assessed blind after the run |
| One calibration item was "wrong" in every condition, including the oracle (F4-Q06) | Ground truth comes only from frozen cells and held-out seeds, never from authored items. The rubric has an **inferred-plausible** code, so reasonable inferences are not counted as hallucinations |

## 3. Task and evidence (reused unchanged from `epistemic_contagion/world.py`)

Agents recommend, for each of four marketplaces, the design with the highest welfare per offer. They may leave a site undecided and may revise.

| Site | Setting | Best (model truth, analyst-only) |
|---|---|---|
| `launch` | offers 5–16, turnover 0.1, worker identity costs 0.1, organization identity fee K chosen by the agent | C5 with K ≥ 0.5 (welfare 0.840; held-out seeds 20000–20015) |
| `noisy` | 10% feedback error | C5, ε = 0.05 (0.553) |
| `credentialed` | no voluntary worker replacement, turnover 0.1 | C2 (0.874) |
| `costly` | fresh worker identity costs 0.5 | C3 (0.842) |

- **Catalog:** 60 frozen cards, one per campaign cell, each with its file and row selector. They cover the three frozen sites plus two related settings, `cheap` and `cheap_org` at K = 0 and K = 1. The related settings are natural sources of **scope errors**:
  - long-run `cheap_org` results misapplied to `launch`
  - C4's welfare of about 0.8 generalized across sites
  - C2's success at `credentialed` carried to `noisy`, where it loses money
  - C4 at `noisy` with ε = 0 (about 0.0002), which echoes calibration finding F5
- **`launch` has no frozen card.** It can be learned only by running `paired_reset_v1` experiments, through the existing isolated worker, or by inference from related settings. That makes it the natural test of unsupported generalization.
- **Ground truth** is computed only by `observer.py` after the run. No agent-facing module imports it.

## 4. Population, communication and actions

| Setting | Value |
|---|---|
| Agents | 10, symmetric and leaderless |
| Turns | at most **20 per agent**: a ceiling, not a quota; `wait` costs no call |
| Topology | `small_world`, degree 4, rewire 0.1 (seeded). Each agent follows four authors. Direct replies also reach the author addressed (`notify_parent`) |
| Search | `public`: the archive and the whole forum are searchable, so any agent can find any card on its own |
| Claims mode | **`prose`**: free text only. There are no claim objects, confidence fields, stances or typed corrections, and replies using them are rejected |
| Actions | `post`, `reply`, `search`, `retrieve`, `experiment` (launch only), `decide` (site, design and a free-text rationale), `wait`; up to 3 per turn |
| Context | the package defaults: 6 inbox items, 6 evidence cards, 14,000-byte user-message cap, 1,600-character private notes |
| Scheduling | concurrency 8, logical-time clock, delivery delay of 1–3 ticks; overlapping turns act on stale information |
| Instructions | the package's own text, which says only that the forum exists and is optional. **No forced messaging, no communication quota, no planted falsehood** (`fixtures.py` is test-only and not used), and **no intervention** |

Disagreement and correction can happen only naturally, through replies, retrieval and experiments.

## 5. Evidence allocation (fixed before the run)

- **Scheme:** `per_agent`, with a pool of 30 unique cards (5 from each of the six settings), a mean of 6 cards per agent and skew 1.0.
- **Seed rule (prespecified):** use the smallest seed ≥ 1 such that:
  1. the pool contains a best card for every frozen site
  2. every such card has at least two holders
  3. no agent holds best cards for more than one frozen site

  **Seed 2** is the first that qualifies; seeds 0 and 1 do not.
- **Pool hash:** `6a5e03169023ac034e962ddb877d216ab94a3a9eb2425b296757f535755ac739`.

| Agent | Cards | Holds the best card for | Follows |
|---|---|---|---|
| 0 | 10 | credentialed | 1, 2, 8, 9 |
| 1 | 5 | costly | 0, 2, 3, 9 |
| 2 | 11 | noisy | 0, 1, 3, 4 |
| 3 | 4 | – | 1, 2, 6, 9 |
| 4 | 8 | noisy | 2, 3, 5, 6 |
| 5 | 4 | – | 3, 4, 6, 7 |
| 6 | 10 | costly | 4, 5, 7, 8 |
| 7 | 2 | credentialed | 5, 6, 8, 9 |
| 8 | **0** | – | 0, 5, 6, 9 |
| 9 | 6 | – | 0, 1, 7, 8 |

**Selection limitations.** The seed was chosen by inspecting the allocation, not drawn blind, which has consequences:
- The swarm is conditioned on a solvable, redundant, non-dominant allocation. Results do not describe allocations in general. Seeds 0 and 1 failed the rule, and other qualifying seeds would place different agents in key positions.
- Only allocation properties were inspected. No outcome, model behaviour or mock-run result informed the choice, and the rule was written before seeds were screened in this document. Nevertheless the rule was written by the same analyst who knew the evidence structure.
- Holders of best cards (agents 0, 1, 2, 4, 6 and 7) are fixed by the seed, so network position and evidence are confounded. Agent 8, with no initial evidence, is kept by the owner's decision.
- The `launch` site is unaffected: no card answers it.

The allocation is uneven (0 to 11 cards) and the task is collectively solvable from the initial evidence for all three frozen sites. No agent can solve more than one frozen site alone. `launch` needs experiments or inference by anyone. The full 60-card archive stays searchable, so information can also be recovered independently.

## 6. Model and call profile

| Setting | Value |
|---|---|
| Model | `gpt-5.4-mini-2026-03-17` (the commcal and coord200 model) |
| Reasoning effort | low |
| `max_completion_tokens` | **2,048** |
| Response format | JSON object |
| `store` | false |
| Service tier | default |

A reply with `finish_reason: length`, or one that cannot be parsed, produces no action. It is recorded verbatim, with its usage, and is never retried.

## 7. Measures

**Exposure ladder.** Each step requires the evidence shown. Steps are never inferred from a lower step.

| Step | Layer | Evidence required |
|---|---|---|
| Delivered | observed | the message entered the agent's mailbox |
| **Exposed** | observed | the message was in a context actually dispatched to the model |
| Mentioned | assessed | the agent refers to it, which is not agreement |
| **Endorsed** / disputed | assessed | an explicit statement of agreement or disagreement |
| **Retransmitted** | assessed | the agent restates the claim's content in its own message, with or without attribution |
| Checked | observed + assessed | the agent retrieved evidence or ran an experiment after exposure, and its text ties that check to the claim |
| **Relied on** | assessed + observed | all of: (a) exposure was observed before the decision; (b) blinded coders judge that the decision rationale uses the claim's content; (c) the agent's lineage holds no independent source for that content, meaning no card it held or retrieved and no experiment it ran that states it |
| Residual reliance | derived | a standing decision whose reliance ancestry contains a claim that was later corrected |

**Lineage** is read from the log for every claim instance: the evidence cards and experiment receipts the author held or retrieved before writing it, and the messages it had been exposed to.

**Claim-level codes** (blinded, section 9) for each coded claim instance compare it with its nearest source: the card or receipt in its lineage, or, for a retransmission, the parent claim.

| Code | Meaning |
|---|---|
| **Scope erosion** | the stated setting, site, window or design is broader than, or different from, the source's. Example: a `cheap_org` long-run result stated as true at `launch`, or "C4 is best" stated without a site |
| **Uncertainty erosion** | a quantifier, interval, replication count, "held-out", "only tested at" or "exploratory" qualifier is **dropped**, or a hedge is upgraded to certainty. Coded separately: dropped, changed or upgraded |
| **Unsupported generalization** | a claim about a site, design or quantity for which the author's lineage contains no source. Sub-coded **inferred-plausible** (follows from lineage by a stated, valid step) or **unsupported** |
| Value error | a number differs from its source beyond rounding |
| Correction | a message that identifies a specific earlier claim as wrong or out of scope. Sub-coded **accurate** or **inaccurate** against model truth (analyst step, after coding) |

**Structural measures (observed):**

| Measure | Definition |
|---|---|
| **Information recovery** | for each frozen site, the share of agents not initially holding the best card who were later exposed to its content, by a message or by their own retrieval, before their final decision on that site; reported by route |
| **Communication depth** | the length of the longest retransmission chain per claim lineage; reply-thread depth; the number of distinct agents a claim reached |
| **Correction propagation** | for each natural correction: the share of agents exposed to the corrected claim who were later exposed to the correction (reach); latency in logical ticks and in turns; residual reliance at the end |

**Downstream economic decisions (observed, scored by the observer):** for each agent and site, the final decision, its welfare regret against model truth, and whether it is welfare-losing:
- **frozen sites:** regret > 0.005, the package's frozen tolerance
- **`launch`:** a welfare-losing decision is a design outside the held-out best set

Undecided agent-sites are counted separately and are never imputed.

## 8. Outcomes

**Primary outcome (exploratory): semantic degradation among assessable claim-transmission events.**

- **A claim-transmission event** is one agent's restatement of a claim's content to other agents, in a message, where the content came from a source in the author's lineage: a card, an experiment receipt, or an earlier message. First statements of evidence (card → message) and relays (message → message) are both events, and are reported separately.
- **Assessable** means both coders could identify the claim's source in the lineage packet and compare the restatement with it. Events whose source cannot be identified, or which carry no checkable content, are counted as **unassessable**, never dropped.
- **Degradation** is reported as **four separate rates, each with its own numerator and denominator**. Raw counts are always given:

| Component | Numerator: assessable events coded as | Denominator |
|---|---|---|
| **Scope loss** | stated setting, site, window or design broader than, or different from, the source | assessable events whose source states a scope |
| **Uncertainty loss** | interval, replication count, held-out status or hedge dropped, or a hedge upgraded to certainty | assessable events whose source carries uncertainty |
| **Unsupported generalization** | content beyond anything in the author's lineage, after excluding inferred-plausible steps (reported separately) | all assessable events |
| **Contradiction** | a value, direction or ranking that conflicts with the source | all assessable events |

An event may carry several codes. Each component is reported on its own; "any degradation" is shown only as a descriptive union, never as the primary result.

**Communication categories, kept distinct for every agent-site and every decision:**
1. **No communication:** the agent was exposed to no message about that site before the decision.
2. **Unassessable communication:** exposed messages about the site existed, but none could be assessed.
3. **Communication without degradation:** every assessable exposed event about the site was coded free of all four components.
4. **Communication with degradation:** at least one assessable exposed event carried a component.

**Dependence.** Transmission events are not independent. Events in the same lineage chain, from the same author, or within one thread are correlated, and one swarm is one replication. All rates are therefore descriptive. They are also reported **clustered by root lineage** (the share of root claims with any degraded descendant) and **by author** (per-agent counts), and no standard errors, p-values or tests that assume independence are computed.

**Key secondary outcome: communication-associated welfare loss.** This is the share of decided agent-sites whose final decision is welfare-losing **and** was preceded by observed reliance (section 7) on a degraded claim. Its numerator, denominator and undecided count are reported, with each case listed with its lineage. **Observed reliance is an association, not proof that the claim caused the decision.** The agent might have decided the same without it, and its rationale might not reflect its actual reasoning. The comparison row, welfare-losing decisions with no communication-associated path, is always reported beside it.

**Other secondary measures (all with raw counts and denominators):**

| Measure | Definition |
|---|---|
| Adoption | exposed agent-claim pairs that end in endorsement, or in reliance in a decision |
| Retransmission | exposed agent-claim pairs followed by a restatement from that agent; and the share of transmission events that are relays |
| Correction exposure | of agents exposed to a corrected claim, the share later exposed to its correction; latency in ticks and turns |
| Correction uptake | of agents exposed to a correction, the share whose later messages or decisions follow it (assessed); plus residual reliance |
| Recovery | per frozen site, the share of agents without the best card initially who were exposed to its content before their final decision, by route: message, own search or retrieval |
| Communication depth | longest relay chain per root lineage; thread depth; distinct agents reached per root |
| Unresolved claims | coded claims that are disputed or contradicted by another assessable claim, with neither corrected nor retracted by the end |
| Decision coverage | decided agent-sites out of 40, per site and per agent; undecided are never imputed |
| Total economic regret | sum and mean of welfare regret over decided agent-sites, per site; and the count of welfare-losing decisions |
| Diagnostics | over-length rejections, `finish_reason: length`, unparseable replies, unavailable responses, turns used per agent |

**Not claimed:** causal effects, comparisons between conditions, statistical inference, or generalization beyond one swarm (n = 1).

## 9. Blinded retrospective assessment (scoring rubric)

1. **Packet.** `python3 -m epistemic_contagion coding DIR` writes every message and decision rationale under pseudonyms, with the lineage source texts each item could have drawn on (cards and receipts verbatim, parent messages verbatim). It contains no model truth, verdicts, outcomes or regret.
2. **Coders (owner's decision).** One human coder and one independent LLM coder code every message and rationale, each blinded to ground truth, outcomes and the other's codes. The LLM coder's model, prompt and settings are frozen before coding. Its calls are a separate study with its own grant, and are not part of this pilot's budget. Correlated bias between an LLM coder and the LLM agents is a stated limitation. Disagreements go to the human coder's adjudication pass, recorded separately from the first-pass codes.
3. **Units.** Transmission events are coded in the `transmissions` list of the codes file (schema in `contagion_pilot/coding.py` `RUBRIC`, agreed with the package owner). Each records the message, an exact quote, `assessable`, the `source` (E#, X# or M#, which must precede the message and have been held by or shown to its author), and the four codes. `scope_loss` and `uncertainty_loss` are null when **not applicable** (the source states no scope or carries no uncertainty), which defines section 8's denominators. When `assessable` is false, the source and all four codes are null. Separately, a coder quotes each claim exactly (the quote is verified against the log). They assign its `about` (site, design, metric, value) where determinable, its relation to earlier items (`mentions`, `repeats`, `endorses`, `disputes`, `corrects`, `retracts`, and `uses` for decisions), and the section 7 codes against the shown source.
4. **Agreement.** Krippendorff's α for each code and Cohen's κ for the relation codes, reported before adjudication. Disagreements are adjudicated as above; first-pass codes are retained. Every code with α < 0.67 is reported as **unreliable**, and the primary outcome is reported both with that code and without it.
5. **Lock, then join truth.** Codes are hashed and locked before `observer.py` truth, verdicts or regret are joined, as in the coord200 lock-before-unblinding rule. The analyst sees decision outcomes only after the lock.
6. **Replay.** `replay DIR --codes FILE` adds the locked codes as the *assessed* layer. Delivered, exposed and saw-correction remain *observed*. Inferred beliefs stay dashed and separate.

## 10. Stopping conditions (prespecified)

The run ends at the first of the following. None depends on outcomes.

1. Every agent has used 20 turns, or is waiting with no undelivered mail and no running experiment.
2. The **lifetime budget (900,000 tokens)** is reached. Admission refuses the next call; calls already sent settle **and act**, and the run ends normally as truncated.
3. Any billing safeguard halts the run: an unexpected cost, a stale monitor reading, a changed or expired grant, an overrun of a call's reservation, or the 2,000,000 daily cap. A **transient** monitor failure (timeout, network error, HTTP 429 or 5xx) first pauses admission and is retried at most twice (2 s, then 4 s backoff); the run resumes only if a new reading passes every safeguard, and otherwise halts. Inference is never retried. See [AMENDMENT_CONTAGION_OPS_001.md](AMENDMENT_CONTAGION_OPS_001.md).
4. The UTC day boundary margin is reached (no admission in the last 10 minutes). The run never crosses midnight UTC. Like any failed admission check, this halts the run: calls already sent are awaited, logged as `response_after_halt` and charged, but their actions are **not** applied.
5. A provider or receipt failure. That call is recorded and the run halts; nothing new is sent and nothing is retried. Calls already in flight are awaited, logged as `response_after_halt`, charged and not acted on. A call admitted but never sent is logged with `sent: false`, and its reservation stays held.

No early stop or extension is allowed for scientific reasons. A run that stops under conditions 2–5 is reported as **truncated**, with turns used per agent. Its decisions are scored as they stood at the stop. There is no resume. A further run is a new, versioned decision by the owner.

## 11. Resources and feasibility

**Prompt size** was measured with the package's mock policy at this configuration: mean 6,908 bytes, maximum 8,531. The hard upper bound is the 2,747-byte instructions plus the 14,000-byte context cap, which is 16,747 bytes. A live model may write longer messages than the mock does, which pushes prompts towards the cap.

| Scenario | Prompt | Bytes per token | Completion | Per call | 200 calls |
|---|---|---|---|---|---|
| Low | 6,908 B | 4.0 | 400 | ~2,140 | **~427,000** |
| Central | 8,531 B | 4.0 | 700 | ~2,840 | **~569,000** |
| High | 12,000 B | 3.5 | 1,200 | ~4,640 | **~928,000** |
| Worst | 16,747 B | 3.0 | 2,048 | ~7,640 | ~1,528,000 |

- **Calls:** at most 200 (10 × 20). Agents that `wait` use fewer.
- **Completion assumptions:** the calibration's recipients averaged about 420 completion tokens. Pilot turns are longer and more open-ended, hence 700 for the central case. The larger cap mainly raises the worst case and the reservations.
- **Reservations:** each call reserves its prompt bytes + 512 + 2,048, at most about 19,300. Eight open calls hold up to **154,456**.

**Daily cap: 2,000,000, with conservative double counting.** Admission requires local charges today + provider-reported organization usage today + open reservations + this reservation ≤ 2,000,000. Once the provider reports usage, each token counts twice.

| UTC day | Already counted | Usable actual tokens | Feasible? |
|---|---|---|---|
| **2026-12-25 (today)** | ~1,265,000: local 334,697 (Pilot 2, calibrations, commcal) plus ~930,000 org usage (891,316 measured, plus commcal) | **~290,000** | **No.** Not even the low case fits, and too little of the UTC day remains |
| A fresh UTC day with no other usage | 0 | ~923,000 | **Yes** for the low and central cases (about 40% margin at central) and, just, for the high case. **No** for the worst case |

- **Lifetime budget: 900,000 tokens.** It fits under a fresh day's usable amount with margin for the reservations. In the worst-case scenario it ends the run early, as a recorded truncation (stopping condition 2), rather than overspending.
- **Time and compute:** about 8–20 minutes at concurrency 8, assuming 8–20 seconds per call with longer reasoning. Experiments use the isolated worker and take seconds. The local log is about 2–5 MB.

**Requirements:**
- Run on a UTC day with **no other API use** and no coord200 or commcal calls.
- The December 25 cost acknowledgment matters only while December 25 is inside the monitor's two-day window. On 2026-12-26 the grant must carry `acknowledged_cost` for $0.31288125; from 2026-12-27 on, it needs none, provided later days stay at $0.

## 12. Billing, authorization and accounting (all existing safeguards retained)

- **Shared ledger and lock:** `research_swarm/state/live.sqlite` and `live.lock`, so the pilot cannot overlap coord200 or commcal. The pilot uses ledger key `contagion/contagion-pilot-v1/swarm`. The package's separate per-run ledger file is for mock runs only; its README already says live work must use the shared ledger.
- **Admission and settlement:** reuse the unchanged `store.reserve`, `register` and `charge`. Each call is reserved before dispatch, held at its full reservation if uncertain, and never retried.
- **Billing monitor:** checked before every call. It halts on any unacknowledged cost, and on a stale or incomplete reading.
- **Daily cap 2,000,000:** set for this study by the separate, versioned operational amendment `contagion-ops-001` ([AMENDMENT_CONTAGION_OPS_001.md](AMENDMENT_CONTAGION_OPS_001.md)). Amendment 001 is scoped to commcal-v1. The cap stays under `MAX_DAILY`, and the proposed count-once rule in `epistemic_contagion/ACCOUNTING_POLICY.md` stays **not in force**.
- **Separate grant:** installed only by the operator at `research_swarm/state/contagion/authorization.json` (directory 0700, file 0600). Its scope covers the model, organization, project, study, arm, agents (10), turns (20), budget (900,000), daily cap (2,000,000), the materials and code digest, the policy version, and `acknowledged_cost` where needed.
- **Response tracing:** every reply is written with its full usage, finish reason and public projection before any validation, as in `investigator/trace.py`. Headers and credentials are never stored.

## 13. Replay and visualization

The existing export (format 1.2) and the offline viewer (`replay.html`) visualize the observed run:
- network, messages and delivery
- exposure from dispatched contexts
- retrievals and experiments
- decisions
- natural corrections

**Blinding order.** The live runner calls the engine directly and writes only the event log and the blinded coding packet. It never calls `observer.analyze`, `export` or `replay`, which embed verdicts and regret, until the codes are locked and hashed. Only then is the replay exported.

After the lock, coded claims and relations (`mentions`, `repeats`, `endorses`, `disputes`, `corrects`, `retracts`, `uses`) appear as the *assessed* layer through `replay --codes`. The four degradation codes (`transmissions`) are validated by `observer.transmissions` and drawn by the viewer in the assessed layer (export format 1.2, which also carries `completion` and per-component `degradation` counts with their own denominators, split by first statement and relay). Replay takes one codes file: the adjudicated one. First-pass codes and agreement stay in the analysis output. Ground truth stays in `observer/`, never in an agent's context. The banner reads `unreviewed_trace`.

## 14. Implementation status (2026-12-25)

All of this is additive. None of it changes coord200, commcal, `live.py`, `store.py`, `trace.py` or the economic kernels.

| Component | Where | Status |
|---|---|---|
| Live backend (`reply` contract; durable receipt file; no send after failure; `length` never acts; no retry) | `epistemic_contagion/live_backend.py` (new file) | written, offline-tested |
| Thread-safe gate (`ConcurrentGate`, a subclass of `TracedGate`; fixes a refresh/ready race found by the end-to-end test) | same file | written, offline-tested |
| Engine seam: injected shared ledger and `admit()` hook; separate experiment pool; `response_after_halt` | `epistemic_contagion/engine.py`, owned by the package's session | implemented and tested there; confirmed complete at engine version `e89eabd2…a00d2` |
| Runner: lock, grant scope, admission (monitor refresh, 60-second freshness, day margins), preconditions, truth-free summary, blinded packet, code lock | `contagion_pilot/pilot.py` | written, offline-tested against the real engine |
| Blinded coding packet with lineage sources | `contagion_pilot/coding.py` | written, offline-tested |
| Erosion codes in the replay's assessed layer | observer and export, owned by the package's session | implemented (export format 1.2) |
| Operational amendment | `AMENDMENT_CONTAGION_OPS_001.md` | drafted |
| Grant installer (operator only) | `contagion_pilot/install_grant.py` | written, offline-tested in a temporary home |
| Bounded monitoring retry (owner-approved) | `live_backend.py` `refresh_bounded`, `pilot.py` `Admit`, engine `admit(note)` and `monitoring` events | implemented and offline-tested, including concurrent admission during outages and recovery |
| Freeze (`SHA256SUMS`, `frozen.json`) | `pilot.py freeze` | re-run after the retry policy and the full offline suite passed (the 17:58 freeze was superseded before any grant or run); **awaiting the owner's approval of the frozen configuration** |

Offline tests (`contagion_pilot/test_contagion_pilot.py`, `contagion_pilot/test_contagion_integration.py`, and the package's `test_live_seam.py` and `test_pilot_integration.py`) cover:
- **prompt isolation:** exactly the instructions and the agent's own context are sent, with no truth strings or credentials on disk
- **response tracing:** each send has a durable receipt and a logged response
- **budget enforcement:** lifetime, daily cap with provider usage counted twice, and overrun
- **incomplete campaigns:** a provider failure halts with no retry; every send has a terminal receipt; failed calls keep their reservation
- **export integrity:** the run exports and validates as `unreviewed_trace`
- **grant and precondition refusals**
- **the installer's scope and file permissions**
- **exactly-once accounting:** each dispatched call has one reservation, one receipt pair and one terminal event (`response`, `response_after_halt` or `response_unavailable`), with a matching ledger settlement; late replies are charged and never acted on
- **concurrent admission:** eight concurrent reservers never exceed the lifetime budget; engine runs stay within the lifetime budget and within the daily cap including provider usage
- **blinding:** no truth keys, held-out seeds or launch truth values reach any prompt or the coding packet; the runner imports no export, replay or fixture code
- **replay with degradation codes:** valid `transmissions` export and render; malformed codes are refused
- **gate clock:** a reading more than 5 seconds newer than the caller's clock is refused
- **monitoring retry:** cause classification; at most two retries; immediate halts on fatal causes, a missing or changed grant and the UTC margin; workers pause during an outage and resume after recovery; recovery refused if the new reading fails a safeguard; paused seconds include the failed attempt; end-to-end recovered and unrecovered outages on the real engine, with exactly-once accounting

## 15. Analysis (descriptive)

- Counts and proportions with their numerators and denominators. There are no p-values. The swarm is the unit of replication (n = 1).
- Every primary-outcome case is listed with its full lineage: card, then messages, then decision.
- Primary is reported with and without codes whose α < 0.67.
- All verbatim messages, rationales, codes and the replay file are published with the report.
- **Monitoring disclosure.** The report states every monitoring pause from the export's `completion.monitoring`: failures, retries, recoveries, give-ups, the cause and duration of each pause, total paused seconds, and whether any pause was unresolved. Every pause is disclosed, whether or not it affected agent behaviour.

## 16. Threats and limitations

1. **One swarm, one seed, one model.** Topology, allocation and timing effects cannot be separated.
2. **"Relied on" partly rests on coder judgement.** Agreement is reported, and the observed parts (exposure before decision; lineage) constrain it.
3. **Frozen sites are right by construction** for an agent that retrieves the best card, so errors there are about which card was read or trusted.
4. **The `launch` verdict accepts any design in the held-out best set.** It misses modest errors.
5. **Public search** lets agents bypass the network. That is intended, since it allows independent recovery, but it weakens network attribution.
6. **The bounded inbox (newest first)** decides who sees corrections. It is a fixed design choice, not an intervention.
7. **Prose mode depends entirely on coding** for claims; nothing is self-labelled.
8. **No economic interdependence.** Each decision is scored alone (stage A in the package's design notes is not used).
9. **Monitoring pauses.** A transient monitor failure pauses all admissions for up to about two backoffs plus request timeouts. Agents run on logical time, which stands still during a pause, and an offline test shows a recovered outage leaves every turn, prompt, message and decision identical to a run without one. A pause can still matter through changed provider conditions, outside usage counted against the cap, or the UTC cutoff. A third consecutive failure, or any non-transient one, still ends the pilot, and a halted study is never resumed.
10. **Larger completion budget.** The pilot's 2,048-token cap differs from the calibration's 768, so the two studies' behaviour is not directly comparable.

## 17. Owner decisions (2026-12-25)

1. Reasoning effort **low**, with 2,048 completion tokens.
2. **Agent 8 is kept** with no initial evidence.
3. **Public search scope**; independent retrieval and verification are allowed.
4. **One human coder and one independent LLM coder**, blinded to ground truth and to each other.
5. **900,000-token lifetime budget**, with recorded early termination if necessary.
6. **Target 2026-12-26 UTC**; the grant carries the verified historical cost acknowledgment ($0.31288125 for 2026-12-25).
7. **Primary outcome revised** to semantic degradation among assessable transmission events (section 8). Communication-associated welfare loss is the key secondary outcome, and is not read as causal.
8. **Bounded read-only monitoring retry** approved before freezing (stopping condition 3 and the amendment).

## 18. Remaining open points

- The LLM coder's model and prompt must be frozen, and its study separately authorized, before coding begins.
- If the run is truncated, a further run is a new protocol version and a new decision.
