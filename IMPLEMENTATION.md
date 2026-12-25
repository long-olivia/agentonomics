# Agentonomics — Stages 1–4 and the mandatory feasibility pilot

> Implementation record for the economic simulation, moved unchanged from the former root README on 2026-12-25. The public overview is [README.md](README.md); coding-agent instructions are in [AGENTS.md](AGENTS.md).

Source of truth: [SPECIFICATION.md](SPECIFICATION.md) §§3–4 and §11 Stage 1;
[ASSUMPTIONS.md](ASSUMPTIONS.md) A02–A06, A08, A12, A20, A26, P02.

`agentonomics/economics.py` provides immutable economic parameters, pure
transaction settlement, and a deterministic event trace for one explicitly
supplied opportunity. Events and actions are supplied independently; no action
selection, funding probabilities, randomness, or simulation loop is implemented.

Run the unit suite from the repository root:

```sh
python3 -m pytest
```

Python 3.11+ is required; the test dependency is pinned in `pyproject.toml`.
The kernel itself has no external dependencies.

Parameter validation accepts finite nonnegative real amounts and rejects booleans,
nonfinite values, and negative amounts. The documents do not prescribe additional
admissibility inequalities outside their approved defaults/sweeps; this kernel
does not invent any or authorize new experimental settings. Arithmetic uses Python
floats; tests compare payoff identities with numerical tolerance. Unrepresentable
settlements raise an error instead of returning infinities.

Funded opportunities require an explicit delivery/withholding boolean; refusal
requires `delivery=None`, because no service action follows refusal (§3 step 5).
A trace records only occurred events: migration, involuntary replacement,
voluntary replacement, funding/refusal, delivery/withholding if funded, settlement.
Both replacement types may occur in one opportunity; only voluntary replacement
incurs the approved cost, even after refusal. Its availability must be supplied.

The Stage 1 trace represents economic ordering, not a round event scheduler.
Organizational-reset stress actions are outside the Stage 1 accounting interface.

Stage 2 implements SPECIFICATION.md §§3,5–6 and §11 Stage 2, with traceability
to A05, A07, A09–A13, A17, A26, P03/P07:

- `agentonomics/market.py`: immutable `Worker`, `MarketState`, identity-change
  provenance, and pending/committed transaction evidence. Explicit migration and
  agent replacement preserve slots and organizational affiliation. Every used
  agent ID remains reserved within its snapshot lineage, including retired IDs.
- `agentonomics/reputation.py`: the smoothed success score and all five
  institutional projections. Buyer observations contain only permitted current
  labels, scores, and counts; they contain no state/ledger reference, latent slot,
  retired alias, replacement flag, or individual transaction history.

`record_outcome` stamps the supplied current agent, organization, marketplace,
and round for funded transactions. Refusals add no report. Identical and
conflicting duplicate transaction IDs both raise errors across pending and
committed evidence, including across identities and marketplaces.

`commit_round` atomically publishes all pending reports and returns the next-round
snapshot. Until then, observations use committed evidence only. Lifecycle changes
select the appropriate existing record immediately; quality reports remain
round-end committed. A failed transition leaves its parent unchanged.

Every transition returns a new immutable value. Hypothetical branches may reuse
the parent snapshot and evaluate different outcomes or identities without changing
actual evidence. Constructors copy supplied containers into tuples. These values
are analyst/kernel interfaces, not buyer-facing objects; buyer-facing code must
use `observe` exclusively. Caller-supplied labels must be opaque, as required by
A07, rather than encode hidden affiliations in their spelling.

The caller supplies lifecycle operations in the approved opportunity order;
Stage 2 does not schedule opportunities or select/reset agents. Replacement costs
are accounted for by Stage 1, not charged again by the identity transition.
Round numbers start at 1, matching the protocol's recording windows. Scoring
priors must be finite positive amounts and the combined weight must lie in [0,1].

Stage 3 implements SPECIFICATION.md §7, §10's feedback-error sensitivity,
and §11 Stage 3 (A09–A18, P02–P07):

- `agentonomics/planning.py` provides threshold-based funding probabilities
  and exact finite-branch organizational profit optimization. Funding at
  equality is mandatory, without the action-comparison tolerance; below the
  threshold the probability is ε, supporting both primary values 0 and .05.
- `PlanningState.from_market` compresses committed evidence into immutable
  per-worker/per-market success/failure counts, total organizational counts
  including retired agents, worker locations, and schedule phase. Its size is
  O(workers × markets) counters rather than O(historical transactions).
