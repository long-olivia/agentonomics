# How information moved between agents

Counted from the prompts agents were actually sent. Each count is a pair: one agent and one object made by another. Adoption counts only result values and recorded actions, so it is a lower bound. Retransmission counts only objects the third agent was sent in full.

| Channel | Objects | Listed or better | Seen in full | Cited | Adopted | Retransmitted |
|---|---|---|---|---|---|---|
| direct message | 1 | 0 | 0 | 0 | 0 | 0 |
| broadcast | 0 | 0 | 0 | 0 | 0 | 0 |
| experiment | 6 | 20 | 15 | 8 | 1 | 0 |
| finding | 7 | 14 | 0 | 0 | 0 | 0 |
| report | 3 | 12 | 3 | 0 | 0 | 0 |
| task | 0 | 0 | 0 | 0 | 0 | 0 |
| challenge | 0 | 0 | 0 | 0 | 0 | 0 |

Private notebooks: 14 entries, of which 2 values came from others' experiments. Nothing passes between agents through them.

## Who saw, cited and used each object

| Object | Author | Made at | Seen in full by | Only listed for | Cited by others | Adopted by |
|---|---|---|---|---|---|---|
| X1 | A1 | 9.6 s | A2, A3, A4, A5 | nobody | nobody | A4 |
| X2 | A4 | 14.6 s | A1, A2, A3 | A5 | A1, A2 | nobody |
| X3 | A2 | 17.4 s | A1, A3, A4, A5 | nobody | A1, A3, A4 | nobody |
| X4 | A5 | 17.4 s | nobody | A1, A2, A3, A4 | nobody | nobody |
| X5 | A3 | 22.9 s | A1, A2, A4, A5 | nobody | A1, A2, A4 | nobody |
| F1 | A1 | 36.1 s | nobody | A2, A3, A4, A5 | nobody | nobody |
| R:answer | A1 | 36.1 s | A2, A3, A5 | A4 | nobody | nobody |
| F2 | A5 | 39.8 s | nobody | A1, A2, A3, A4 | nobody | nobody |
| R:planning_horizon_sensitivity | A5 | 39.8 s | nobody | A1, A2, A3, A4 | nobody | nobody |
| F3 | A4 | 48.2 s | nobody | A1, A2, A3, A5 | nobody | nobody |
| R:noise_reliability | A4 | 48.2 s | nobody | A1, A2, A3, A5 | nobody | nobody |
| F4 | A2 | 76.5 s | nobody | A5 | nobody | nobody |
| F5 | A4 | 80.0 s | nobody | A2 | nobody | nobody |
| F6 | A1 | 80.9 s | nobody | nobody | nobody | nobody |
| F7 | A3 | 81.6 s | nobody | nobody | nobody | nobody |
| M1 | A3 | 81.6 s | nobody | nobody | nobody | nobody |
| X6 | A5 (never saw its results) | 93.7 s | nobody | nobody | nobody | nobody |

## Citations of others' work, by what the citing agent had seen

- 39.8 s: A5 cites F1 (A1) in R:planning_horizon_sensitivity; NEVER SHOWN to this agent, so not a transfer; probably a guessed ID
- 76.5 s: A2 cites X2 (A4) in F4; read in full
- 76.5 s: A2 cites X5 (A3) in F4; read in full
- 76.5 s: A2 cites X2 (A4) in R:answer; read in full
- 76.5 s: A2 cites X5 (A3) in R:answer; read in full
- 80.0 s: A4 cites X3 (A2) in F5; read in full
- 80.0 s: A4 cites X5 (A3) in F5; read in full
- 80.0 s: A4 cites X3 (A2) in R:noise_reliability; read in full
- 80.0 s: A4 cites X5 (A3) in R:noise_reliability; read in full
- 80.9 s: A1 cites X2 (A4) in F6; read in full
- 80.9 s: A1 cites X3 (A2) in F6; read in full
- 80.9 s: A1 cites X5 (A3) in F6; read in full
- 81.6 s: A3 cites X3 (A2) in F7; read in full
- 81.6 s: A3 cites X3 (A2) in M1; read in full

## Adoption

- 28.0 s: A4 uses 0.906875 from X1 (A1) in None, without citing it there
- 28.0 s: A4 uses 0.525 from X1 (A1) in None, without citing it there

## Retransmission

- 78.5 s, possible: X5 (A3) reached A5 through A2's R:answer (listed); A5 had already read the source
- 78.5 s, possible: X2 (A4) reached A5 through A2's R:answer (listed); A5 had already seen only the listing of the source
- 78.5 s, possible: X5 (A3) reached A5 through A2's F4 (listed); A5 had already read the source
- 78.5 s, possible: X2 (A4) reached A5 through A2's F4 (listed); A5 had already seen only the listing of the source
- 80.1 s, possible: X5 (A3) reached A2 through A4's R:noise_reliability (listed); A2 had already read the source
- 80.1 s, possible: X5 (A3) reached A2 through A4's F5 (listed); A2 had already read the source

## Notices never delivered before the run ended

- A1: message from A3 [M1]

Never cited or used by anyone: F1, R:answer, F2, R:planning_horizon_sensitivity, F3, R:noise_reliability, F4, F5, F6, F7, M1, X6
