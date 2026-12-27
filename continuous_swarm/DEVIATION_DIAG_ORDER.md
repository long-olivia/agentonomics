# Operational deviation: order and dates of the three-arm diagnostic

Recorded December 26, 2026 UTC, before any arm ran, at the owner's instruction.

| | Approved plan | Revised |
|---|---|---|
| Order | C, A, B | A, B, then C |
| Date (UTC) | One day, C first | A and B on December 26; C on a later, unused day |

**Reason:** an unconfirmed report says GPT-5.4-mini tokens may count against GPT-5.4's smaller complimentary allowance. Mini has already been used on December 26, so C waits for a fresh day.

**Unchanged:** version `e5b9472d65bd1e2892fd9469992633c8f949944b446bfa088210595382f31ea5`, all three configs, prompts, limits, measures and billing safeguards.

**Conditions:** a fresh preflight and dashboard check before each arm. If either run halts or a billing check fails, nothing further starts.

**Effect on interpretation:** C will run on a different day from A and B, so differences in provider conditions between days cannot be ruled out. A and B results will be known before C runs; C's configuration must not change because of them.

## Second deviation: C ran the same day after all

Recorded December 26, 2026 UTC, after C finished. The table and conditions above are left as first written.

- C ran on **December 26 UTC** (started about 15:21:50), not on a later unused day. The operator started it after an earlier attempt failed for want of a grant.
- Mini had already been used that day, so the allowance overlap this plan meant to avoid was possible. The run's billing checks saw no new cost. Costs can appear late, so the dashboard needs checking again.
- C ran after A, B and the hidden-profile `mini-1` run. Its version and config were unchanged.
- The different-day caveat above no longer applies.
