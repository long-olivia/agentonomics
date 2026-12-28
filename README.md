# Agentonomics

Agentonomics is a research project about **accountability when identities are cheap to replace**, and about **whether teams of AI research agents can coordinate on real evidence**. The original program had two layers:

1. A deterministic economic simulation of organizations, replaceable workers and buyers who rely on reputation. Its campaigns are complete and frozen.
2. A research harness in which language-model "investigators" choose questions, run bounded experiments against that simulation, and hand results to one another. One live pilot exposed a coordination failure. A redesigned harness has been built and validated offline; its first live calibration has not been run.

The work later expanded to communication, persistent research teams, and markets for evidence. In one GPT-5.4 market, eleven settled answers cited evidence acquired from suppliers. One further purchase paid out even though the buyer had already dispatched its decision using its own experiment.

A follow-up replayed one of those purchases with the supplier's report altered in transit. The buyer relied on it, answered wrongly and lost its stake. When answers had to cite evidence the buyer could access, it held off, obtained the certified record in scheduled follow-up turns, spotted the error unprompted and answered correctly. The rule also delayed the correct answer when the report was accurate. This is one run per condition from one world ([results](matched_fault/VERIFICATION.md#results-december-27)). Whether such an error spreads beyond the first buyer remains open.

| Start here | Use |
|---|---|
| [Study register](STUDIES.md) | Execution status, result, historical protocol and provenance for each study |
| [Reliance audit](matched_fault/RELIANCE.md) | All fourteen deliveries linked to buyer prompts and settled actions |
| [Evidence at settlement](matched_fault/VERIFICATION.md) | Protocol and results for the evidence rule and recovery runs |
| [Morning handoff](MORNING_HANDOFF.md) | Matched fault protocol, fixture results and operator commands |

Everything below is a model result or an observation of one specific system. Nothing here measures real organizations, and one pilot cannot estimate how well language models do research in general.

## Why study this

If cheap, replaceable software agents someday buy and sell services, the actor that earned a reputation may not be the one you deal with next time. A worker can be swapped out, or the organization behind it can rebrand. Reputation systems assume some identity persists long enough to be held accountable. We wanted to know which identity layer has to persist, and what happens when starting over is free.

The second question is about research itself. If several AI agents investigate a problem together, do corrections reach the agents relying on an outdated result? Do conclusions survive a handoff with their scope, units and caveats intact? And does a team produce more checkable knowledge per unit of compute than one agent or a simple script?

## Layer 1: the economic simulation

Twenty organizations each run two workers across two marketplaces. Each round, an organization receives one offer. It decides whether to deliver or withhold and whether to replace a worker so it gets a fresh reputation. Organizations maximize profit with an exact three-step planner. Buyers see only the reputation their institution exposes and fund a seller whose score is at least 0.5. Five reputation institutions are compared:

| | Institution |
|---|---|
| C1 | No reputation |
| C2 | Per-marketplace worker records |
| C3 | Portable worker records |
| C4 | Portable organizational records |
| C5 | Equal blend of worker and organizational scores |

The primary factorial has 80 cells with 100 paired seeds each. Sensitivity sweeps, organizational replacement and an all-worker replacement "pulse" add further campaigns, for **23,400 new trajectories** in total. Matched baseline references and overlapping panels are not independent replications.

### What we found

