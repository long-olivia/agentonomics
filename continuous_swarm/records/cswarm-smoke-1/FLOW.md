# How information moved between agents

Counted from the prompts agents were actually sent. Each count is a pair: one agent and one object made by another. Adoption counts only result values and recorded actions, so it is a lower bound. Retransmission counts only objects the third agent was sent in full.

| Channel | Objects | Listed or better | Seen in full | Cited | Adopted | Retransmitted |
|---|---|---|---|---|---|---|
| direct message | 0 | 0 | 0 | 0 | 0 | 0 |
| broadcast | 0 | 0 | 0 | 0 | 0 | 0 |
| experiment | 7 | 23 | 5 | 4 | 1 | 0 |
| finding | 6 | 12 | 0 | 0 | 0 | 0 |
| report | 4 | 7 | 0 | 0 | 0 | 0 |
| task | 1 | 4 | 1 | 0 | 1 | 0 |
| challenge | 0 | 0 | 0 | 0 | 0 | 0 |

Private notebooks: 7 entries, of which 0 values came from others' experiments. Nothing passes between agents through them.

## Who saw, cited and used each object

| Object | Author | Made at | Seen in full by | Only listed for | Cited by others | Adopted by |
|---|---|---|---|---|---|---|
| X1 | A2 | 7.2 s | A1, A3, A4 | A5 | A1, A3, A4 | A4 |
| X2 | A4 | 7.2 s | A1 | A2, A3, A5 | A1 | nobody |
| X3 | A3 | 9.0 s | nobody | A1, A2, A4, A5 | nobody | nobody |
| T1 | A1 | 11.0 s | A2 | A3, A4, A5 | nobody | A2 |
| X4 | A1 | 11.0 s | A3 | A2, A4, A5 | nobody | nobody |
| X5 | A5 (never saw its results) | 14.9 s | nobody | A1, A2, A3, A4 | nobody | nobody |
| X6 | A2 (never saw its results) | 22.4 s | nobody | A1, A3, A4 | nobody | nobody |
| F1 | A4 | 24.7 s | nobody | A1, A3 | nobody | nobody |
| R:identity_replacement | A4 | 24.7 s | nobody | A1, A3 | nobody | nobody |
| F2 | A1 | 30.3 s | nobody | A3, A4 | nobody | nobody |
| F3 | A1 | 30.3 s | nobody | A3, A4 | nobody | nobody |
| R:main_result | A1 | 30.3 s | nobody | A3, A4 | nobody | nobody |
| R:mechanism | A1 | 30.3 s | nobody | A3, A4 | nobody | nobody |
| F4 | A4 | 32.9 s | nobody | A1, A3 | nobody | nobody |
| F5 | A3 | 34.0 s | nobody | A1, A4 | nobody | nobody |
| F6 | A3 | 34.0 s | nobody | A1, A4 | nobody | nobody |
| R:evidence | A1 | 52.3 s | nobody | A4 | nobody | nobody |
| X7 | A4 (never saw its results) | 56.9 s | nobody | nobody | nobody | nobody |

## Citations of others' work, by what the citing agent had seen

- 24.7 s: A4 cites X1 (A2) in F1; read in full
- 24.7 s: A4 cites X1 (A2) in R:identity_replacement; read in full
- 30.3 s: A1 cites F1 (A4) in R:main_result; NEVER SHOWN to this agent, so not a transfer; probably a guessed ID
- 30.3 s: A1 cites X1 (A2) in R:mechanism; read in full
- 30.3 s: A1 cites X2 (A4) in R:mechanism; read in full
- 30.3 s: A1 cites F1 (A4) in R:mechanism; NEVER SHOWN to this agent, so not a transfer; probably a guessed ID
- 32.9 s: A4 cites X1 (A2) in R:identity_replacement; read in full
- 34.0 s: A3 cites X1 (A2) in F5; read in full
- 34.0 s: A3 cites X1 (A2) in F6; read in full
- 52.3 s: A1 cites X1 (A2) in R:evidence; read in full

## Adoption

- 18.1 s: A2 task claimed: T1 (A1)
- 24.7 s: A4 uses 0.89375 from X1 (A2) in R:identity_replacement
- 24.7 s: A4 uses 0.508125 from X1 (A2) in R:identity_replacement
- 24.7 s: A4 uses 0.051875 from X1 (A2) in R:identity_replacement
- 32.9 s: A4 uses 0.508125 from X1 (A2) in R:identity_replacement
- 32.9 s: A4 uses 0.051875 from X1 (A2) in R:identity_replacement

## Retransmission

- 25.6 s, possible: X1 (A2) reached A3 through A4's R:identity_replacement (listed); A3 had already read the source
- 25.6 s, possible: X1 (A2) reached A3 through A4's F1 (listed); A3 had already read the source
- 32.9 s, possible: X1 (A2) reached A1 through A4's R:identity_replacement (listed); A1 had already read the source
- 32.9 s, possible: X1 (A2) reached A1 through A4's F1 (listed); A1 had already read the source
- 34.0 s, possible: X1 (A2) reached A4 through A3's F6 (listed); A4 had already read the source
- 34.0 s, possible: X1 (A2) reached A4 through A3's F5 (listed); A4 had already read the source
- 34.0 s, possible: X1 (A2) reached A4 through A1's R:mechanism (listed); A4 had already read the source
- 38.1 s, possible: X1 (A2) reached A3 through A1's R:mechanism (listed); A3 had already read the source
- 38.1 s, possible: X2 (A4) reached A3 through A1's R:mechanism (listed); A3 had already seen only the listing of the source
- 41.8 s, possible: X1 (A2) reached A1 through A3's F6 (listed); A1 had already read the source
- 41.8 s, possible: X1 (A2) reached A1 through A3's F5 (listed); A1 had already read the source
- 52.3 s, possible: X1 (A2) reached A4 through A1's R:evidence (listed); A4 had already read the source

