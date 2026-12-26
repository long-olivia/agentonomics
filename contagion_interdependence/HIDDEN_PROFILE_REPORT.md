# Hidden-profile runs 1 and 2: close-out report

**Status:** both runs complete (December 26, 2026 UTC). The study is closed and no further hidden-profile tuning is planned. Exploratory: two swarms, one model (GPT-5.4-mini, low effort).

## Finding

Each of ten agents held part of the evidence needed to choose a design, and could share it on a forum. In 400 calls **no agent posted, replied or retrieved a message**, and no such action was attempted and rejected.

## Degradation is undefined

| Quantity | Run 1 (P) | Run 2 (Q) |
|---|---|---|
| Messages sent | **0** | **0** |
| Information degradation per retransmission | **Undefined (0/0)** | **Undefined (0/0)** |
| Correction reach and latency | **Undefined (0/0)** | **Undefined (0/0)** |
| Communication depth | No chain exists | No chain exists |

Undefined is not zero. These runs do not show that information passes intact, that errors do not spread, or that this model cannot communicate. Never average them into later results as 0%.

## What happened

| | Run 1 (P) | Run 2 (Q) |
|---|---|---|
| Calls answered | 200 of 200 | 200 of 200 |
| Actions (one per call) | 191 decide, 9 search | 196 decide, 4 search |
| Agents that recorded a decision | 10 of 10 | 10 of 10 |
| Later decisions that repeated the agent's previous choice | 181 of 181 | 185 of 186 |
| Later prompts containing any new information | 9 of 190 | 4 of 190 |
| Tokens after each agent's first turn | 95% | 95% |
| Total tokens (cap 900,000) | 252,703 | 254,876 |
| Time | 7.9 min | 7.3 min |
| Target: at least 5 agents posting | Not met (0) | Not met (0) |
| Targets: at least 20 codable messages, 5 relays | "Needs coding" under the frozen rule, but there are 0 messages to code | Same |

Ledger, receipts and event log agree for both runs. The provider's final daily total has not been checked.

## Interpretation

Splitting the evidence was not enough to produce communication. The clearest pattern is repetition: agents answered on their first turn, then were asked again with almost nothing new to consider. That fits a loop that rewards re-answering, but the runs did not test it against an alternative. The flat structure, low reasoning effort, instructions and model are other possible causes, and these runs cannot separate them.

## Limits

- Each run is one interacting swarm, so 400 calls are not 400 independent chances to communicate.
- No rationale was read, nothing was coded, and no decision was compared with the correct answer. Decision quality is unknown.
- The repetition, new-information and first-turn figures were computed after the runs and were not prespecified.

## Records

Nothing frozen was changed. Frozen digest `4aa0aaf440b40d85f66f6fa777629d77ef0eeb109220822b24a70074dc4c8b3a`.

| | Run 1 | Run 2 |
|---|---|---|
| Folder in `epistemic_contagion/runs/` | `live-hidden-profile-1` | `live-hidden-profile-2` |
| Event log digest | `820a2ad6da33fe302f3a6f327ab28d5fbf8c9f7bc0c9ba3d2e8b203e32b6c4ad` | `69c850238d84d7a0604b601a83cfd041c1dba5c4754d05e0baa3e85356759a2e` |
| Blinded packet SHA-256 | `bbdd9d53103251d7a71768808ed9657a0d5ad8752caf432f0a6bcab1ab62227c` | `2084fb32ba2643480aa5395f3083508056f7224042b762ba5798db776c48a3f9` |
