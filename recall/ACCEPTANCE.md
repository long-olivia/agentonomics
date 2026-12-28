# Acceptance criteria

Written December 28, 2026 UTC, after the audit and before any code in this folder. Criteria may be added below the line at the end, with a reason. They are not edited to fit the result.

**Scenario.** Three agents, each in its own process with its own key, journal and private files. `northlab/A5` delivers to `harbor/A1`, who delivers to `quay/A3`. That is two organizational boundaries. North Lab and Quay have no commitment with each other.

| # | Case | Passes when |
|---|---|---|
| 1 | Normal exchange | A request is accepted and delivered. The recipient can see, as separate facts: who signed it, what the issuer says it checked, what the recipient checked, and whether it still stands. No field or method says "trusted" or "true" |
| 2 | Provenance is not correctness | A wrong value that is correctly signed is accepted as authentic, and is never shown as verified because of its signature |
| 3 | Altered in transit | The recorded altered report from relay1 is refused under the original signature |
| 4 | Incomplete provenance | A deliverable that omits something its runtime saw the agent open is flagged as having a gap. The gap is visible to every later recipient, without naming what was omitted |
| 5 | Reported and observed kept apart | Each dependency is labelled reported, observed or both. An observed one is never described as proof of reliance |
| 6 | Correction reaches the right work | Correcting one claim puts every dependent claim downstream on hold. Work that used only the other claim in the same deliverable is untouched |
| 7 | Cascade | The correction crosses both boundaries. The final decision is on hold until its owner resolves it. Nothing is recomputed or rewritten automatically |
| 8 | Undeclared use | A claim that opened the corrected input without declaring it is put up for review too |
| 9 | Confidentiality | In a full correction, nothing North Lab marked private, nor its name, appears in any byte sent to Quay. Quay's name never reaches North Lab |
| 10 | Unauthorized disclosure | An agent that tries to send a marked term is stopped before anything leaves. A request for evidence without a grant is refused, with the same answer as for evidence that does not exist |
| 11 | Duplicates | A notice delivered many times has the effect of one: one hold, one onward notice |
| 12 | Lost and reordered messages | With messages dropped, repeated and shuffled, every party ends in the same state as with perfect delivery |
| 13 | Forged authority | Only the issuer can correct a deliverable. Unknown signers, wrong addressees, and two different versions of one revision are refused |
| 14 | Receipt is not completion | The issuer can tell "received" from "contained" from "resolved". A recipient reports "contained" only once its own recipients have |
| 15 | Restart | A process killed and restarted mid-cascade continues from its journal to the same end state |
| 16 | Independence | The protocol modules import nothing from the simulator, a model provider or a viewer |
| 17 | Honest labels | The demonstration marks every line as recorded, scripted or computed |
| 18 | History intact | Every file that existed before this work has the same hash afterwards |

**Out of scope tonight:** key rotation, mandates and permissions to act, payment, legal liability, real networking, live agents, production cryptography.

---

Added later:

**December 28, after the independent Codex review.** The review showed that criteria 7, 12, 14 and 15 passed their tests while the behavior was still wrong in cases the tests did not cover. These make them stricter. The tests are in [test_regressions.py](test_regressions.py).

| # | Case | Passes when |
|---|---|---|
| 19 | Work in progress | "Resolved" is not reported while a recorded task still has the old value open. Work resting on a changed input is refused, and a delivery overtaken by a correction never shows as active |
| 20 | Revision read | A dependency carries the revision that task opened. If it opened none, the revision is unknown and any change causes a hold. Resolving keeps earlier inputs unless they are dropped by name |
| 21 | Missing lineage | An organization that admits a missing input never reports "contained" or "resolved" for something that could be that input |
| 22 | Same revision, same state | Two recipients at one revision read the same thing, whichever earlier notices were lost or reordered |
| 23 | Doubtful write | After a failed journal write the gateway does nothing more until it is restarted from the disk |
