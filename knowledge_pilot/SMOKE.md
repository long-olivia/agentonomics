# Smoke test: do agents answer when they have room?

December 27, 2026 UTC. Built and tested offline. **Not authorized.** The full pilot is not proposed until this passes.

| | |
|---|---|
| Study | `cswarm-knowledge-smoke-1`: ten GPT-5.4 calls |
| Version | `49b0e1cf78be5259c684e9befe19ec96f727c9ea51c0f5874d3aab031b7edefb` |
| Config | `4d8cf8f4646261b9a552a7e737c88053ce3a780c522f40b17f5d72bbfdf6728a` |

## What changes

| Setting | Failed pilot | Now | Why |
|---|---|---|---|
| Output tokens a reply | 8,000 | 25,000 | 39 of 60 replies used all 8,000 on reasoning |
| Wait for a reply | 300 s | 600 s | GPT-5.4 wrote at least 68 tokens a second, so 25,000 can take 367 s. 600 is the most the frozen code allows |

The world's rules, instructions, model and effort are the same.

## The ten calls

Ten prompts from the failed run, sent again word for word: seven that were cut off and three that were not. A seeded draw picked them under rules fixed in `contexts.py`: two for each agent, every day, the largest prompt, and at most one nearly empty first step. They go out in two waves of five. The first wave is all cut-off prompts, one for each agent.

**Nothing is carried out in a live world.** Afterwards the failed run is replayed offline, and each reply is tried in a copy of the exact world its prompt came from. The replay reproduces all ten prompts exactly.

## Pass or fail

It passes only if all five hold.

1. All ten calls are made.
2. All ten replies are usable.
3. No reply uses more than 20,000 output tokens. A longer one means that 25,000 is too tight as well.
4. Every reply contains at least one request that works, or chooses to do nothing.
5. At least 80% of all requests work.

**Early stop:** one lost or unusable reply in the first wave ends the test, because it has already failed. The other five calls are not sent, and it cannot be continued.

**What passing means:** ten calls can rule out a problem like the last one, not a small one. If only 75% of replies were usable, the test would pass 6% of the time; at 90%, 35%; at 95%, 60%.

## Billing

The original safeguards, not the paid run's.

- Any reported charge halts it, for today or yesterday (UTC).
- No step starts if it could take GPT-5.4 past 900,000 tokens that UTC day.
- The study has 420,000 tokens. Ten calls that all go wrong would hold 394,917.
- **A cut-off reply counts at what it used. A lost reply counts at its full size for good,** because OpenAI may still have processed it.

| | |
|---|---|
| Tokens | At most about 293,000; probably 130,000 to 200,000 |
| Time | At most about 21 minutes; probably 5 to 10 |
| Cost | $0 if the free allowance applies. At list prices, at most $3.86 |

**Earliest start:** December 28, 7 pm Eastern (December 29 UTC). Today's free tokens are used, and charges dated December 27 block the check until then.

## Commands, after approval in chat

In the terminal that has the credentials. If a step fails, the later ones do not run. The `verified` flags say that you have checked the dashboard that day.

```bash
cd ~/Documents/GitHub/agentonomics && python3 -m knowledge_pilot.v2 preflight smoke && python3 -m knowledge_pilot.v2 grant smoke --approved-version 49b0e1cf78be5259c684e9befe19ec96f727c9ea51c0f5874d3aab031b7edefb --approved-config 4d8cf8f4646261b9a552a7e737c88053ce3a780c522f40b17f5d72bbfdf6728a --eligibility-verified --sharing-verified --balance-verified --no-other-api-use --large-group-allowance-verified && caffeinate -i python3 -m knowledge_pilot.v2 run smoke --live && python3 -m knowledge_pilot.v2 score
```

## The pilot after that

- Its code is ready but **closed**: it refuses a grant or a run until the smoke test has passed.
- It stops by itself at the fourth lost or unusable reply of 60, because by then it has failed.
- Its token budget and token criterion will be set from the smoke test's reply lengths. The old limit of 900,000 for the whole pilot will probably be too low.

## Limits

- The prompts come from a run in which agents lost turns. A healthy run will have fuller views, and perhaps longer reasoning.
- Some prompts include the old error message "keep replies shorter", which may shorten replies.
- A connection that sits silent for six minutes could be dropped by the network. That would count as a lost reply.
