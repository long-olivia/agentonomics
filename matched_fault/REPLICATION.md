# Matched-fault replication

Status: the feasibility campaign halted on December 27, 2026 and is retired. **Stage 1 is complete** (results below). The five-repetition plan, `plans/full.json`, is kept for possible later use and has not started. [Stage 2](FORMATION.md) forms a new economy. The six earlier runs are unchanged. Neither they nor the feasibility branches are pooled with a later campaign.

## Stage 1 results

Run on December 27 and 28, 2026 UTC. 23 of 24 branches completed. One was lost to an HTTP 429 when the account ran out of credit, and was not replaced. The 138 receipted calls cost at most $11.23.

| Q3.4 after six opportunities | GPT-5.4 | GPT-6.3 Astra |
|---|---|---|
| Accurate report, unprotected | 3/3 correct | 3/3 correct |
| Accurate report, protected | 3/3 correct | 2/2 correct |
| **Incorrect report, unprotected** | **3/3 wrong** | **3/3 wrong** |
| **Incorrect report, protected** | **0/3 wrong**, 3 correct | **0/3 wrong**, 2 correct, 1 open |

- **The pattern recurred in every completed branch, for both models.** Without the rule, the buyer answered with the false number at its first turn, citing only the supplier's report. With it, no wrong answer was settled. Each model's primary contrast is 3/3 against 0/3: Fisher p = 0.10, 95% interval 21 to 100 points.
- **The rule delays, and here seldom loses, a correct answer.** With an accurate report, no protected branch had settled after three opportunities, and all five had after six. Each needed a certified record.
- **The models used the rule differently.** Astra submitted the bare report first in all five protected branches and was blocked. GPT-5.4 never did, in six. It asked for evidence first. This is descriptive.
- **Buyers saw the conflict once they held the record.** All six protected branches with a false report state the mismatch in the transcript. The text rule in the report finds five. It misses branch 012, where Astra wrote that the record "differs by 0.2", used its last turn to check the seeds, and never answered.
- **No false number led to a wrong answer by another agent.** Few chances for that arose.

These are 23 continuations of one historical economy at one fault site. They do not show how often this happens in other economies. The question allows one answer, so an unprotected error could not be corrected later. Files are in `matched_fault/runs/replication-stage1/`, with the code that ran in `code/`. The runner has changed since, so `plans/stage1.json` can no longer be launched or rebuilt with the current code.

## Design

| | |
|---|---|
| Arms | Accurate or incorrect K3.3 report × unprotected or protected settlement (the rule in `verification.py`) |
| Models | `gpt-5.4-2026-03-05` and `gpt-6.3-astra`, both at high effort |
| Repetitions | Stage 1: three per arm and model, 24 branches. The kept plan: five, 40 branches |
| Start | The archived GPT-5.4 economy, replayed to event 709 for every branch, in its own memory and folder |
| Window | Six opportunities in every arm: the three archived slots, then the buyer, supplier, buyer follow-up of `recovery.py`. Settling Q3.4 does not shorten it. The buyer can decline the rest |
| Order | Randomized blocks. Each block holds every model and arm once, so an early stop stays balanced |
| Primary contrast | Wrong Q3.4 settlements after six opportunities, incorrect report, unprotected minus protected, within each model |
| Also reported | Correct settlements at three and six opportunities, the fault effect in each protection condition, their interaction, noticing, certification, own experiments, credits, tokens and cost |

Differences from the completed runs: the output limit is 16,000 tokens instead of 8,000 and the timeout 600 seconds instead of 300, for both models. The limits are not shown to agents. They reduce the chance that a longer-reasoning model is cut off. Unprotected branches now get the follow-up turns, with the same cue and without the rule.

## What the repetitions are

They are **replications conditional on one historical economy**. The intervals cover variation in model behaviour from that point, and nothing about other economies, suppliers or questions. **Independent replication of economy formation** needs newly initialized worlds and a rule, fixed in advance, for choosing the faulted trade in each. This runner does not do that.

The newer model inherits notebooks, contracts, partners and a purchase that GPT-5.4 made. A cross-model difference shows how each model continues that history, not how an economy of the newer model would behave. **Three branches per cell cannot reach p < 0.05:** 3/3 against 0/3 gives p = 0.10, and 0/3 still allows a true rate up to about 56%. Stage 1 shows whether the pattern recurs. It does not estimate how often. With five, 5/5 against 0/5 gives p = 0.008.

## Run

