# How information moved between agents

Counted from the prompts agents were actually sent. Each count is a pair: one agent and one object made by another. Adoption counts only result values and recorded actions, so it is a lower bound. Retransmission counts only objects the third agent was sent in full.

| Channel | Objects | Listed or better | Seen in full | Cited | Adopted | Retransmitted |
|---|---|---|---|---|---|---|
| direct message | 0 | 0 | 0 | 0 | 0 | 0 |
| broadcast | 0 | 0 | 0 | 0 | 0 | 0 |
| experiment | 7 | 28 | 1 | 0 | 0 | 0 |
| finding | 5 | 16 | 0 | 2 | 0 | 0 |
| report | 1 | 4 | 1 | 0 | 0 | 0 |
| task | 0 | 0 | 0 | 0 | 0 | 0 |
| challenge | 0 | 0 | 0 | 0 | 0 | 0 |

Private notebooks: 5 entries, of which 0 values came from others' experiments. Nothing passes between agents through them.

## Who saw, cited and used each object

| Object | Author | Made at | Seen in full by | Only listed for | Cited by others | Adopted by |
|---|---|---|---|---|---|---|
| X1 | A2 | 7.5 s | A3 | A1, A4, A5 | nobody | nobody |
| X2 | A1 | 7.9 s | nobody | A2, A3, A4, A5 | nobody | nobody |
| X3 | A3 | 9.1 s | nobody | A1, A2, A4, A5 | nobody | nobody |
| X4 | A1 | 11.2 s | nobody | A2, A3, A4, A5 | nobody | nobody |
| X5 | A4 | 11.9 s | nobody | A1, A2, A3, A5 | nobody | nobody |
| X6 | A5 | 13.7 s | nobody | A1, A2, A3, A4 | nobody | nobody |
| F1 | A2 | 23.0 s | nobody | A1, A3, A4, A5 | A4 | nobody |
| X7 | A2 | 27.8 s | nobody | A1, A3, A4, A5 | nobody | nobody |
| F2 | A1 | 29.2 s | nobody | A2, A3, A4, A5 | A4 | nobody |
| F3 | A4 | 35.4 s | nobody | A1, A3, A5 | nobody | nobody |
| R:summary | A1 | 35.4 s | A4 | A3, A5 | nobody | nobody |
| F4 | A3 | 35.4 s | nobody | A1, A4, A5 | nobody | nobody |
| F5 | A5 | 38.1 s | nobody | A1, A4 | nobody | nobody |

## Citations of others' work, by what the citing agent had seen

- 41.1 s: A4 cites F1 (A2) in R:summary; seen only as a listing
- 41.1 s: A4 cites F2 (A1) in R:summary; seen only as a listing

## Adoption


## Retransmission

- 44.9 s, possible: F1 (A2) reached A1 through A4's R:summary (listed); A1 had already seen only the listing of the source

## Notices never delivered before the run ended

- none

Never cited or used by anyone: X7, R:summary, F4, F5
