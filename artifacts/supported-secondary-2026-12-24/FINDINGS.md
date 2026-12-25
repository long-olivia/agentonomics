# Secondary findings: whitewashing is conditional, not uniformly robust

All 12,400 new runs and 1,000 verified primary references are complete. The
220 predeclared sweep-panel cells × 100 frozen seeds are all accounted for.
All eight supported one-factor sweeps, both experimentation probabilities,
500-round histories and 101–500 measurement windows were retained. The full
749-test suite passed before launch, including all 134 parameterizations
against the original Bellman recursion on tiny states, generic cost/report
accounting, exact weight-irrelevance reuse, baseline aggregation agreement,
and the complete synthetic secondary-report pipeline. No failures occurred.
Both frozen manifests, original protocol/assumptions and all source locks
remain unchanged. No outcome-based parameter choice or optional stopping ran.

The primary mechanisms were examined before launching these sweeps, using
existing histories only. See `primary_mechanisms/MECHANISMS.md`: C3 repeatedly
resets negative agent records from score 1/3 to newcomer .5, funds at equality,
and withholds. C4 cannot erase its record by changing workers. Fresh involuntary
worker records increase C3 deliveries when voluntary evasion is unavailable,
explaining why the primary turnover contrasts were negative without C4's own
throughput falling. No primary post-transient offer was below threshold,
so experimentation was inactive along those baseline paths.

## What survives, and what fails

- Cheap replacement preserves the baseline mechanism. At k=0 or .1, agent-only
  C3 has Q=0 and frequent voluntary evasion; C4 retains Q=.5. C5 is approximately
  .5 at baseline. The H=5, cost c=.1/.8 and one-worker A=1 sweeps retain this
  qualitative separation at both epsilon values. In A=1, C4−C3=.5 and
  C5−C3=.50001 (pointwise CI [.50000324,.50001676]); this supports persistence
  beyond two-worker pooling at this registered r=.1/Z=1 corner.
- At k=.5, evasion disappears. C3 Q=.52638375 exceeds C4 .5 and C5 .521085.
  C4−C3=−.02638375 (pointwise CI [−.02663760,−.02612990]); C5−C3=−.00529875
  (CI [−.00547238,−.00512512]), at both epsilon values. Their welfare values
  are .842214, .8 and .833736 respectively. This reverses the organizational
  throughput/welfare ordering when the whitewashing incentive is removed;
  it is not evidence that strategic evasion persists at expensive replacement.
- H=1 or discount δ=0 eliminates cooperation in every institution. Agent-only
  sellers may still reset to continue exploitation, but organizational memory
  has no delivery incentive when future organizational profit is irrelevant.
  An organizational cooperation advantage is therefore absent.
- Pessimistic prior (1,3) yields Q=0 in every institution at both epsilon values.
  With epsilon=0 newcomers cannot obtain the first evidence; epsilon=.05
  supplies some trades but does not induce actual delivery under this policy.
  Experimentation alone does not guarantee reputational recovery/cooperation.
- At combined weight w=1, C5 reduces to agent-only scoring: Q=0 and evasion
  .89985625, matching C3. At w=0 it matches organizational scoring. The endpoint
  loss is a prescribed scope equivalence, not a parameter excluded from results.
- Noisy feedback e=.1 substantially weakens persistence without experimentation:
  C4 Q=.00009625 (CI [.00003470,.00015780]) and C5 Q=.00912375 (CI
  [.00754725,.01070025]); their refusal rates are .99979375 and .98060875.
  With epsilon=.05, Q rises to .1381675 and .34878 respectively. C3 remains at
  Q=0. Thus the sign of organizational throughput differences remains positive,
  but much of the cooperation level collapses without exploratory access.
  Actual delivery and reported quality remain separate throughout.
- The optimistic prior (3,1) preserves a C4 advantage but weakens C5: Q=.25
  versus C3 zero. C5 evasion is .67527375 per offer, exceeding C3's approximately
  .26899. At δ=.8 C5 also resets frequently (.44969 per offer) despite Q=.5.
  Higher throughput must not be presented as uniformly suppressing evasion.

All exact values, confidence intervals and denominators appear in REPORT.md,
`analysis/all_sweeps_all_windows.csv`, and the paired JSON files. Across the
88 organizational-versus-agent Q comparisons (including repeated baseline
panels), 70 differences are positive, 4 negative and 14 zero. These comparisons
are dependent, secondary and exploratory, not 88 independent confirmations.
Intervals are pointwise Student-t over 100 paired replications. Raw p-values
carry no primary familywise claim; zero-variance t tests retain conservative
p=1. Undefined conditional metrics retain their counts/NA: for example, noisy
C4 with epsilon=0 has funded-trade conditional metrics defined in only 13 of
100 post-transient replications. Pooled and defined-replication means are both
reported rather than suppressing that selection.

## What cannot be concluded

The original strategic contrast is a difference-in-differences at r=0 across
Z=0/1. Section10 fixes r=.1 and Z=1, so this campaign does NOT re-estimate that
contrast under each sensitivity. It tests the observed whitewashing mechanism
and the paired institutional differences at the registered sensitivity corner.
The mechanism and organizational advantage survive many settings, but are not
universal: expensive replacement, no foresight, pessimistic entry beliefs,
agent-only weighting and feedback noise qualify the baseline claim. No
unregistered r/Z sweep was added after observing those qualifications.

Supported secondary completion is not full experimental completion.
Organizational identity replacement and simultaneous worker replacement are
two separate, unimplemented/unexecuted tasks listed in DEFERRED_TASKS.md.
The persistence claim remains conditional on fixed organizational binding.

## Resources and evidence

Execution took about 4.69 hours including audits/controller overhead, with
83.6 MiB sampled aggregate peak RSS (63.0 MiB peak worker RSS). New compressed
transcripts total 86.03 MiB. Primary plus secondary allocated storage is about
225 MiB, below the shared 2 GiB ceiling; the 2 GiB memory ceiling was respected.
The original primary evidence was referenced, not duplicated. All actual
transactions, refusals, reports, identities and float64 value gaps remain
replayable. SQLite retains each seed, organization, window and diagnostic
summary; source snapshots and manifest checksums preserve provenance.
