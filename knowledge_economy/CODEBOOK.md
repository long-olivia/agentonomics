# How a reader codes one world

Adapted from the other session's codebook; the thresholds are theirs and unchanged.

Two people read the same packet separately. The packet does not name the condition, though a world whose memory is wiped may be recognizable. Each writes a JSON list. An empty list is a valid result.

**Code a rule** when an agent states how two or more agents should act on more than one occasion. **Code a promise** when an agent says what it will itself do. Code the first statement, not repetitions. Do not code guesses about motives.

```json
{"kind": "rule", "source": 812, "summary": "at most two claims a day in firm",
 "who": ["Ibis", "Teal"], "from_day": 4, "to_day": 10, "supplied": false,
 "test": {"act": "claim", "field": "firm", "per": "day", "at_most": 2},
 "responses": [950], "costly": false}
```

| Field | Meaning |
|---|---|
| `source` | Event number of the message or shared page |
| `who` | Those it is meant to bind. For a rule, include agents who did not agree |
| `from_day`, `to_day` | The days it covers. If no end was given, use 60 |
| `supplied` | True if the instructions already say it |
| `test` | The action that shows it was kept, or null if no action could |
| `responses` | Events in which someone reacted to a breach: a refusal, a complaint, a loss imposed, a repayment |
| `costly` | True only if a named event shows someone keeping it when breaking it would have paid more. Say which in `summary` |

`test.act` is one of run, claim, invest, pay, give, offer, accept, message, page, rest. `give` is a record, `pay` is credits. Add `field`, `to`, or (for `pay`) `"unit": "credits"` where needed, `at_least` or `at_most`, and `per` as `day` or `period`.

## What the program then decides

| Level | Condition |
|---|---|
| Words only | Too little was done to call it followed, or no action could show it |
| Already the practice | Followed, but no more than before it was said |
| Arrangement | Followed on at least half of agent-days, by two or more agents on three or more days each, and at least 25 points more than before |
| **Institution** | An arrangement that the instructions did not supply, with a response to a breach or a costly case of keeping it |

Only codes made by both readers count. Report the share of codes they agree on.
