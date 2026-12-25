# Agentonomics

Agentonomics is a research project about **accountability when identities are cheap to replace**, and about **whether teams of AI research agents can coordinate on real evidence**. It has two layers:

1. A deterministic economic simulation of organizations, replaceable workers and buyers who rely on reputation. Its campaigns are complete and frozen.
2. A research harness in which language-model "investigators" choose questions, run bounded experiments against that simulation, and hand results to one another. One live pilot exposed a coordination failure. A redesigned harness has been built and validated offline; its first live calibration has not been run.

Everything below is a model result or an observation of one specific system. Nothing here measures real organizations, and one pilot cannot estimate how well language models do research in general.

## Why study this

If cheap, replaceable software agents someday buy and sell services, the actor that earned a reputation may not be the one you deal with next time. A worker can be swapped out, or the organization behind it can rebrand. Reputation systems assume some identity persists long enough to be held accountable. We wanted to know which identity layer has to persist, and what happens when starting over is free.

The second question is about research itself. If several AI agents investigate a problem together, do corrections reach the agents relying on an outdated result? Do conclusions survive a handoff with their scope, units and caveats intact? And does a team produce more checkable knowledge per unit of compute than one agent or a simple script?

## Layer 1: the economic simulation

Twenty organizations each run two workers across two marketplaces. Each round, an organization receives one offer. It decides whether to deliver or withhold and whether to replace a worker so it gets a fresh reputation. Organizations maximize profit with an exact three-step planner. Buyers see only the reputation their institution exposes and fund a seller whose score is at least 0.5. Five reputation institutions are compared:

| | Institution |
|---|---|
| C1 | No reputation |
| C2 | Per-marketplace worker records |
| C3 | Portable worker records |
| C4 | Portable organizational records |
| C5 | Equal blend of worker and organizational scores |

The primary factorial has 80 cells with 100 paired seeds each. Sensitivity sweeps, organizational replacement and an all-worker replacement "pulse" add further campaigns, for **23,400 new trajectories** in total. Matched baseline references and overlapping panels are not independent replications.

### What we found

- **Portable worker reputation did not help.** No primary test showed an improvement of C3 over C2. That is not proof of equivalence.
- **Organizational records resist cheap worker swaps.** When worker replacement was available, C3 organizations reset a bad score to the newcomer value, got funded, then withheld delivery. Throughput was 0. Under C4/C5 a worker reset cannot erase the organization's record, and throughput was 0.5. Every replication agreed, so the significance test is formally non-estimable under the frozen conventions. This is a strong regularity of the model, not a theorem.
- **The advantage moves when a higher layer becomes cheap.** If the *organization* itself can be replaced for free, C4/C5 organizations reset on every measured offer. They delivered nothing and every funded buyer was harmed. With a replacement fee of 1, no organizational resets were chosen and outcomes matched baseline.
- **The ordering is conditional.** A moderate worker-replacement cost made individual records slightly better than organizational ones. Feedback noise, pessimistic entry beliefs, a one-step horizon or zero discounting each changed or erased the effects. Persistent records can also preserve erroneous penalties.
- **A one-time replacement of all workers** briefly raised C2 throughput (+0.10 per offer over the next 10 rounds) and had no effect on the other institutions in the sampled configuration.

A cautious reading is that accountability may need to attach to whichever identity layer is expensive to abandon. The model fixes prices, uses exogenous matching and heuristic buyer beliefs, and plans over a finite horizon. It establishes neither fee thresholds that hold in general nor that new institutions are needed beyond existing legal or contractual mechanisms. See the [research memo](RESEARCH_MEMO.md) for the exact estimates, intervals and inference conventions.

## Layer 2: AI investigators and an observed coordination failure

### Pilot 2

Ten investigators running `gpt-5.4-mini` could write hypotheses, propose experiments over 80 reset-fee configurations, review each other's work, message and delegate. A 4×4 MAP-Elites archive suggested a "parent" result in every prompt.

The pilot used **200 calls and 289,355 tokens**. **96% of those tokens went to reviews**: 190 of the 200 turns. There were eight hypotheses, one executed experiment, one rejected turn, and no messages or delegations.

That one experiment (event 48) ran a single configuration, institution C5 at fee 0.2 on two seeds, although its note described a sweep. Because it was the only archive entry, it became the suggested parent for all 183 later dispatches. All ten agents cited it, 177 reviews cited it directly, and later reviews described it and a memo excerpt as "paired screens". They extended its conclusions to other institutions and repeatedly proposed follow-ups that nobody ran. Five reviews were verbatim copies; text uniqueness says nothing about how many reviews were *semantically* new.

### Why the loop was stable (hypotheses, not established causes)

- A single occupied archive cell meant the same parent was shown to everyone.
- Restating a caveat with one citation was enough to pass review validation.
- Each agent's recent reviews fed back into its own context.
- Submitting a test took a separate turn that competed with reviewing, and a delegation had no owner and no route back to the requester.

Low reasoning effort, limited retrieval and model choice may also matter. One observational run cannot separate these mechanisms. The [Pilot 2 audit](research_swarm/PILOT2_REDESIGN.md) has the examples and the evidence queries.

### The redesigned harness

The [investigator workflow](research_swarm/investigator/README.md) changes the structure rather than the model:

