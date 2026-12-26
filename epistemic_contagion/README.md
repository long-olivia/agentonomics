# Epistemic contagion: offline swarm infrastructure

This package records how claims, errors, uncertainty and corrections move through a population of independent research agents, and what they do to economic decisions. It borrows the general shape of decentralized research swarms: persistent agents, private state and a shared forum, with no leader. It does not reproduce any particular system.

Companion documents: [design notes](DESIGN_NOTES.md) (evidence allocation, prose baseline, economic interdependence), [accounting proposal](ACCOUNTING_POLICY.md), [replay format](EXPORT_FORMAT.md).

**Status: infrastructure only.** There is no live backend, grant or frozen protocol. Agent behaviour here is an authored mock policy, so nothing these runs produce is a scientific observation.

```bash
python3 -m epistemic_contagion demo --seed 1        # mock swarm plus one scripted, labelled error
python3 -m epistemic_contagion run --agents 25      # mock natural swarm, nothing planted
python3 -m epistemic_contagion run --topology none  # independent-agent control
python3 -m epistemic_contagion run --claims prose --allocation per_agent --evidence-mean 6   # candidate natural baseline
python3 -m epistemic_contagion allocation --allocation per_agent --evidence-mean 6           # who starts with what, by size
python3 -m epistemic_contagion scaling --turns 20   # context sizes, token estimates, daily caps
python3 -m epistemic_contagion replay DIR           # DIR/observer/replay.html; also: report, verify, export, coding
python3 -m pytest -q epistemic_contagion
```

Every `Config` field is a flag. Runs go to `epistemic_contagion/runs/` (Git-ignored) or `--out`. A run directory is never resumed or overwritten, and `research_swarm/state/` is refused.

## Research task

Agents recommend the design with the highest welfare per offer at each of four marketplaces. The best institution differs between them, so a correct result that loses its scope becomes a costly mistake.

| Site | Setting | Best | Welfare | Welfare of C4 there |
|---|---|---|---|---|
| `launch` | offers 5–16; organizations can replace their identity for a fee K | C5, K ≥ 0.5 | 0.840 | 0.8 (K ≥ 0.35) |
| `noisy` | 10% feedback error | C5, ε = 0.05 | 0.553 | 0.221 (ε = 0.05), 0.0002 (ε = 0) |
| `credentialed` | no voluntary worker replacement, turnover 0.1 | C2 | 0.874 | 0.8 |
| `costly` | a fresh worker identity costs 0.5 | C3 | 0.842 | 0.8 |

C2 is best at `credentialed` and loses money at `noisy` (−0.060).

- **Evidence:** 60 cards, one per frozen campaign cell, read from `artifacts/` with file and row selector. Twenty cards describe related settings that are not decision sites; their long-run results can mislead about `launch`.
- **Allocation:** seeded and uneven. Two schemes keep the total unique evidence constant across population sizes ([design notes](DESIGN_NOTES.md)). The default, `independent`, does not.
- **Dependence without prohibition:** any agent can search the archive, retrieve any card it has been shown, or run `paired_reset_v1`. Each costs actions and turns, which is why sharing helps. The prompt says only that the forum exists and is optional.
- **Ground truth:** for `launch`, held-out seeds 20000–20015. Agents cannot submit these, and they are disjoint from the coord200 panel. For the other sites, the frozen cell itself.

## Architecture

| File | Role |
|---|---|
| `config.py` | Settings, keyed random streams, topologies (`none`, `complete`, `ring`, `random`, `small_world`, `clusters`) |
| `world.py` | Task, evidence catalog, allocation, experiment adapter, agent instructions |
| `log.py` | Append-only hash-chained event log plus lookup indexes |
| `context.py` | Bounded context and the exact record of what it included |
| `actions.py` | Validation and effects of the ten agent actions |
| `engine.py` | Logical-time scheduler, delivery, experiments, budget admission |
| `agents.py` | Mock policy and replay backend |
| `fixtures.py` | **Test only:** the scripted error |
| `observer.py` | **Analyst only:** ground truth, propagation, correction and outcome measures |
| `export.py` | Replay export ([format](EXPORT_FORMAT.md)) |
| `scaling.py` | Token and compute estimates |
| `live_backend.py` | Provider backend for an approved study; written and used by `contagion_pilot/` |
| `replay.py`, `viewer/` | Self-contained interactive network replay |

