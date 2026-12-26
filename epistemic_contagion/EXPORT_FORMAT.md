# Replay export, version 1.1

`python3 -m epistemic_contagion export DIR` writes `DIR/observer/replay.json`. `demo` and `run` write it automatically. `export.validate` checks a file. Within major version 1, fields may be added but not removed or redefined; readers should ignore unknown fields and event types.

**The file contains ground truth. Never put it in an agent's context.**

| Field | Contents |
|---|---|
| `format`, `version` | `agentonomics.epistemic-contagion.replay`, `1.1` |
| `provenance` | log digest, code version, backend, `fixture` (null if nothing was scripted), `scientific`, `data_class` (`scripted_mock` or `unreviewed_trace`), notice |
| `config`, `agents`, `topology` | settings, `{id}` nodes, and edges `{from: author, to: reader}` |
| `sites` | decision sites and their descriptions |
| `evidence` | `{id, title, site, source, card}`; `card` holds the values an agent sees; `source` is null for experiments run during the study |
| `outcomes` | per site: best designs and welfare, agents decided and undecided, mean welfare and regret (null if nobody decided) |
| `tokens` | totals; `estimated` is true for mock runs |
| `availability` | per agent: initial cards, retrievals, experiments, distinct cards read |
| `traces` | one path per claim, see below |
| `completion` | how far the run got, read from the log: `status`, `reason`, `error`, turns used per agent, calls dispatched, acted on, `after_halt`, `unavailable` and `unrecorded`, undelivered messages, unfinished experiments, and `monitoring`: billing-check failures, retries, recoveries and each pause in wall-clock seconds |
| `degradation` | null without coded restatements; otherwise counts per component, each with its own denominator, for all restatements, first statements and relays |
| `layers` | the four lists below |

## Layers

Every record has `id`, `layer`, `type`, `t` (logical time) and `agent` (null for the system). A viewer must draw the layers differently and must not merge them.

| Layer | Meaning | Also required |
|---|---|---|
| `observed` | an event in the log | `seq`, `object`, `data` |
| `assessed` | a logged claim or decision compared with model truth: `claim_verdict`, `decision_outcome`; or a coder's judgement of wording: `transmission_coding` | `object`, `basis`, `data` |
| `inferred` | a guess at a state no event records: `belief`, `possible_undeclared_restatement`, `possible_undeclared_reliance` | `object`, `basis`, `method` |
| `simulated` | an extrapolation beyond the run; empty in current exports | `model`, `assumptions` |

`basis` lists the `seq` numbers a record rests on. `belief` methods end in `accepts` or `rejects`.

IDs: `M` message, `S` claim, `E` frozen evidence, `X` experiment receipt, `D` decision, `T<agent>.<turn>` turn.

## Traces

A trace restates logged events in order, so a viewer need not re-derive the counting rules. `source` is `structured` (the agent filled in claim fields) or `coded` (a coder found the claim in prose; `method` names the coder). Fields: `id`, `author`, `message`, `text`, `about`, `seq`, `t`, `residual_reliance` and `steps`.

Each step has `step`, `agent`, `seq`, `t`, `object` and `layer`. Steps are `asserted`, `delivered`, `exposed`, `mentioned`, `checked`, `endorsed`, `disputed`, `unsure`, `retransmitted`, `acted_on`, `corrected`, `retracted` and `saw_correction`. In coded traces only `delivered`, `exposed` and `saw_correction` are observed; the rest are assessed.

## Run status

`complete`: every agent finished or was waiting. `truncated`: a budget stopped admission, and calls already sent still acted. `halted`: a failure or a refused admission check stopped the run. `interrupted`: the log has no end record because the process died. Only `complete` runs may be described as finished.

## Coded restatements

A codes file may hold a `transmissions` list. Each entry has exactly these fields: `id`, `message`, `quote`, `claim` (or null), `assessable`, `source`, `scope_loss`, `uncertainty_loss`, `generalization`, `contradiction`. The quote must be exact, and the author must have held or been shown the source before writing. Null in `scope_loss` or `uncertainty_loss` means not applicable, and leaves that entry out of the component's denominator. An unassessable entry has a null source and null codes, and is still counted.

They become `transmission_coding` records in `assessed`, with the coder as `method`. They use no model truth and are never merged with `claim_verdict`: wording can lose its scope and still be right, or keep it and be wrong.

**Changed in 1.2:** added `completion`, `degradation`, `transmission_coding` and the observed types `response_after_halt` and `monitoring`.

**Changed in 1.1:** added `sites`, `availability`, `traces`, `evidence.card` and `provenance.data_class`. Claim IDs moved from `C#` to `S#`, because `C1`–`C5` also name institutions. Readers should treat IDs as opaque.

## Observed types by view

| View | Types |
|---|---|
| Activity | `context`, `response`, `state_updated`, `searched`, `waited`, `action_rejected`, `response_unavailable`, `response_after_halt`, `admission_denied`, `monitoring`, `run_finished` |
| Transmission | `message_authored`, `delivered` (`data.recipients`), `context` (`data.included`), `message_retrieved` |
| Evidence and lineage | `evidence_registered`, `evidence_assigned`, `evidence_retrieved`, `experiment_submitted`, `experiment_result`, `experiment_failed`, `claim_asserted`, `cited` (`data.source` → `object`, with `relation` and whether the citer had `read` it) |
| Adoption | `claim_assessed`; `cited` from a `D` source |
| Correction | `correction_issued`, `retraction_issued` |
| Economic outcome | `decision`, joined to its `decision_outcome` |

Draw a message as sent at `message_authored`, arrived at `delivered`, and read only when a `context` includes it. Do not colour an agent as believing a claim because it was exposed. Prompts are replaced by a hash and a size; the full text stays in `events.sqlite`.
