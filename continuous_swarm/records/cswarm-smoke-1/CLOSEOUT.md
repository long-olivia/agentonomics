# Smoke test close-out: cswarm-smoke-1

One live run on December 26, 2026 UTC: five GPT-5.4-mini agents at medium effort, A1 as lead. The authorization is used up. These are observations from a single run. The agents' records are kept as written, including their mistakes.

## Result

| | |
|---|---|
| Calls | 27 answered, none lost or halted |
| Tokens | 127,393 of 150,000; the ledger and receipts agree |
| Ended | "lifetime budget reached", with 22,607 tokens left |
| Work | 7 experiments, 6 findings, 4 report sections, 1 delegated task (unfinished) |
| Direct messages, broadcasts, challenges | 0 |
| Log digest | `0b9b200069b09d092417d53672fee173117141164641eab3cb937f789c5c01da`, verified |

## Defects found, now fixed for later runs

1. **Starvation.** A2 and A5 were woken at 28 to 29 s and never got another turn, because agents already in a session went first. Now whoever has gone longest without a turn goes next.
2. **Early end.** The run stopped when the first agent's call did not fit. A5's call (17,374 tokens) would have fitted. Now every ready agent is tried first.

## Two results to keep in view

**F1 and F2 conflict as worded.** F1 (A4, 24.7 s) says reputation is reliable "only when it is tied to the organization rather than the worker". F2 (A1, 30.3 s) reports that worker-following records recover when replacing an identity costs 0.5. F1's stated scope leaves out the replacement cost, which would reconcile them.

- A1 and A3 were sent F1's "only when" wording. Neither challenged it or asked A4.
- A4 and A3 were sent F2 only as a listing cut off before the recovery result, so the listing could not show A4 the conflict.
- Nobody opened either finding in full.

**The planning-horizon result was lost.** X5 (A5) shows that organization records stop working at horizon 1: participation and delivery are both 0. It finished at 29.1 s. A5, who asked for it, was starved and never saw it. Others saw only "4 design(s), C3, C4, C3, C4", which does not mention the horizon. A1 had been waiting for X5 among others and did not return to it. The report omits it.

## Correction

An earlier summary said A1 cited F1 without opening it. The A1.5 prompt contained neither F1 nor F2. A1 was publishing its own first findings in that reply and apparently guessed that they would become F1 and F2, but A4 had just taken F1. The report's citation of A4's F1 is therefore probably an ID mix-up, not a transfer of information. The log marks it as never shown. The tools still accept such citations; that is unchanged, as you asked for no tool changes.

## Files

[TRACE.md](TRACE.md) is the readable history, [FLOW.md](FLOW.md) shows who saw, cited and used what, and `summary.json` and `flow.json` hold the same as data. The two SQLite files are backup copies of the event log and provider receipts. `SHA256SUMS` covers everything here. The original run directory is unchanged.
