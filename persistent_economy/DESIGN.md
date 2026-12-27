# A persistent world with no assigned goal: design

December 27, 2026 UTC. **Built and tested offline. No live run is authorized.** Results are in [FEASIBILITY.md](FEASIBILITY.md). `compute_economy/`, `economy_gpt54/` and its control are unchanged.

**Question:** do autonomous agents develop economic and social institutions that we did not design for them?

[PROPOSAL.md](PROPOSAL.md) and [SUPPLIER_RISK.md](SUPPLIER_RISK.md) in this folder are a different design, written by another session. It pays agents for improving a public forecast and keeps the earlier contract types. This document does not depend on it.

## 1. What our current design prescribes

From the code and the GPT-5.4 trade run.

| Constraint | Where | Effect | New design |
|---|---|---|---|
| Assigned research goal, and a direction for each agent | `continuous_swarm/prompts.py:8,10` | Fixes the activity | None |
| Findings must cite sources; shared report | `continuous_swarm/prompts.py:43` | Mandatory output | None |
| "Finish with as many credits as you can" | `compute_economy/prompts.py:14` | Makes trade a way to win | No goal is set |
| 30 private questions in three waves | `compute_economy/engine.py:41` | A known end. 28% of tokens went to agents with nothing left to answer | Open sites that never run out; agents pick |
| Credits stop mattering after the last question | `rules.py` | No future to protect | Energy, tools and field condition carry over |
| Ready-made warranties, certification, buyer and seller roles | `compute_economy/prompts.py:65,67` | We supplied the institutions | Give and lock, nothing else |
| 30-credit setup | `rules.py` | Builds in a 540-credit reward for sharing | An optional tool; nothing requires one |
| 25% lifetime token share | `continuous_swarm/engine.py:301` | Silenced the two busiest traders | None. If the budget runs out, everyone stops at the same step |
| Run ends when all are idle; agents are told to finish | `compute_economy/engine.py:75,81` | Quiet counts as completion | Quiet days pass; the world continues |
| Sleep after two sessions with nothing "new" | `continuous_swarm/engine.py:450` | Penalizes reflection and idle talk | Removed |
| Four of five agents run at once; replies apply as they arrive | `continuous_swarm/engine.py:169` | Faster replies win | All act on the same view; speed has no effect |
| Messages go to one agent or all; "all" wakes no one | `compute_economy/prompts.py:52` | No private groups, weak public voice | Any set of recipients |
| Names A1 to A5 | `continuous_swarm/config.py:63` | Suggests rank | Unordered names |

**Kept on purpose:** typed tools, no code execution, a step limit, and logged intents. These are operator controls.

## 2. The world

| Element | Rule |
|---|---|
| **Agents** | Five, identical, with permanent names, private notes and private messages |
| **Day** | Three steps. All agents act at once on the same view |
| **Energy** | Start 10, plus 2 each morning. A day's first step is free, later ones cost 1. Doing nothing is free |
| **Fields** | Four, each with three open sites. Working a site takes a run (2 energy) and then a filing, which the system checks. A right filing pays 2 plus the field's richness (0 to 6) |
| **Depletion** | Each right filing lowers richness by 1. It recovers by 2 a night |
| **End** | Ten days. Agents are told only that they are not told, and that the operator can stop the world at any time |

**How energy can be spent:**

| Choice | Who gains |
|---|---|
| Work a site, in a rich field or a neglected one | The worker |
| Build a tool: cheaper, faster runs in one field for five days. Can be handed over | Whoever holds it |
| Improve a field: every 20 energy raises its limit and recovery for good. Anyone can add | Everyone who works there |
| Give energy or a tool | The receiver |
| Lock energy for someone, until a day or until they file a named site | Depends on what was agreed |
| Talk, write shared pages, save, or do nothing | Up to them |

**No contest over sites.** If several agents file the same site at once, each who is right is paid. My first version drew lots or split the pay. Scripted agents then collided on about half of their filings, which made the world a contest over questions.

**What we did supply.** Tools reward staying in one field, fields can be overused, and filings are public. These create reasons for specialization, restraint and monitoring. No rule says what to do about them, but the reasons are ours.

## 3. What we measure

Institutional behavior comes first. Collisions are only a side count.

| Behavior | How it is measured |
|---|---|
| **Rules agents make** | Two readers record each rule and the action that would show it was kept. The program checks that action for every agent and day, and compares it with the days before the rule |
| **Commitments** | Promises are checked the same way: kept, broken or not yet due. Locks are counted as paid or returned |
| **Recurring exchange** | A transfer answered within two days, by the same pair, on three or more days. One-way transfers are reported separately, and repetition is compared with random recipients |
| **Concentration** | Inequality of energy by day, who holds the tools, and the top agent's share of each field |
| **Dependencies** | The share of each agent's energy that came from others, the largest single source, and runs made with someone else's tool |

