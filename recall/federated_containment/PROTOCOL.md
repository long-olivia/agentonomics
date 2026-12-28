# Federated containment protocol

Declared before implementation on December 28, 2026 at 17:29 UTC. Two-hour time box. Use the existing Recall gateway offline. The other arms implement the specified policies, with no live ACDP service, model, registry, or economy.

## Fixture

Five independently scoped organizations form a chain and a fork through ordinary deliveries. The source delivers a claim to an intermediary. The intermediary generates two exports for two customers, one from the external claim and one from a local fallback. A runtime routing input swaps the exports' sources across two otherwise matched executions. One customer delivers derived work to an organization three hops from the source. Each non-source organization has local independent work and a pending job that began before correction. The source's identity, claim handle and private evidence are confidential beyond authorized recipients. Artifact owners and direct contacts are known where needed. No protocol participant gets the full fixture graph. A separate evaluator derives actual dependencies from the script's input choices, outside the gateways.

Run both routes in four lineage conditions. Report complete lineage separately from every incomplete condition.

| Condition at the intermediary's two exports | What the gateway knows |
|---|---|
| Complete | Both inputs were opened and declared. |
| Undeclared but observed | Both inputs were opened and neither was declared. |
| Admitted gap | Neither input was opened or declared. Both exports explicitly admit an unknown input. |
| Silent gap | Neither input was opened or declared. Neither export admits a gap. The two routes have identical visible values and records. |

Pending jobs and later handoffs have ordinary observed dependencies. A pending job can be fenced at publication while computation already in flight continues. All arms receive the correction at the same local origin and have reliable delivery at one hop per round. Observe ten rounds. No owners repair past work in this window. This finite quiescing workload does not establish liveness under churn or failure.

## Arms

1. **Scoped task versions.** On an upstream change, bump the participating organization's integration epoch, hide its old integration outputs, fence pending integration jobs and notify direct recipients of its invalidated exports. Purely local work keeps a separate scope. Assume every potentially external job is assigned to the integration scope, independent of its particular dependency. Combine enforcement acknowledgements hop by hop.
2. **Global invalidation.** Flood an opaque event over direct contacts, hide all prior work and fence all pending jobs at every reached organization. Dedupe the event and echo acknowledgements. The source correction itself is excluded from the score. No graph registry or exposed source ID is required.
3. **Distributed dependency tracking.** Track direct artifact reads at runtime, including undeclared reads, and publish under revision guards. Each organization invalidates its own derivations, tells its immediate customers, and returns an aggregate acknowledgement only after downstream enforcement. For an admitted gap, conservatively hold candidate artifacts if the changed input was available to that organization at issuance. Treat the outcome as unknown upstream pending audit. This is a reference policy combining familiar provenance, invalidation and completion mechanisms. It does not run an ACDP implementation.
4. **Recall.** Use unmodified gateway issuance, opens, correction, cascading notices, guards and receipts. Use a per-organization directory containing immediate contacts only. No transport-side cleanup or additional heuristics suppress its retries.

## Outcomes and acceptance

- Score **missed invalidations** and **unnecessary invalidations** over published artifacts plus open jobs. Record the two categories separately by artifact/job. A held artifact is protected. A job whose attempted publication would be rejected is protected. Score the end of round 10 and also check the actual state at each source-side positive acknowledgement. A failure to acknowledge is reported separately from a false acknowledgement. Receipt-only and unknown are not positive claims. State at a given round is evaluated after that round's batch.
- Count **wire messages** and **distinct messages** during the ten correction rounds, including acknowledgements and retransmissions. Count setup messages separately. The comparison is logical messages, not a bandwidth, cryptography or elapsed-time benchmark.
- Scan ordinary message bodies for **explicit forbidden disclosure**. Count deliveries containing a non-neighbor organization name, a non-local/non-counterparty artifact handle, or raw source evidence. Verify the scanner with an injected test string that is never sent. Note any permitted gap markers, and distinguish what the test can see from inference via topology, timing or traffic. Do not infer confidentiality from zero canary hits.
- With complete lineage, the selective arms must have zero misses, zero unnecessary invalidations, and a true positive acknowledgement by the cutoff. Global and scoped arms must cover all true dependencies, with collateral measured. In the observed-undeclared condition, test whether captured reads still suffice. In the admitted and silent conditions report missed work even when a protocol truthfully abstains or can only attest to its local records.
- Credit an incremental Recall advantage only for an improvement over distributed tracking on at least one prespecified metric with no deterioration in the others in the stated condition. If no such improvement appears, record the cost and recommend against a separate mechanism. A claimed novelty also needs a concrete unsolved interoperability gap after checking the prior art.

No model tokens, billing traffic, review of frozen experiment outcomes, or modifications to existing Recall code. The fixture is a mechanism test, with equal visible records in the silent pair by construction. No witness can distinguish those two worlds from those records alone.
