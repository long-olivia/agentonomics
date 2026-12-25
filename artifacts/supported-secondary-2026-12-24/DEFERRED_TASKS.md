# Separate deferred implementation and validation tasks

Neither task was implemented or executed in this campaign. No supported
sensitivity outcome changes their predeclared scope.

## Task 1: Organizational identity replacement

Source: SPECIFICATION.md §§6,7,10; A14/A23, P09. Add the third pre-offer reset
action: retire the organization label and every agent ID, replace them with
empty records, preserve latent controller, locations, slots and schedule,
and archive prior evidence. Exactly one of none/agent/organization reset is
allowed per opportunity. K=0/1 replaces, never adds to, the agent-reset cost
for that action. The cost is paid even on refusal. Extend exact Bellman
successors, visibility, compact state, event schema and replay accordingly.

Validation gate: independently hand-check funding/refusal payoffs and
organization resets; no double charging; archived evidence remains immutable;
no old affiliation leaks through observations; original disabled-action paths
remain equivalent; exhaustive tiny-state solver agrees on actions/values;
all current tests, resource/replay checks and K=0/1 fixtures pass before the
separately frozen stress campaign. No silent organizational reset surrogate.

## Task 2: Simultaneous all-worker replacement pulse

Source: SPECIFICATION.md §10; A25/P10. With r=0, Z=0, mu=.25 and both epsilons,
after frozen B=100 replace each worker exactly once before round101, preserving
organization evidence, locations, latent controllers and schedules. Pair with
the no-pulse counterpart using existing keyed exogenous streams. Keep the
predeclared101–110 and101–150 comparison windows and the500-round recording.

Validation gate: every worker changes once without resource costs or quality
evidence; round100 committed reports and persistent organization counts survive;
no migration/draw schedule shift; archives and buyer visibility remain correct;
C4 institutional-score invariance at the pulse boundary; deterministic replay
and paired no-pulse fixtures pass before a separately frozen pulse campaign.
This exogenous pulse is distinct from both ordinary involuntary turnover and
voluntary organizational whitewashing.