- **Portable worker reputation did not help.** No primary test showed an improvement of C3 over C2. That is not proof of equivalence.
- **Organizational records resist cheap worker swaps.** When worker replacement was available, C3 organizations reset a bad score to the newcomer value, got funded, then withheld delivery. Throughput was 0. Under C4/C5 a worker reset cannot erase the organization's record, and throughput was 0.5. Every replication agreed, so the significance test is formally non-estimable under the frozen conventions. This is a strong regularity of the model, not a theorem.
- **The advantage moves when a higher layer becomes cheap.** If the *organization* itself can be replaced for free, C4/C5 organizations reset on every measured offer. They delivered nothing and every funded buyer was harmed. With a replacement fee of 1, no organizational resets were chosen and outcomes matched baseline.
- **The ordering is conditional.** A moderate worker-replacement cost made individual records slightly better than organizational ones. Feedback noise, pessimistic entry beliefs, a one-step horizon or zero discounting each changed or erased the effects. Persistent records can also preserve erroneous penalties.
- **A one-time replacement of all workers** briefly raised C2 throughput (+0.10 per offer over the next 10 rounds) and had no effect on the other institutions in the sampled configuration.

A cautious reading is that accountability may need to attach to whichever identity layer is expensive to abandon. The model fixes prices, uses exogenous matching and heuristic buyer beliefs, and plans over a finite horizon. It establishes neither fee thresholds that hold in general nor that new institutions are needed beyond existing legal or contractual mechanisms. See the [research memo](RESEARCH_MEMO.md) for the exact estimates, intervals and inference conventions.

## Layer 2: AI investigators and an observed coordination failure

### Pilot 2

Ten investigators running `gpt-5.4-mini` could write hypotheses, propose experiments over 80 reset-fee configurations, review each other's work, message and delegate. A 4×4 MAP-Elites archive suggested a "parent" result in every prompt.

The pilot used **200 calls and 289,355 tokens**. **96% of those tokens went to reviews**: 190 of the 200 turns. There were eight hypotheses, one executed experiment, one rejected turn, and no messages or delegations.

That one experiment (event 48) ran a single configuration, institution C5 at fee 0.2 on two seeds, although its note described a sweep. Because it was the only archive entry, it became the suggested parent for all 183 later dispatches. All ten agents cited it, 177 reviews cited it directly, and later reviews described it and a memo excerpt as "paired screens". They extended its conclusions to other institutions and repeatedly proposed follow-ups that nobody ran. Five reviews were verbatim copies; text uniqueness says nothing about how many reviews were *semantically* new.

### Why the loop was stable (hypotheses, not established causes)

- A single occupied archive cell meant the same parent was shown to everyone.
- Restating a caveat with one citation was enough to pass review validation.
- Each agent's recent reviews fed back into its own context.
- Submitting a test took a separate turn that competed with reviewing, and a delegation had no owner and no route back to the requester.

Low reasoning effort, limited retrieval and model choice may also matter. One observational run cannot separate these mechanisms. The [Pilot 2 audit](research_swarm/PILOT2_REDESIGN.md) has the examples and the evidence queries.

### The redesigned harness

The [investigator workflow](research_swarm/investigator/README.md) changes the structure rather than the model:

- **Durable questions with ownership.** An investigator can open, offer, claim, release, resolve or abandon a question. Claims are renewable 30-minute leases, so abandoned work can be picked up.
- **Executable comparisons.** A critique can carry a typed paired comparison (`paired_reset_v1`), which a trusted worker runs in a sandboxed process. Identical submissions share one job. The **receipt** records the design, seeds, per-seed measurements and a result hash, and goes back to the requester and the question owner.
- **Evidence is separated from interpretation.** Proposals and citations add no measurements. Receipts are the only measured evidence, and repeated citations add no independent evidence.
- **Search, waiting and targeted corrections.** Investigators retrieve evidence when they ask for it instead of having a parent pushed at them. They can sleep without spending tokens until mail arrives. An operator can deliver a revision to a chosen investigator and trace who saw it and who kept citing the old version.
- **Honest accounting.** One shared SQLite ledger reserves tokens before every call. A crash leaves the reservation charged as uncertain. Billing gates check grants, organization usage, project costs and the UTC day.
- **Full decision traces.** Every provider reply is stored as received, before any normalization, together with its finish reason, detailed usage and its validation outcome (accepted, rejected or rewritten). Provider errors are recorded explicitly. Credentials and headers are never stored.

