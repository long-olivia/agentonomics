# Supported secondary campaign — ex ante execution/analysis plan

Source: SPECIFICATION.md §10, A23/P06–P09 and the approved primary manifest.
All changes below are computational/analytical conventions, not new economic
assumptions. The original protocol, assumptions, primary source lock and results
are immutable. User authorization covers the complete supported sweeps.

Execute one-factor sweeps: k={0,.1,.5}, c={.1,.4,.8}, H={1,3,5},
δ={0,.8,.95}, (α,β)={(1,3),(1,1),(3,1)}, w={0,.5,1}, A={1,2},
e={0,.1}. Each uses all five institutions, μ=.25, r=.1, Z=1, both
ε={0,.05}, all 100 production seeds0–99, O20/T500, transient1–100,
primary101–500. Maintain one offer per organization per round when A=1.
Namespace `production` and existing fixed slot labels preserve pairing with
the primary evidence. For A=1 retain slot1; its worker schedule necessarily
differs from A=2, so full draw-sequence fingerprints cannot be equated across
those topologies. Common event keys still have identical uniforms.

There are 220 sweep-panel cells (22 levels × 5 institutions × 2 epsilons).
Reuse exact baseline runs from the primary campaign by verified file reference.
Reuse w endpoint panels for C1–C4: their buyer observations, decisions, random
keys, actual transitions and economic outcomes are independent of w. The source
header retains w=.5 and the panel explicitly documents the irrelevant override.
Run both C5 endpoints, because their visibility projection still differs from
C3/C4 even when the score/decision path is equivalent. No reuse is selected from
observed outcome similarity; no fields/events/precision are dropped.

Freeze 134 unique run configurations: 10 baseline configurations referenced
from primary evidence, 124 new configurations (12,400 new runs). Preserve all
22,000 panel/seed results by mapping them to these unique audited records.
Reused rows are not extra independent replications. No pilot/validation seeds
are pooled. No organizational reset or simultaneous worker pulse is executed.

Use the validated bounded exact planner and streaming format. Generalize
accounting to each declared c/k; record actual versus reported quality
separately. Retain every500-round transcript, full/transient/primary summaries,
all organizations, diagnostic histories and null/negative outcomes. Keep the
primary timing/censoring conventions unchanged. Baseline reused summaries may
lack newly added report-flip fields; baseline e=0 proves zero report errors,
and reported successes equal actual successes. Label this derivation.

Within each panel/epsilon, report C4−C3, C5−C3 and C3−C2 paired differences
in Q, welfare, harm and voluntary evasion. Also report each cell's paired
change from its matched baseline. Report all means/SDs/95% pointwise Student-t
intervals over100 replications. Raw two-sided p-values may be retained as
exploratory, with zero-variance p=1. There is no secondary confirmatory family
specified; do not claim primary multiplicity protection or reuse the26-test
family. No results are emitted until all22,000 panel keys are accounted for.

Define mechanism robustness descriptively: under each registered sensitivity,
show agent-only evasion, its delivery throughput, organizational evasion and
paired institutional throughput/welfare differences. A positive C4/C5−C3
difference alone does not identify the primary causal strategic contrast.
These sweeps fix r=.1/Z=1 and do not cross r=0/Z=0; therefore the original
strategic difference-in-differences is not re-estimable here. Report failures
of the mechanism/advantage and ties equally. Neither sign nor significance
selects settings, seeds, horizons or which results to publish.

Execution is serial and resumable, bounded by 2 GiB aggregate memory and a
shared 2 GiB allocated-storage ceiling INCLUDING the existing primary campaign.
Reserve64 MiB for metadata/filesystem/compressor closure. No wall-time cutoff
or optional stopping is introduced. Preserve interrupted partials and retry
only the same registered key. Only completion/resource diagnostics appear
while running. Organizational identity replacement and simultaneous all-worker
replacement remain two separate implementation/validation tasks, not omitted
sensitivities claimed complete. Supported secondary completion is not full
experimental completion.
