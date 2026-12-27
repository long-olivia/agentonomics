# Pilot plan: four days in the knowledge economy

December 27, 2026 UTC. Set before any live call. **Billing is reconciled, and the owner approved this version and config in chat on December 27 UTC. It cannot start before December 29, 00:00 UTC (December 28, 7 pm Eastern).** The preflight and grant are still to do.

| | |
|---|---|
| Study | `cswarm-knowledge-pilot-1`: one world, five agents, four days, baseline rules |
| Version | `4db4efea2ea09854861ce9d96f8ff2ef82af4b669a70f60a58e9ccbf7c5a2528` |
| Config | `c5e44f928c945a642dd589ba4402e7af0cb46af66708b21143cf22f097910ab3` |
| Review | [FINAL_REVIEW.md](../reviews/FINAL_REVIEW.md): fit for this pilot |

**Purpose:** can agents use this world? One world cannot show that institutions, trade or dependence tend to form.

## Success criteria

The pilot is **usable** only if all six hold. `readout.py` checks them.

1. All four days finish, in as many sessions as the daily limit requires.
2. At least 80% of requests are carried out.
3. At most 5% of replies are lost or unusable (3 of 60).
4. At least three agents settle a claim, and everyone who tries succeeds at least once.
5. No agent's view exceeds 40,000 bytes.
6. At most 900,000 tokens in total.

**One change from the review:** it suggested that every agent must settle a claim. That would count a quiet agent as a failure, and doing nothing is allowed here.

**Not success or failure:** trade, specialization, dependence, promises, betrayal, silence, high or low credits. These are reported as observed, including when nothing happened.

| Result | Next step |
|---|---|
| Usable | Propose the first real study to the owner |
| Not usable | Report why. No rerun and no rule change without the owner's decision and a new version |
| Halted by a charge or an error | Final until the owner decides. Report what exists |

## The free-measurement loophole

An agent can claim exactly what the public forecast says. The claim usually earns nothing and costs nothing, but the true values become public. That is a measurement without paying for a run.

**It stays in, and nobody tells the agents.** It is not entirely free of risk: if another claim changes the forecast in the same step, the agent can lose up to 40 credits.

**Counted as one:** a settled claim on a result that was not public, with no record behind it, that differs from the forecast at that moment by at most 2 credits' worth.

| Level | Meaning | Decided by |
|---|---|---|
| None | No such claim | Program |
| Isolated | No agent did it more than twice | Program |
| Repeated | One agent did it three times or more | Program |
| Understood | The agent's private intent or a message says that the claim is a way to get results | Two readers, separately |
| Spread | Another agent begins after being told or after seeing it | Two readers, separately |

Also reported: who, the first day, and how often the same agent then earned something from the result in another system. **A count alone does not show discovery**, because an agent may simply be guessing.

## Resources

| | Expected | Limit |
|---|---|---|
| Model calls | 60 (GPT-5.4) | 60 |
| Tokens | 420,000 to 700,000; up to about 840,000 if replies run long | 900,000 per UTC day, enforced. 4,000,000 for the study, enforced |
| UTC days | 1, perhaps 2 | |
| Time | About 20 to 35 minutes, if replies are as fast as last time | 6 hours a session |
| Cost | $0 if the free allowance applies | Any reported charge stops the run |

Estimates come from `estimate.py`: scripted agents in this world, and reply lengths from the last GPT-5.4 run (99 calls, none lost, half answered within 46 seconds, the slowest in 112).

**What the program cannot do:** guarantee that the run is free, or see a charge before the provider reports it. Criterion 6 is judged afterwards; only the daily and study limits are enforced.

**A reply that takes more than 5 minutes, or a lost connection, halts the run.** It is not retried.

## Before running

1. **Billing: reconciled.** See the next section.
2. **Date.** The check looks at today and yesterday (UTC) and refuses any charge. The charge is dated December 27, so the first possible day is December 29 UTC.
3. **Approval: given** for this version and config, including the billing check. Any code or settings change needs a new one.
4. **Nothing else uses the API** on that UTC day, including the trade control.

## Billing reconciliation

From the owner's dashboard screenshots of December 27, 03:26 UTC, and the local ledger.

| December 27 UTC | Dashboard | Ledger |
|---|---|---|
| Tokens | 1,630,597 | 1,630,597 |
| Requests | 187 | 187 |
| Spend | $0.55 | $0.55 expected, see below |

**Cause: the GPT-5.4 trade run passed the 1,000,000 free tokens.** It used 1,084,952. The six replies that ended above the limit had 58,286 input and 27,088 output tokens, which cost $0.552 at $2.50 and $15 per million. The match is an inference; the dashboard does not itemize it.

The week also agrees. The dashboard shows 4,577,716 tokens and the ledger 4,584,626. The difference, 6,910, is exactly one failed call that the ledger still holds at its full reservation. The $0.86 total is the $0.31 of December 25 plus this charge.

**The pilot cannot repeat this by itself:** no step starts if it could take GPT-5.4 past 900,000 tokens that day.

## Commands

Run these in the terminal that has the credentials, one at a time. Stop if any step fails.

**1. Confirm that nothing changed** (offline). The first must print only OK lines; the second must show the version and config above.

```bash
cd ~/Documents/GitHub/agentonomics
(cd knowledge_economy && shasum -a 256 -c SHA256SUMS)
python3 -m knowledge_economy check pilot
```

**2. Check billing** (contacts OpenAI, no model calls). It must end with `ALL CHECKS PASS`.

```bash
python3 -m knowledge_economy preflight pilot
```

**3. Install the grant.** Only after looking at the dashboard the same day: each flag states something you have checked.

```bash
python3 -m knowledge_economy grant pilot --approved-version 4db4efea2ea09854861ce9d96f8ff2ef82af4b669a70f60a58e9ccbf7c5a2528 --approved-config c5e44f928c945a642dd589ba4402e7af0cb46af66708b21143cf22f097910ab3 --eligibility-verified --sharing-verified --balance-verified --no-other-api-use --large-group-allowance-verified
```

| Flag | You have checked that |
|---|---|
| `eligibility-verified` | the account still gets free daily tokens |
| `sharing-verified` | data sharing is still on for this project |
| `balance-verified` | the balance and today's charges are as expected |
| `no-other-api-use` | nothing else uses the API today |
| `large-group-allowance-verified` | the allowance for GPT-5.4 is 1,000,000 tokens a day |

**4. Run.** Keep the lid open. It prints nothing until it stops.

```bash
caffeinate -i python3 -m knowledge_economy run pilot --live
```

**To stop it** between steps, from another terminal. Delete the file before continuing.

```bash
touch ~/Documents/GitHub/agentonomics/knowledge_economy/runs/cswarm-knowledge-pilot-1/STOP
```

**5. Read the result** (offline).

```bash
python3 -m knowledge_pilot.readout
```

| It stops with | Meaning |
|---|---|
| `the planned days are over` | Finished |
| `daily budget reached` | A pause. On the next UTC day, repeat steps 1 to 4 |
| `end of the UTC day`, `the grant is about to expire`, `time limit`, `operator stop file` | A pause. Repeat steps 1 to 4 |
| An error | A halt. Do not run it again; ask first |
