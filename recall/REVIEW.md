# Response to the Codex review

December 28, 2026. For independent re-review. All three P1 findings were reproduced and fixed. Code: [node.py](node.py). Tests: [test_regressions.py](test_regressions.py).

## Fixes

| Finding | Before | Now |
|---|---|---|
| **1. False completion** | "Resolved" was reported while a task still had the old value open | That task keeps the report at "contained" until it reads the new value, issues work or is closed |
| **1. Stale delivery** | Work on an old input was sent as active, with the hold following | Issuing is refused. If a correction arrives after issue but before the delivery is confirmed, the delivery waits until the recipient has the notice |
| **1. Admitted gaps** (found in the ACDP comparison) | Work marked "partial" did not affect the report | The report stays at "received" for any input that could be the missing one |
| **2. Revision** | A declared input was stamped with the latest revision | It carries the revision that task opened. If none, the revision is unknown and any change causes a hold |
| **2. Lineage on resolving** | Reaffirming without inputs erased the old ones | Old inputs stay unless named in `drops`, and block the resolution if they have changed |
| **3. Reordering** | Hold notices left out the value, so recipients kept different ones | Notices carry the full state of every changed claim. Opening a held claim from someone else shows no value and records no use |
| **3. Early notices** | A notice arriving before its delivery was refused | It is checked, kept and applied together with the delivery |
| **3. Failed journal write** | The next command succeeded, and the restart then failed | The gateway refuses every call until restarted. It then follows whatever reached the disk |

**Related changes**
- Marking a term as private could have blocked a later hold notice that repeated old text. Now only new text is checked against marked terms.
- Two small additions were needed: a `close` command, and the `drops` argument.
- The message version is now `recall/0.2`, because notices changed. Journals written by the earlier code may not load.

**Demonstration**
- Keys, times and identifiers are fixed, so the output is identical on every run.
- The privacy check reads each field. A short term or number must stand alone, so "6866" inside a signature no longer counts.
- The evidence labels now separate the two recorded runs, say that several fields were altered, and state that A5 certified the record directly to A3.

## Tests

| | |
|---|---|
| New tests on the old code, before any fix | 19 of 24 failed. The other 5 were cases that already worked |
| All Recall tests now | 146 passed |
| Fixes undone one at a time | 18 of 18 caught. On the first attempt three were missed, so I added 4 tests. A nineteenth change turned out not to be a fault and was removed |
| Existing suites | 885 passed, 5 subtests |

- **Randomized check.** In 40 runs with lost and reordered messages, restarts and repeated corrections, each "contained" or "resolved" is compared with every gateway's records. It found no false report. It was written after the fixes and uses new internal fields, so it is not evidence about the old code.
- **Two original tests changed.** `test_7_correction_between_opening_and_issuing` expected stale work to be recorded and held; it is now refused. `test_7_withdrawal_and_reaffirmation` now has to name the input it drops.

## Remaining limitations

**Cannot be fixed by this design**
- Reports are each organization's own word. A dishonest one can sign a false report, and a silent one stalls the chain.
- Unrecorded use is invisible. That includes reading in one task and using the value in another without declaring it, and closing a task but using the value anyway. The report can then be "resolved".
- An agent that reads the new value but still issues the old one is recorded as having used the new one.
- A recipient sees the old value as active until the notice arrives.
- Actions already taken are not undone.

**Accepted for now**
- Work marked "partial" blocks "contained" for good, unless withdrawn.
- A supplier's gap is shown to recipients but does not limit what they report.
- "Resolved" also covers "nothing recorded as affected".
- A report describes the moment it was sent.
- Circular dependencies are held but never reported as contained.

**Needed before real use**
- Reviewed signature code, key rotation and encrypted transport.
- Testing against power loss. After a failed sync, a restart syncs the journal again, but some systems can report success wrongly.
- Enforcement where actions are taken, not only where work is issued.

## Please check in particular

1. Can any order of messages still make a report better than the records support?
2. Is it right that a doubtful write is kept if it reached the disk, although the caller saw an error?
3. Should "partial" work be able to clear itself after a review, without being withdrawn?
