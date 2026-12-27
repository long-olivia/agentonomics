# Full pilot: four days with room to answer

December 27, 2026 UTC. Built and tested offline. **Not authorized.** It replaces the failed pilot's reply limit and nothing in the world.

| | |
|---|---|
| Study | `cswarm-knowledge-pilot-2`: one world, five agents, four days, 60 calls |
| Version | `a6db59a95cb884fea83cc25836cca6fac90d6527f9663f739a07458f166492db` |
| Config | `ef7fe5e666ed3cbe9e17dc7a26e86e460f79a4b6f90f4c721f818eee5c8ef459` |
| World | `4db4efea2ea09854861ce9d96f8ff2ef82af4b669a70f60a58e9ccbf7c5a2528`, unchanged; all checksums match |

## Configuration

Four settings differ from the frozen pilot. The rules, instructions, model, high effort and seed 101 do not.

| Setting | Frozen pilot | Now |
|---|---|---|
| Study name | `cswarm-knowledge-pilot-1` | `cswarm-knowledge-pilot-2` |
| Output tokens a reply | 8,000 | 25,000 |
| Wait for a reply | 300 s | 600 s |
| Token budget | 4,000,000 | 1,600,000 |

## What the smoke test showed

It passed: 10 of 10 replies usable, 64 of 64 requests worked, 131,623 tokens.

| Per reply | Average | Most |
|---|---|---|
| Output tokens | 8,834 | 18,518 |
| Seconds | 100 | 206 |

Five of the seven prompts that had been cut off needed more than 8,000 tokens this time. The longest reply used 74% of the new limit.

## Resources

From those ten replies, drawn at random 4,000 times, with prompt sizes from scripted agents that say little or a lot.

| | Quiet agents | Talkative agents | Limit |
|---|---|---|---|
| Tokens, middle 90% | 670,000 to 780,000 | 960,000 to 1,070,000 | 1,600,000 |
| UTC days | 1 (90%) or 2 | 2 | 900,000 tokens a day |
| Value at list prices | about $8.50 | about $9.20 | |

- **Cost: $0 if the free allowance applies.** Nothing in the program can guarantee that.
- **Time:** about 20 to 45 minutes of running in all.
- **Budget:** 60 replies as long as the longest smoke reply, with the fullest views, need 1,598,638 tokens. A lost reply counts at its full size for good.
- Ten replies are a small sample. The real average could be higher.

**The smoke test's own tokens** count against December 27, not against this pilot or its days. December 27 is used up: GPT-5.4 is at 1,951,794 tokens.

## Stops

- **Fourth lost or unusable reply:** it ends for good, because the pilot has failed by then. A single one costs that agent its turn. Three lost in a row also halt it.
- **Any reported charge** for today or yesterday (UTC).
- **API use that the ledger cannot explain.**
- **900,000 GPT-5.4 tokens in a UTC day:** a pause, not a halt. No step starts if it could pass that.
- **1,600,000 tokens in all.**

Nothing is retried.

## Success

The six criteria of [PILOT.md](PILOT.md), with one change made now, before the run: the token limit is 1,600,000 instead of 900,000. Free measurement is tracked as planned there, and nobody tells the agents. PILOT.md says that a slow reply halts the run; that is wrong, and the list above is right.

## Billing

**December 27 should come to $9.46.** About $8.00 of it was there before the smoke test.

| Run | GPT-5.4 tokens | Expected |
|---|---|---|
| Trade run, the part above 1,000,000 free tokens | 1,084,952 | $0.55 |
| Failed pilot | 706,662 | $7.45 |
| **Before the smoke test** | | **$8.00** |
| Smoke test | 131,623 | $1.34 |
| K3.3 fault test, from the other session | 28,557 | $0.11 |
| **Total** | **1,951,794** | **$9.46** |

These are calculated from the receipts at list prices ($2.50 in, $0.25 cached, $15 out per million). **OpenAI's own figure has not been checked yet.** The command below does that.

**Delayed charges.** The existing monitor sees only today and yesterday, so on December 29 it would no longer see December 27. The new `reconcile` step looks back to December 27 every time. The pilot refuses to start, and to continue after a pause, unless:

1. December 27 shows the expected amount, within $0.20, and all tokens in the ledger;
2. no later day shows any charge;
3. the receipts add up to the ledger.

It cannot see a charge that OpenAI has not reported yet.

**Until the pilot is finished, no paid runs on December 28 or later,** including the second K3.3 arm. A charge on those days blocks this pilot. If that arm runs on December 27, it is included automatically.

## Commands

In the terminal that has the credentials.

**1. Reconcile.** Read-only requests to OpenAI's billing pages, no model calls. It can run now, and again later if it says that charges are still arriving.

```bash
cd ~/Documents/GitHub/agentonomics && python3 -m knowledge_pilot.pilot reconcile
```

**2. Run, after approval in chat.** From December 28, 7 pm Eastern (December 29 UTC). The flags say that you have checked the dashboard that day. It is quiet while it works and ends with the criteria.

```bash
cd ~/Documents/GitHub/agentonomics && python3 -m knowledge_pilot.pilot preflight && python3 -m knowledge_pilot.pilot grant --approved-version a6db59a95cb884fea83cc25836cca6fac90d6527f9663f739a07458f166492db --approved-config ef7fe5e666ed3cbe9e17dc7a26e86e460f79a4b6f90f4c721f818eee5c8ef459 --eligibility-verified --sharing-verified --balance-verified --no-other-api-use --large-group-allowance-verified && caffeinate -i python3 -m knowledge_pilot.pilot run --live
```

**3. If it says `daily budget reached`:** the same command again after the next 7 pm Eastern. The world continues where it paused.