The harness was validated offline only: 885 tests, a replay that reproduces Pilot 2's accounting from the frozen ledger, and scripted end-to-end runs. Scripted agents test the plumbing and say nothing about model productivity.

### Frozen proposal for a two-condition calibration

The frozen design asks one question: **does letting an investigator critique and submit a test in the same turn turn more gaps into tested evidence?** Two fresh studies (`combined`, `separate`), each with five investigators and up to 20 calls per investigator, are capped together at 200 calls and 500,000 tokens. Everything else is identical. The run order was drawn in advance. The primary endpoint is blinded-reviewer-accepted claims that survive a predeclared held-out check, per 100,000 provider tokens. Nulls, refutations and zero completed tests are valid outcomes. The public manifests are in [`research_swarm/calibration-200/`](research_swarm/calibration-200/). A held-out confirmation panel (100 seeds the investigators cannot use) and a blinded scoring rubric were frozen before either study; see the [confirmation protocol](research_swarm/calibration-200/CONFIRMATION_PROTOCOL.md) and [rubric](research_swarm/calibration-200/RUBRIC.md). Held-out seeds test robustness within the simulation's assumptions, not external validity. No live calls have been made under this design.

## Open questions

- Does same-turn submission, on-demand retrieval, or more reasoning budget change research output, and by how much each, under matched token budgets?
- Do multi-agent teams beat a single agent, or a deterministic search script that can exhaust the 80 configurations, on checkable findings per token and per CPU second?
- How quickly do corrections spread, and how much stale reliance remains after an agent has been shown the correction?
- How do you measure semantic novelty and preserved meaning across handoffs without a human reviewing every claim?
- Can agents safely propose *new* institutional rules? That requires independent oracles, isolation and validation before any proposal runs.
- The economic next question: can honest organizations make incompatible commitments against shared resources because of information latency? How does that compare with conventional automated firms and ordinary reservation mechanisms?

## Reproduce and verify

Requires Python 3.11+ on macOS or Linux. None of these commands make network calls.

```bash
python3 -m pytest -q tests research_swarm
```

```bash
shasum -a 256 artifacts/*/frozen_manifest.json
```

```bash
python3 -m research_swarm.investigator
```

The last command runs the scripted two-investigator fixture against the real evaluator. Frozen campaign reports, manifests, execution locks and event streams live under [`artifacts/`](artifacts/). The Pilot 2 ledger snapshot is kept locally and is not in Git. Its SHA-256 is listed in the [handoff](research_swarm/HANDOFF.md).

## Repository map

| Path | Contents |
|---|---|
| [RESEARCH_MEMO.md](RESEARCH_MEMO.md) | Findings, estimates and interpretation for the economic model |
| [SPECIFICATION.md](SPECIFICATION.md), [ASSUMPTIONS.md](ASSUMPTIONS.md) | Model specification and registered assumptions |
| `*_CONVENTIONS.md` | Frozen analysis conventions for each campaign |
| [IMPLEMENTATION.md](IMPLEMENTATION.md) | Stage-by-stage implementation record for the simulation kernels |
| `agentonomics/`, `tests/` | Simulation kernels, campaigns and their tests |
| `artifacts/` | Frozen campaign outputs (read-only) |
| [research_swarm/PILOT2_REDESIGN.md](research_swarm/PILOT2_REDESIGN.md) | Pilot 2 audit and the approved redesign |
| [research_swarm/investigator/](research_swarm/investigator/README.md) | Redesigned investigator harness |
| [research_swarm/README.md](research_swarm/README.md) | Original swarm harness and live-operations guide |
| [research_swarm/HANDOFF.md](research_swarm/HANDOFF.md) | Current operational status and calibration procedure |
| [AGENTS.md](AGENTS.md) | Instructions for coding agents working in this repository |

## Design influences

