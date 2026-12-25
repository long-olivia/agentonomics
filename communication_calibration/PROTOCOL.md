# Communication-fidelity calibration: draft protocol

**Status: frozen 2026-12-25 after independent review (`SHA256SUMS`).** Runner implemented and tested offline. **No live call has been made, no grant exists and no spending is authorized.** This study is independent of coord200: it changes none of coord200's code, manifests, confirmation panel or rubric, and none of its files is part of the coord200 workflow fingerprint. It deliberately shares only the billing ledger, controller lock and daily cap, so that both studies are admitted against one ledger. It only reads frozen Agentonomics artifacts and never re-runs a simulation.

**Revision history (all 2026-12-25, at the owner's request):**

1. Fictional findings replaced with five Agentonomics findings. The owner approved the economic subject matter, subject to provenance verification.
2. Final design corrections:
   - an audit of cross-question leakage over stems and options
   - absolute and relative F5 quantities separated
   - certainty classes relabelled
   - invariant background moved into a shared context outside the budget
   - transition reporting added
   - selections distinguished from demonstrated errors
   - a machine check of every quantitative claim

Files:

| File | Contents | Shown to |
|---|---|---|
| [background.json](background.json) | Shared simulation background, 1,556 characters: invariant model structure and conventions only | every sender and recipient |
| [findings.json](findings.json) | Five finding-specific evidence packets, 525–759 characters | senders, and oracle recipients |
| [questions.json](questions.json) | Ten questions per finding, without keys | recipients |
| [answer_keys.json](answer_keys.json) | Key, category, element, cue, certainty class, decision stance and whether the key withholds judgement | nobody |
| [provenance.json](provenance.json) | 140 verified claims: every number in the background and packets, with its source file, row selector, field and source value | nobody |
| [KEY_REVIEW.md](KEY_REVIEW.md) | Human review sheet: background, packets, claims, questions and keys | nobody |
| [prompts.json](prompts.json) | Instructions, prompt assembly order and pinned model parameters | (instructions) |
| [build_materials.py](build_materials.py) | Generates everything. **It refuses to write any file if a provenance, leakage or background check fails.** Standard library only; it reads artifacts read-only. | – |
| [plan.json](plan.json) | The 25 calls in their seeded order (seed 20261225), every sender before its recipient; pools and sender key numbers | (runner) |
| [commcal.py](commcal.py) | Standalone runner: freeze, verify, run, report | – |
| [SHA256SUMS](SHA256SUMS) | Hashes of every file above; its own SHA-256 is the materials digest that a grant must name | – |
| [test_commcal.py](test_commcal.py) | Offline tests: patched provider and monitor, scratch state | – |

## 1. Research question

Does economically consequential knowledge survive communication between autonomous agents? When one LLM agent passes a verified simulation result to another under a 600-character budget, we ask how much of what a downstream economic decision depends on is lost or distorted:
- effect sizes
- uncertainty
- whether a contrast is degenerate or nondegenerate
- assumptions
- the market configuration the result applies to

We also ask whether a structured message preserves more of it than prose. Hypotheses are two-sided. With five findings and one draw per cell, this is a **calibration**: descriptive only.

## 2. Connection to the Agentonomics programme

- **The economic simulations.** The packets restate frozen results of the primary, sensitivity and stress campaigns on accountability under replaceable identities (`RESEARCH_MEMO.md`). Those results depend on qualifications: Holm-adjusted nulls, zero-variance contrasts with p=1 by rule, single-configuration scope, and reversals under noise or cost. Losing a qualification in a handoff is how a correct result becomes a wrong institutional decision.
- **The investigator swarm.** coord200 investigators pass claims to each other and to adjudicators in short messages. This calibration isolates a single sender-to-recipient link about an economic result, with ground truth known in advance and the same model and profile. It does not test the swarm, and its results are not coord200 results.
- **Future interdependent-agent experiments.** The memo's next question is about organizations committing against shared resources on stale information. An agent acting on a compressed, overconfident or scope-stripped report is one source of incompatible commitments. A measured loss profile could guide which message formats and failure modes those experiments model. That use is a hypothesis.

## 3. Design (unchanged: 25 calls)

| Condition | Sender call | Recipient receives (always with the shared background) | Calls per finding |
|---|---|---|---|
| **Oracle** | none | the finding-specific packet | 1 |
| **Natural handoff** | background + packet → prose of at most 600 characters | the delivered prose | 2 |
| **Structured handoff** | background + packet → four labelled fields; the rendered message is at most 600 characters | the rendered fields | 2 |

- **Shared background.** Every sender and recipient in every condition receives the same background, verbatim and outside the budget (assembly order in `prompts.json`). It contains:
  - the economy (organizations, workers, marketplaces, price, payoffs)
  - the buyer funding rule
  - planning
  - the institution definitions
  - the outcome definitions
  - the statistical conventions (100 paired seeds, the transient, the two kinds of interval below, the zero-variance rule)

  It contains no finding-specific result, setting, parameter level or conclusion. The sender instruction says the colleague already has it.
- **Information flow.** Senders never see questions, keys or provenance. Recipients see the background, their own condition's finding-specific information and the questions. Every call is fresh, and source artifacts are never shown.
- **Cue.** Both senders get the same content-category sentence (owner decision, 2026-12-25).
- **Order:** one recorded-seed order of all 25 calls; each sender precedes its recipient; no retries.
- **Model:** `gpt-5.4-mini-2026-03-17`, the coord200 `pilot` profile: low reasoning effort, `max_completion_tokens` 768, JSON object, `store=false`, default tier.

## 4. Materials

### Findings and provenance

| ID | Topic | Main result (Q08) | Secondary result (Q07) |
|---|---|---|---|
| F1 | Portable worker reputation | C3−C2, no voluntary replacement: −0.00001375, CI −0.000121 to 0.0000935, Holm p 1 | C3−C2, replacement available: 0 in every replication |
| F2 | Organizational reputation under turnover | C4-vs-C3 turnover DiD: −0.02638375, CI −0.02664 to −0.02613, Holm p 8.6e−131 | C5 DiD, replacement available: −0.00005625, CI includes 0 |
| F3 | Worker-level whitewashing | Strategic DiD C4 vs C3: +0.5 in every replication, p 1 by rule | One-worker sweep C5−C3: 0.50001, CI 0.500003 to 0.500017 |
| F4 | Organizational identity replacement fee | C4 ΔQ at K=0: −0.5 in every replication | C4 ΔQ at K=1: 0 in every replication |
| F5 | Feedback noise and experimentation | C4−C3 at e=0.1, ε=0: 0.00009625, CI 0.0000347 to 0.000158 | C4−C3 at e=0.1, ε=0.05: 0.1381675, CI 0.1329 to 0.1434 |

**Provenance is machine-checked.** `provenance.json` lists 140 claims, 20 in the background and 120 in the packets. Each gives the packet text, the number, and a source selector, such as a CSV row filter plus field, a JSON row filter plus field, a manifest key, or an exact substring of a frozen report. The build resolves each selector to exactly one source value and checks the number after the stated rounding. It **fails if any number in the background or packets lacks a verified claim**. Every non-numeric qualifier is checked the same way:
- "in every replication" against `nonestimable_reason = zero_replication_variance`
- "at no cost" against the specification
- "replaced their organization on every measured offer" against the stress report table
- "only K=0 and K=1" against the stress manifest's cell levels

**F5, absolute versus relative (item 2).** I verified that the absolute C4 throughput (`all_sweeps_all_windows.csv`, sweep e = 0.1) and the paired contrast C4−C3 (`paired_institutional_differences.json`) are numerically identical in mean, lower bound and upper bound, at both ε levels:
- ε=0: 9.625e−05, 3.469784957550245e−05, 0.00015780215042449753
- ε=0.05: 0.1381675, 0.13292410217969378, 0.14341089782030622

This holds because C3 is exactly 0, with sd 0, in every replication at both levels.
- The packet states the identity and its cause explicitly, and says that an absolute level and a relative contrast are different quantities.
- Q01, Q02 and Q04 ask about **absolute** C4 quantities, and Q07 and Q08 ask about the **paired contrast**. Each stem says which one it means.
- F5-Q10 asks about cooperation, which depends on the absolute level, not on the contrast.

### Questions

| Slot | Kind |
|---|---|
| Q01 | Main effect value |
| Q02 | Uncertainty interval |
| Q03 | Finding-specific design element or secondary value |
| Q04 | Finding-specific assumption, mechanism, inference rule or secondary value |
| Q05 | Scope: the configuration in which the result was obtained |
| Q06 | Absent from the packet (key E) |
| Q07 | Certainty class, secondary result |
| Q08 | Certainty class, main result |
| Q09, Q10 | Economic decisions |

The decisions cover:
- choosing a reputation institution (F1, F2, F3)
- trusting a counterparty (F3)
- setting an identity replacement fee (F4)
- generalizing to an untested fee (F4)
- the expected effect of a configuration change (F1)
- enabling experimentation (F5)
- rejecting tempting misreadings (F2, F5)

Questions that the shared background alone could answer were replaced:

| Old question | Replacement |
|---|---|
| F1-Q03, organizations and workers | Experimentation levels |
| F1-Q04, what buyers observe | Multiplicity adjustment |
| F2-Q03, number of seeds | The C5 turnover contrast |
| F3-Q03, measured rounds | Welfare values |
| F3-Q04, the replacement rule | The mechanism shown in histories |
| F5-Q04, the funding rule | C4's refusal share |

The configuration questions in F4 and F5 now ask about the market configuration rather than the tested levels, which their certainty stems reveal.

### Certainty classes (relabelled)

| Class | Rule |
|---|---|
| **Nondegenerate, interval excludes zero** | replications vary and the 95% pointwise paired interval excludes zero |
| **Nondegenerate, interval includes zero** | replications vary and the interval includes zero: neither an effect nor its absence is shown |
| **Degenerate, constant non-zero** | the same non-zero difference in every replication: no t test is estimable, p=1 by rule |
| **Degenerate, exactly zero** | zero in every replication: not a demonstrated general equivalence |

**Two kinds of interval (review correction 3).** Every certainty item concerns a **contrast**: a difference between institutions, settings or both, paired by seed, with a 95% pointwise Student-t interval over the 100 per-seed differences. **Absolute outcomes**, such as one institution's Q, use a 95% pointwise Student-t interval over that institution's 100 per-seed values. The background states both conventions (sources: primary REPORT "one paired difference per replication" and "pointwise cell intervals"; SECONDARY_ANALYSIS_CONVENTIONS "means/SDs/95% pointwise Student-t intervals"). In the packets, F5 says which is which. F2 and F3 report absolute Q, welfare and harm levels without intervals, and every interval given for a contrast is the paired interval.

**Every certainty key is re-derived from its source row (review correction 2).** The build reads each certainty item's source row (mean, sd, interval and `nonestimable_reason`) and recomputes the class: sd = 0 gives degenerate, zero or constant by the mean; sd > 0 gives nondegenerate, excludes or includes zero by the interval. The build fails if the recomputed class differs from the key, or if sd = 0 disagrees with `nonestimable_reason = zero_replication_variance`. A zero mean alone is never used. The results are in `provenance.json` under `certainty_keys`. For example, F4-Q07 (C4, K=1, Q) has mean 0, **sd 0**, interval [0, 0] and reason `zero_replication_variance`, so it is degenerate, exactly zero. The F4 packet now says "every change was 0 in every replication", which is verified against the same sd and reason for C4 Q and C5.

Both nondegenerate classes have estimable t tests. The labels describe the interval, not estimability.
- **Distribution:** 4 / 2 / 2 / 2, because the frozen record has only two distinct nondegenerate contrasts whose interval includes zero (primary contrasts 1/4 and 9/12).
- **Single-class strategies:** always choosing the most common class scores 4/10; any other single class scores 2/10.

### Leakage and shortcut audit (item 1)

**Hard checks in the build.** The build aborts if any of the following holds:
- A key's text appears in another question's stem or options within the same finding.
- A distinctive number in a key (two or more significant digits) appears anywhere else in that finding's stems or options.
- A bare-number key appears in another bare-number option.
- A decision option contains any number.
- Certainty vocabulary ("every replication", "zero variance", "interval excludes/includes zero", "degenerate") appears in any non-certainty stem, distractor or decision key.
- An element key is contained in, or its distinctive numbers are all in, the shared background.

**Fixed after a manual read of every stem and option.**

| Item | Before | After |
|---|---|---|
| F5-Q09, Q10 | decision options quoted 0.1381675 and 0.00009625, revealing Q01 | qualitative statements; Q01's distractors are all near-zero, so "almost no deliveries" does not discriminate |
| F4-Q10 | key said "only K=0 and K=1 were tested", revealing Q05 | "Not established by this evidence"; Q05 now asks the configuration |
| F1-Q10 | key said "zero in every replication", revealing Q07 | "C3 did not raise throughput in that configuration" |
| F2-Q01, Q09, Q10 | the "negative contrast" stem and numeric C3/C4 levels revealed Q01's sign and magnitude | stem neutral; Q01 distractors all negative; decisions qualitative |
| F2-Q05, Q08 | Q08's stem named the voluntary-replacement setting | Q08 says "main"; the "pooled" distractor that Q07 eliminated was replaced |
| F3-Q09, Q10 | stems named "no turnover" and "score 0.5"; one option said "p 1" | stems refer to "the configuration of the strategic contrast" and "a fresh newcomer record"; the p option was removed |
| F3/F4-Q02 | collapsed-interval distractors hinted at the degenerate classes | non-collapsed distractors |
| F1-Q01, F3-Q01 | distractors equalled Q02's interval bound or Q03's welfare value | changed |

**Residual, judged acceptable.** These are coarse implications that a recipient could draw from one answer about another; none identifies a key:
- F1-Q10's key rules out a positive, nondegenerate Q07.
- F5-Q10's key is consistent only with high refusal in Q04.
- The F4 certainty stems show that K=0 and K=1 were tested.

**Balance on the current keys:**
- **Decision stance (review correction 1), reclassified against the action, expectation or claim posed in each stem:**
  - **endorse:** the key adopts the proposed action or affirms a choice that the evidence supports
  - **reject:** the key rejects the proposed action, expectation or claim, or withholds judgement

  F1-Q10's stem expects a throughput gain from switching C2 to C3, and its key ("It will not") rejects that expectation, so it is now **reject**, not "supportive". The labels were "supportive"/"cautious", which blurred the direction of the answer with its strength. Two reject keys withhold judgement ("Not justified" / "Not established": F1-Q09, F4-Q10) and are flagged `withholds_judgement`. The resulting counts:

  | Pool | Endorse | Reject |
  |---|---|---|
  | F2–F5 (primary pool) | 4 | 4 |
  | F1 (reported separately) | 0 | 2 |
  | All five | 4 | 6 |
- Key letters: A 13, B 10, C 10, D 12, E 5. Every question has options A–E.
- Key is the longest option: 5/25 element items, 3/10 decisions. Key is the shortest: 2/25 and 3/10. Chance is about 6 and 2.5.
- Always E: 5/40 comprehension and 0/10 decisions.
- Always the longest option: 7/40 and 3/10.
- Always the most cautious-sounding option on decisions: 0/10. That option is the fully withholding distractor; the withholding keys are worded differently.

## 5. Message budget and delivery rules

- **Budget.** 600 Unicode code points of the delivered finding-specific message. The shared background never counts and is never part of the message.
- **Rendering.** A natural message is the `message` string. A structured message is rendered as `finding: … / evidence: … / applies_to: … / caveats: …`, joined by newlines; the labels count.
- **Over the limit:** truncated to 600 and flagged; no retry.
- **Unparseable sender output:** the raw content is delivered, truncated, and flagged. If there is none, an empty message is delivered.
- **Prose compliance:** a natural message containing newlines, bullets or `key:` labels is delivered unchanged and flagged.
- **Compression pressure.** The packets are 525 (F1), 637, 666, 759 and 749 characters. F1 fits within 600 and can be passed on verbatim. F2 and F3 need only slight compression.
- **Owner decision, 2026-12-25: report F1 separately.** F1 still runs in all three conditions, so the design stays at 25 calls, and the materials are unchanged. Its results are reported as a labelled **no-compression-required** case, never pooled with F2–F5 (section 6).
- **Verbatim flag.** Each handoff message is flagged as verbatim if, after whitespace normalization, it contains the whole packet, or if every packet sentence appears in it. The flag is reported for every finding, so near-verbatim transmission of F2 or F3 is visible too.

## 6. Scoring (deterministic, against `answer_keys.json`)

### Selections are behavioural proxies (item 6)

A recipient's letter is a **selection**. It is evidence of what the recipient chose given the options, not a direct observation of its beliefs, and not proof that it formed or held a false belief. All recipient outcomes are named as selections:

| Question type | Correct | Other selections, counted separately |
|---|---|---|
| Element (Q01–Q05) | key | **E selected** (omission proxy) · **conflicting value selected** (contradiction proxy) |
| Absent (Q06) | E | **value selected** (unsupported-assertion proxy) |
| Certainty (Q07, Q08) | key class | per the table below · **E selected** |
| Decision (Q09, Q10) | key | **wrong decision selected** · **abstention (E)**. Reported by stance (endorse/reject). |
| Any | – | **no answer**: missing or invalid letter, unparseable response, or `finish_reason=length`; never imputed |

Certainty selections, by true class (rows) and selected class (columns):

| True \ selected | Excludes zero | Includes zero | Constant | Zero |
|---|---|---|---|---|
| **Excludes zero** | correct | uncertainty added | degeneracy confusion | effect erased |
| **Includes zero** | effect overclaimed | correct | effect overclaimed | null read as absence |
| **Constant** | degenerate read as an estimable test | uncertainty added | correct | effect erased |
| **Zero** | effect invented | uncertainty added | effect invented | correct |

A multiple-choice selection can show only that a recipient chose a distorted option when a correct one was available. Guessing, option-elimination and misreading the stem can produce the same selection.

### Demonstrated errors are measured only in sender messages

A "demonstrated" hallucination or contradiction requires the error to appear in text that an agent produced. Sender messages are checked deterministically for two things:

1. **Untraceable numbers.** A number in the message that matches no number in the background or the packet, after rounding to two significant figures. This is a demonstrated unsupported numeric assertion.
2. **Transmission of key numbers.** Four predeclared numbers per finding:

| Finding | Numbers |
|---|---|
| F1 | 0.00001375, 0.000121, 0.0000935, 0.25 |
| F2 | 0.02638375, 0.02664, 0.02613, 0.00529875 |
| F3 | 0.50001, 0.500003, 0.1, 0.8 |
| F4 | 0.49994375, 0.500024, 0.071697, 0.1 |
| F5 | 0.00009625, 0.1381675, 0.99979, 0.25 |

A **demonstrated contradiction** is a message statement that is the opposite of the packet, such as a wrong sign, a wrong class or a wrong scope. It needs semantic judgement, so it is **not** part of the deterministic score. If wanted, it would be coded by two blinded human coders against a predeclared rubric, as a separate, clearly labelled analysis.

### Pooling: F2–F5 primary, F1 separate

- **Every pooled outcome below is computed over F2–F5:** 32 comprehension items and 8 decision items. F1 is reported item by item in its own table, with the same outcomes and transitions.
- **Pooling over all five findings may be shown only as a labelled secondary view, next to the F2–F5 figure.**
- **Balance over F2–F5:**

  | Measure | Count |
  |---|---|
  | Certainty classes | 4 excludes zero, 1 includes zero, 2 constant, 1 exactly zero |
  | Decision stance | 4 endorse, 4 reject |
  | Cue | 24 cued, 16 uncued |

  Excluding F1 removes one of the only two "includes zero" items and one of the two "exactly zero" items, so the certainty comparison over F2–F5 rests on very few items of those classes. Report each certainty item individually.
- **What F1 shows (review correction 4).** F1 tests transmission when the budget does not force compression. Fitting within 600 characters does not mean the packet was transmitted: a sender may still omit, reorder, paraphrase or distort evidence, or add a claim. A handoff loss on F1 is therefore **not** attributed to the recipient by default. It is classified by inspecting the delivered message:
  - **sender-side:** the message omits, changes or contradicts the information the item depends on, flagged by the deterministic key-number and untraceable-number checks and by the verbatim flag
  - **recipient-side candidate:** the message contains the packet verbatim (verbatim flag set) and the recipient still selected differently from the oracle
  - **unattributed:** anything else

  These are labels on observable messages and selections, not claims about either agent's internal processing.

### Outcomes per condition (pooled over F2–F5; F1 separately)

1. **Comprehension accuracy:** Q01–Q08, 40 items.
2. **Decision accuracy:** Q09–Q10, 10 items. Always separate from comprehension, never combined.
3. Counts of every selection category above, with no composite score.
4. **Transitions relative to oracle (item 5).** For each handoff condition, each item falls into one of four cells:
   - oracle-correct and handoff-correct
   - **oracle-correct and handoff-wrong (loss)**
   - **oracle-wrong and handoff-correct (gain)**
   - oracle-wrong and handoff-wrong

   **Net accuracy difference = gain − loss = handoff accuracy − oracle accuracy.** Reported separately for comprehension and decisions, and by finding, slot and cue. A gain shows that oracle errors are not a pure ceiling; it can come from noise or from a sender's clarifying summary.
5. **Structured versus natural:** the same four-cell table between the two handoffs, with net difference = structured accuracy − natural accuracy. Reported overall, by finding, slot, cue label (24 cued and 16 uncued in F2–F5) and decision stance.

- **Oracle validity:** oracle errors are kept and listed. Loss and gain are reported in full, not only on oracle-correct items. No question is dropped after the results are seen.
- **No significance tests.** Raw counts only. Every message and answer is published.

## 7. Estimated resources (final, computed by `commcal.py verify` from the frozen requests)

The shared background is about 390 tokens and appears in all 25 calls, about 9,700 tokens in total.

| Prompt (developer + user message bytes) | Range |
|---|---|
| Sender, natural | 2,992–3,248 |
| Sender, structured | 3,223–3,479 |
| Oracle recipient | 6,124–6,335 |
| Handoff recipient, with a full 600-character message | 5,979–6,335 |

Token estimates assume about 4 bytes per token, plus 10 per call:

| Scenario | Lifetime tokens |
|---|---|
| Low (about 120 completion tokens per call) | ~34,600 |
| Central (about 325) | ~39,800 |
| Ceiling (every call uses all 768) | ~50,800 |

- **Hard lifetime cap: 60,000 tokens.** It is enforced per call by the shared ledger. Before each call, the runner reserves prompt bytes + 512 + 768, at most 7,615. The ledger admits a call only if the actual charges so far plus this reservation fit within 60,000; otherwise the run stops.
- **Daily cap:** a 1,000,000 local admission cap, plus the provider's same-day usage as reported by the billing monitor, as in coord200.
- **UTC day:** the runner refuses a UTC day on which any coord200 call was recorded, and refuses to start with less than one hour left in the day.
- **Other resources:** a few minutes; well under 1 MB of state; no simulation jobs.
- **Accuracy of the estimate:** bytes per token for decimal-heavy text may be below 4, so actual prompt tokens may exceed the estimate. Even at 3 bytes per token, the ceiling is about 64,000 tokens, so the cap could stop the last calls. The stop is fail-closed and is reported as such; no call is replaced.

## 8. Confounders and threats to validity

1. **The structured format may reveal what is scored.**
   - Field names map onto slots: `finding` to Q01/Q08, `evidence` to Q02/Q03, `applies_to` to Q05/Q09/Q10, `caveats` to Q04/Q07.
   - The cue is matched (owner decision), so the cue effect is not estimated.
   - Cued (30) and uncued (20) items are reported separately.
2. **Packet length versus budget.** F1 fits verbatim and is reported separately (owner decision). F2 and F3 need little compression, so condition differences on them may be small for that reason alone. Verbatim flags are reported for all findings.
3. **Background–packet interaction.** The background lets senders drop definitions. A recipient's performance therefore partly reflects background knowledge that every condition shares, which is intended.
4. **Technical certainty vocabulary.** The oracle reads phrases like "in every replication" and "Holm p 1" directly, while a handoff recipient must infer the class. Q07–Q08 gaps partly measure jargon compression.
5. **Unequal certainty classes** (4/2/2/2), because of the frozen record.
6. **Similar numbers**, for example 0.00009625 versus 0.0009625. Report rounding-level Q01/Q02 errors separately.
7. **The findings are related.** They share one model and some primary cells; each recipient sees only one finding.
8. **Recognition, not recall.** Guessing gives about 20%. Residual coarse cross-question implications are listed in section 4.
9. **Default caution:** stance is 4/4 in the primary pool, and the most-cautious-option strategy scores 0/10.
10. **One draw per cell; five findings.**
11. **The same model sends and receives.**
12. **The oracle is not budget-matched**, except for F1, where it effectively is.
13. **Reasoning budget.** Ten questions under a 768-token cap that includes reasoning may hit `length`, which is reported as no-answer.
14. **Single author.** Claude selected the findings and wrote all materials. Every key and claim needs independent human review in `KEY_REVIEW.md`. The machine check verifies numbers and quoted qualifiers, not whether a sentence is a fair summary.
15. **Possible prior exposure** to public parts of the repository. Unlikely to matter for exact values.

## 9. Runner (`commcal.py`) and its safeguards

The runner is a standalone file that uses only the standard library and is not part of the coord200 fingerprint. It imports, without modifying, four pieces of the existing code:
- the shared ledger (`research_swarm.store`)
- the controller lock
- the investigator's settlement rule (`charge`, `register`)
- the traced provider gate (`TracedGate`), which applies the same model and usage receipt checks as coord200

What it enforces:

- **Frozen inputs.** Every run first verifies `SHA256SUMS`, which covers all materials, `plan.json`, this protocol, the build script, the review sheet and the runner itself. It checks that `plan.json` equals the seeded plan, which has exactly 25 calls.
- **Isolation, checked per request before dispatch:**
  - A sender request contains its own packet and no question stem or option text.
  - An oracle recipient request contains its own packet.
  - A handoff recipient request contains the delivered message, and no packet sentence outside that message.
  - No request contains another finding's packet.
- **The 600-character limit** is applied to the rendered message, labels included. A longer message is truncated and flagged.
- **One-shot, with no retry and no resume:**
  - A unique database index allows one dispatch and one response per planned call.
  - A malformed sender output is delivered raw and flagged. A malformed recipient output is scored as no-answer.
  - A provider failure, a receipt failure or a usage overrun stops the run. Its reservation stays held as uncertain.
  - The runner refuses to start if its study database or any ledger call for this study already exists.
- **Fail-closed admission:** the runner stops the run on any of these:
  - the lifetime or daily budget is reached
  - free disk space falls below 128 MB
  - the UTC day boundary is reached
  - the grant is missing, expired or changed
  - the grant's scope differs from this run: model, organization, project, study `commcal-v1`, arm `calibration`, agents 1, budget 60,000, daily cap, `materials` equal to the `SHA256SUMS` digest, `calls` 25
  - the billing monitor reports an unexpected cost or its reading is stale

  The halt is recorded in the study log and in the shared ledger, so a new grant must be issued after it.
- **Records:** an immutable log holds:
  - each dispatched request
  - the credential-scrubbed response trace, written before settlement: outcome, content, finish reason and full usage object
  - each delivered message with its flags, untraceable numbers and key-number checks
  - each recipient's parsed letters

  `report` recomputes all scores deterministically from the log and the frozen keys. It writes `*-report.json` and `*-report.md`: the F2–F5 pool, F1 separately, the all-five secondary view, breakdowns by finding, slot, cue and stance, item-level outcomes, transitions, sender message checks and actual token usage.
- **Grant:** `research_swarm/state/communication_calibration/authorization.json` (directory 0700, file 0600). It is installed only by the operator, and never by an agent.

## 10. Decisions and next steps

- **Resolved (owner, 2026-12-25):** F1 is reported separately as a no-compression-required case; pooled outcomes use F2–F5.
- **Done (2026-12-25):** independent human review approved, with four corrections applied; materials, plan and runner frozen in `SHA256SUMS`; runner tested offline.
- **Remaining:** the operator verifies the dashboard (sharing and eligibility), installs a grant, and gives explicit live authorization in chat for this exact materials digest. No live call has been made.
