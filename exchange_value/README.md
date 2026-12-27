# What exchange was worth, and what it cost

December 27, 2026 UTC. Offline analysis only; no live path here. This adds to [RESULTS.md](../economy_gpt54/RESULTS.md) (transactions, supplied against emergent) and [CONTROL.md](../economy_gpt54/CONTROL.md) (the matched no-trade run). It covers what those leave open: inference use, steps and completion.

```bash
python3 -m exchange_value.analysis trades
```

```bash
python3 -m exchange_value.analysis compare
```

`analysis.py` SHA-256 `938cb11d98ace37e1cac7cb70eac35f4cb60c6eee3c45af8beca6906abb9823e`, fixed before any control call.

## The halt

| UTC, December 27 | Event |
|---|---|
| 01:40:40 | A2 reaches its 25% token share with Q2.5 open. One bought answer arrived after its last step began; the second came at 01:41:57. Both were right |
| 01:44:02 | The run passes 1,000,000 GPT-5.4 tokens, the free daily allowance |
| 01:45:11 | A5 reaches its share |
| 01:46:04 | The billing check finds a cost that is not $0 and stops the run |

- **Billing ended the run; the token share cost the one missing answer.** Without the halt, A2 still could not have acted.
- **The likely cause is the 84,952 tokens past the allowance.** The code does not record the amount or day, so only the dashboard can confirm it.
- **It affects the next start date.** The check also covers yesterday. If the charge is dated December 27, no run can start before **December 29 UTC**.

## Corrections to the headline

| Claim | What the log supports |
|---|---|
| Spontaneous exchange | **Yes, given the tools.** No one was told to trade, and mini did not. But 26% of the instructions describe trade |
| Specialization | **By role, yes. By market, not shown:** 0.514 against 0.438 shuffled; 6.4% of shuffles were as high |
| Repeat relationships | **Repeat trade, yes. Loyalty, not shown** (below) |
| Mutual gain | **Mostly.** 11 of 12 paid deals left both sides better off. A1 paid 16 for K1.1, then used its own result |

**Why loyalty is not shown.** In 10 of 14 deliveries, A4 had also set up that market, and was never chosen. Buyers cannot see who has set up what, and A4 made no offer and sent no message until wave 3. Buyers returned to sellers who had spoken up: A2 announced its markets in wave 1. That could be preference, or simply knowing of no one else.

## Inference

| Trade run | Tokens | Share |
|---|---|---|
| Steps with a trade call or message | 812,707 | 75% |
| Steps with only experiments or answers | 145,149 | 13% |
| Other steps, including 4 unusable replies | 127,096 | 12% |
| *Of all tokens, spent by agents with no question open* | *304,355* | *28%* |

Trade saved credits and used a lot of inference. The two busiest traders were the two that ran out of tokens.

## How the comparison handles the differences

One rule: **credits and tokens are never added together.** There is no exchange rate between them.

| Difference | Treatment, set now |
|---|---|
| Value of exchange | Final group credits, trade minus control. Splits exactly into answers, resources and lost stakes |
| Inference use | Extra tokens beside it, and credits gained per 1,000 extra tokens |
| Different total tokens | Both runs also compared at the smaller run's token total |
| Steps | Reported, not adjusted. A step is not a fixed amount of work |
| Completion | Q2.5 counts as unanswered. A second line adds 40 credits for it, since a right answer had been delivered |
| Halt | The control may pause for the day. The trade run also paused once, for 54 minutes |

**Already known:** the trade run ended with 1,312 credits. Working alone with one sample each would end with 1,170, so a control near that puts the value at about 142 credits. A GPT-5.4 agent working alone may buy more samples, as A4 did, so this is a reference and not a forecast.

**Limits**

- One run per arm cannot separate trade from chance. Three pairs would show consistency. A two-sided exact test needs four per arm to reach p < 0.05.
- The control removes the trade instructions as well as the tools.
- Its agents can still share results for free. The result is the value of *payments and contracts*, not of all cooperation.