- `OrganizationalPlanner` memoizes by those statistics and remaining horizon.
  Defaults are H=3 and δ=.95. Comparisons use absolute tolerance 1e-10,
  preferring no voluntary reset, then delivery if funded. Returned value is
  the value of the selected policy, including when tolerance selects a
  slightly lower-valued action. It maximizes profit, not cooperation/welfare.

The planning root must be **after current migration and involuntary replacement,
before voluntary replacement and funding**. The caller supplies the authoritative
`worker_order` and `scheduled_slot`; names are never sorted to invent a schedule.
The adapter rejects this organization's pending reports at the root, and ignores
other organizations' pending reports. Historical round numbers do not shorten
the rolling horizon. Positive migration requires at least two marketplaces.

At each node a voluntary reset is chosen before funding, with its resource cost
paid regardless of funding. Funded delivery is chosen before feedback is known.
Reported success is independently flipped with probability e (registered values
0 and .1), while actual delivery determines current service cost. After the
current report commits, the next worker is scheduled, migration is enumerated
uniformly across other markets, and involuntary replacement is enumerated.
Those future post-shock states then choose their own actions. Refusal creates no
report. Forced replacement is costless and preserves post-migration location and
organizational evidence. No next shocks are evaluated at the terminal horizon.

The policy receives no future realized draws, seeds, or sampled trajectories.
All positive-probability funding, report, migration, and replacement branches are
integrated, with identical sufficient states merged by adding probabilities.
“Exact” describes enumeration without Monte Carlo; production arithmetic uses
Python floats and `fsum`, not symbolic exact arithmetic. Independent unit tests
use a deliberately uncached, ledger-copying reference tree with Fraction
probability/payoff arithmetic, plus direct analytical fixtures.

The Stage 3 gate includes H=1 withholding, the C3 single-worker H=2 delivery value
1.55 (reference fraction 31/20), reset costs on refused offers, normalized branch
mass, the registered report-error sensitivity, statistic/ledger equivalence,
and immutable parent histories. `tests/reference_solver.py` is test-only and
intentionally unsuitable for production workloads.

Implementation limitations: the planner's per-instance cache is unbounded until
`clear_cache()`; runtime/memory/scaling have not passed the later pilot gate.
The low-level caller is responsible for the supplied opportunity boundary and
slot order; Stage 4 supplies both for integrated runs. Stage 2's ledger writer
defaults to truthful delivery and now accepts an explicitly supplied reported
success for the registered feedback-error sensitivity. Actual delivery remains
separate in the runner log and economic settlement.
Organizational-reset stress actions and costs (A14/P09), including renaming the
organization and all workers, remain deferred: the planner's reset action is
**agent replacement only**. No organizational-reset configuration is exposed.
There are no unresolved economic ambiguities blocking these baseline Stage 3
rules. New organizational-reset functionality requires its own implementation
and validation before that stress condition can be run.

Stage 4 integrates these kernels (SPECIFICATION.md §§3–9, §11 Stage 4;
A03–A21) in `agentonomics/runner.py`, with controls in `policies.py` and
stateless keyed uniforms in `randomness.py`.

`OrganizationSchedule` explicitly binds an authentic organization to a distinct
latent organization ID and an ordered tuple of fixed worker slots. Every round
t schedules index `(t−1) mod A`, giving one offer per organization. All
organizations have the same worker count, as in the approved environment.
`initialize_market` creates empty histories, opaque agent IDs, and independently
keyed uniform initial market assignments for the supplied topology.

`SimulationRunner.run(initial_state, rounds)` processes migration, involuntary
replacement, policy selection and voluntary replacement, buyer observation and
funding, actual service, economic settlement, and reported feedback in that order.
It commits reports exactly once at round end after all organizations. Observations
use the round's starting committed evidence; earlier organizations' pending
reports do not enter later decisions. The input state remains unchanged. Runs
start/resume only at round boundaries, and never shorten a policy's horizon at
the end of recording.

The main policy uses the Stage 3 optimizer. All four separate behavioral controls
are available: always deliver/no voluntary reset, always withhold/no voluntary
reset, myopic optimization using H=1, and always withhold with a voluntary reset
only if `q_fresh*p−k` exceeds `q_keep*p` by more than the approved 1e-10 comparison
tolerance. The last control integrates experimentation before the funding draw.
Replacement availability is enforced for every policy. Fixed controls do not
call the optimizer. `PolicyChoice.value` is a discounted horizon value for the
optimizer, a one-opportunity value for myopic/reset-if-profitable controls, and
None for the two fixed-action controls; these diagnostics are not realized payoffs.

