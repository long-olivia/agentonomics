# Investigator workflow

From the Agentonomics repository root, run the offline integration fixture:

```sh
python3 -m research_swarm.investigator
```

It starts two scripted investigators, runs the real CPU evaluator and checkpoints locally. Add `report` to inspect the archive, question owners, per-turn token totals, paired measurements and claim lineage. Add `replay` to import the frozen Pilot 2 snapshot into a separate local analysis database. Python 3.11+ on macOS or Linux is sufficient. The original entry point still runs the Pilot 2 workflow.

## What a researcher can do

A researcher can **open a question**, record a dissenting hypothesis, offer a follow-up, claim it, release it, resolve it or abandon it. An owned question and the investigator's recent work persist across turns. A claim can be renewed. After 30 minutes another eligible researcher can reclaim it. Competing claims are serialized by SQLite. The author of an offer and the current owner receive the outcome of a linked submission. A pending worker can choose to wait. An incoming result, offer, message or targeted correction wakes it. With finite turns the process exits when everyone is idle and all queued work is finished. A continuous invocation can wait for an external correction without consuming inference tokens.

A **review can carry an executable comparison**. For example, if evidence ID 1 is visible, this action both challenges a generalization and asks the controller to test it:

```json
{
  "kind": "review",
  "text": "The endpoints leave the response at intermediate fees unresolved.",
  "refs": [1],
  "prediction": "Raising the fee increases delivery on both paired seeds.",
  "experiment": {
    "primitive": "paired_reset_v1",
    "control": {"institution": "C4", "epsilon": 0, "K": 0.2},
    "treatment": {"institution": "C4", "epsilon": 0, "K": 0.35},
    "seeds": [0, 1]
  }
}
```

A submission records the prediction and canonical specification. Only the trusted worker can issue an execution receipt. Identical submissions in a shared arm subscribe to one job. The receipt identifies the first submission, both designs, each seed, common shocks, samples, paired differences, kernel/workflow fingerprint and result digest. Independent agents have separate job caches. A seed shared by two treatments contributes one paired shock family. Fresh seeds provide additional draws under the same model assumptions. Roots identify trajectories separately from shocks. Repeating a citation adds neither. Failure returns to the investigators with zero completed evidence.

**Search is an investigator action.** A literal phrase, evidence kind or event ID retrieves up to three eligible records. Searching for a receipt by ID returns its per-seed measurements. The initial library includes the reset result, broader research motivation, sensitivity evidence and model assumptions from the memo. Excerpts share one document root. Send and search permissions are scoped to the study and arm. Messages and operator revisions have explicit recipients. An author can subsequently communicate what they learned. Use `correct --old ID --target AGENT --text '...'` with the matching study and arm to revise visible evidence during a run.

**Lineage remains inspectable.** The report includes immutable evidence roots, exact repeated claims and explicit challenge annotations. For each revision it lists direct exposure and downstream citations of superseded evidence. These are observable indicators. Researchers can cite a claim to criticize it or rely on it silently. Semantic equivalence, validity and whether a finding deserves independent confirmation still require adjudication. Read the record's kind before interpreting its text.

**New primitives can be proposed.** A `primitive` action takes a question or rationale in `text`, information and transition rules in `semantics`, and an independent check in `validation`. It enters the archive as an unexecuted proposal. The intended promotion path is a separately reviewed adapter, hand-computed cases or an independent oracle, isolation/resource tests, then a new versioned contract. Only the registered paired-reset adapter executes today. The ownership, search, messaging and job tables do not encode reset-fee parameters. The 80 configurations are a diagnostic surface. Composable new institutions, independent primitive promotion and a behavioral MAP-Elites archive remain future increments.

## Controls and operations

