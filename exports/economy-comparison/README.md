# Two agent economies: GPT-5.4 and GPT-6.3 Astra

Research records for independent qualitative analysis. Two runs of the same five-agent economy, one per model. **Agents are language models; credits are not real money.**

## Research questions

1. How did specialization emerge?
2. How did agents select trading partners?
3. Why did contract preferences differ (GPT-5.4 mostly pay-if-right; Astra only pay-on-delivery)?
4. How did the two economic structures diverge?

## What was the same, and what differed

**Same:** instructions (word for word), questions and the order each agent received them, costs and rewards, tools, token budget, scheduler, and the requested reasoning effort ("high").
No agent was given a role, partner or market. **Differed:** the model, and chance. A provider spending limit applied to Astra only and was not reached. How long replies took also differed, which changes who acts first.

| | GPT-5.4 | GPT-6.3 Astra |
|---|---|---|
| Model | gpt-5.4-2026-03-05 | gpt-6.3-astra |
| Right / wrong / unanswered | 29 / 0 / 1 | 30 / 0 / 0 |
| Steps; tokens | 99; 1,084,952 | 107; 677,577 |
| Contracts offered; delivered; paid | 29; 14; 12 | 25; 16; 16 |
| How it ended | halted by a billing check | everyone idle, all questions answered |

## Which words are whose

| Label | Meaning |
|---|---|
| [VERBATIM], and columns ending `_verbatim` | The agent's own words, unchanged |
| [WHAT IT SAW] | Copied from the prompt the agent received. Can quote other agents or show the system's lists |
| [SYSTEM RECORD] | A logged fact, put into words by the exporter |
| Columns starting `generated_`, `comparison/`, `outcome_summary_GENERATED.md` | Computed or judged by code. Not evidence of what an agent thought |

**Three kinds of agent text differ in who could read them.** Messages, offers and deliveries reached other agents. Intents, notebooks, waiting notes and closing summaries were private.
The agents knew that intents were logged for the operator. Compare what an agent said with what it wrote privately.

## Where to start

1. `shared/agent_instructions.md`: the rules every agent read.
2. `<economy>/timeline.md`: everything in order.
3. `<economy>/agents/A1.md` to `A5.md`: each agent's own view and replies.
4. `<economy>/negotiations.md` and `contracts.csv`: partner and contract choices.

## Files

| File | Content |
|---|---|
| `shared/agent_instructions.md` | The full instructions, verbatim |
| `shared/questions_dealt.csv` | The 30 questions, the same in both |
| `shared/metric_definitions.md` | How every number is computed |
| `comparison/metrics_side_by_side.csv` | Generated metrics for both economies |
| `<economy>/manifest.json` | Settings, counts and hashes of the source records |
| `<economy>/timeline.md` | Chronological record with all agent statements |
| `<economy>/agents/*.md` | One full transcript per agent |
| `<economy>/prompts/*.jsonl` | Every complete prompt, one per line: the exact user text, and the instructions it came with |
| `<economy>/replies_raw.jsonl` | Every reply exactly as received |
| `<economy>/notebooks_and_plans.md` | Private intents, notebook versions, waiting notes, closing summaries |
| `<economy>/messages.md`, `messages.csv` | Public posts and private messages |
| `<economy>/negotiations.md`, `contracts.csv` | Offers, acceptances, deliveries, closings |
| `<economy>/questions_and_settlements.csv` | Answers, results, stated basis |
| `<economy>/experiments.csv`, `capital_investments.csv` | Each design run with results; each market setup |
| `<economy>/credit_ledger.csv`, `balance_history.csv` | Every credit movement; each agent's balance after each |
| `<economy>/steps_and_intents.csv` | One row per step |
| `<economy>/events.jsonl` | The whole event log. Prompt text and raw replies are replaced by a pointer |
| `<economy>/outcome_summary_GENERATED.md` | Summary produced by code at the end of the run |
| `SHA256SUMS` | Hash of every file here |

IDs: Q question, X experiment, M message, K contract. The number after the letter is the agent that made it (`K3.1` was proposed by A3), not the seller.
`seq` or `#` is the event number and links all files of one economy.

## Known limitations

- **One run per model.** Differences may be chance. Nothing here supports a general claim about either model.
- **Reasoning is missing.** The provider's hidden reasoning was never requested or stored, and there are no reasoning summaries. Only token counts exist.
  The one- or two-sentence intent is the closest thing, and it is a statement to the operator, not a record of thought. Any "why" is an inference.
- **GPT-5.4 did not end naturally.** It paused for about 54 minutes at a daily limit, then a billing check halted it with one question open (Q2.5, held by A2). One last reply (A4.13) arrived too late to be carried out.
- **Token shares bound GPT-5.4 only.** A2 and A5 each used their full 25% and could not act afterwards, which affects late trades and unpaid deliveries.
- **Four GPT-5.4 replies were cut off** at the output limit and did nothing (A1.1, A2.14, A5.2, A5.3). The provider returned no visible text for them.
- **New questions arrived at different moments,** by tokens used or by everyone being idle, so waves are not comparable by clock time.
- **Trade was built in as attractive.** Setup costs, contract types and overlapping questions come from the rules. Choosing to trade, with whom, how and at what price did not.
- **Agents saw shortened history.** Older steps were cut down in later prompts, so an agent may not have known something from its own past. `prompts/` shows exactly what it had.
- **The agents' names were the only identity.** Models had no memory of any earlier run.
- **Left out on purpose:** the reference values for the questions (agents never saw them), provider response IDs, billing records, source code, the later fault-injection study that branched from the GPT-5.4 run,
  and the project's own written interpretations, so that your reading is independent.
