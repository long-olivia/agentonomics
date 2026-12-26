# commcal-v1 operational amendment 001: internal daily cap 2,000,000

**Status: drafted 2026-12-25 at the owner's request. Takes effect only when the owner approves the revised authorization in chat.** This is an operational policy amendment. It does not change the experimental design. The frozen artifacts listed in [SHA256SUMS](SHA256SUMS) are preserved byte for byte, so the materials digest remains `a3094c7a1ad8327500c3d75f8fb4ed676615de3457a660ab7f87f1b1c3398ec9`. This file is deliberately not in `SHA256SUMS`.

## What changes

| Parameter | Frozen protocol (section 7) | Amendment 001 |
|---|---|---|
| Internal daily admission cap for commcal-v1 | 1,000,000 | **2,000,000** |

Nothing else changes:
- the 25-call plan, model, prompts, materials, questions, keys and scoring
- the 60,000-token lifetime cap
- the billing monitor, the historical cost acknowledgment and the conservative double counting
- the one-shot, no-retry rule
- the coord200 day exclusion, the one-hour UTC margin, and every other safeguard

coord200 keeps its own 1,000,000 cap; this amendment applies only to commcal-v1.

## Why

The 1,000,000 figure was based on the wrong model group. OpenAI's help article on sharing data ("Sharing feedback, evaluation and fine-tuning data and API inputs and outputs with OpenAI", article 10306912) was read on 2026-12-25. It lists `gpt-5.4-mini-2026-03-17` in the group with a complimentary limit of 10M tokens per day for Launch and Grow organizations and 2.5M for Build organizations. The other group (for example `gpt-5.4-2026-03-05`) has 1M and 250K. The article also states:
- each group has its own daily limit
- the limit resets at 00:00 UTC
- only traffic on projects opted in to sharing qualifies
- a request that pushes the daily total over the limit is billed in full at normal rates
- eligibility requires the offer text on the data-sharing settings page and a positive account balance

**2,000,000 is below the smallest published limit for this model (2.5M, Build).** It is therefore safe for either tier, with at least 500,000 tokens of margin. That margin is far larger than any single commcal request, at most about 7,615 reserved and about 2,400 actual.

## Why the margin holds with the existing admission rule

Before each call, the shared ledger admits a request only if all three of the following, added together, stay at or below the cap:
- **local charges** for the current UTC day across every study in the ledger, plus calls from the previous day that are still unsettled
- **organization-wide usage** reported by the provider for the current UTC day, across all models and all projects
- **the request's reservation**, which is prompt bytes + 1,280 and never less than its actual tokens

Because ledger usage is counted both locally and in the provider figure, the provider's true usage for the 10M/2.5M group stays at or below the cap at every admission, apart from usage by other clients that the provider has not yet reported. Counting all models and projects overstates usage of this model group, which makes the rule more conservative. The billing monitor still stops the run on any unacknowledged cost before every call.

**Remaining risk:** usage outside the ledger, such as other scripts, the playground or other projects, that the provider reports with a delay. **Operator precondition:** no other API use in the organization from the grant until the run ends.

## Operator preconditions (attested by issuing the grant)

1. The data-sharing settings page shows "You're eligible for free daily usage on traffic shared with OpenAI".
2. Sharing is enabled for this project.
3. The account balance is positive.
4. Note the organization's tier (Build, Launch or Grow). 2,000,000 is safe for all three.
5. For this project, December 24 UTC costs $0 and December 25 UTC costs exactly $0.31288125 (verified by the owner on 2026-12-25). Any other figure stops the run.
6. There is no other API use until the run ends.

## Implementation changes

- **None to frozen code.** `commcal.py` already takes `--daily-cap`, rejects values above `live.MAX_DAILY` (7,000,000), and builds the grant check from the requested cap. `live.Gate` requires the grant's `daily_cap` to equal the run's value exactly. A run with `--daily-cap 2000000` therefore fails closed against a grant naming 1,000,000, and the reverse also fails.
- **Grant:** `daily_cap` is 2,000,000. It also carries two informational fields that the runner does not check: `policy: "commcal-v1-amendment-001"` and `policy_sha256`, the SHA-256 of this file.
- **Run command:** `python3 communication_calibration/commcal.py run --live --daily-cap 2000000`.
- **Offline tests added** in `test_commcal.py`, which is not frozen. They check that:
  - the frozen default and the 7,000,000 ceiling are unchanged
  - a mock run at 2M completes
  - double counting still refuses admission near 2M, both from local charges and from provider-reported usage
  - a 1M grant with a 2M run is refused before any dispatch
  - a 2M run is admitted at about today's observed usage
  - the cost acknowledgment check still stops the run before any dispatch

**Relation to AGENTS.md.** AGENTS.md says an agent never raises a daily cap. This amendment does not override that rule for agents. The change is an explicit, versioned decision by the owner, limited to commcal-v1, and it takes effect only through an owner-installed grant.

## Earlier attempts dispatched no model requests

Both live attempts on 2026-12-25 halted before any reservation or provider request. In each, the study log has only `start` and `halt`, there are no `dispatch` or `response` rows, and the shared ledger holds 0 calls for `commcal/commcal-v1/calibration`.

| Attempt | Archived study database | Halt reason |
|---|---|---|
| 1 | `halted-monitor-20261225-live-commcal-v1.sqlite` | `swarm cost differs from authorized historical baseline`. The grant did not yet acknowledge the December 25 cost. |
| 2 | currently `live-commcal-v1.sqlite`, to be archived as `halted-daily-20261225-…` | `daily budget would be exceeded`, under the 1,000,000 cap. Local charges today were 295,867; provider-reported organization usage was therefore at least about 697,000. |

Neither attempt is a retry of a paid request: no request was sent.
