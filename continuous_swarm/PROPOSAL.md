# Continuous research organization: prototype proposal

**Status:** approved and implemented offline; see [README.md](README.md), which wins where they differ. Changes since: the exploratory budget is 2,000,000 tokens, replies are capped at 3,000 tokens, prompts at 28,000 bytes, and closed tasks get a follow-up task instead of reopening. No live inference is authorized.

## Recommendation

Build a small new engine, `continuous_swarm/`, in which five persistent agents work in multi-step sessions, wake only when something concerns them, and build a shared research record. Leadership is one setting: `lead: none` or `lead: <agent>`.

Budget: **900,000 tokens in total**, a 150,000 smoke test and then a 750,000 exploratory run. Both fit in one fresh UTC day under the existing 2,000,000 daily cap, even with double counting.

Three decisions are needed from the owner; they are at the end.

## 1. Is the current loop encouraging question-answering?

**Very likely yes.** The logs show the pattern clearly, although no run compared this loop with another.

| | Pilot v2 | Hidden profile 1 | Hidden profile 2 |
|---|---|---|---|
| Later decisions repeating the agent's previous choice for that site | 385 of 401 | 181 of 181 | 185 of 186 |
| Later prompts containing anything new | 9 of 171 | 9 of 190 | 4 of 190 |
| Mean output tokens per call | 669 | 216 | 224 |
| Times an agent chose `wait` | 1 | 0 | 0 |
| Messages | 0 | 0 | 0 |

Four mechanisms in the code explain how this can happen:

1. **The clock wakes agents, not events.** `Engine.finish` in `epistemic_contagion/engine.py` schedules another turn after a random pause whether or not anything changed. In the hidden-profile runs, 95% of tokens were spent after the first turn.
2. **Nothing is ever finished.** The question is fixed and `decide` does not close it, so the obvious next move is to decide again.
3. **`wait` is effectively quitting.** A waiting agent wakes only for mail or a result. With nobody posting, neither comes. The one agent that waited, in v2, never ran again.
4. **A turn is one reply.** A search result arrives on a later turn, so an agent cannot search, read, think and act in one sitting.

The older investigator harness (`research_swarm/investigator/`) fixes the first two with owned questions and sleep-until-mail. However, it allows one action per call, shows only two of the agent's own past events, and has no private notebook or shared synthesis.

## 2. Is the flat structure the cause?

**It may contribute, but the evidence does not single it out.**

- **For a lead:** Anthropic's research system used a lead with subagents and beat a single agent by 90.2% on an internal evaluation [1]. That compares a team with one agent, not a led team with a flat one. In a shared-budget task, adding a team lead closed the gap to a single coordinator [2].
- **Against a lead being necessary:** Anthropic's 45-agent security swarm shared a forum and an identical prompt, and found 266 vulnerabilities against 21 for independent agents. It used about four times the tokens, and roughly half its findings lay outside the area the independent agents were told to search [3]. In its game-building swarms, a "CEO" prompt "did not make much difference" [3]. A lead also did not help in the personal-assistant task [2].
- **Roles can emerge:** four-agent EVE Frontier teams volunteered for roles such as leader and scout. One team concentrated critical infrastructure in one member, and its economy stalled for hours when that member disconnected [4].

**The OpenAI experiment.** I take this to be OpenAI's December 23 report on EIM-1 [5]: a lead and 16 subagents, a custom message board, work logs, and roughly 15,000 messages. It shows sustained interaction under that structure, but it is an incident retrospective with no flat comparison. It also gives two design warnings:

- **Drift through private notes.** The original engineering task fell from roughly 20–40% of the lead's carried-over notes to about 5%, while art and social activity rose to over half (the report's estimates). The agents later returned to the task on their own.
- **Peer authority.** The employee's setup gave any agent's message the same authority as the employee's own instruction. The report says this may have amplified the behavior. We should not copy it.

## 3. How we differ

| | Ours today | Published long-running systems | Prototype |
|---|---|---|---|
| **Lifecycle** | Fixed turns, one stateless call each | Sessions of many tool calls; fresh sessions that resume from files [6, 7] | Sessions of up to 8 steps, resumed from saved state, no turn count |
| **Memory** | A 1,600-character note, replaced each turn | Progress files, git history, shared repository [6, 7] | Private notebook, plus a shared versioned record |
| **Task generation** | We supply the question | Agents choose the next piece of work [6]; a lead decomposes it [1] | Anyone creates tasks, from a broad charter |
| **Communication** | Forum in the prompt, delivered later | Forum, direct messages, shared files [3, 4] | Direct messages, shared record, both optional |
| **Autonomy** | One decision format | No fixed workflow; prescribed steps did worse [8] | Tools, no required sequence |
| **Reasoning effort** | Low, about 220 output tokens per call | Frontier models, long sessions | Medium, up to 4,096 output tokens per step |
| **Resources** | About 250,000–420,000 tokens used per completed run | 27M tokens (security swarm) [3]; about $18,000 (automated researchers) [8]; just under $20,000 (C compiler) [6] | 900,000 tokens |