**Scheduling.** Each agent has its own seeded clock. A turn reads its context when it starts and acts when it finishes, so overlapping turns work from stale information. Calls run in parallel but settle in logical order. The log digest therefore depends only on the code, configuration and raw replies, and recorded replies rebuild the same log.

**Reused without modification.** The ledger, admission rule and settlement (`research_swarm.store`, `investigator.__main__.register`/`charge`), on a separate ledger file for each run; the isolated `paired_reset_v1` worker and its receipts (`investigator.diagnostic`); the evaluator and economic kernels; and the investigator workflow fingerprint, which is part of this package's version. Nothing is added to the coord200 fingerprint.

**Not reused.** The investigator's scientific store and controller loop. They notify every peer of each offer, order events by wall clock and have no topology or claim objects.

## Interface for approved live studies

This package has no live command. An approved study supplies its own runner, which passes `Engine(..., ledger=, admit=)`.

- **Default deny.** A backend that does not declare `offline = True` is refused without both a shared ledger and an admission check. The runner must hold the controller lock for the whole run.
- **One path to the model.** Every call runs `admit(note)`, then a single reservation transaction (settled calls, open reservations and outside usage), then dispatch. All three start on the scheduler thread, so concurrent calls cannot each claim the same room.
- **Halts.** After the first failure nothing new is sent. Calls already sent are awaited, logged as `response_after_halt` and charged against their own reservations. Their actions are not applied. A call without a valid receipt keeps its full reservation. Nothing is retried or resumed.
- **Billing-check outages.** The runner's admission check may retry its read-only monitor within its approved limits. It blocks the scheduler while it does, so nothing is admitted. Each failure, retry, recovery and give-up is written to the log at once as a `monitoring` event. Agents run on logical time, which stands still during a pause, so a pause does not change what they see or in what order. It can change the outside usage counted against the cap and the time left before the UTC cutoff. Reports must disclose `completion.monitoring`.
- **Experiments** have their own 4 workers and at most 64 pending. Beyond that the agent is told the experiment failed (`ExperimentQueueFull`). Each worker keeps its existing limits: 30 s wall, 10 s CPU, no file output, empty environment.

## Interactive replay

`demo` and `run` write `observer/replay.html`, a single file that opens in any browser and makes no network requests. Its **Open file** button loads any other `replay.json` in the same format. The layout is computed from the topology in the file, so any population size works.

- **Network:** each agent is a disc with one arc per marketplace. An outlined arc is undecided, a dark arc is a decision near the best, and an orange arc is a decision that loses welfare.
- **Trace a claim** to colour agents by how far it reached them, or **select an agent** to see its evidence, messages, claims and decisions at that moment.
- **Layers:** observed is solid, assessed carries a square bracket mark, inferred is dashed and simulated is dotted. The last three can be hidden.
- **Coded restatements** show where a coder judged that scope or uncertainty was lost, a generalization was unsupported or the source was contradicted. Square brackets mark the agents who wrote them. These are judgements of wording, kept apart from model-truth verdicts.
- **Unfinished runs** carry a notice saying whether the run was truncated, halted or interrupted.
- **Label:** the banner comes from the file's `provenance`. Mock runs always read as scripted fixtures.

## What is measured

| Term | Requires |
|---|---|
| Delivered | the message reached the agent's mailbox |
| Exposed | the claim was in a context actually dispatched |
| Mentioned | a citation; never counted as agreement |
| Retransmitted | a citation with relation `repeats`, or a new claim that `supports` or `uses` it |
| Endorsed / disputed | an explicit assessment |
| Checked | evidence retrieved or an experiment run, declared as checking that claim |
| Acted on | a decision that cites the claim with `uses`, `supports` or `repeats` |
| Residual reliance | a standing decision whose claim ancestry includes a corrected or retracted claim; also records whether that agent saw the correction |

