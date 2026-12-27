# Can agents tell a requested action from a completed one?

Read-only audit of the smoke run and arms A, B and C. A text search of all replies for statements of completed actions was compared by hand with the logged outcomes. It can miss unusual wording.

## Found

- The log holds 28 refused calls: 3 in the smoke run, 8 in A, 4 in B and 13 in C.
- **Two false completion claims, both written in the same reply as the refused call:**
  - B, A3.8: "I added a report section with the checkable numbers and refs" was sent to another agent. The edit was refused in the same reply for missing sources. The message was never read, and A3 had no later step, so it was not corrected.
  - C, A5.5: the notebook says "Claimed T2". The call was sent to a tool named "claim task", which does not exist. A5 called the real tool in the next step.
- The search found no later step claiming that an earlier refused action had succeeded. Most agents who had another step after a refusal changed or repeated the request.

## Why

1. All calls in a reply are written before any is carried out. A message in that reply cannot know the outcome. Version 1 did not say this.
2. Results had no tool name or status, and matched their calls only by position.
3. The oldest steps kept only tool names, so a refused call later looked like a completed one.

So agents could usually tell one step later, but not within a step, and the record blurred the difference with time.

## In version 2

Points 2 and 3 are fixed. For point 1, the instructions state the fact: nothing in a reply, "such as a message or a note, can know whether the others were done." An agent can still make a false claim. The system neither blocks nor corrects it, and `step_outcome` makes it easy to find.

Whether this reduces false claims is unknown until a live run.