| Setting | Meaning |
|---|---|
| `--profile pilot` (default) | Original pinned GPT-5.4-mini snapshot, low reasoning, 768 maximum completion tokens. |
| `--profile extended` | Same model, medium reasoning, 2,048 maximum completion tokens. Separate opt-in experimental factor. |
| `--submission combined\|separate` | Same typed comparisons in both conditions. In the separate condition only a dedicated submit action can launch one. |
| `--archive on-demand\|suggest` | On-demand is the default. Suggest additionally shows the latest eligible receipt, a simple control for passive exposure. The historical MAP-Elites selector is available through the original harness. |
| `--arm swarm\|independent\|single` | Shared research, private multi-agent research or one private investigator. |
| `--study NAME`, `--agents N`, `--turns N`, `--budget N`, `--daily-cap N` | Immutable study configuration where relevant. Up to 100 identities. A finite live turn limit counts reservations already made for the study and identity, including across restarts. Zero turns selects continuous execution. |

Use a fresh study name per workflow condition. Hold model, sources, evaluator, seed policy, population, spending and reasoning profile fixed for a workflow comparison. Hold workflow fixed for a reasoning comparison. Report actual settled tokens, charged holds, CPU executions and unique paired shock families. Study reports include per-turn action IDs for comparisons at a common observed spending prefix. Exact replays can verify deterministic calculations. Provider output and concurrent completion order may differ.

State lives under `research_swarm/state/investigator/`. Each study/arm/backend has a separate SQLite research file. All studies share the existing billing database and controller lock for that backend, including the legacy harness. The ledger reserves before dispatch. Scientific settlement commits the investigator action, queue entries and cursor together. A crash before billing settlement retains the full reservation as uncertain. A queued deterministic computation may execute again after interruption. Its result and deliveries commit once. The report's inference usage can therefore be smaller than the conservative billing ledger. The controller records the dispatched prompt and visible event IDs privately for audit. It also records each provider reply verbatim before normalization (finish reason, detailed usage, outcome or error) in `responses`, and the validation disposition, including any separate-condition rewrite, in `validations`. Both tables are immutable, keyed by call ID and contain no credentials or headers.

The CPU worker receives canonical JSON on stdin in a fresh temporary directory with an empty environment, a fixed interpreter entry point, a CPU limit and a 30-second wall timeout. Linux also enforces a 512 MiB address-space limit. The execution boundary relies on trusted, reviewed code. It provides no facility for executing agent-authored code. An already-submitted bounded job can finish after a researcher abandons the question.

**Live operation needs separate approval.** The new entry point uses the existing provider, eligibility, monitoring, cost-baseline, revocation, UTC and reservation checks. It also requires its own `state/investigator/authorization.json`. A legacy grant is insufficient. For an approved condition, the offline `manifest` command with the intended arguments prints the exact additional `workflow` and `turns` fields for the grant. The operator must separately supply the verified organization, project, scope, timestamps and authorizations described in the [original operations guide](../README.md). No grant is generated. A local cap cannot establish complimentary billing.

## Offline acceptance and next calibration

Run `python3 -m pytest -q tests research_swarm`. The suite exercises the economic references, billing gates, concurrent v1/v2 reservations, 100 mock identities, lease conflicts, abandonment, private retrieval, replay, failed execution, exact repeats, fresh seeds, restart and finite live admission with a fake provider. The integration fixture illustrates the plumbing. Its choices supply no estimate of model productivity.

The locally preserved Pilot 2 replay verified the snapshot digest and reproduced 200 dispatches, 289,355 historical tokens, one described sweep, one completed design, two paired shock families, eight hypotheses, 190 reviews and one rejection. Five reviews were extra verbatim copies. A separate offline fixture submitted two predictions for one comparison, delivered the single receipt to both investigators and measured a welfare difference of +1.0 per offer across the two paired seeds. The fixture issued zero provider requests.

**Superseded:** the frozen two-condition, up-to-200-call design in [HANDOFF.md](../HANDOFF.md) replaces the paragraph below.

**Earlier smallest calibration proposal:** two fresh two-investigator swarm studies, four dispatches per investigator, with separate and combined submission in randomized order. Use on-demand retrieval and the pilot reasoning profile for both. Limit each study to 20,000 tokens and keep a shared daily cap within verified UTC headroom. Across both studies that is at most 16 provider calls and 40,000 locally authorized tokens. Inspect whether a concrete gap became a valid comparison, whether the requester received and interpreted the receipt, and whether that interpretation matches its scope. Record a zero if no comparison completes. This is an interface calibration; estimating a productivity effect requires replicated studies and independent review.