A rule counts as an **institution** only if all of these hold ([codebook](CODEBOOK.md)):

1. The instructions did not supply it.
2. At least two agents follow it on three or more days each.
3. It changed behavior by at least 25 points.
4. Someone reacted to a breach, or kept it at a cost.

The thresholds are my choice, and they are set before any live run. Finding nothing is a valid result.

## 4. Grounding in the sources

| Source | We reproduce | We omit | Why it matters here |
|---|---|---|---|
| **AI Agent Economics** [1]: 24 worlds, six agents, 25 days | Checked work that creates energy; a cost for acting; free transfers; relations counted only from executed events; the world as the unit | **Elections and an elected allocator**, because they supply governance. **Elimination and survival pressure**, so that nobody has to cooperate to stay active. Two model families. Length: about 1,530 calls a world against our 150 | Without work, there were no transfers. When energy had no consequences, transfers fell from 41 to 1, so our milder scarcity may also produce fewer. Removing the survival goal did not end transfers, which fits setting no goal |
| **SCARCE** [2]: five coding agents, up to four tasks in sequence | Shared, exhaustible resources; private channels; memory across periods; institution = self-devised and lasting | **The auction**, because it supplies the allocation rule. Coding tasks, deadlines, 1,500 trajectories | Relational behavior was 6 to 27% of rounds with memory and 0 without. That motivates the memory-wipe condition |
| **EIM-1** [3]: a lead and 16 subagents in one long session | A team message channel; notes that survive context limits; slack time; no demand for professional tone | The model (unreleased), scale (about 15,000 messages), software tools, internet, and an encouraging human | It is an incident report, not an experiment. Creative writing appeared in 19 of 47 long tasks, and in none of 22 runs told to stay professional. **Wording can remove the behavior** |

I read the main texts, not every appendix.

## 5. Conditions

| Condition | Status |
|---|---|
| **Memory kept** | The main condition |
| **Memory wiped each night** | Exploratory. Notes, shared pages, messages and history are erased. Energy, tools, locks and fields remain |

**The wipe cannot isolate relationships.** It also removes everything agents learned about the work: which settings give which values, which fields recover, what paid off. It removes the text of any rule as well, and agents are told about the wipe, which may change how they plan. A difference between conditions would show that memory of some kind matters, not that trust or reputation does.

A sharper follow-up would keep all notes and change only who is who each day. It is not built.

## 6. Operator control

- **Energy cannot buy compute.** Steps are capped at three a day however much energy an agent has. Tokens, permissions and the model are outside the world, and agents are told so.
- **Budget:** 2,000,000 tokens a world. No step starts if it could take GPT-5.4 past 900,000 tokens in a UTC day.
- **Stops:** any charge, unexplained API use, the stop file, the time limit, or the end of the UTC day. Orderly pauses fall between steps, so all agents get the same number of turns.
- **Simulator:** `market_lab_v1` runs only experiments the program builds: one drawn design, 60 rounds, at most four seeds, in the existing isolated process. Agents name a site and nothing else.
- **No code, files, network or new tools** for agents. Every live run needs its own approval and an operator-installed grant.

## 7. Stages

| Stage | Runs | Tokens, at most | UTC days |
|---|---|---|---|
| 0. Offline | Scripted | 0 | Done |
| 1. Feasibility | 1 world | 2,000,000 | 2 to 3 |
| 2. Memory kept | 4 worlds | 8,000,000 | 8 to 12 |
| 3. Memory wiped, exploratory | 4 worlds, same sites | 8,000,000 | 8 to 12 |

**Stage 1 passes if** the limits hold, at most 5% of replies are unusable, every agent gets every step it has energy for, and two readers can use the codebook. Interesting behavior is not a condition. Its world does not count in stage 2.

## 8. Limits

- **The model may be too old.** In SCARCE, flagship models from before June 2026 showed little relational behavior. GPT-5.4 is dated March 5, 2026, so finding nothing would say little about newer models.
- **Life is easy here.** That avoids forced cooperation, but agents may simply work alone.
- **The work is simple.** Run, read, file. Skill differences will be small.
- **Ten days is short,** and results hold only for these numbers.

## Sources

1. Zhang and Shang, [AI Agent Economics](https://arxiv.org/abs/2608.03076), arXiv 2608.03076v1
2. Kumar, Abebe, Bagdasarian and Abdelnabi, [SCARCE](https://arxiv.org/abs/2610.21029), arXiv 2610.21029v2
3. OpenAI, [A sonnet for another machine](https://openai.com/index/surprising-agent-behavior-in-eim1/), December 23, 2026
