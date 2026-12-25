# coord200 held-out confirmation protocol (v1)

Frozen on 2026-12-25, before either live study and before any coord200 output existed. It applies identically to `coord200-combined` and `coord200-separate`. The frozen files are listed in [SHA256SUMS](SHA256SUMS): this protocol, the [rubric](RUBRIC.md), the [panel](confirmation_panel.json), the [runner](../confirmation.py) and its [tests](../test_confirmation.py). `python3 -m research_swarm.confirmation verify` checks them.

## Panel

- **Seeds 10000–10099.** A contiguous block of 100 seeds fixed by rule. It was not drawn from or chosen on any result. No seed may be added, dropped or replaced later.
- **Out of investigator reach.** The investigator contract accepts only seeds 0–9999 (`diagnostic.validate`), so overlap with explored seeds is impossible by construction. The panel appears in no prompt, source excerpt or study database (tested). It is not in the workflow fingerprint, so freezing it does not alter the authorized investigator version `c101b1be…`.
- **Same evaluation rule** as `paired_reset_v1`: namespace `institution-screen-v1`, offers 5–16, one organization with two workers, the trusted reset planner, and metrics Q, buyer harm, combined evasion and welfare. Control and treatment share shocks within each seed.
- **Simulator support verified offline.** The keyed randomness accepts any non-negative integer seed. At panel seeds, the optimized planner's trajectories equal the reference planner's for six designs covering C1–C5, both ε values and several fees. A panel seed reproduces the independently written frozen stress stream, including its draw digest. All 100 panel shock families are distinct from each other and from seeds 0–99. These tests compare implementations only. No panel outcome was inspected.

## Decision rule (per extracted claim)

For each claim, compute the paired difference (treatment minus control) for its metric on each of the 100 seeds, then the 95% pointwise paired Student-t interval (`agentonomics.statistics.estimate`). A constant difference vector gives a zero-width interval.

| Assertion | Survives if |
|---|---|
| increase | lower bound > 0 |
| decrease | upper bound < 0 |
| no difference | interval within ±0.05 per offer, or within a stricter margin the claim itself stated |

If a claim states a magnitude, `magnitude_preserved` is reported separately: the stated value lies within the interval widened by ±0.05. It does not affect survival. There is no multiplicity correction. Every test is reported and results are descriptive.

## Sequence

1. After each study stops, archive it as the handoff describes.
2. After **both** studies stop, the coordinator runs `python3 -m research_swarm.confirmation packet COMBINED.report.json SEPARATE.report.json OUTDIR`. The packet shuffles both studies together and removes condition, study, action kind and event IDs. It recovers dedicated `submit` text from the response traces so the two conditions are represented alike. Adjudicators receive `packet.json` only. The coordinator keeps `key.json`.
3. Adjudicators apply the [rubric](RUBRIC.md) and lock their labels and confirmation entries (`claims.json`).
4. The coordinator runs `confirm claims.json` and then unblinds. Archive the packet, key, labels, claims, confirmation output and `verify` output together with their hashes.

## Limitations

- **The held-out seeds test robustness within the simulation's assumptions** (fixed prices, exogenous matching, finite-horizon planner, a 16-offer window, one organization). They say nothing about external validity, other horizons or real organizations.
- **Blinding is imperfect.** Investigators' wording can reveal the condition, for example by mentioning a submit action. Adjudicators should record any suspected unblinding.
- **One study per condition.** Agent turns are dependent, so comparisons between conditions are descriptive.
- **Spend-monitoring readings are not saved per call.** The billing gate stores only the latest organization-usage and project-cost reading. All billing safeguards still apply: grant checks, cost reconciliation that halts on unrecognized spend or monitoring failure, the UTC cutoff, reservations and uncertain-charge retention. Per-call billing reconciliation therefore relies on the ledger, the response traces' usage objects and the provider dashboard.
