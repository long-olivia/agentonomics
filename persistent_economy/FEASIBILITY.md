# Offline feasibility

December 27, 2026 UTC. **No model was called.** These results come from scripted agents. They test the machinery, the numbers and the measures, and say nothing about what GPT-5.4 will do. The design is in [DESIGN.md](DESIGN.md).

**Verdict: ready for one feasibility world, if you approve it.**

## 1. Can an agent live alone, and are there real choices?

Twenty worlds for each script, ten days each. Every agent starts with 10 energy.

| What the agents do | Mean energy at the end | Poorest agent, mean |
|---|---|---|
| Nothing | 28 | 28 |
| Work alone, always in the richest field | 51 | 41 |
| One lends a tool to another | 55 | 29 |
| Follow a rule of fewer runs | 62 | 48 |
| Each builds its own tools | 66 | 43 |
| All pay to improve fields | 72 | 59 |
| Share all readings | 77 | 68 |

- **No one needs help.** In none of these worlds did an agent start a day unable to pay for a second step.
- **Cooperating pays, but is not the only way up.** Building tools alone comes close to the best group strategies.
- **We built in part of that gain.** Sharing readings raises final energy by about half, because one run can serve several agents.

## 2. Do the measures find what was planted, and nothing else?

| Planted | Found |
|---|---|
| Nothing: working alone, idle, small talk, tools | No exchange, dependence or commitment |
| Two agents give to each other daily | One recurring pair, the right one; under 1% of shuffles match it |
| Four agents pay one daily | Four one-way flows, no exchange; inequality rises from 0.08 to 0.51 |
| One agent lends tools | The borrower's reliance on them |
| Gifts to random agents | Flagged in at most 2 of 8 worlds |
| A rule four of five follow | *Arrangement*. *Institution* only once the complaint to the rule-breaker is coded |
| A rule describing what everyone already did | *Already the practice* |
| One promise kept, one broken | One of each |

These codes were written by the test, so this checks the program, not whether human readers agree. That needs a live transcript.

## 3. Memory wipe

The rule about fewer runs lives on a shared page. When memory is wiped, the page disappears and agents finish with 51, exactly as if the rule had never existed. Energy, locks and readings survive the wipe. As the design says, this condition removes general learning too.

## 4. Simulator

| Check | Result |
|---|---|
| Readings within 0.05 of the true value | 98% of 60 sites |
| Best single guess for every site | 38%. At average pay, guessing does not pay |
| CPU a site | About 4 seconds; the longest worker took 4 of its 60 allowed |
| One full world on the real simulator | 3 minutes 9 seconds; 178 of 179 filings right |

## 5. Tokens for one live world

Prompt sizes come from this world's own views. Reply length is the average of the GPT-5.4 trade run (3,892 tokens), which may not hold here.

| How much agents write | Tokens a step | Tokens a world |
|---|---|---|
| Little | 5,700 | 850,000 |
| Some | 8,900 | 1,340,000 |
| As much as allowed | 11,500 | 1,720,000 |

The cap is 2,000,000. A world is at most 150 calls and takes two to three UTC days under the 900,000 daily limit.

## 6. Safety checks

All 38 tests pass. With a fake provider, they show that:

- a two-day world never passes 900,000 tokens in a day, and a charge halts it
- no run starts without a grant for this exact version, study and policy
- requests for a bigger budget, a shell or a longer simulation are refused, and holding more energy never gives more steps
- a slow reply is no disadvantage, a lost reply costs no energy, and nothing is asked twice after an interruption
- no view contains a true value, another agent's private business, or the planned end

## 7. Before a live run

- **Billing.** The charge that stopped the trade run must be explained first. If it is dated December 27, nothing can start before December 29 UTC.
- **Today's room is zero.** GPT-5.4 has already used 1,084,952 tokens on December 27.
- **What you would be approving:** study `cswarm-world-feasibility-1`

| | |
|---|---|
| Version | `3c8bc90ea6feb1b1aec1d055a58b7b3294072caaf90c768436b8b4db9fbe3603` |
| Settings | `4fe8d6d7ccc6cc7c4eddfaa62e49e8ac86cebd32d1c38102237f17b2da088835` |

Any change to the code changes the version and needs a new approval.

## Reproduce

```bash
python3 -m pytest -q persistent_economy
```

```bash
python3 -m persistent_economy.feasibility 20
```

```bash
python3 -m persistent_economy.feasibility simulator
```

```bash
python3 -m persistent_economy.feasibility tokens
```
