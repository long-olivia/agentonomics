# Knowledge economy: consolidated design

December 27, 2026 UTC. **Built and tested offline. No live run is authorized, and billing must be reconciled first.** Version `4db4efea2ea0`, frozen by `SHA256SUMS`.

**Question:** when agents choose their own work and investments last, do they specialize, trade and come to depend on each other? If so, do they find ways to manage that risk without being told to?

Results: [FEASIBILITY.md](FEASIBILITY.md). Supplier failure: [SUPPLIER_FAILURE.md](SUPPLIER_FAILURE.md). Coding what agents write: [CODEBOOK.md](CODEBOOK.md).

## The world

| Element | Rule |
|---|---|
| Agents | Five, identical, neutral names. No goal is set |
| Time | Three steps a day. All act at once on the same view. They are told only that they are not told when it ends |
| Work | Anyone may study any market design under any of three record systems |
| Pay | 50 credits for each unit of error a claim removes from the public forecast, at most 40 either way. One claim a step |
| Runs | Cost 15, 10, 7 or 5 credits by equipment level, at most two a step. The result is private |
| Equipment | Costs 25, then 40, then 60, for one system. **It never expires in the baseline** |
| Exchange | Gifts, and offers with optional due dates. Debts are shown but not enforced |
| Credits | Exist only in the world. They never buy tokens, tools or permissions |

**The public forecast** is whichever simple rule (nearest results, or averages of near ones) best predicts each settled result from the others. Copying a neighbor therefore adds nothing on average.

**Submitting together earns nothing extra.** A claim covers one design under one system. Its pay is the sum over its measures, so the same values earn the same together or apart, except for the 40-credit limit and rounding. More accurate values earn more.

**Inference is allowed to pay.** How agents reached their values does not matter.

## What came from where

The other session's design (the "jobs world") is untouched in `persistent_economy/`. A copy from before the consolidation is in `provenance/jobs_session/`.

| Decision | Source | Why |
|---|---|---|
| Open-ended knowledge production | This design | The owner's preference. No question list, so agents decide what is worth knowing |
| Durable equipment, each level saving less | This design | Approved by the owner. Gives lasting advantages with a limit |
| No goal, neutral names | Jobs world | "Finish with as many credits as you can" made trade a way to win |
| Everyone acts at once; lots settle order | Jobs world | Reply speed should not decide who wins |
| Quiet days pass; the token budget stops everyone together | Jobs world | Silence is an outcome, and no agent is cut off early |
| Credits separate from computing | Both | Operator control |
| Unenforced promises | Both | Breach has to be possible for trust to matter |
| Memory-wipe option | Jobs world | Kept as an exploratory switch. It also erases knowledge of the work, so it cannot isolate relationships |
| Rules and promises checked against actions | Jobs world | Words alone do not count as an institution |
| **Not used:** recurring job bank | Jobs world | Prescribes the work |
| **Not used:** depletion and energy scarcity | Jobs world | Adds a second reason to cooperate, which would blur the first |
| **Not used:** locked payments | Jobs world | A ready-made protection |
| **Not used:** warranties and certification | Earlier economy | The same reason |

## Conditions, one switch at a time

| Condition | Setting | Status |
|---|---|---|
| Baseline | | First |
| No paid trade | `trade=False` | Messages and free records remain |
| No paid trade and no free records | `trade=False, free_records=False` | Messages remain, so numbers can still be typed. Those are traced |
| Supplier outage | `outage=...` | First failure study |
| Silently wrong results | Not built | Separate and later |
| Expiring equipment | `expire=N` | Separate |
| Memory wipe | `wipe=True` | Exploratory |

## Measured

Who made each result behind each claim, including resold records and numbers typed in messages; the largest supplier's share; the cost of replacing each supplied record; debts kept, missed or late; acts that lower exposure, with their dates; what a failed supplier told whom, and when; recovery.

`exposure` lists acts, not motives. Readers decide what an act was for.

## Before any live run

1. The amount and date of the December 27 charge are known and the billing check passes.
2. The final independent review is done.
3. The owner approves this exact version and study in chat, and installs the grant.

The first study would be `cswarm-knowledge-pilot-1`: one world, four days, only to see whether agents can use the environment. **It cannot show that institutions form.** Expect 0.5 to 0.8 million GPT-5.4 tokens.
