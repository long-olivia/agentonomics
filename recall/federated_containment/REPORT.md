# Can organizations contain corrections without a shared dependency graph?

**Yes, when participating organizations capture the relevant reads and enforce holds at publication. Recall showed no advantage over ordinary distributed tracking.** Both selectively contained every affected artifact and open job when all relevant reads were captured. When reads went unrecorded and nobody disclosed the gap, both reported containment while stale work was still usable.

## Prior art and the remaining problem

- **Distributed systems and truth maintenance.** Cache leases constrain stale reads, incremental builds discover dependencies at runtime, and distributed truth maintenance maintains locally justified and shared beliefs. Dijkstra–Scholten shows how completion of distributed work can be acknowledged using local messages. These cover the building blocks of selective invalidation and acknowledgement. [Gray and Cheriton](https://web.stanford.edu/class/cs240/WWW/readings/89-leases.pdf) · [Build Systems à la Carte](https://www.microsoft.com/en-us/research/wp-content/uploads/2018/03/build-systems-a-la-carte.pdf) · [Distributed Truth Maintenance](https://cdn.aaai.org/AAAI/1990/AAAI90-011.pdf) · [Dijkstra–Scholten](https://www.cs.utexas.edu/~EWD/transcriptions/EWD06xx/EWD687a.html)
- **Data lineage and supply chains.** PROV defines derivation and invalidation. OpenLineage distinguishes observed and declared edges. CycloneDX can declare incomplete composition. EU food traceability requires direct supplier and customer records, with access for authorities. FDA effectiveness checks distinguish receiving a notice from taking action. Privacy-preserving multi-hop traceability has also been demonstrated for supply chains. [PROV](https://www.w3.org/TR/prov-dm/) · [OpenLineage](https://openlineage.io/docs/spec/facets/job-facets/lineage/) · [CycloneDX](https://cyclonedx.org/use-cases/compositions-dependencies) · [EU Article 18](https://eur-lex.europa.eu/eli/reg/2002/178/2022-07-01/gle) · [FDA §7.42](https://www.ecfr.gov/current/title-21/chapter-I/subchapter-A/part-7/subpart-C/section-7.42) · [Pennekamp et al.](https://www.comsys.rwth-aachen.de/publication/2020/2020_pennekamp_private-multi-hop-accountability-for/2020_pennekamp_private-multi-hop-accountability-for.pdf)
- **ACDP and agent coordination.** ACDP already has signed lineage, visibility restrictions and a changes feed with optional webhook hints. An intermediary can watch a private input and retract or replace its own artifact so customers only watch that intermediary. The reviewed RFCs leave the holder's enforcement policy to the holder and define no interoperable receipt for downstream enforcement or unknown coverage. A2A status concerns task execution, and ACDP's A2A binding leaves per-task reliance and recall fan-out out of scope. ACDP cites Seam's recall conformance work. Seam's handling of enforcement acknowledgements remains unverified here. [ACDP context body](https://github.com/agentcontextdistributionprotocol/agentcontextdistributionprotocol/blob/main/rfcs/RFC-ACDP-0002-context-body.md) · [Recall feed](https://github.com/agentcontextdistributionprotocol/agentcontextdistributionprotocol/blob/main/rfcs/RFC-ACDP-0018-retraction-recall.md) · [A2A binding](https://github.com/agentcontextdistributionprotocol/agentcontextdistributionprotocol/blob/main/rfcs/RFC-ACDP-0022-a2a-artifact-provenance.md) · [A2A](https://a2a-protocol.org/latest/specification/)

The narrow interoperability question is how to attest that a specific correction was enforced over a stated coverage boundary, including queued publication, without revealing the downstream graph. A silently missing dependency makes selective containment unverifiable from protocol records alone. The silent-gap pair changes which work is affected while keeping the visible trace identical. A broader hold can cover that uncertainty if the scope is enforceable.

## Offline comparison

The five organizations shared only direct contacts. Two runtime choices swapped which export depended on the corrected input. This was a scripted comparison with reliable one-hop rounds and no repair during observation. It ran the existing Recall gateway and a small distributed tracking baseline with guards and aggregate acknowledgements. The latter used ordinary dependency tracking and a conservative hold for admitted gaps. No ACDP service was run. [Predeclared protocol](PROTOCOL.md)

**Counts sum both routes per row.** A work item is a published artifact or a queued publication. The message column counts ten correction rounds. False all-clears count routes with an incorrect positive acknowledgement.

| Lineage | Method | Missed items | Unnecessary holds | Messages (distinct) | False all-clears |
|---|---|---:|---:|---:|---:|
| Complete | Scoped versions | 0 | 8 | 16 (16) | 0/2 |
| Complete | Global invalidation | 0 | 18 | 16 (16) | 0/2 |
| Complete | Distributed tracking | 0 | 0 | 10 (10) | 0/2 |
| Complete | Recall | 0 | 0 | 90 (13) | 0/2 |
| Observed, undeclared | Distributed tracking | 0 | 0 | 10 (10) | 0/2 |
| Observed, undeclared | Recall | 0 | 0 | 90 (13) | 0/2 |
| Admitted gap | Distributed tracking | 0 | 8 | 16 (16) | 0/2 |
| Admitted gap | Recall | 8 | 0 | 38 (4) | 0/2 |
| Silent gap | Distributed tracking | 8 | 0 | 4 (4) | 2/2 |
| Silent gap | Recall | 8 | 0 | 38 (4) | 2/2 |

Scoped and global results were identical across all four lineage conditions. Scoped versions assumed every potentially external task was already in the integration scope. With an admitted gap neither selective method issued an all-clear. Distributed tracking quarantined both candidate branches and reported `unknown`. Recall reported `received`, left five stale artifacts available and allowed three stale queued publications in its probes. The same five artifacts and three queued publications escaped both selective arms with silent gaps.

No arm sent a forbidden identity, handle or raw evidence canary. Recall did transmit gap flags, and the source could distinguish the two complete routes by acknowledgement timing. Zero payload hits establish only the tested disclosure property. Recall sent 96 setup messages per pair against 8 for each reference arm, including its commitments and receipts. Its ten-round correction count includes retries while work remained held. The baseline assumes reliable delivery and omits protocol handshakes. These are message counts for this schedule.

## Decision

**Use existing change feeds and local dependency tracking. Avoid a separate Recall mechanism.** Track runtime reads and fence publication with local revisions. For admitted gaps, a conservative quarantine improves coverage at the cost of unnecessary holds. For silent gaps, even a signed acknowledgement can be false against the actual state. The defensible contribution is a possible interoperability profile for coverage-scoped enforcement acknowledgements with an explicit `unknown`, layered on ACDP where needed. The experiment supports distinguishing a receipt from an enforcement claim with stated coverage. It establishes neither demand for the profile nor novelty of its mechanisms.

Reproduce with `python3 -B -m recall.federated_containment.replay` from the repo root. [Runner](replay.py) · [Raw results](RESULTS.json)