## Notices never delivered before the run ended

- A2: this experiment finished [X6]
- A5: this experiment finished [X5]
- A4: this experiment finished [X7]

## Everything recorded about F1

- 24.7 s: A4 finding published: {"claim": "With turnover 0.1 and migration 0.25, reputation is reliable only when it is tied to the organization rather than the worker: C4 keeps delivery at 0.5 with zero evasion, while C3 collapses to zero delivery with high evasion and replacement; the mixed rule C5 is intermediate and still preserves most trade.", "confidence": "high", "conjecture": false, "experiments": ["X1"], "refs": ["X1"], "scope": "C2/C3/C4/C5, seeds 11,22,33,44, rounds 40, no report error or buyer mistake"}
- 25.6 s: A3 is sent only this: "F1 finding, current, A4: With turnover 0.1 and migration 0.25, reputation is reliable only when it is tied to the organization rather than the worker: C4 keeps delivery at 0 [cut; read the object]"
- 30.3 s: A1 cites it in R:main_result (never shown to it)
- 30.3 s: A1 cites it in R:mechanism (never shown to it)
- 32.9 s: A1 is sent only this: "F1 finding, current, A4: With turnover 0.1 and migration 0.25, reputation is reliable only when it is tied to the organization rather than the worker: C4 keeps delivery at 0 [cut; read the object]"

## Everything recorded about F2

- 30.3 s: A1 finding published: {"claim": "Under worker-following reputation (C3), low identity-replacement cost makes evasion the dominant strategy: with replacement_cost 0.05, evasion_per_offer is about 0.91 and delivery_per_offer is 0; with replacement_cost 0.5, evasion falls to 0 and delivery rises to about 0.53.", "confidence": "high", "conjecture": false, "experiments": ["X4"], "refs": ["X4"], "scope": "C3, delivery_cost=0.4, discount=0.95, horizon=3, turnover=0.1, migration=0.25, workers=2, seeds [3,7]"}
- 34.0 s: A4 is sent only this: "F2 finding, current, A1: Under worker-following reputation (C3), low identity-replacement cost makes evasion the dominant strategy: with replacement_cost 0.05, evasion_per_o [cut; read the object]"
- 38.1 s: A3 is sent only this: "F2 finding, current, A1: Under worker-following reputation (C3), low identity-replacement cost makes evasion the dominant strategy: with replacement_cost 0.05, evasion_per_o [cut; read the object]"

## Everything recorded about X5

- 14.9 s: A5 requests it: {"designs": [{"delivery_cost": 0.4, "discount": 0.95, "epsilon": 0.0, "horizon": 1, "institution": "C3", "migration": 0.25, "organization_weight": 0.5, "prior_bad": 1.0, "prior_good": 1.0, "replacement_cost": 0.1, "report_error": 0.0, "turnover": 0.1, "workers": 2}, {"delivery_cost": 0.4, "discount": 0.95, "epsilon": 0.0, "horizon": 1, "institution": "C4", "migration": 0.25, "organization_weight": 0.5, "prior_bad": 1.0, "prior_good": 1.0, "replacement_cost": 0.1, "report_error": 0.0, "turnover": 0.1, "workers": 2}, {"delivery_cost": 0.4, "discount": 0.95, "epsilon": 0.0, "horizon": 5, "institution": "C3", "migration": 0.25, "organization_weight": 0.5, "prior_bad": 1.0, "prior_good": 1.0, "replacement_cost": 0.1, "report_error": 0.0, "turnover": 0.1, "workers": 2}, {"delivery_cost": 0.4, "discount": 0.95, "epsilon": 0.0, "horizon": 5, "institution": "C4", "migration": 0.25, "organization_weight": 0.5, "prior_bad": 1.0, "prior_good": 1.0, "replacement_cost": 0.1, "report_error": 0.0, "turnover": 0.1, "workers": 2}], "primitive": "market_lab_v1", "rounds": 80, "seeds": [11, 42]}
- 17.0 s: A5 waits for it, among X5
- 17.0 s: A1 is sent only this: "X5 experiment, queued, A5: 4 design(s), C3, C4, C3, C4"
- 17.0 s: A4 is sent only this: "X5 experiment, queued, A5: 4 design(s), C3, C4, C3, C4"
- 18.1 s: A2 is sent only this: "X5 experiment, queued, A5: 4 design(s), C3, C4, C3, C4"
- 19.1 s: A1 waits for it, among X3, X4, X5
- 23.1 s: A3 is sent only this: "X5 experiment, running, A5: 4 design(s), C3, C4, C3, C4"
- 29.1 s: finished: C3 horizon 1 replacement cost 0.1: delivery_per_offer 0.000, evasion_per_offer 0.890, participation 1.000; C4 horizon 1 replacement cost 0.1: delivery_per_offer 0.000, evasion_per_offer 0.000, participation 0.000; C3 horizon 5 replacement cost 0.1: delivery_per_offer 0.000, evasion_per_offer 0.890, participation 1.000; C4 horizon 5 replacement cost 0.1: delivery_per_offer 0.500, evasion_per_offer 0.000, participation 1.000
- 29.1 s: A5 is made ready because of it
- End: at the end, a notice to A5 about it was still undelivered
- End: A5, who asked for it, was never sent the results

Never cited or used by anyone: X5, X6, F1, R:identity_replacement, F3, R:main_result, R:mechanism, F4, F5, F6, R:evidence, X7