The harness borrows ideas from [Karpathy's autoresearch](https://github.com/karpathy/autoresearch) (a fixed evaluator and bounded trials), [Cursor's continuous executor](https://cursor.com/blog/self-driving-codebases) (ownership and return paths for asynchronous work), [Sakana AI Scientist v3](https://github.com/SakanaAI/AI-Scientist-v3) (tracing claims to computations), the [OpenHands SDK](https://github.com/openhands/software-agent-sdk) (resumable state and explicit tool contracts) and [OpenEvolve](https://github.com/algorithmicsuperintelligence/openevolve) (behavioral archives). The runtime itself uses only the Python standard library and this repository's kernels.

## Research diary

This diary is **append-only**. New entries go at the end. Earlier entries are not rewritten; a later correction is added as a new, dated note. Dates use US Eastern time (EST, UTC−5), the time zone of the repository's commits. Recorded UTC timestamps are quoted where they exist. Each entry separates what was **observed** from **hypotheses** and **planned** work. Sources are Git history, the frozen artifact manifests and reports, the local Pilot 2 ledger snapshot and the documents linked here.

### 2026-12-23: protocol proposal

**Research question.** Does making an agent's transaction history portable across independent marketplaces improve cooperation and surplus? Does attaching history to a persistent organization preserve those effects when agents are replaced? ([SPECIFICATION.md](SPECIFICATION.md) §1)

**Architecture (proposed, not built).** A binary-service moral-hazard market adapted from the dynamic reputational-capital model in *Tempting the Agent*. It has buyers, several marketplaces, organizations with replaceable workers, and five reputation institutions. Every design choice and numerical setting is classified in [ASSUMPTIONS.md](ASSUMPTIONS.md).

**Observed.** Both documents are dated 2026-12-23 and marked "proposal for human review". They record that the source papers were examined in full text that day. No simulation or experiment is recorded for this date. The repository history cannot establish that no earlier activity took place.

**Limitations.** At this stage the protocol was a proposal. Hypotheses were declared two-sided, and no institutional ordering was assumed.

**Next decision.** Implementation was to begin only after the protocol was approved. The approval date is not recorded in the repository. The Stage 1–4 kernels ([IMPLEMENTATION.md](IMPLEMENTATION.md)) first appear in the 2026-12-24 commit, and their exact build dates are not recorded.

### 2026-12-24: economic simulation campaigns

**Research question.** The same as 2026-12-23, plus the then-deferred stresses: replacing the organization's identity, and replacing all workers at once (the "pulse").

**Architecture.** Deterministic kernels in `agentonomics/`: settlement, market state, five reputation projections, an exact finite-horizon profit planner (H=3, δ=0.95), a round-based runner, and event-keyed randomness that keeps treatments paired. Campaigns are source-locked, checksummed and resumable.

**Observed, in order:**
- **Feasibility pilot,** executed 2026-12-24. 306 unique runs over all 80 primary cells finished in 813 s, with a peak of about 1.28 GiB.
- **Optimization and storage benchmark.** 72 probes showed no decision discrepancy against the reference planner.
- **Production-length validation** (O20/T500).
- **Primary campaign** frozen at 17:38 UTC (12:38 EST): 8,000 trajectories.
- **Supported sensitivity sweeps** frozen at 20:14 UTC (15:14 EST): 12,400 new trajectories plus 1,000 primary references.
- **Organizational-replacement and pulse campaign** frozen at 01:12 UTC on 12-25 (20:12 EST on 12-24): 3,000 new trajectories plus 2,000 references.
- **Research memo** dated 24 December 2026. All of this was committed at 21:11 EST.

The findings are summarized in [What we found](#what-we-found) and given in full in the [memo](RESEARCH_MEMO.md):
- No primary improvement from portable worker reputation.
- Organizational records resisting worker-level evasion, with the advantage disappearing when organizational replacement is free.
- An ordering that depends on costs, noise, priors and horizon.

**Limitations.** These are model results under fixed prices, exogenous matching, heuristic buyer beliefs and finite-horizon planning. Baseline references and overlapping panels are not independent replications. Some contrasts have zero variance and are formally non-estimable under the frozen conventions.

**Next decision.** The memo named shared-resource commitments under information latency as the next economic question; nothing has been built for it. The repository's next step instead became a second research layer: language-model investigators working on this simulation.

### 2026-12-25: live LLM pilots, audit and redesign

**Research question.** Can several AI investigators turn gaps in evidence into tested, correctly scoped findings? Do they coordinate on real evidence?

**Architecture of the first harness (legacy swarm, `research_swarm/`, committed at 14:12 EST).**
- Agents and model: `gpt-5.4-mini-2026-03-17` at low reasoning, 768 completion tokens.
- Context: each prompt held the seed memo excerpt, the agent's last three actions, up to four unread items, and a uniformly sampled occupied cell of a 4×4 MAP-Elites archive as a suggested parent.
- Actions: hypothesis, experiment, review, message or delegate, one per turn.
- Experiments: a design space of 80 configurations on two fixed seeds.
- Accounting: a shared SQLite ledger that reserved tokens before each call.

**Observed (live ledger, all on 2026-12-25 UTC):**
- `calibration/swarm` at about 14:01 EST: 2 agents, 4 calls, 3,206 tokens, one hypothesis and three reviews.
- `pilot/swarm` at about 14:02 EST: halted with a `RuntimeError` before making any call. The ledger records only the exception type.
- `calibration2/swarm` at about 14:08 EST: 2 agents, 4 calls, 3,306 tokens, one hypothesis and three reviews.
- **Pilot 2** (`pilot2/swarm`) from about 14:08 to 14:09 EST: 10 agents, 200 calls, 289,355 tokens. 190 turns were reviews, using 95.9% of tokens. There were 8 hypotheses, one executed experiment, one rejected turn, and no messages or delegations.
  - That experiment ran a single configuration although its note described a sweep. It was then the suggested parent for all 183 later dispatches, and all ten agents cited it.
  - Reviews expanded its scope beyond what it measured.
  - Five reviews were verbatim copies.

  Details are in [Pilot 2](#pilot-2) and the [audit](research_swarm/PILOT2_REDESIGN.md).

**Hypotheses, not established.** These are possible causes of the review loop; one observational run cannot separate them:
- A single archive cell meant every agent was shown the same parent.
- A caveat with one citation was enough to pass review validation.
- Recent reviews fed back into each agent's own memory.
- Submitting a test cost a separate turn.
- Delegation had no owner and no route back to the requester.
- Low reasoning effort and model choice may also contribute.

**Design decisions (committed 14:30–15:03 EST).**
- Built the investigator harness and an offline replay of Pilot 2. Replay reproduces its accounting exactly, but the model outputs themselves cannot be regenerated.
- Froze a two-condition calibration of up to 200 calls.
- Added verbatim response traces.
- Froze a held-out confirmation panel, a blinded rubric and the prefix analysis convention.
- Wrote an operator runbook.

Development was moved from one coding agent to another through [HANDOFF.md](research_swarm/HANDOFF.md). The offline suite passes 885 tests. **No coord200 call has been made.** The preflight found that this UTC day's existing usage leaves too little headroom under the 1,000,000-token daily cap.

#### Current investigator architecture (as frozen for coord200)

| Component | Implementation |
|---|---|
| **Population** | Five investigators (identities 0–4) per study. One shared (`swarm`) scope per study. Separate studies keep separate scientific databases and share one billing ledger. |
| **Model and reasoning** | `gpt-5.4-mini-2026-03-17`, profile `pilot`: low reasoning effort, at most 768 completion tokens, JSON-object responses, `store=false`. |
| **Context construction** | Rebuilt from the database on every call. It contains the first memo excerpt, the investigator's two most recent own records, up to three questions it owns, up to three unread inbox items (deliveries, revisions, messages, search matches, availability notices) and the visible records those items cite. Receipts appear in brief unless the investigator searched for them, in which case per-seed measurements are shown. Long text fields are trimmed to 320 bytes if the state exceeds 18 KB. No archive parent is pushed automatically. The initial memo excerpt and inbox deliveries are still supplied, and anything else is retrieved by search. |
| **Persistent memory** | There is no conversation history across calls. Persistence is the study's SQLite record: immutable events, owned questions, an inbox cursor and a sleep flag per investigator. |
| **Action space** | 13 kinds: `question`, `offer`, `claim`, `release`, `resolve`, `abandon`, `review`, `hypothesis`, `message`, `search`, `wait`, `primitive` (an unexecuted proposal for a new capability) and `submit`. Each action carries text of 1–600 characters and 0–4 visible citations. A review needs a citation, and reviews and hypotheses can mark which citations they challenge. |
| **Communication** | Identical in both conditions. Direct messages go to a named peer. Offers and releases notify every peer. Receipts are delivered to each requester and to the linked question's owner and author. Search results are private to the searcher. An operator can deliver a targeted revision with `correct`. |
| **Question ownership** | Opening a question makes its author the owner, with a 30-minute renewable lease. An offer leaves a question open for anyone to claim. Claims are serialized by SQLite, and an expired lease can be reclaimed. Release, resolve and abandon change state and are visible to others. |
| **Scheduling** | An asyncio controller cycles through investigators in round-robin order. Each has at most one call in flight. Live admissions are spaced at least 0.25 s apart, so up to five calls can be in flight. A waiting investigator is skipped until mail arrives. Each investigator gets at most 20 calls, and the count survives restarts. The run ends when everyone is idle with no queued jobs, or when the token budget is exhausted. |
| **Experiment execution** | Only `paired_reset_v1` runs. A submission gives a typed control and treatment (institution, ε, fee K) and 1–4 seeds from 0–9999. A trusted subprocess executes it with an empty environment and a temporary directory, under a 10 s CPU limit, a 30 s wall timeout and no file writes (plus 512 MiB of memory on Linux). Identical specifications within a study share one job, and one job runs at a time. |
| **Evidence lineage** | Events are immutable, enforced by database triggers. Each record carries backward citation edges and evidence roots for source, shock family and trajectory. A receipt records the canonical design, evaluator version, originating submission and an artifact hash. The prompt shown on each call is stored, along with the verbatim provider reply, finish reason and usage, and whether the reply was accepted, rejected or rewritten. The report also lists exact repeats and who cited a superseded record after a revision. |
| **Resource limits** | Per study: 250,000 lifetime tokens, including outstanding reservations. A daily admission cap of 1,000,000 that counts local and organization usage. At most 24,000 tokens reserved per request. No new calls in the last 2 minutes of each UTC day. A scoped, expiring operator grant. Live spend monitoring no more than 60 s old. At least 128 MiB of free disk. |

```mermaid
flowchart LR
  subgraph Study["Study (one per condition)"]
    I["5 investigators<br/>gpt-5.4-mini, low reasoning"]
    C["Context builder<br/>own records, owned questions,<br/>inbox, cited records"]
    V["Action validation<br/>13 action kinds"]
    DB[("Study database<br/>immutable events, questions,<br/>jobs, responses, validations")]
  end
  S["Scheduler and billing gate<br/>reservation, grant, monitor,<br/>UTC cutoff"]
  L[("Shared billing ledger")]
  P["Provider API"]
  Q["Job queue<br/>deduplicated specs"]
  W["Sandboxed worker<br/>paired_reset_v1 on<br/>economic kernels"]
  DB --> C --> S
  S <--> L
  S --> P --> S
  S -->|verbatim reply trace| DB
  S --> V --> DB
  V -->|valid submission| Q --> W -->|receipt| DB
  DB -->|deliveries, messages,<br/>offers, search matches| C
  I -.-> C
```

**How this differs from Pilot 2:**

| | Pilot 2 harness | Current investigator harness |
|---|---|---|
| Parent exposure | A sampled archive elite was pushed into every prompt | No automatic archive parent; the seed excerpt and inbox deliveries are still supplied, and other evidence is retrieved by search |
| Follow-up work | "Test this next" was text with no owner | Questions have owners, leases, offers and handoffs |
| Testing a gap | A separate experiment turn competed with reviewing | In the `combined` condition a critique can carry an experiment; in `separate`, a dedicated submit turn is required |
| Results | Ten agents could cite one measurement as if it were many | Receipts are distinct from proposals and citations; independence comes from shock families |
| Delegation | Text delivered to a peer, with no return path | Receipts go back to requesters and question owners |
| Idle behaviour | Every turn spent tokens | `wait` sleeps without spending tokens until mail arrives |
| Decision trace | Parsed actions and rejection reasons only | Verbatim replies, finish reasons, usage and validation outcomes |

**The coord200 conditions.** `coord200-combined` and `coord200-separate` **both allow inter-agent communication**: the same messages, offers, deliveries, search, ownership and waiting. They differ in one respect only:
- In `combined`, a review, hypothesis, question or claim may include an executable comparison, so a critique and its test can be made in the same turn.
- In `separate`, only a dedicated `submit` action can launch a comparison. Verified against the controller (`turn` in `research_swarm/investigator/__main__.py`) and an offline run of `work.settle`:
  - If a reply parses as a JSON object whose kind is not `submit` and that includes an `experiment` field, the controller replaces it with `{"kind":"combined submission disabled"}` before validation.
  - Validation then rejects the turn as `unknown action`. The **whole action is rejected**, including its critique, which is not recorded as a review. The investigator sees only a generic rejection record. The turn still uses one of its 20 calls and its tokens.
  - The original reply is preserved verbatim in `responses`. The rejection and the replacement text are stored in `validations`.
  - A non-submit action with a `prediction` but no `experiment` is not rewritten. It is recorded, followed by a `declined` record, exactly as in `combined`.
  - A `submit` without an experiment is rejected (`submit requires a comparison`).
  - Unparseable replies are rejected without any rewrite.

Everything else is held fixed: population, model, reasoning profile, sources, evaluator, budgets and confirmation rules.

**Architecture limitations (potential confounders, not established causes).** Several fixed design choices may affect how often investigators communicate and how faithfully meaning survives a handoff:
- the 600-character limit on each action's text
- the bounded inbox (three unread items per call)
- the small window of recent records (an investigator's two latest own records)
- the low reasoning budget (low effort, 768 completion tokens)
- the need to spend an action to retrieve evidence

They are identical in both conditions, so they do not explain a difference *between* conditions. They may still limit what either condition can show, and they were not varied in this design.

**Scope of this harness.** This is an experimental research harness built for this project on the Python standard library. It is not a reproduction of, or a claim about, Anthropic's internal agent infrastructure or any other production multi-agent system.

#### Future research directions (planned, not implemented or validated)

None of the following is an implemented or validated capability. Nothing in coord200 measures them.

- **Interdependent agents.** Investigators whose work requires another agent's output, such as a result one depends on before deciding, to study how dependency structure affects throughput and error.
- **Semantic drift.** Whether a claim's meaning changes as it is restated and handed off. The current report detects only *exact* repeats; semantic equivalence needs blinded human adjudication.
- **Uncertainty erosion.** Whether caveats, scope limits, comparators and units are lost as claims pass between agents. The rubric audits scope at scoring time, but no intervention targets this.
- **Correction propagation.** Whether a revised result reaches the agents relying on the old one, and how much stale reliance remains after they are shown it. Offline infrastructure exists (the `correct` command, the exposure records and the report's revision-citation tracking). It has not been validated in a live run, and coord200 injects no correction.

### 2026-12-25 (later): communication-fidelity calibration, designed and frozen

**Research question.** Does economically consequential knowledge survive when one LLM agent passes a verified simulation result to another under a 600-character budget? A loss is measured as a recipient selecting a wrong answer about a quantity a downstream decision depends on:
- an effect size
- uncertainty
- whether a contrast is degenerate
- an assumption
- the market configuration the result applies to

The study also asks whether a structured message preserves more than prose. It is independent of coord200. Its protocol is [communication_calibration/PROTOCOL.md](communication_calibration/PROTOCOL.md).

**Architecture (built offline, not run).**
- **Findings and evidence.** Five findings are drawn from the frozen primary, sensitivity and stress campaigns:
  - F1: portable worker reputation
  - F2: organizational reputation under turnover
  - F3: worker-level whitewashing
  - F4: an organizational identity replacement fee
  - F5: feedback noise and experimentation

  Each finding has a finding-specific evidence packet. Every sender and recipient also receives the same shared background, which states only the invariant model structure and statistical conventions and sits outside the budget.
- **Calls.** There are 25: per finding, one oracle recipient that reads the packet, and natural and structured sender-to-recipient handoffs.
- **Questions.** Each finding has ten fixed multiple-choice questions: value, interval, design, assumption, scope, an absent item, two certainty classes and two economic decisions. Senders never see them.
- **Certainty classes:** nondegenerate with the interval excluding zero; nondegenerate with it including zero; degenerate constant; degenerate exactly zero.
- **Model:** the coord200 profile (`gpt-5.4-mini-2026-03-17`, low reasoning, 768 completion tokens).

**Observed (offline only).**
- **Provenance.** The build verifies all 140 numeric and qualifier claims against their source rows, fields or quoted lines. It re-derives every certainty key from the source's standard deviation, mean and interval. It rejects cross-question leakage among stems and options.
- **Review.** An independent human review approved the materials, with corrections:
  - decision stance relabelled as endorse or reject
  - zero variance verified explicitly
  - paired intervals for contrasts distinguished from intervals for absolute outcomes
  - F1 losses not attributed to the recipient by default

  The materials, the seeded 25-call plan and the runner were then frozen. The materials digest is `a3094c7a1ad8327500c3d75f8fb4ed676615de3457a660ab7f87f1b1c3398ec9`.
- **Runner.** [communication_calibration/commcal.py](communication_calibration/commcal.py) shares the coord200 billing ledger, lock, daily cap and traced provider gate without modifying them, and enforces:
  - sender and recipient information isolation
  - the 600-character limit on the delivered message, including for malformed sender output
  - a single attempt per call, with no retry or resume
  - fail-closed stops on budget, grant, monitor, receipt or overrun errors

  Its offline tests (43) use a patched provider and monitor.
- **Tokens.** Counted with the o200k_base tokenizer, assumed compatible with the pinned model. Prompts total about 30,100 input tokens, or 31,900 when every handoff message is a numerals-and-symbols 600-character string. With every call using all 768 completion tokens, the totals are about 49,300 and 51,100, within the 60,000-token cap. A sender reply of 600 multi-byte characters (about 2,100 tokens each) could exceed it; admission would then stop the remaining calls rather than overspend.
- No live call has been made and no grant exists.

**Limitations.**
- Five findings with one draw per cell make this a descriptive calibration.
- Selections are behavioural proxies, not observations of beliefs.
- Moving the shared background outside the budget left F1's packet (525 characters) within the limit. F1 is therefore reported separately, and F2–F5 form the primary pool.
- With F1 excluded, the "includes zero" and "exactly zero" certainty classes have one item each in the primary pool.
- The structured format's fields may cue scored content.
- The same model sends and receives.
- One author (Claude) wrote the materials; the human review checked them.

**Planned.** A live run needs an operator dashboard check, an operator-installed grant naming the materials digest, and separate explicit authorization.