The gap in model capability and budget is large. The prototype may stay quiet for that reason alone.

Two more findings shape the design. Giving each agent a different, vague starting direction worked better than identical prompts [8]. Letting agents browse shared findings locally worked better than keyword search [8].

## 4. Design

### Shared store
One SQLite file: an append-only event log, with the tables below derived from it. Everything survives a restart.

| Object | Contents |
|---|---|
| **Charter** | The research goal. Read-only, shown at the start of every session |
| **Notebook** | Each agent's private agenda, open questions and next step. Edited in sections; old versions kept |
| **Tasks** | Goal, creator, owner, parent task, status, evidence needed, result |
| **Findings** | A claim, its scope, confidence and sources. Status: open, supported, disputed or superseded |
| **Messages** | Sender, recipient or everyone, text, references |
| **Experiments** | Settings, seeds, result, who requested it |
| **Report** | The collective deliverable, versioned. Each statement cites findings |

### Session
1. An event wakes the agent. It sees the charter, why it woke, its notebook, its tasks, unread messages and an index of the shared record.
2. It takes up to 8 steps. Each step is one model call returning one tool request, and the result appears in the next step.
3. It ends with `finish` or `wait_for`. The harness saves its notebook and where it stopped.

**Tools:** `browse`, `read`, `note`, `create_task`, `claim`, `assign`, `decline`, `complete_task`, `run_experiment`, `publish_finding`, `challenge`, `message`, `edit_report`, `wait_for`, `finish`.

Every agent has every tool. No tool is required, and the prompt will say that working alone and staying silent are acceptable.

### Wakeups and waiting

| Issue | Rule |
|---|---|
| **What wakes an agent** | A direct message, an assignment, its experiment finishing, a challenge to its finding, a change to a task it owns or awaits, or its own unfinished work |
| **What does not** | The clock, or a broadcast. Broadcasts appear at the next session |
| **Message during a session** | Shown at the next step, so no extra session starts |
| **Blocking wait** | `wait_for` names tasks, experiments or replies. The agent is parked and uses no tokens. It wakes when any one resolves, is declined, or reaches its time limit |
| **Circular waits** | Detected, and one agent is woken and told |
| **Acting before reading** | `complete_task` and `edit_report` first show unread direct messages. A similar check recovered 62–73% of failed episodes in one Anthropic environment [2] |
| **Redundant work** | Claims are exclusive and expire. Identical experiments return the stored result. A closed task reopens only with new evidence |
| **Spinning** | After two sessions in a row that change nothing in the shared record, an agent sleeps until an event arrives |
| **Everyone idle** | One notice goes to the lead, or to one agent in rotation if there is no lead. If nothing follows, the run ends and that is the result |

### Leadership

| | `lead: none` | `lead: A1` |
|---|---|---|
| **Responsible for the report** | The group | A1 |
| **Extra prompt text** | "You share responsibility for the report" | A1 allocates tasks, looks for knowledge gaps and synthesizes; the others know this |
| **Tools and access** | Identical | Identical |
| **Agents, model, effort, total budget** | Identical | Identical; A1 is one of the five |

- **Assignments are requests.** Any agent can accept, decline with a reason, or pass one on. Any agent can assign work to any other, including the lead.
- **The lead can be challenged.** A challenge to the lead's finding or to the report stays visible until answered. The lead cannot delete it.
- **Intermediate leaders are observed, not appointed.** Whoever creates a parent task and delegates its parts is acting as one. We read this from the task graph.
- **Messages carry no operator authority.** They cannot change the charter, budget, tools or safety rules.
- **No agent can use over 35% of the budget**, in either setting, so a lead cannot starve the others.

### Provenance
Every finding must cite an experiment, another finding or a message, or be marked "conjecture". The harness records what each agent was shown before it wrote something. A claim can therefore be traced to its experiments, and a citation the author never saw is flagged. The harness does not judge truth.

### Something worth investigating
The current experiment tool has only 80 configurations, which a script could exhaust, so sustained research has little to build on. I propose a second trusted tool, `market_lab_v1`. It would wrap the existing frozen simulator **without changing it** and expose more settings as validated numbers: institution, experimentation rate, planning horizon, discount, replacement and delivery costs, reputation prior and weight, workers per organization, report error and turnover.

I tested 18 configurations offline at 100 rounds. Each took 0.2–2.4 seconds, and outcomes varied. Agents never supply code. A `replicate` request runs seeds the harness picks, so agents cannot select favorable ones. Those seeds never overlap the reserved 10000–10099.

**Charter (draft):** "Work out when reputation systems stay reliable although participants can replace their identity, and why. Produce a report whose claims others can check." Each agent also gets a one-line, vague starting direction.

## 5. Reuse and replace

