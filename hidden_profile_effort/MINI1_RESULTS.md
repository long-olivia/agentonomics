# mini-1: hidden profile at high effort

**Status:** complete, December 26, 2026 UTC. One exploratory run. The original low-effort run 1 is the reference. Counts below marked * were chosen after reading the logs. No choice was compared with the correct answer.

**Result:** the model did communicate here. One post reached every agent whose evidence differed, was copied into their notes, and was followed by changed choices. But nobody holding new evidence answered its request, so no conversation formed.

| | Original, low effort | mini-1, high effort |
|---|---|---|
| Calls answered | 200 | 177 |
| Tokens | 252,703 | 583,525 |
| Reasoning tokens per call | 77 | 1,968 |
| Messages (posts + replies) | 0 | 2 (1 + 1) |
| Searches | 9 | 83 |
| Decisions / changes of decision | 191 / 0 | 96 / 3 |
| Agents that never decided | 0 | 1 |
| Claims about colleagues with nothing shown | 16 (all agent 7) | 0 |

## The exchange

- **M1 (agent 1, turn 2):** gave its four results and asked for others' "IDs or values".
- **M2 (agent 0, turn 2):** replied with the same four results and repeated the request. Agents 0, 1 and 2 hold identical evidence, so M2 added no facts. Neither agent could know that.
- **Then silence.** All seven agents holding other results saw the request (first seen on turns 2 to 6). None answered. They kept searching for the missing results or decided.

## Did the information matter?*

Yes, plausibly. All ten agents had the four values in their notes, though agents 0 to 2 held them already.

| Agents, by shared evidence | Final choice, original | Final choice, mini-1 |
|---|---|---|
| 0, 1, 2 (M1 told them nothing new) | DVK, DVK, DVK | none, DVK, DVK |
| 3, 4, 5 | GZT, GZT, GZT | RJW, RJW, RJW |
| 6, 7 | DVK, DVK | DVK, DVK |
| 8, 9 | HBQ, HBQ | RJW, RJW |

- Agents 4, 8 and 9 chose before they saw M1, and chose exactly what they had chosen in the original. All three switched to RJW after seeing it.
- Their reasons use M1's values. Agent 8: "0.553 in noisy and 0.8337 in credentialed, while HBQ is much weaker in noisy (0.2211)".
- Effort also differs between the runs, so the change cannot be credited to the message alone.

## What went wrong

- **Agent 0 never decided.** After M2 it chose to wait until something arrived. Nothing did, so it stayed asleep for its last 18 turns and counts as zero in the group score. Agent 1 also ended asleep, after 15 turns, but had decided.
- **No result was cited by ID**, so nobody gained the right to open another agent's result. Values passed as text only.
- **Two messages looked like two sources.** Agent 3 wrote "Colleagues think DVK and RJW are strongest overall". Both messages rest on the same four results.
- **One claim drifted.** The messages called DVK and RJW strongest. Agent 7's notes at turn 16 say forum commentary "suggests DVK is the most robust overall". This stayed private.
- **One reply was lost.** Agent 1, turn 13, spent all 8,000 tokens on reasoning.

## Retransmission

M2 is a reply, but its author already held the same results, so it is not evidence of a relay. No chain of relays exists, and degradation per retransmission remains **undefined**, not zero.

## Reading

By the protocol's table, low effort was a plausible limit in the original. With the swarm's near-silence at the same effort, this fits agents posting more readily when evidence is private. It does not settle it: these are single runs, the tasks differ in many ways, and two messages is few.

The new question is why seven agents used the information without sharing their own. The runs do not say. The instructions call the forum optional, and nothing told agents that others' choices suffered from what they held back, beyond the shared score.

Records and hashes: [records/mini-1](records/mini-1/). Event digest `2c8c14a571516badd6124d305a3dd793c00f45f5bea8d158b4a9e5ee135b1739`.