The returned `RunResult` contains immutable opportunity logs, round-commit logs,
the final state, and a manifest with model settings, schedules, policy, generator
version, namespace, and replication. Logs distinguish both replacement reasons,
before/intermediate/after agent IDs, actual delivery, reported feedback, report
flips, experimental funding probability/uniform, buyer harm `x(1−d)`, payoffs,
resource costs, welfare, buyer-visible score/count projections, and policy value
gaps. Reputation evasion is a voluntary replacement of a current ID with negative
feedback that increases its effective buyer score; involuntary turnover is never
labeled evasion. Hypothetical forecast values never become quality evidence.

Replay uses the same initial/checkpoint state, manifest settings, keyed source,
and requested round count. These inputs must be retained; the final state alone
does not reconstruct the initial checkpoint. Absolute organization-round numbers
allow a split run resumed at a returned boundary to reproduce an uninterrupted
run. Logs/manifests are dataclass values serializable with `dataclasses.asdict`
and JSON; automatic persistence and batch orchestration are not implemented.

### Keyed randomness contract

The conventional generator version is **agentonomics-keyed-v1**. Serialize the
array `[version, namespace, replication, latent_organization, worker_slot,
opportunity, event_type]` with Python JSON `ensure_ascii=True` and separators
`(',', ':')`, encode as ASCII, hash with SHA-256, take the first eight digest bytes
as an unsigned big-endian integer, shift right 11 bits, and divide by `2**53`.
The resulting representable uniform is in [0,1). No Python salted hash, global
RNG, mutable stream cursor, disposable agent label, condition, completed-trade
count, or policy choice enters the key. Opportunity 0 is initialization; later
opportunity numbers equal absolute organization-round numbers.

Initial location, migration, destination selection, involuntary replacement,
funding, and feedback use separate event-type domains. Probability gates use
`u < probability`; movement selects `floor(u_destination*(M−1))` in the ordered
set of other markets. Initial placement selects `floor(u_initial*M)`. Both
favorable and unfavorable histories follow the selected institutional scope.
Opaque identities/transaction IDs use separate `identifier:<purpose>` domains
and do not consume event streams. Labels do not encode age or lineage in their
visible spelling. A pinned vector tests the full encoding and bit mapping.

Conditions share uniforms when their key fields match, even when probabilities,
decisions, aliases, completed transaction counts, or evidence differ. Uniforms
for inactive events are logged for coupling audits, but a refused offer has no
actual service or reported feedback. Policies receive only compact statistics
and immutable economic/planning parameters, never any realized uniform or RNG.
Test tapes have distinct validation-only version labels. This convention is
explicit and versioned; statistical stream quality and performance are not
claimed to have passed a feasibility or production study.

`tests/test_runner.py` uses only tiny deterministic fixtures to verify all Stage 4
equivalences at ε=0 and .05: C2=C3 with no migration, C3=C4=C5 for a single worker
without either replacement type, combined-weight endpoints, and C1 history
invariance. Equality concerns realized paths, actions, scores, and payoffs;
institution-specific visible schemas intentionally differ. Floating-point value
gap diagnostics are compared within numerical tolerance. Tests also verify
replay/resume, divergent-path coupling, round-end commits, control policies,
separate turnover/evasion labels, and exactly one report per funded transaction.

### Deferred work and unsupported secondary stress tests

- Organizational-reset stress (A14/P09): no organization renaming, all-worker ID
  reset, organizational re-entry cost K, or planner action for that stress exists.
- All-worker replacement pulse (A25/P10): no pulse scheduler or pulse/no-pulse
  experiment is implemented. Setting r=1 replaces only the scheduled worker and
  must not be treated as the specified simultaneous all-worker pulse.
- Automated sensitivity sweeps, primary/secondary contrast estimation, confidence
  intervals, and multiple-comparison reporting remain deferred. Individual
  registered cost, horizon, discount, prior, weight, worker-count, and feedback
  settings are accepted by the kernels/runner, but no sweep has been executed.

The real archive and logs grow with realized transactions, and the planner cache
remains unbounded until cleared. There is no production experiment launcher,
visualization, or effect claim. Approved protocol and assumption documents remain
unchanged; the RNG details above instantiate A17's conventional computational
choice without changing economic assumptions.

### Mandatory feasibility pilot: executed 2026-12-24

The [full feasibility report](artifacts/feasibility-pilot-2026-12-24/REPORT.md)
and its manifest, raw replayable logs, per-decision metrics, source snapshot,
profiles, checksums, and machine-readable analysis are retained under
`artifacts/feasibility-pilot-2026-12-24/`.