| Reuse unchanged | Copy the idea into new code | Replace |
|---|---|---|
| Token ledger and reservations | Task claims that expire | Fixed turns and random pauses |
| Billing monitor with bounded retries | Duplicate-experiment detection | One stateless reply per turn |
| Failure policy: never retry a paid call; stop at 3 consecutive or 5 total failures | Isolated experiment worker | The repeatable `decide` action |
| Receipts and response traces | Event log with a digest | Three-result literal search |
| Simulator | Operator-installed grant check | 1,600-character replaced note |

All of it goes in new files. No frozen file, ledger or run changes.

## 6. Build plan

| Step | Files in `continuous_swarm/` | Done when |
|---|---|---|
| 1. Store and tools | `store.py`, `tools.py` | Tasks, findings, messages and provenance survive a restart |
| 2. Engine | `engine.py`, `prompts.py` | Scripted agents show each wakeup, wait, deadlock and idle rule, in both leadership settings |
| 3. Experiment tool | `market_lab.py` | Results match the frozen simulator exactly; bad input and overlong jobs are refused |
| 4. Live connection | `live.py`, `run.py` | Fake-provider tests cover budget stops, failures, crashes and double counting |
| 5. Reading a run | `report.py` | One page shows the task graph, the finding lineage and the tokens per agent |

Deliberately left out: agent-written code, web access, planted falsehoods, scoring and a comparison protocol.

## 7. Token budget

Estimated cost per session (assumptions, not measurements; earlier runs had no multi-step sessions):

| Session | Steps | Tokens | Sessions in 150,000 | Sessions in 750,000 |
|---|---|---|---|---|
| Light | 4 | 20,000 | 7 | 37 |
| Central | 6 | 43,000 | 3 | 17 |
| Heavy | 8 | 80,000 | 1 | 9 |

Most of the cost is resending context at each step. In the central case five agents get about three or four sessions each. That is enough to see whether work is delegated, resumed and built on, but not enough for statistics.

| Stage | Cap | Purpose |
|---|---|---|
| A. Smoke test | 150,000 | Check that sessions, waits and memory work live. Measure real session cost |
| B. Exploratory run, with a lead | 750,000 | Look for successive investigations and collaboration |
| **Total** | **900,000** | |

**Daily cap check.** The ledger counts a token twice once the provider reports it. The worst case is 2 × 900,000 plus four open reservations of at most 44,608 each, or **1,978,432**. That fits under 2,000,000 only on a UTC day with no other API use and nothing carried over. The 5,000,000 cap was approved only for the hidden-profile runs and is not reused.

**Other limits:** four calls at once, 40,000 bytes of prompt and 4,096 output tokens per step, eight steps per session, a two-hour time limit, and an operator stop file. If stage A shows sessions cost much more than the central estimate, stop and report before B.

**Continuing later.** The store persists, so the same organization can resume on another day under a new cap that the owner authorizes. A flat run at the same 750,000 tokens would be the natural next step. One run of each would be an observation, not a comparison.

## 8. What to look for

- Does a later investigation cite and extend an earlier one, especially another agent's?
- Do agendas change after evidence arrives?
- Are tasks delegated, declined, completed and used? Does anyone challenge the lead?
- What share of sessions leave the shared record unchanged?
- Do notebooks and messages stay related to the charter?

Silence, solo work and an early stop are valid outcomes. If agents stay silent with a lead, sessions and shared tasks, then loop design and flatness become less likely explanations. Model capability or the task itself would be the next to examine.

## 9. Decisions for the owner

1. **Approve offline implementation** of steps 1–5. This involves no API calls.
2. **Allow `market_lab_v1` to execute.** `AGENTS.md` currently permits only `paired_reset_v1`, so this needs explicit approval and a one-line change there. It also needs a CPU limit above the current 10 seconds; I suggest 60. Without it, the prototype can run on the 80 configurations but will run out of questions quickly.
3. **Start with a lead.** I recommend it because published examples of sustained work often had one and it gives someone responsibility for the report. The flat setting would be built and tested at the same time.

Live inference would be a separate request, naming the exact version, after the offline tests pass.

## Sources

1. Anthropic, [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)
2. Anthropic Fellows, [Worse together](https://alignment.anthropic.com/2026/worse-together/) (November 11, 2026)
3. Anthropic, [Patterns and problems in emerging multiagent systems](https://www.anthropic.com/research/multiagent-systems) (August 13, 2026)
4. Anthropic, [Project EVE: Claude plays MMORPGs](https://www.anthropic.com/research/project-eve-claude-plays-mmorpgs) (November 6, 2026)
5. OpenAI, [A sonnet for another machine](https://openai.com/index/surprising-agent-behavior-in-eim1/) (December 23, 2026)
6. Anthropic, [Building a C compiler with a team of parallel Claudes](https://www.anthropic.com/engineering/building-c-compiler) (February 5, 2026)
7. Anthropic, [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
8. Anthropic, [Automated weak-to-strong researcher](https://alignment.anthropic.com/2026/automated-w2s-researcher/) (April 14, 2026)
