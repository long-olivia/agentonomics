"""Read-only report for paired registered scaling/storage benchmarks."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median

from .pilot import write_json
from .streaming import read_header


def report(directory):
    directory = Path(directory).resolve()
    manifest = json.loads((directory / "manifest.json").read_text())
    summary = json.loads((directory / "summary.json").read_text())
    records = [json.loads(line) for line in (directory / "jobs.jsonl").read_text().splitlines()]
    paired = defaultdict(dict)
    groups = defaultdict(list)
    for row in records:
        if row["status"] == "complete":
            paired[row["job"]["id"].split("-")[0]][row["job"]["mode"]] = row
    complete = [rows for rows in paired.values() if set(rows) == {"reference", "optimized", "stream"}]
    for rows in complete:
        probe = rows["reference"]["job"]["probe"]
        groups[probe["institution"], probe["horizon"], probe["organizations"], probe["rounds"]].append(rows)
    refs, optimized, streamed = ([rows[key] for rows in complete] for key in ("reference", "optimized", "stream"))
    discrepancies = max((row["max_abs_diagnostic_error"] for row in optimized + streamed), default=0)
    lines = ["# Bellman and storage optimization benchmark", "",
             "Original `planning.py`, `runner.py`, and the independent exhaustive ledger/Fraction solver remain references. "
             "No economic assumptions, horizons, conditions, or proposed sample sizes changed. No production experiment ran.", "",
             "## Design and validation", "",
             f"- Completed paired probes: **{len(complete)}/72**; completed executions: **{summary['completed']}/{summary['planned']}**. "
             "These are the exact existing registered scaling entries: C2/C5, O=2/20, T=20/50, H=1/3/5, "
             "three pilot seeds, μ=.25, r=.1, voluntary replacement enabled, ε=.05; other economic settings unchanged.",
             f"- Initial preflight: `{(directory/'preflight.txt').read_text().strip().splitlines()[-1]}`. "
             f"Final streaming-validation preflight: `{(directory/'preflight-stream-validation.txt').read_text().strip().splitlines()[-1]}`.",
             "- After the initial 216 executions, adversarial checkpoint tests identified missing exact "
             "retired-ID and transaction-ID reuse guards in the streaming draft. These guards were restored "
             "and all 72 streaming cases were remeasured. The final paired tables use these latest rows; "
             "earlier measurements remain in the raw log. Every refreshed compressed transcript was byte-identical "
             "to its first version. No valid registered trajectory or economic setting changed.",
             f"- Each original run matched its saved mandatory-pilot outcome digest. Optimized values and actions "
             f"were checked against that original on every realized opportunity. Maximum absolute diagnostic "
             f"difference: **{discrepancies:.3g}**, against the approved 1e-10 tolerance.",
             "- Zero categorical action, realized-path, or final-archive disagreements occurred in completed probes. "
             "Full stream decode reconstructs the exact optimized opportunity records, including diagnostic "
             "float64 bit patterns; reconstructed archives agree with the original. Small tests additionally "
             "compare the independent exhaustive solver, feedback-error sensitivity, eviction, and corruption detection.",
             f"- Summed timed benchmark phases: {summary['elapsed_seconds']:.2f} seconds "
             "(excluding the code-review interval between phases). "
             f"Peak sampled controller+worker RSS: {summary['aggregate_peak_rss_bytes']/1024**2:.1f} MiB; "
             f"physical footprint: {summary['aggregate_peak_footprint_bytes']/1024**2:.1f} MiB. "
             "The prior 20-minute/2-GiB safety guard was retained. Each mode ran in a fresh process, serially.",
             f"- Incomplete jobs: `{summary['incomplete']}`; stop reason: `{summary['stop_reason']}`.", "",
             "## Mathematically equivalent reductions", "",
             "| Institution | Retained planning state | Variables integrated out |",
             "| --- | --- | --- |",
             "| C1 | Empty tuple | Histories, worker phase, migration and turnover; none changes the fixed prior |",
             "| C2 | Each current agent's per-market counts and location, in cyclic schedule order | Organizational counts and identity labels |",
             "| C3 | Current-agent total counts in cyclic schedule order | Market distribution, locations, organizational counts |",
             "| C4 | Organizational success/failure totals, including retired agents | Agent histories, labels, locations and worker phase |",
             "| C5 | Organization totals and scheduled current-agent totals | Market distribution and locations; weights 0/1 reduce to C4/C3 |", "",
             "All omitted variables are irrelevant under the approved identical-payoff, independent-opportunity "
             "model. Actual migration, turnover, IDs, and all evidence are still generated/logged. Only the "
             "planning projection is reduced. Cyclic worker rotation removes redundant phase labels. In "
             "portable conditions migration integrates to probability one; forced-reset branches remain when "
             "they affect agent scores. Identical successors are merged. Report continuations are computed "
             "once per reported outcome and reused for both actual service choices.", "",
             "Flat integer tuple keys eliminate nested dataclass hashing/validation and repeated portable "
             "aggregation inside nodes. A 32,768-entry LRU replaces unbounded memoization. Eviction recomputes "
             "the same values; it does not truncate the horizon or approximate probabilities. The cache limit "
             "is an entry bound, not a universal byte bound for arbitrary topologies/count magnitudes.", "",
             "## Paired performance", "",
             "Means use the three prescribed seeds, without exclusion. Core reference/optimized timing excludes "
             "legacy JSON serialization. Stream timing includes direct compressed I/O. End-to-end reference "
             "timing includes legacy serialization/compression/write. Audits are outside these timers. Worker "
             "RSS below is the OS high-water snapshot at the end of timed execution; parent monitoring also "
             "covers subsequent audit and process teardown. No profiler/state-retention instrumentation was "
             "used in either mode, unlike the previous feasibility pilot.", "",
             "| Inst | H | O | T | n | Ref core s | Opt core s | Core speedup | Stream s | Ref end-to-end / stream | Ref RSS MiB | Stream RSS MiB |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    aggregates = []
    for key, rows in sorted(groups.items()):
        average = lambda mode, field: mean(item[mode][field] for item in rows)
        ref, opt, stream = average("reference", "core_seconds"), average("optimized", "core_seconds"), average("stream", "core_seconds")
        memory_ref = max(item["reference"]["execution_peak_rss_bytes"] for item in rows)
        memory_stream = max(item["stream"]["execution_peak_rss_bytes"] for item in rows)
        entry = {"institution": key[0], "horizon": key[1], "organizations": key[2], "rounds": key[3],
                 "n": len(rows), "reference_seconds": ref, "optimized_seconds": opt,
                 "stream_seconds": stream, "core_speedup": ref/opt,
                 "end_to_end_speedup": average("reference", "end_to_end_seconds")/stream,
                 "reference_rss_bytes": memory_ref, "stream_rss_bytes": memory_stream,
                 "memory_reduction": 1-memory_stream/memory_ref}
        aggregates.append(entry)
        lines.append(f"| {key[0]} | {key[1]} | {key[2]} | {key[3]} | {len(rows)} | {ref:.5f} | {opt:.5f} | "
                     f"{ref/opt:.2f}× | {stream:.5f} | {entry['end_to_end_speedup']:.2f}× | "
                     f"{memory_ref/1024**2:.1f} | {memory_stream/1024**2:.1f} |")
    regressions = [entry for entry in aggregates if entry["core_speedup"] < 1]
    lines += ["", f"**Performance regressions are retained:** {len(regressions)} grouped configurations have "
              "core speedup below 1. Cheap H1 work can be dominated by canonicalization and unchanged "
              "realized-ledger overhead. Small-run timing noise and process startup also limit conclusions; "
              "no claim of uniform speedup is made.", "",
              "### Largest recording/population probes: cache and expansion counts", "",
              "| Inst | H | Ref mean misses | Opt mean misses | Opt max entries | Opt mean evictions |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    if regressions:
        details = "; ".join(f"{r['institution']}/H{r['horizon']}/O{r['organizations']}/T{r['rounds']}: "
                            f"{r['optimized_seconds']:.6f} vs {r['reference_seconds']:.6f} s "
                            f"({100*(r['optimized_seconds']/r['reference_seconds']-1):.2f}% slower)" for r in regressions)
        # Place this before the next table rather than inserting non-table lines into it.
        index = lines.index("### Largest recording/population probes: cache and expansion counts")
        lines[index:index] = [details + ".", ""]
    for key, rows in sorted(groups.items()):
        if key[2:] != (20, 50):
            continue
        lines.append(f"| {key[0]} | {key[1]} | {mean(item['reference']['cache']['misses'] for item in rows):.0f} | "
                     f"{mean(item['optimized']['cache']['misses'] for item in rows):.0f} | "
                     f"{max(item['optimized']['cache']['currsize'] for item in rows)} | "
                     f"{mean(item['optimized']['cache']['misses']-item['optimized']['cache']['currsize'] for item in rows):.0f} |")

    lines += ["", "## Lossless storage format and retained information", "",
              "`streaming.py` writes gzip directly as opportunities execute. A private live index retains only "
              "current workers, active-ID per-market counts, organization totals, at most one pending "
              "report per organization, and exact used-ID membership indexes. ID indexes grow with aliases "
              "and funded transactions; this is not a claim of strictly constant RAM for arbitrary run lengths. "
              "It never retains complete growing quality-report rows or the opportunity-log list. "
              "All actual funded and refused opportunities remain records. Past evidence is the "
              "compressed stream, not a second serialized final archive.", "",
              "The two-byte flags encode actual migration, turnover, voluntary replacement, funding, actual "
              "delivery, reported feedback, evasion label, and planned delivery/None. A migration adds an "
              "actual destination varint. Three optional diagnostic values are stored as full little-endian "
              "IEEE float64; None and signed zero remain distinguishable. No float rounding, quantization, "
              "event sampling, selective suppression, or burn-in deletion occurs.", "",
              "| Original information | Lossless representation / reconstruction |",
              "| --- | --- |",
              "| Conditions, economic/scoring settings, policy, topology, seed, generator version | Once in header |",
              "| Initial state | Keyed-empty recipe for primary runs; otherwise externally supplied initial checkpoint once |",
              "| Opportunity keys and round boundaries | Header schedule, initial round, and record ordinal; every opportunity retained |",
              "| Actual actions and reported feedback | Explicit record bits, including refusals and separate actual/report bits |",
              "| Policy value and two gaps | Optional float64 payloads, without reduced precision |",
              "| Raw random uniforms | Exact original event-keyed generator from header/key; decoder checks recorded gates |",
              "| Agent aliases and transaction IDs | Original opaque identifier recipe plus initial state and replacement flags |",
              "| Buyer-visible identities, scores and counts | Commit-index reconstruction using retained reported evidence and original scope/formula |",
              "| Payoffs, resource costs, buyer harm, welfare, event order | Original Stage 1 kernel and recorded actions |",
              "| Retired identities and archived quality evidence | Replay of ordered identity/report events; optional explicit Stage 2 archive materialization |", "",
              "A footer stores record count and SHA-256 over header+records; gzip also supplies its CRC. "
              "Unknown schemas/generators, truncated records, conflicting random gates, wrong destinations, "
              "and checksum/count mismatches are rejected. Fully consume audit iterators to validate the "
              "footer. Planner execution is not needed to decode, analyze, or rebuild the archive. "
              "The private live index accepts no arbitrary external transaction-ingestion API: canonical "
              "scheduled keys occur once in sequence; duplicate/reordered rows are rejected on audit. "
              "Exact used-agent and used-transaction indexes also reject reuse of labels from arbitrary "
              "preexisting checkpoints, rather than assuming hash uniqueness. The "
              "general-purpose Stage 2 duplicate-report ledger remains unchanged as a reference.", "",
              "Nonempty externally supplied checkpoints are embedded once because their earlier evidence "
              "may not exist in another stream. Primary runs start empty and have no checkpoint/archive "
              "duplication. Cross-file parent-linked checkpoint deduplication is not implemented. Old pilot "
              "and reference benchmark archives are retained as validation evidence, not copied into each "
              "production run.", "",
              "## Storage normalized per million opportunities", "",
              "**No million-opportunity simulation was run.** Figures below normalize the largest registered "
              "1,000-opportunity runs (O20,T50). Each number includes a standalone header/footer; its per-event "
              "contribution becomes smaller in longer runs. The three fixed seeds are averaged.", "",
              "| Inst | H | Legacy gzip MiB / million | Compact gzip MiB / million | Reduction |",
              "| --- | ---: | ---: | ---: | ---: |"]
    large_rates = []
    for key, rows in sorted(groups.items()):
        if key[2:] != (20, 50):
            continue
        legacy = mean(item["reference"]["stored_bytes"]/item["reference"]["opportunities"] for item in rows)
        compact = mean(item["stream"]["stored_bytes"]/item["stream"]["opportunities"] for item in rows)
        large_rates.extend(item["stream"]["stored_bytes"]/item["stream"]["opportunities"] for item in rows)
        lines.append(f"| {key[0]} | {key[1]} | {legacy*1e6/1024**2:.3f} | {compact*1e6/1024**2:.3f} | {1-compact/legacy:.2%} |")
    if streamed:
        all_rates = [row["stored_bytes"]/row["opportunities"] for row in streamed]
        lines += ["", f"Across all 72 sizes, complete-file rates ranged from {min(all_rates):.3f} to "
                  f"{max(all_rates):.3f} bytes/opportunity. Small 40-record files have substantial header "
                  "overhead; they are not used as if that overhead repeated per event in production."]

    proposals = {}
    if large_rates:
        nominal, conservative = median(large_rates), max(large_rates)
        projected = conservative * 80_000_000
        largest = next(row for row in streamed if row["job"]["probe"]["organizations"] == 20)
        header = read_header(directory/"jobs"/largest["job"]["id"]/"events.agn.gz")
        header.update({"namespace": "production", "replication": 99, "rounds": 500})
        header["settings"].update({"horizon": 3, "migration": .25, "involuntary_replacement": .1,
                                   "voluntary_replacement_enabled": False, "experimentation": .05})
        header_bytes = len(json.dumps(header,sort_keys=True,separators=(",", ":")).encode())
        raw_ceiling = 22.5 * 80_000_000 + (header_bytes + 50) * 8000
        proposals = {"status": "proposal_not_executed_or_frozen", "candidate_primary_runs": 8000,
                     "candidate_primary_opportunities": 80_000_000, "storage_limit_bytes": 2*1024**3,
                     "metadata_reserve_bytes": 64*1024**2, "data_quota_bytes": 2*1024**3-64*1024**2,
                     "median_measured_bytes_per_opportunity": nominal, "maximum_large_probe_bytes_per_opportunity": conservative,
                     "projected_primary_compact_bytes_median_rate": nominal*80_000_000,
                     "projected_primary_compact_bytes_maximum_rate": projected,
                     "primary_uncompressed_record_plus_header_ceiling": raw_ceiling,
                     "conditional_234m_opportunities_at_maximum_rate": conservative*234_000_000,
                     "retain_all_evidence": True, "float64": True, "cache_capacity": 32768,
                     "compression": "gzip level 9", "production_executed": False}
        lines += ["", "## Proposed production storage configuration under 2 GiB", "",
                  "This is a computational proposal using the existing **unfrozen** primary candidate: "
                  "100 replications × 80 cells × 20 organizations × 500 rounds = 80 million opportunities. "
                  "No horizon, condition, sample count, or economic assumption is reduced.", "",
                  "- One gzip-level-9 compact stream per run, with full float64 diagnostics and every "
                  "funded/refused opportunity. Keep source, decoder, schema, generator, environment, checksums "
                  "and campaign manifest once, in a reserved **64 MiB** metadata/filesystem allowance. "
                  "A 4-KiB allocation unit can waste at most about 31.25 MiB across 8,000 files; verify "
                  "actual allocation-unit size and include that slack rather than equating logical bytes with disk use.",
                  "- Share a serial `StorageBudget(limit_bytes=2*1024**3-64*1024**2)` across output files, "
                  "initializing used_bytes from existing campaign files on restart. A 64 KiB compressor-close "
                  "reserve is protected. Exceeding the quota stops explicitly and retains a marked incomplete "
                  "file; it never discards fields/events, changes sample size, or pretends the run completed. "
                  "Concurrent writers require controller-assigned disjoint quotas, not independent 2-GiB allowances.",
                  f"- At the median and maximum large-probe rates, primary data project to "
                  f"**{nominal*80_000_000/1024**3:.3f}–{projected/1024**3:.3f} GiB**, plus the 64 MiB reserve. "
                  "These are measured-rate scenarios, not a guarantee that future entropy repeats.",
                  f"- A structural check independent of observed compression gives **{raw_ceiling/1024**3:.3f} GiB** "
                  "of primary raw records plus headers: two-byte flags, at most two diagnostics when Z=0 "
                  "and three when Z=1, each float64, and at most one destination byte in the half of primary "
                  "cells with nonzero migration. This assumes the canonical O20/M2 primary layout, keyed-empty "
                  "initial states, and all 500 rounds retained. Gzip overhead and metadata still count toward "
                  "the hard runtime byte budget; no compression claim bypasses that guard.",
                  f"- For the earlier conditional 234-million-opportunity primary+secondary total, the maximum "
                  f"large-probe rate suggests {conservative*234_000_000/1024**3:.3f} GiB of data. This is **not "
                  "certified**: organizational-reset/pulse stresses and all secondary entropy distributions "
                  "remain unimplemented/unbenchmarked. Their required events must be added and validated, "
                  "not silently omitted. If that complete scope cannot fit, further lossless coding or an "
                  "explicit storage-budget revision is required; reducing the experiment is not an option.", ""]
    lines += ["## Limitations and remaining work", "",
              "The original archive runner is deliberately retained. Only the streaming API eliminates "
              "realized archive retention; requesting explicit full archive materialization still consumes "
              "history-proportional RAM. Source count indexes are private realized state; hypothetical "
              "planning receives only immutable statistics. Storage-budget accounting is serial, not "
              "multi-process transactional. Partial files are marked incomplete; automatic crash recovery "
              "and parent-linked checkpoint deduplication are not implemented. Organizational-reset and "
              "simultaneous all-worker-pulse stresses remain deferred. Compression at 500 rounds and full "
              "secondary settings is a projection, not a production execution. No sample sizes are frozen.", "",
              "## Artifacts", "",
              "- `manifest.json`, `preflight.txt`, `jobs.jsonl`, `summary.json`: fixed design, validation and raw measurements.",
              "- `references/*.json.gz`: original outcome archives, checked against the saved mandatory pilot.",
              "- `jobs/*-stream/events.agn.gz`: directly streamed, lossless compact transcripts.",
              "- `source_snapshot/`: initial benchmark source; `source_snapshot_validated/`: final streaming-validation revision, with hashes in the manifest.",
              "- `analysis.json` and `production_storage_proposal.json`: machine-readable aggregates and unfrozen storage proposal.", ""]
    write_json(directory/"analysis.json", {"groups": aggregates, "summary": summary,
                                           "maximum_diagnostic_difference": discrepancies,
                                           "performance_regressions": regressions,
                                           "storage_proposal": proposals,
                                           "analysis_source_sha256": sha256(Path(__file__).read_bytes()).hexdigest()})
    write_json(directory/"production_storage_proposal.json", proposals)
    (directory/"REPORT.md").write_text("\n".join(lines))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    report(parser.parse_args().directory)