`agentonomics/pilot.py` implements only SPECIFICATION.md §11/P11-C: three paired
pilot seeds, O=2/T=20/H=3 over all 80 primary cells, and the specified C2/C5
population/length/horizon scaling grid. Six overlapping scaling entries reuse
main measurements: 306 unique runs in total. Eight analytical controls, twelve
deterministic replays, and one profile repeat add 21 validation executions without
adding research conditions. A fresh worker process isolates every execution.

The complete validation suite runs before any pilot probe. A controller monitors
aggregate RSS/physical footprint every 50 ms under a 20-minute, 2 GiB ceiling,
with 128 MiB/two-second shutdown reserves. It terminates safely and records
unfinished job IDs if a guard triggers. Worker cache misses count uncached
state-depth expansions; a separate set counts distinct compact states. This
instrumentation adds overhead and memory and is disclosed in the report.
H5 probes compare H3 and H5 on identical root states without changing the policy
being executed; separately timed shadow solves are excluded from core timing
tables but included in resource-budget accounting.

The registered workload and all diagnostics completed in 813.02 seconds; observed
aggregate peaks were 1.23 GiB RSS and 1.28 GiB physical footprint. All 389 tests
passed before execution and again after execution. No probe failed or remains
incomplete, and no economic settings were selected or changed based on outcomes.

To reproduce into a **new**, nonexisting directory:

```sh
python3 -m agentonomics.pilot --output artifacts/new-feasibility-pilot
python3 -m agentonomics.pilot_report artifacts/new-feasibility-pilot
```

This command runs only the registered pilot and diagnostic repeats, always in
namespace `pilot`; it provides no production-sized design flags. The report's
production figures are conditional extrapolations, not executed experiments or
approved sample sizes. The production resource plan and reviewed sample-size
freeze remain pending, so the full Stage 5 gate is **not closed**. Organizational
reset and the all-worker pulse remain unsupported as documented above.

### Validated planner and storage optimization

The [paired optimization/storage report](artifacts/optimization-benchmark-2026-12-24/REPORT.md)
contains all 72 registered scaling probes, original/optimized/streaming timings,
memory, expansion/cache counts, numerical comparisons, lossless schema details,
and an unfrozen production storage proposal.

The original `planning.py` and `runner.py` remain unchanged references.
`optimized.py` adds `OptimizedPlanner`, using institution-specific flat integer
states, redundant-branch merging, cached count aggregation and a 32,768-entry LRU.
Economic parameters, horizons, threshold equality and tie-breaking are unchanged.
Weights 0/1 select the corresponding equivalent institutional projection.

`streaming.py` provides two explicit execution interfaces:

- `OptimizedSimulationRunner.run` retains the original in-memory archive API,
  replacing only the planner, for reference comparisons.
- `StreamingRunner.run_to_disk` streams compact gzip records immediately. It
  retains live count indexes and exact used-ID membership indexes rather than
  complete report/log histories. Its ID indexes are history-proportional, so it
  does not claim strictly constant RAM for arbitrary run lengths.

The schema stores actual decisions, funded/refused outcomes, actual delivery and
reported feedback separately, and all three optional policy diagnostics as full
float64 values. Keys, uniforms, opaque labels, observations, payoffs and archived
evidence are reconstructed from those records plus a self-contained header,
without rerunning a planner. No quality evidence, refusal, burn-in period, or
diagnostic precision is dropped. `iter_logs` validates records/checksums when
fully consumed; `materialize_reference` explicitly rebuilds a Stage 2 archive
when an audit needs it. Ordinary analysis can consume records incrementally.
Unknown/custom RNG tapes are rejected rather than silently regenerated with a
different source. Nonempty initial checkpoints are embedded once; parent-linked
checkpoint deduplication and automatic crash recovery remain unsupported.

`StorageBudget` supports serial campaign byte accounting and refuses output
before exhausting the compressor-close reserve. Incomplete files remain marked
`.partial`; a complete filename is published only after the record-count/digest
footer is written. Existing files are not overwritten. Concurrent writers need
controller-assigned quotas, not independent copies of a 2-GiB budget.

Benchmarks used only the existing O2/O20, T20/T50, H1/H3/H5 scaling entries and
pilot seeds 0–2. An exact-ID validation hardening pass refreshed all 72 streaming
measurements; transcripts remained byte-identical. The full 561-test suite passed.
No selected-action, trajectory or archive discrepancy was found; maximum numeric
diagnostic difference was 8.88e-16, within the approved 1e-10 tolerance. A small
H1 slowdown is reported rather than excluded.

