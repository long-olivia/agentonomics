# How this was done

Written December 28, 2026, before any research report existed. Scores, gates and the selection rule are not edited afterwards. Changes, if any, are listed at the end with a reason.

## Evidence labels

Every factual claim carries one.

| Label | Meaning |
|---|---|
| **Observed** | It happened to someone identifiable, and a primary source says so: a postmortem, a reproducible issue, a court or regulator document, a security advisory, a first-hand account |
| **Reported** | Practitioners, buyers or a survey say they have the problem. There is no event to check |
| **Demonstrated** | Shown in a paper, a lab or a red-team exercise |
| **Projected** | A forecast, a threat model, or a claim about what will happen |
| **Judgment** | Our inference |

A source that sells a fix for the problem is marked *vendor*. Vendor statistics are never the only support for a score.

## The conventional-solution test

For each problem: would the same failure happen with an ordinary script, a microservice or a human contractor? If the strongest existing mechanism, correctly applied, already prevents it, the problem may be real but it is not a technical gap. "Nobody has configured it" is an adoption problem, not a gap.

## Scores

1 to 5. Higher always means more attractive, so two criteria are reversed and renamed.

| Criterion | 1 | 3 | 5 |
|---|---|---|---|
| **Current demand** | Only projections | Several independent complaints, or one well-documented incident. No sign of spending | Several independent organizations report losses or already pay for a fix |
| **Future demand** | Needs several unproven shifts | Follows if work between organizations becomes more autonomous | A dated rule or a deployed standard makes the problem unavoidable |
| **AI safety relevance** | Purely commercial | Improves oversight or traceability indirectly | Directly limits unauthorized or uncontrolled behavior, or its spread |
| **Technical differentiation** | A conventional tool is enough | The parts exist, their combination does not | A strong conventional baseline demonstrably fails, and the reason is hard |
| **Commercial potential** | No obvious payer | A plausible buyer, unclear budget | A named buyer type already spends money on a workaround |
| **Competitive openness** (saturation, reversed) | Funded companies or incumbents already ship it | Adjacent products, none squarely on the gap | No product or active standard found |
| **Five-minute demonstration** | Cannot be shown | Needs explanation or scripted parts | Failure and fix are visible at once, offline |
| **Cheapness of the test** (cost, reversed) | Needs a production deployment | Two or three weeks, under $500, or a set of interviews | One day, offline, no spending |

Each score has a line of evidence and a line of judgment, and a confidence: high, medium or low.

## Selection rule for the top three

The unit of selection is a specific opportunity, not a whole direction. It qualifies only if it passes three gates:

1. **Observed.** At least one primary-sourced real case of the specific failure. A case that merely resembles it does not count.
2. **Residue.** The strongest conventional solution was examined, and a stated part of the problem remains.
3. **Killable.** A test costing under a week and $50 could show that it is not worth pursuing.

Those that qualify are ordered by the plain sum of the eight scores. Ties go to technical differentiation, then current demand. The order is also shown with demand counted twice and with safety counted twice, to show how much it depends on the weights. If fewer than three qualify, the report says so and does not relax a gate.

## Review

Someone who took no part in the research challenges the three. The reviewer checks sources, looks for products or papers that already do it, and tries to show that a conventional tool is enough. A challenge that holds changes the ranking. If one of the three falls, the next candidate goes through the same review. The review is published as written.

## Limits fixed in advance

- Public sources only. No interviews were done, so buyer claims are inferred from what people publish.
- Companies publish successes and vendors publish fears. Quiet failures and quiet satisfaction are both under-represented.
- "None found" means not found by the listed searches.
- No model calls, no prototype, no change to earlier studies.
