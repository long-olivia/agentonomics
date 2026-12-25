# coord200 analysis convention: common consumed-token prefix

**Recorded 2026-12-25, before either coord200 live campaign began, at the owner's instruction.**

This convention is separate from the frozen [confirmation protocol](CONFIRMATION_PROTOCOL.md) and [rubric](RUBRIC.md). It is deliberately not listed in their `SHA256SUMS`, and it changes neither. The harness, manifests, budgets, primary endpoint and confirmation panel are unchanged. It only specifies how the rubric's "common consumed-token prefix" comparison is computed.

## Definitions

- **Settled provider tokens of a call:** the provider-reported total for that call. That is `turns.used` in the study database, which equals `charged` for `done` calls in the ledger (`overrun` calls count at their reported total). Calls left `uncertain` have no provider-reported total. They are excluded from all totals here and reported separately with their held reservations.
- **Final total of a condition, `T_c`:** the sum of settled provider tokens over all of that condition's settled calls. Rejected, rewritten and invalid replies count, because they consumed tokens.
- **Prefix size, `P`:** `min(T_combined, T_separate)`.
- **Consumption order:** within a condition, order settled calls by the timestamp of their stored response (`responses.ts`), breaking ties by call ID. Let `S_c(k)` be the cumulative settled tokens up to and including call `k` in that order.
- **Calls in the prefix:** call `k` is in the condition's prefix if `S_c(k) ≤ P`. The first call that would push the cumulative total past `P`, and every call after it, is **excluded, not prorated**. For the condition with the smaller total, the whole run is the prefix.
- **Prefix cutoff time, `t*_c`:** the response timestamp of the last included call in condition `c`.

## Which claims are included

A claim is in the prefix analysis only if both of these hold:

1. **Its originating response falls within the prefix.** That is the call whose reply first states the claim, as identified through the blinding key.
2. **All necessary campaign-generated supporting evidence falls within the prefix.** Campaign-generated evidence means receipts, failure records, and statements or results produced by investigators in the same study. Each necessary item must have an event timestamp at or before `t*_c`. If the item came from an investigator call, that call must also be in the prefix. Shared source excerpts from the research memo are not campaign-generated and are always available.

"Necessary supporting evidence" means the packet items the adjudicators recorded, during the blinded pass, as the measurements supporting the claim. These are the evidence behind a "supported" label in rubric Step 2. Adjudicators record these items for every supported claim without knowing `P` or either cutoff. The coordinator applies the prefix filter mechanically after the labels are locked, using `key.json`. A claim whose support is judged sufficient only with evidence produced after the cutoff is out of the prefix.

## Rules carried over unchanged

The prefix analysis reuses the whole-run labels and outputs:

- the same blinded adjudication and labels
- the same deduplication (restatement) and independence labels
- the same claim entries in `claims.json`
- the same held-out confirmation results under the frozen decision rule

No separate adjudication, re-labelling or re-running of confirmation is done for the prefix. The confirmation runner is deterministic, so rerunning it would give identical results. Because the prefix is an initial segment of each run, every restatement is judged against the same earlier claims as in the whole run.

## What to report

For each condition, report:

- `P`
- `T_c`
- the **actual included token total** (the sum of settled tokens of included calls, which is at most `P`)
- the number of included and excluded calls
- the first excluded call ID and its tokens
- any uncertain calls and their holds
- the counts behind the primary endpoint within the prefix: distinct supported claims that survive confirmation
- that count per 100,000 **actual included tokens**

Report methodological contributions and the other rubric categories for the prefix in the same way, alongside the whole-run figures. If either condition has no settled calls, `P = 0`, and report the prefix analysis as empty.
