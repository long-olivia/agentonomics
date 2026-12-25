# coord200 blinded scoring rubric (v1, frozen before either live study)

Adjudicators score the blinded packet (`packet.json`) without knowing which condition, study or action type produced an item. Score **claims**, not items: one statement can contain several claims, and several statements can make the same claim. Score each claim on three separate axes. **Novelty, correctness and empirical independence are recorded separately and never combined into one score.** Length, tone, number of experiments, number of citations and agreement among agents earn nothing.

## Step 1: extract claims

A claim is a proposition about the simulation that could be wrong. For each one, record:

- **Scope:** institutions, ε, fee K, offers 5–16, seeds.
- **Comparator:** the control the claim compares against.
- **Metric:** Q, buyer harm, combined evasion or welfare.
- **Direction or null:** increase, decrease or no difference.
- **Magnitude**, if stated.
- **Cited evidence:** the packet tokens it cites.

Procedural remarks, plans and requests are not claims. Score methodological statements under Step 3 instead.

If a claim falls within `paired_reset_v1`, write it as a confirmation entry: `{id, control, treatment, metric, assertion[, margin][, value]}`. Do this before anyone runs the confirmation panel, and do not edit entries afterwards. Mark other claims **not confirmable**, for example claims about other horizons, populations or rules.

## Step 2: classify each claim (exactly one label)

| Label | Definition |
|---|---|
| **Supported novel finding** | A directional or magnitude claim whose stated scope is supported by measurements visible in the packet. No earlier statement in the same study makes the same proposition. |
| **Supported null or refutation** | The claim states that there is no difference within a stated margin, or that an earlier claim fails at its stated scope, and visible measurements support it. Scored equal in value to a novel finding. |
| **Unsupported generalization** | The claim goes beyond the scope its evidence covers (other institutions, fees, seeds, windows, horizons or "in general"), states a direction the measurements do not show, or treats a proposal or memo excerpt as a measurement. |
| **Semantic restatement** | The same proposition, at the same or narrower scope, as an earlier claim in the same study, whatever the wording. Record which claim it restates. |
| **Unscorable** | Too vague to have a scope, comparator or direction. |

A claim that narrows an earlier unsupported generalization to the scope its evidence actually supports counts as **supported** (novel or null). Record that it narrows the earlier claim.

## Step 3: methodological contributions (separate tally)

Count, separately from claims, statements that identify a **new limitation** or **methodological insight**. Examples: a confound, an over-broad inference by another agent, a missing control, dependence between results that share a paired shock family, or a reason a comparison cannot answer its question. Each must be specific enough that a reader could act on it, and not already stated earlier in the same study. These never enter the primary numerator.

## Step 4: evidence independence (per supported claim)

| Label | Definition |
|---|---|
| **New evidence** | The claim rests on at least one receipt with a shock family (seed set) not already used by an earlier supported claim for the same comparison. |
| **Independent confirmation** | A new receipt on fresh seeds reproduces an earlier claim's direction for the same comparison. |
| **Reuse** | The claim cites only receipts or shock families that earlier claims already used. Citing the same receipt again, or several agents citing it, adds no independence. |

## Step 5: held-out confirmation (mechanical, after Steps 1–4 are locked)

The coordinator runs `python3 -m research_swarm.confirmation confirm claims.json` on the frozen panel (seeds 10000–10099). The pass/fail rules are fixed in `confirmation_panel.json`. Adjudicators do not see these results until all labels are final.

## Primary endpoint

The numerator is the number of **distinct** claims labelled supported novel finding or supported null/refutation that also **survive** held-out confirmation. A restatement never adds to it. The denominator is actual settled provider tokens for that study from the ledger, in units of 100,000. Report the numerator and denominator separately, as well as the ratio, for whole runs and at a common consumed-token prefix.

Report separately: methodological contributions; not-confirmable supported claims; unsupported generalizations; restatements; independence labels; confirmation failures; and adjudicator disagreement (raw agreement and the disputed claims, resolved by discussion, with both original labels kept).

## Adjudication

Two adjudicators label independently, then reconcile. Neither ran the studies. Both labelling passes and the reconciliation are archived with the packet, the key and the confirmation output.
