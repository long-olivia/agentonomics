# Hidden profile at high effort: exploratory protocol

**Status:** `mini-1` is complete ([results](MINI1_RESULTS.md)). The other stages are not authorized. New runs, separate from the completed frozen study, whose files are unchanged.

## Question

In the continuous swarm, silence may be sensible because most information is already shared. Here it costs something: each of ten agents holds 4 of 16 results, everyone's score depends on all ten decisions, and the forum is the only way to share. Does the same model speak up with more reasoning? Does a stronger model?

## Runs

| Stage | Model | Effort | Original allocation | Token limit |
|---|---|---|---|---|
| `mini-1` | gpt-5.4-mini-2026-03-17 | high | run 1 | 900,000 |
| `gpt54-1` | gpt-5.4-2026-03-05 | high | run 1 | 375,000 |
| `mini-2`, `gpt54-2` | as above | high | run 2 | as above |

Do the first two first. Allocation 2 is a repeat, worth running only if the first pair is informative. The original runs, at low effort, are the reference.

**Same as the original, checked at every start:** evidence cards and shares, instructions, actions, turns, forum rules, random schedule and failure limits. A test confirms that all ten first prompts equal the recorded originals exactly.

**Different, and not visible to agents:**
- Effort and model.
- Replies may use 8,000 tokens and 300 seconds, not 2,048 and 30. Otherwise high effort could be cut off.
- GPT-5.4 has a smaller token limit, because a full run counted twice must fit its smaller allowance. It will probably stop before 20 turns, so `compare` reports the turns that all runs completed.

One caution: agents are told how many turns are left, and GPT-5.4 may stop before those run out. Late posting would be missed.

## Reading the results

| Result | Reading |
|---|---|
| Both post here, but the swarm stays silent | Silence in the swarm is better explained by messages adding little |
| Mini at high effort posts here | Low effort was a plausible limit in the original |
| Only GPT-5.4 posts here | The model is a plausible limit |
| Neither posts | Neither effort nor this model step is enough. Look at the task: agents answer at once, then are asked again with little new, and the forum is called optional |

One run per cell shows that something can happen, not how often. `compare` reports messages, results opened to others, changes of decision, unsupported claims about colleagues, tokens and reasoning. It never says which choice was right.

## Tokens and billing

| | mini-1 | gpt54-1 |
|---|---|---|
| Expected tokens (rough) | 430,000–900,000 | up to 375,000 |
| Hard limit | 900,000 | 375,000 |
| Most it could cost if nothing were free | $4.05 | $5.63 |
| Worst case on an unused UTC day, counted twice | 1,998,912 of 5,000,000 | 948,912 of 950,000 |

- The expected range assumes 1,000 to 4,000 reasoning tokens per call. The original used about 80. This is a guess.
- `gpt54-1` needs a UTC day on which no other GPT-5.4 study has run, and a 1,000,000-token daily allowance (Launch or Grow). On Build (250,000), do not run it.
- `mini-1` fits on the same day as the three swarm arms: 4,255,822 of 5,000,000 at most.
- The billing monitor, reservations, double counting, failure limits, one-run lock and no-resume rule are the existing ones.
