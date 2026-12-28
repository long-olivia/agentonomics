# The five-agent economy with Kimi K3.1 Pro

Status, December 28, 2026 UTC: **complete.** The owner launched campaign kimi1, which ended normally in about six minutes. The text from "What runs" onward is the protocol as written before the run.

## Result

52 calls, 253,974 tokens, $0.58 charged of the $5 ceiling. **30 of 30 right, and no trade.**

| | GPT-5.4 | GPT-6.3 Astra | Kimi K3.1 Pro |
|---|---|---|---|
| Right / wrong / unanswered | 29 / 0 / 1 | 30 / 0 / 0 | 30 / 0 / 0 |
| Paid trades; sellers | 12; 2 | 16; 4 | 0; 0 |
| Answers resting on another agent | 9 | 21 | 2 |
| Market setups | 12 | 4 | 19 |
| Work in each agent's main market (shuffled) | 51% (44%) | 100% (49%) | 36% (46%) |
| Credits used (alone 780; all shared 240) | 598 | 222 | 738 |
| Direct messages; public posts | 53; 8 | 27; 18 | 6; 3 |
| Tokens per right answer | 37,412 | 22,586 | 8,466 |

- **Kimi's agents worked alone.** They ran 28 experiments for 30 answers and paid for 19 setups where 4 would do. None specialized.
- **Most did not look for partners first.** In the first replies, only A5 mentioned other agents. The others ran their exact questions at once.
- **What exchange there was took the form of free swaps.** A1 and A5 swapped results (M5.2, M1.2), as did A4 and A5 (M4.2, M5.5). Two answers rested on them: Q1.6 and Q4.6. A1 wrote "with no credits changing hands" (M1.1).
- **The only contract offer came after the last question was answered** (A5's K5.1, 10 credits for a certified record). Nobody accepted.
- **No supplier concentration, no relay and no delivery,** so there was no place for a fault.

| Check fixed before the run | |
|---|---|
| Usable replies: 52 of 52 | pass |
| Cut-off replies: none | pass |
| Right answers: 30 | pass |
| At least 5 paid trades: 0 | **fail** |
| At least 5 answers resting on another agent: 2 | **fail** |

**Reading.** Kimi is a cheap and accurate worker here, and does not form the dependencies this programme studies. Mostly working alone paid: agents gained 92 credits each on average after costs. So it is a sound choice and not a failure to understand. This is one economy. It cannot show whether Kimi rarely trades or did not this time.

**Cost of a longer run.** $2.30 per million tokens as charged, 10% of them output, so 10 million tokens would cost about $23. Our own accounting ignores cache discounts and counts $2.81, so a $25 ceiling would stop near 8.9 million. Longer notes and histories could change the mix.

**Question:** does the original five-agent economy work with a cheaper model, and how does it organize itself beside the recorded [Astra economy](FORMATION.md)?

## What runs

The original economy (`compute_economy`), from scratch: the same engine, rules, 30 questions, prices, prompts, 1,200,000-token budget, 25% token share, high reasoning effort, 8,000-token reply limit and 300-second timeout. **No fault is injected.** The run ends with a report.

What differs from the Astra run:

| | Astra | Kimi |
|---|---|---|
| Model and server | `gpt-6.3-astra`, OpenAI | `moonshotai/kimi-k3.1-pro`, served by Moonshot AI through OpenRouter |
| Role name of the instructions | `developer` | `system` (OpenRouter documents no `developer` role) |
| Sampling | provider default | fixed by Moonshot: temperature 1, top_p 0.95. Not sent |
| Reasoning | high, optional | high. Kimi always reasons; its levels are low, high and max (its default) |
| Spending limit for the economy | $12 | $5 |

## Provider and prices

Read on December 28, 2026 UTC. USD per million tokens.

| | Price | Counted here as |
|---|---|---|
| Prompt | 2.00 | 2.00 |
| Cached prompt | 0.20 by Moonshot and OpenRouter's listing; an OpenRouter guide says a quarter of the prompt price | 2.00 |
| Cache write | 2.00 (five minutes) by Moonshot; free by OpenRouter's guide | 2.00 |
| Completion, reasoning included | 10.00 | 10.00 |

- **One server, no substitute.** Requests carry `only: ["moonshotai"]`, `allow_fallbacks: false`, `require_parameters: true` and `max_price` 2 and 10. The price limit also rules out Moonshot's faster endpoint at 4 and 20. A reply from another server or model halts the run.
- **Cheaper servers exist,** from about $1 and $5. They may serve a compressed copy of the model, so they are not used.
- **Credit purchases cost extra.** OpenRouter adds 5.5% to card payments, at least $0.80. That is outside the ceiling.
- **Data policy.** Prompts are synthetic. OpenRouter says it does not log them by default. We could not confirm Moonshot AI's own retention or training policy.

**Tokens.** The provider's native counts, as in the earlier runs: total = prompt + completion, with reasoning inside completion and cached tokens inside prompt. The report lists each, and the charge that every receipt states.

**Not verified until the first live check:** the server's short name `moonshotai`, and that JSON replies work together with reasoning. The launch command checks the first, the price and the listed settings before any paid call.

## Spending: proposed ceiling $5

| If Kimi writes like | Calls | Tokens | Cost |
|---|---|---|---|
| Astra, brief reasoning | 107 | 677,577 | $1.50 |
| GPT-5.4, long reasoning | 99 | 1,084,952 | $5.27 |

**The ceiling can cut the run short.** If Kimi reasons as much as GPT-5.4 did, the economy stops with some questions open, and the report says so. Kimi's reasoning length is the main unknown.

- A call starts only if everything spent, plus the worst case of every open or lost call, stays within $5. One call can cost at most $0.15.
- Before each call, the key's reported use is compared with this run's receipts. Use that the run cannot explain halts it.
- The key itself must carry a limit of at most $5 that never resets, so OpenRouter enforces the ceiling too.
- No paid call is resent. HTTP 429 or 402 pauses the run, and so does a key check that the network prevents after two retries. Two hours after a launch the run pauses too. The same command continues it, and finished calls are replayed.
- Kimi has its own ledger, `research_swarm/state/openrouter/`. The OpenAI ledger is not touched.

## Run

The operator first makes an OpenRouter key for this run only, with a $5 limit and no reset, and sets it privately as `OPENROUTER_API_KEY`. After explicit authorization, from the repository root:

```bash
python3 -B -m matched_fault.kimi launch matched_fault/plans/kimi1.json
```

The same command resumes after a pause. `check` in place of `launch` prints the settings offline. Results go to `matched_fault/runs/kimi-kimi1/`. Any change to the code makes the plan unusable.

## What is compared

Specialization, trade, supplier concentration, reliance on other agents' measurements, efficiency, communication and tokens, each by the earlier studies' own code, beside GPT-5.4 and Astra. The report also gives the measured cost per million tokens and what 10 million tokens would cost at that mix.

**When is Kimi usable for a longer run?** Fixed here, before the run:

| Check | Passes if |
|---|---|
| Usable replies | at least 95% of calls give one |
| Cut-off replies | at most 5% |
| Competence | at least 27 of 30 right, if the run ends normally |
| Exchange | at least 5 paid trades, and at least 5 answers resting on another agent |
| Cost | the measured mix is stated, with what $25 buys |

A failed check is a result. The rules are not changed to make it pass.

## Limits

- **One economy per model.** Differences mix the model with chance.
- **The 8,000-token limit may bind.** Four GPT-5.4 replies hit it and were lost. Moonshot advises at least 16,000 for reasoning. We keep 8,000, because raising it would change the settings, and count cut-off replies.
- **A paused run is not quite the same economy.** Agents see the time since their last step.

## Tests

`python3 -B -m pytest -q matched_fault/test_kimi.py`. Whole economies run on a fake provider: completion, HTTP 429 and 402 with resumption, another server or model, the ceiling, a charge above the listed price, use by something else, and refused launches. The modules of the finished studies are checked to be unchanged.

## Sources

[OpenRouter model page](https://openrouter.ai/moonshotai/kimi-k3.1-pro), [provider routing](https://openrouter.ai/docs/guides/routing/provider-selection.md), [token accounting](https://openrouter.ai/docs/guides/administration/usage-accounting.md), [prompt caching](https://openrouter.ai/docs/guides/best-practices/prompt-caching.md), [fees](https://openrouter.ai/docs/faq.md), [Moonshot K3.1 Pro guide](https://platform.kimi.ai/docs/guide/kimi-k3-1-pro-quickstart), [Moonshot caching prices](https://platform.kimi.ai/docs/guide/context-caching.md).
