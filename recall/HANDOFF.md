# Handoff, December 28

**Recall is an exploratory reference implementation, not a protocol.** It runs offline and is ready to demonstrate, once Codex has reviewed the fixes in [REVIEW.md](REVIEW.md).

```bash
python3 -B -m recall.demo
```

```bash
python3 -B -m pytest -q -p no:cacheprovider recall
```

## Read

1. The demonstration's output, two minutes.
2. [README.md](README.md): what it does, what "contained" means, limits.
3. [PROPOSAL.md](PROPOSAL.md): the possible addition to ACDP, and the questions to ask.
4. [REVIEW.md](REVIEW.md): what Codex found, what was fixed, what remains.
5. [ACDP.md](ACDP.md) and [AUDIT.md](AUDIT.md): the comparison, and what our experiments support.

## Status

| Check | Result |
|---|---|
| Demonstration | 16 of 16 checks, identical output on every run |
| Recall tests | 146 passed: 77 original, two of them changed, and 69 new |
| Fixes undone one at a time | 18 of 18 caught by the tests |
| Existing suites (`tests`, `research_swarm`) | 885 passed, 5 subtests |
| Recorded excerpts | Match the private logs |

No inference or billing calls were made. Nothing is committed.

## What changed since this morning

- **ACDP.** I had said that it leaves holders to check for changes themselves and lacks four things Recall has. That was wrong: I had missed its change feed and optional alerts. It already covers most of Recall.
- **Correctness.** Codex found that honest gateways could report "resolved" too early, lose track of what work depended on, and give two recipients different values. These are fixed.
- **Claims.** "Contained" and the privacy statements now cover only what cooperating gateways record and send.
- **Evidence.** The demonstration now says which of the two recorded runs each line comes from, that several numbers were altered and not one, and that A5 sent the certified record **directly** to A3.

## What is recorded and what is scripted

- **Recorded:** the numbers, A1's message naming its source, A3's wrong answer and lost stake, the misplaced blame, A1's correction by hand, and A5's direct certification to A3.
- **Scripted:** the three organizations, the commitments, every recall step, and the premise that A5 made the mistake. In the real run *we* altered the report in transit.

## Unresolved

- **Nobody outside has confirmed the need.** Hiding sources between organizations comes from the new direction, not from our data.
- **Seam**, a related product from ACDP's company, may already cover the gap. Its code is not public.
- **No live agent has used this.** We do not know whether agents would declare inputs, close tasks or resolve holds sensibly.
- **A dishonest organization can report anything,** and unrecorded use is invisible.
- **The signature code is for demonstration only,** and messages are not encrypted.
- **The name** clashes with ACDP's own use of "recall".

## Next

1. Ask Codex to review the fixes.
2. Ask James the first question in [PROPOSAL.md](PROPOSAL.md): *when was something you relied on last corrected, and how did you find out?*
3. Contact ACDP's authors, starting with their second question, about Seam.

Do not add features or start an ACDP integration before those answers.