- **Durable questions with ownership.** An investigator can open, offer, claim, release, resolve or abandon a question. Claims are renewable 30-minute leases, so abandoned work can be picked up.
- **Executable comparisons.** A critique can carry a typed paired comparison (`paired_reset_v1`), which a trusted worker runs in a sandboxed process. Identical submissions share one job. The **receipt** records the design, seeds, per-seed measurements and a result hash, and goes back to the requester and the question owner.
- **Evidence is separated from interpretation.** Proposals and citations add no measurements. Receipts are the only measured evidence, and repeated citations add no independent evidence.
- **Search, waiting and targeted corrections.** Investigators retrieve evidence when they ask for it instead of having a parent pushed at them. They can sleep without spending tokens until mail arrives. An operator can deliver a revision to a chosen investigator and trace who saw it and who kept citing the old version.
- **Honest accounting.** One shared SQLite ledger reserves tokens before every call. A crash leaves the reservation charged as uncertain. Billing gates check grants, organization usage, project costs and the UTC day.
- **Full decision traces.** Every provider reply is stored as received, before any normalization, together with its finish reason, detailed usage and its validation outcome (accepted, rejected or rewritten). Provider errors are recorded explicitly. Credentials and headers are never stored.

The harness was validated offline only: 885 tests, a replay that reproduces Pilot 2's accounting from the frozen ledger, and scripted end-to-end runs. Scripted agents test the plumbing and say nothing about model productivity.

### Next step: a two-condition calibration (pending approval)

The frozen design asks one question: **does letting an investigator critique and submit a test in the same turn turn more gaps into tested evidence?** Two fresh studies (`combined`, `separate`), each with five investigators and up to 20 calls per investigator, are capped together at 200 calls and 500,000 tokens. Everything else is identical. The run order was drawn in advance. The primary endpoint is blinded-reviewer-accepted claims that survive a predeclared held-out check, per 100,000 provider tokens. Nulls, refutations and zero completed tests are valid outcomes. The public manifests are in [`research_swarm/calibration-200/`](research_swarm/calibration-200/). A held-out confirmation panel (100 seeds the investigators cannot use) and a blinded scoring rubric were frozen before either study; see the [confirmation protocol](research_swarm/calibration-200/CONFIRMATION_PROTOCOL.md) and [rubric](research_swarm/calibration-200/RUBRIC.md). Held-out seeds test robustness within the simulation's assumptions, not external validity. No live calls have been made under this design.

## Open questions

- Does same-turn submission, on-demand retrieval, or more reasoning budget change research output, and by how much each, under matched token budgets?
- Do multi-agent teams beat a single agent, or a deterministic search script that can exhaust the 80 configurations, on checkable findings per token and per CPU second?
- How quickly do corrections spread, and how much stale reliance remains after an agent has been shown the correction?
- How do you measure semantic novelty and preserved meaning across handoffs without a human reviewing every claim?
- Can agents safely propose *new* institutional rules? That requires independent oracles, isolation and validation before any proposal runs.
- The economic next question: can honest organizations make incompatible commitments against shared resources because of information latency? How does that compare with conventional automated firms and ordinary reservation mechanisms?

## Reproduce and verify

Requires Python 3.11+ on macOS or Linux. None of these commands make network calls.

```bash
python3 -m pytest -q tests research_swarm
```

```bash
shasum -a 256 artifacts/*/frozen_manifest.json
```

```bash
python3 -m research_swarm.investigator
```

The last command runs the scripted two-investigator fixture against the real evaluator. Frozen campaign reports, manifests, execution locks and event streams live under [`artifacts/`](artifacts/). The Pilot 2 ledger snapshot is kept locally and is not in Git. Its SHA-256 is listed in the [handoff](research_swarm/HANDOFF.md).

## Repository map

| Path | Contents |
|---|---|
| [RESEARCH_MEMO.md](RESEARCH_MEMO.md) | Findings, estimates and interpretation for the economic model |
| [SPECIFICATION.md](SPECIFICATION.md), [ASSUMPTIONS.md](ASSUMPTIONS.md) | Model specification and registered assumptions |
| `*_CONVENTIONS.md` | Frozen analysis conventions for each campaign |
| [IMPLEMENTATION.md](IMPLEMENTATION.md) | Stage-by-stage implementation record for the simulation kernels |
| `agentonomics/`, `tests/` | Simulation kernels, campaigns and their tests |
| `artifacts/` | Frozen campaign outputs (read-only) |
| [research_swarm/PILOT2_REDESIGN.md](research_swarm/PILOT2_REDESIGN.md) | Pilot 2 audit and the approved redesign |
| [research_swarm/investigator/](research_swarm/investigator/README.md) | Redesigned investigator harness |
| [research_swarm/README.md](research_swarm/README.md) | Original swarm harness and live-operations guide |
| [research_swarm/HANDOFF.md](research_swarm/HANDOFF.md) | Current operational status and calibration procedure |
| [AGENTS.md](AGENTS.md) | Instructions for coding agents working in this repository |

## Design influences

The harness borrows ideas from [Karpathy's autoresearch](https://github.com/karpathy/autoresearch) (a fixed evaluator and bounded trials), [Cursor's continuous executor](https://cursor.com/blog/self-driving-codebases) (ownership and return paths for asynchronous work), [Sakana AI Scientist v3](https://github.com/SakanaAI/AI-Scientist-v3) (tracing claims to computations), the [OpenHands SDK](https://github.com/openhands/software-agent-sdk) (resumable state and explicit tool contracts) and [OpenEvolve](https://github.com/algorithmicsuperintelligence/openevolve) (behavioral archives). The runtime itself uses only the Python standard library and this repository's kernels.
