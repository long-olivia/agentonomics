# How information moved between agents

Counted from the prompts agents were actually sent. Each count is a pair: one agent and one object made by another. Adoption counts only result values and recorded actions, so it is a lower bound. Retransmission counts only objects the third agent was sent in full.

| Channel | Objects | Listed or better | Seen in full | Cited | Adopted | Retransmitted |
|---|---|---|---|---|---|---|
| direct message | 4 | 4 | 4 | 0 | 0 | 0 |
| broadcast | 0 | 0 | 0 | 0 | 0 | 0 |
| experiment | 13 | 42 | 18 | 3 | 0 | 3 |
| finding | 1 | 3 | 0 | 0 | 0 | 0 |
| report | 0 | 0 | 0 | 0 | 0 | 0 |
| task | 2 | 8 | 2 | 0 | 1 | 0 |
| challenge | 0 | 0 | 0 | 0 | 0 | 0 |

Private notebooks: 16 entries, of which 0 values came from others' experiments. Nothing passes between agents through them.

## Who saw, cited and used each object

| Object | Author | Made at | Seen in full by | Only listed for | Cited by others | Adopted by |
|---|---|---|---|---|---|---|
| X1 | A3 | 15.7 s | A1, A2, A4 | A5 | A1, A2 | nobody |
| X2 | A4 | 28.3 s | A1, A3, A5 | A2 | nobody | nobody |
| X3 | A1 | 29.5 s | A3, A5 | A2, A4 | A3 | nobody |
| X4 | A5 | 36.5 s | nobody | A1, A2, A3, A4 | nobody | nobody |
| X5 | A2 | 39.7 s | A1, A4, A5 | A3 | nobody | nobody |
| M1 | A2 | 39.7 s | A1 | nobody | nobody | nobody |
| T1 | A1 | 47.3 s | A2 | A3, A4, A5 | nobody | nobody |
| T2 | A1 | 47.3 s | A5 | A2, A3, A4 | nobody | A5 |
| X6 | A3 | 67.2 s | A2, A5 | A1, A4 | nobody | nobody |
| M2 | A5 | 86.9 s | A1 | nobody | nobody | nobody |
| X7 | A2 | 106.2 s | A1, A5 | A3 | nobody | nobody |
| X8 | A2 | 106.2 s | A1, A5 | A3 | nobody | nobody |
| X9 | A2 | 106.2 s | A5 | A1, A3 | nobody | nobody |
| X10 | A3 | 122.1 s | nobody | A1, A2, A5 | nobody | nobody |
| M3 | A3 | 122.1 s | A1 | nobody | nobody | nobody |
| X11 | A5 | 126.2 s | nobody | A1, A2 | nobody | nobody |
| X12 | A1 | 141.6 s | nobody | A2, A5 | nobody | nobody |
| X13 | A2 | 155.5 s | nobody | A1, A5 | nobody | nobody |
| F1 | A3 | 156.0 s | nobody | A1, A2, A5 | nobody | nobody |
| M4 | A3 | 156.0 s | A1 | nobody | nobody | nobody |

## Citations of others' work, by what the citing agent had seen

- 39.7 s: A2 cites X1 (A3) in M1; read in full
- 47.3 s: A1 cites X1 (A3) in T1; seen only as a listing
- 47.3 s: A1 cites X1 (A3) in T2; seen only as a listing
- 122.1 s: A3 cites X3 (A1) in M3; read in full
- 156.0 s: A3 cites X3 (A1) in F1; read in full
- 156.0 s: A3 cites X3 (A1) in M4; read in full

## Adoption

- 150.8 s: A5 task claimed: T2 (A1)

## Retransmission

- 47.3 s: X1 (A3) reached A1 through A2's M1 (full); A1 had already seen only the listing of the source
- 56.0 s: X1 (A3) reached A2 through A1's T1 (full); A2 had already read the source
- 56.0 s, possible: X1 (A3) reached A2 through A1's T2 (listed); A2 had already read the source
- 64.8 s, possible: X1 (A3) reached A4 through A1's T2 (listed); A4 had already read the source
- 64.8 s, possible: X1 (A3) reached A4 through A1's T1 (listed); A4 had already read the source
- 86.9 s: X1 (A3) reached A5 through A1's T2 (full); A5 had already seen only the listing of the source
- 86.9 s, possible: X1 (A3) reached A5 through A1's T1 (listed); A5 had already seen only the listing of the source
- 161.8 s, possible: X3 (A1) reached A5 through A3's F1 (listed); A5 had already read the source
- 166.0 s, possible: X3 (A1) reached A2 through A3's F1 (listed); A2 had already seen only the listing of the source

## Notices never delivered before the run ended

- none

Never cited or used by anyone: X2, X5, M1, T1, M2, X7, X8, X9, M3, X11, X12, X13, F1, M4