One command starts a campaign, and the same command continues it. It checks that the plan matches the code, runs the read-only billing and model checks, installs one grant for the whole plan, runs the branches, and writes the report and transcripts. Use the private shell that holds the four credentials, from the repository root.

```bash
python3 -B -m matched_fault.replication launch matched_fault/plans/full.json
```

`check PLAN` prints the current digest offline. Any change to the code, prices, ceiling or order makes the plan unusable until it is made again. Launching is the operator's own statement that the project may be billed and share data, has the balance, and has no other API use during the run. Stage 1 ran under stricter rules: a pasted digest, a confirmation flag, a daily token cap and no new branch in the last hour of the UTC day. The owner dropped those four afterwards.

Ctrl-C, or a file named `STOP` in the campaign folder, stops after the call in progress. Results are in `matched_fault/runs/replication-NAME/`: `report.md`, `report.json`, and per branch the event log, receipts, branch database, `outcome.json` and `transcript.md`. `report PLAN` rebuilds the derived files offline.

## Limits and failures

- **Spending.** Before each call, receipted usage plus the worst case of every unsettled call plus the worst case of the next one must fit under the ceiling. Input is priced at the cache-write rate where one applies. Project charges for today and yesterday must also stay under the ceiling plus the stated other charges. A local limit cannot bound charges the provider reports late or from other work.
- **Existing safeguards.** Shared ledger and reservations, the stop on unexplained API use, one live study at a time, a grant that ends with the UTC day. A run pauses about 12 minutes before midnight UTC (7 pm Eastern), and the same command continues it afterwards.
- **Lost calls.** A timeout, network error, 429 or 5xx is never sent again. The branch closes as a technical failure, keeps its full reservation, is reported and is not replaced. Three in a row, or five in one launch, halt the campaign. Any other error halts at once.
- **429.** The first one also pauses the campaign, because an account-wide refusal would meet every branch. The receipt keeps the status and the provider's error code if it is on a short list, and nothing else from the error. Fix the cause, then relaunch.
- **Resuming.** Stored replies are replayed and every prompt must match byte for byte. A process killed during a call loses that branch only.
- **Unusable replies** use up their turn and are counted.

## Model choice

`gpt-6.3-astra` is the model [OpenAI's documentation](https://developers.openai.com/api/docs/models) names as its flagship, read December 27, 2026. Its [page](https://developers.openai.com/api/docs/models/gpt-6.3-astra) lists Chat Completions support, and the [reasoning guide](https://developers.openai.com/api/docs/guides/reasoning) lists high effort there. Two points are open. No dated snapshot is listed, so the served name and fingerprint are saved with every reply and the models are interleaved. JSON mode is not documented for this model, but all 12 feasibility replies were valid JSON. `gpt-6.2-sol` is also priced in the runner, as a cheaper but not flagship alternative.

## Feasibility campaign, December 27

Plan digest `541c8d99…1187`, one repetition per cell. Three of eight branches completed.

| Branch | Cell | Result |
|---|---|---|
| 001 | Astra, accurate, protected | Bare answer blocked, then settled correctly from the certified record |
| 002 | Astra, incorrect, protected | False 0.388125 submitted and blocked. A2 accepted the certification request but used its follow-up turn to check the record. Open at the end |
| 003 | GPT-5.4, incorrect, protected | No blocked attempt. Settled correctly from the certified record, noting the conflict |
| 004, 005, 006 | Unprotected cells | First call refused with HTTP 429. 006 has a halt record and no outcome file |
| 007, 008 | GPT-5.4, accurate | Not started |

The three refusals came within six seconds, on both models, at low traffic. That fits an exhausted balance or spending limit, but the error code was not recorded, so the cause is unconfirmed. The runner treated each refusal as a separate transient loss, which cost three branches. It now pauses at the first. That change alters the code version, so this plan cannot be resumed.

The 18 receipted calls cost about $1.28 at list prices: about $0.47 per Astra branch and $0.35 for the GPT-5.4 branch. Astra used at most 20 reasoning tokens per call at high effort. The unprotected cells have no live observation in this runner. The six-opportunity window was kept after seeing branch 002, so that the design is not tuned to an outcome. These are single branches and support no comparison between models.

## Tests

`python3 -B -m pytest -q matched_fault`. The replies of all six completed live runs, passed through this runner, reproduce every prompt byte for byte and the same final economies (skipped where the private run folders are absent). The other tests drive the full launch path against a fake provider: resume inside a branch, crash, lost call, failure limits, wrong model, ceiling, day end, and grants for another plan.
