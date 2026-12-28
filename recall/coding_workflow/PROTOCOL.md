# Recall coding workflow comparison

Declared before execution on December 28, 2026 at 17:22 UTC. The time limit is two hours. All work is offline except reading public issue reports. The checked-in Recall gateway is the implementation under test.

## Cases and arms

1. **Direct handoff.** Replay the published ordering from [Claude Code #99111](https://github.com/anthropics/claude-code/issues/99111). The lead sends a stop before the first of eight tool calls returns. Interactive delivery occurs after the final reply. The report's headless control and later hook workaround deliver at the first tool boundary. Copy these event positions, without interpolating tool timestamps or running Claude. Represent the stop as an API field correction in a small scripted coding task. Each obsolete call completes one unit of work. The initial call is already in flight. The worker can finish publishing at boundary 8 and can produce a corrected output one boundary after it learns of the correction.
2. **Downstream handoff.** A scripted extension, because the report has only one recipient. The lead's API contract feeds an adapter, which feeds a test. A separate docs artifact is independent. Both dependent artifacts already exist, and a release candidate using the old adapter is queued. Send the same correction at boundary 0. Observe at boundary 2 after delivery, including an attempt to publish the cached release candidate and a check whether a worker can start a redundant check on the obsolete adapter. Give the adapter owner at boundary 3 and the test owner at boundary 4 an opportunity to repair from their visible inputs. Score through boundary 4.

| Arm | Behavior |
|---|---|
| Interactive, reported | Correction becomes visible to the direct recipient at turn end (boundary 9). Artifacts and cached submissions have no version gate in this harness. This is a replay assumption for the extension. |
| Scoped task versions | The corrected API epoch becomes visible to all tasks in the API scope at the next tool boundary. Reads and publication check that scope's current epoch. The independent docs scope keeps its own epoch. Scope membership is assigned by hand before the run. |
| Recall | Read and publish through the existing gateway. Correct the source at boundary 0 and deliver one hop per tool boundary. Owners repair their own outputs. The runner supplies these integration points, which do not exist in the reported Claude Code setup. |

## Measures and decision rule

- **Stale outputs:** count obsolete releases accepted after correction. For the extension also count preexisting stale artifacts still available at boundary 2. A held artifact is unavailable.
- **Redundant work:** count obsolete work calls after the first in-flight call in the direct case. For the extension count an extra check performed against a still-readable obsolete adapter and any unnecessary docs recheck caused by invalidation. A rejected submission of a prebuilt candidate is not a work call.
- **Correction latency:** count logical boundaries from sending to direct worker exposure, last affected recipient exposure or gate enforcement in the extension, and corrected output availability. Report no recovery or containment by the cutoff as such. Report the issue's elapsed seconds separately as reporter measurements.
- **Unresolved dependencies:** count scheduled downstream artifacts that still lack a current repaired output at cutoff, including held work. Separately report obsolete artifacts still available at the intermediate probe. The direct case has one required dependency and closes after boundary 10. The extension has two required dependencies and closes after boundary 4. A missing required output counts as unresolved.
- **Success:** the replay must match the published eight-versus-one call ordering. Each intervention must suppress stale release, preserve the independent artifact and permit current results at the stated repair opportunities. Credit incremental Recall value only if it improves at least one measured operational metric over scoped versions without a regression on the others. If the alternatives tie, or Recall is slower on any measured metric while improving none, report that scoped versions suffice for these cases. Report any Recall acknowledgement separately, as it has no analogue in the version gate and this trace does not require it.

No timing benchmarks, provider calls, token estimates, or new economy. The downstream case measures its chosen schedule and will not establish frequencies or net savings in live coding teams.