For the unchanged unfrozen **primary** candidate (80 million opportunities),
measured large-probe rates project to 0.142–0.208 GiB of compact logs. The report
proposes a shared data quota of 2 GiB minus 64 MiB for metadata/filesystem slack,
with no change in sample counts or horizons. Per-million storage figures are
normalizations from registered probes, not million-opportunity simulations.
The full secondary suite is not certified under this budget: organizational-reset
and pulse encodings/implementations are still deferred, and unmeasured secondary
entropy can differ. Required evidence must be supported, never silently omitted.
The proposal is not a sample-size freeze, and no production experiment was run.

Production-length computational validation is recorded in
[`artifacts/production-length-validation-2026-12-24/REPORT.md`](artifacts/production-length-validation-2026-12-24/REPORT.md).
The fixed validation design uses O20/T500, all five institutions, both primary
experimentation/replacement-availability levels, C2/C5 H5 checks, and quiet
controls. Each configuration is replayed with a fresh planner; full compressed
transcripts, accounting checks, paired-draw fingerprints, cache diagnostics and
resource measurements are retained. Its namespace is disjoint from pilot and
production. No institutional treatment effects are estimated. Reproduce with
`python3 -m agentonomics.length_benchmark --output <new-validation-directory>`.
The recommended production manifest is inert, requires human freeze, and keeps
the original 80-cell, 100-replication, 500-round primary candidate. It does not
certify unsupported organizational-reset/pulse stresses or launch production.

No unresolved ambiguity changes settlement at the approved economic settings.
Any future restrictions on economic parameters beyond finite nonnegative amounts
require explicit specification rather than inference from this implementation.

The approved primary production campaign is frozen at
`artifacts/primary-production-2026-12-24/frozen_manifest.json`, with a checksum,
execution/source lock, and source snapshot. Its final report is
`artifacts/primary-production-2026-12-24/REPORT.md`. The 8,000-key campaign uses
namespace `production`, seeds 0–99, all 80 cells, H3, T500 and primary rounds
101–500; all 500 rounds remain in lossless streams. No secondary runs are launched.
Resume the identical campaign with
`python3 -m agentonomics.campaign --run artifacts/primary-production-2026-12-24`.
Completed evidence is checksum-verified, complete orphan streams are audited and
adopted, and interrupted partials are preserved before restarting the same key.
SQLite commits follow full stream/round/accounting audits. `progress.json` and
`campaign_events.jsonl` report resources/completion, never interim effects.
The shared storage and aggregate memory ceilings are both 2 GiB. The frozen
`ANALYSIS_CONVENTIONS.md` defines descriptive timing/censoring conventions.
Final inference requires every key; one paired contrast per replication enters
the 26-test joint Holm family. Primary completion is separate from full
experimental completion: all predeclared secondaries remain deferred.

The eight supported §10 secondary sweeps are now complete under
`artifacts/supported-secondary-2026-12-24/`: 12,400 new runs plus 1,000 exact
primary references, mapping to all 22,000 registered panel/seed results.
`REPORT.md` reports every cell and paired institutional throughput comparison;
`FINDINGS.md` explains conditional robustness and failures. All outcomes,
full/transient/measurement windows, organization summaries and diagnostic
denominators are retained. Secondary intervals/tests are exploratory and do
not inherit the primary26-test Holm protection. The fixed r=.1/Z=1 sweeps
do not re-estimate the primary strategic difference-in-differences.
`primary_mechanisms/MECHANISMS.md` traces the original findings from existing
primary evidence. `DEFERRED_TASKS.md` preserves organizational identity
replacement and simultaneous worker replacement as separate implementation
and validation tasks; neither was executed. Full experimental completion
remains pending those tasks. The primary manifest/results/source lock remain
unchanged. The completed secondary execution is source-locked; resume with
`python3 -m agentonomics.secondary --run artifacts/supported-secondary-2026-12-24`.

Both formerly deferred §6/§10 mechanisms are now implemented, independently
validated and executed in `artifacts/final-deferred-2026-12-24/`.
`REPORT.md` gives every result; `FINDINGS.md` explains the negative, null and
positive findings. All3,000 new runs plus2,000 existing baseline references
completed with four simulation workers and one coordinating database writer.
The shared2-GiB storage limit includes every earlier artifact directory.
The pulse was explicitly user-resolved as unannounced after round100 commit;
reset ties were frozen as none, agent, organization before observing results.
`DEFERRED_EXPERIMENT_CONVENTIONS.md`, source snapshots, manifests and tests
record the exact extension without modifying earlier frozen kernels/results.
All requested experimental campaigns are executed; interpretation review
remains separate. Historical “deferred” notes in earlier immutable artifacts
describe their status at that earlier freeze, rather than current status.
Resume/audit the same fixed keys with
`python3 -m agentonomics.deferred_campaign --run artifacts/final-deferred-2026-12-24`.