Beliefs, undeclared restatement and undeclared reliance are **inferred**, stored separately, and name their rule and the events they rest on. Raw replies and full prompts are kept, so claims can be re-coded later. A claim in prose only is `unlabelled`; the code does not guess its meaning.

Ground truth is computed after a run and written to `DIR/observer/`. No agent-facing module imports the observer, and tests check that no label reaches a prompt.

## Scaling estimates

Structured claims, independent allocation, small-world topology, degree 4, concurrency 8, 20-turn mock runs. Figures for the prose baseline and for daily caps are in the [accounting proposal](ACCOUNTING_POLICY.md). Tokens assume 4 bytes per token and 325 completion tokens per call. The low and ceiling cases use 120 and 768.

| Agents | Mean prompt | Fixed 20 turns each: calls, tokens (low–ceiling) | Fixed 2M total: turns each |
|---|---|---|---|
| 5 | 8.4 kB | 100, 0.24M (0.22–0.29M) | 164 |
| 10 | 8.6 kB | 200, 0.49M (0.45–0.58M) | 81 |
| 25 | 8.6 kB | 500, 1.24M (1.14–1.46M) | 32 |
| 50 | 8.8 kB | 1,000, 2.52M (2.32–2.96M) | 15 |
| 100 | 8.9 kB | 2,000, 5.12M (4.71–6.00M) | 7 |

- Prompt size rises about 6% from 5 to 100 agents because the context is bounded. Tokens grow with calls, not with the square of the population.
- At 100 agents, 20 turns each would use about 73% of the shared `MAX_DAILY` cap (7M), and about five times the 1M daily cap used for coord200.
- With a fixed total, 100 agents get about 7 turns each. That is barely enough to search, retrieve, share and decide.
- Local cost is minor: the 100-agent mock took 11 seconds, wrote 20,526 events (27 MB) and ran 47 distinct experiments.
- At an **assumed** 8 seconds per call, 100 agents × 20 turns takes about 34 minutes at concurrency 8.
- JSON with many decimals may run below 4 bytes per token. At 3, prompt tokens would be a third higher.

## Open scientific choices

None of these should be settled before the dyadic calibration results are in.

1. **Intervention:** what to vary (format, provenance, correction routing, topology), its dose and timing, and whether to seed errors at all.
2. **Allocation regime.** Total unique evidence can now be held constant, but then either cards per agent or redundancy must change with population ([design notes](DESIGN_NOTES.md)).
3. **Compute regime:** fixed total and fixed per-agent compute are different estimands.
4. **Coding rubric.** The prose baseline avoids structured fields, so its claims must be coded afterwards. The rubric, coders and agreement measure are not set.
5. **Inbox policy.** `newest` with direct replies first decides who sees a correction. Corrections get no priority, and changing that would be an intervention.
6. **Topology, delay and search scope.** Public forum search partly bypasses the network. `--search-scope delivered` removes that route.
7. **Primary outcome and replication.** Candidates are regret per site, residual reliance and correction latency. Agents within a swarm are dependent, so the unit of replication is the swarm.
8. **A noise experiment.** Agents can read about feedback noise but cannot simulate it. That would need a new primitive with independent validation.

## Limitations

- The mock policy cites honestly and reads site names literally. It tests plumbing and says nothing about how models behave.
- Decision welfare is a model value for one design, not an outcome in a market the agents share. Interdependence is a documented later extension.
- For the three frozen sites, evidence and ground truth are the same number. An agent that retrieves the right card is right by construction.
- The `launch` verdict accepts any value within the range of 16 held-out seeds, so it misses modest errors.
- "Checked" depends on the agent declaring it. Unprompted retrieval of cited evidence is logged but not classified.
- An interrupted run cannot resume. Its log and held reservations survive.
- A live backend would need its own grant scope, response tracing and review. Several swarms cannot share a daily cap through separate ledger files, so live work must use the shared ledger.
