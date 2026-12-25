"""Final-only paired statistical aggregation, frozen SPEC §§8–9/A22/P08."""
from collections import Counter, defaultdict
import csv
import gzip
import json
from math import fsum
from pathlib import Path

from .aggregation import metrics
from .statistics import cell_key, contrast_counts, estimate, holm


def paired_results(counts_by_seed,manifest):
    if set(counts_by_seed)!=set(manifest['replication_seeds']):
        raise ValueError('all and only frozen seeds required before inference')
    expected={cell_key(c) for c in manifest['cells']}
    vectors=[[] for _ in manifest['primary_contrasts']]
    for seed in manifest['replication_seeds']:
        if set(counts_by_seed[seed])!=expected:
            raise ValueError('all and only frozen cells required before inference')
        for index,value in enumerate(contrast_counts(counts_by_seed[seed],manifest['primary_contrasts'])):
            vectors[index].append(value)
    results=[dict(id=index+1,**c,**estimate(v)) for index,(c,v) in enumerate(zip(manifest['primary_contrasts'],vectors,strict=True))]
    for row,p in zip(results,holm([r['p_raw'] for r in results]),strict=True):
        row.update(p_holm=p,reject_joint_holm_05=p<=.05)
    return results


def report(output):
    from .campaign import allocated,connect,decode_summary,digest,verify,LIMIT
    output=Path(output)
    manifest=verify(output)
    db=connect(output)
    if db.execute('SELECT COUNT(*) FROM runs').fetchone()[0]!=8000:
        raise RuntimeError('no interim inference: exactly 8000 completed runs required')
    values=defaultdict(lambda:defaultdict(list))
    sums=defaultdict(Counter)
    events=defaultdict(lambda:defaultdict(Counter))
    runs=defaultdict(Counter);recovery=defaultdict(Counter)
    by_seed={s:{} for s in manifest['replication_seeds']}
    expected_keys={(s,c) for s in manifest['replication_seeds'] for c in range(80)}
    seen=set();pairing=defaultdict(set)
    execution_seconds=0;peak_worker=0;total_gzip=0
    for seed,index,relative,checksum,payload,draw_hash,seconds,stored_bytes,peak_rss in db.execute(
        'SELECT seed,cell,path,sha256,metrics,draw_sha256,seconds,stored_bytes,peak_rss FROM runs ORDER BY seed,cell'):
        if (seed,index) not in expected_keys or (seed,index) in seen:
            raise RuntimeError('unexpected or duplicate registered key')
        seen.add((seed,index))
        if len(seen)%80==0:
            from .pilot import memory_usage
            import os
            if max(memory_usage(os.getpid()))>=LIMIT:
                raise RuntimeError('analysis memory ceiling reached; evidence preserved')
        if digest(output/relative)!=checksum:
            raise RuntimeError('evidence checksum changed before final inference')
        summary=decode_summary(payload)
        assert summary['audit']['complete_footer_and_accounting_audit']
        assert summary['audit']['draw_sha256']==draw_hash
        pairing[seed].add(draw_hash)
        execution_seconds+=seconds;peak_worker=max(peak_worker,peak_rss);total_gzip+=stored_bytes
        c=summary['primary']['counts']
        by_seed[seed][cell_key(manifest['cells'][index])]=(c['successes'],c['offers'])
        for name in ('full','transient','primary'):
            w=summary[name];key=(index,name)
            sums[key].update(w['counts'])
            for metric,value in w['metrics'].items():
                if isinstance(value,(int,float)):
                    values[key][metric].append(value)
            for metric,value in w['metrics']['organization_profit_distribution'].items():
                if value is not None:
                    values[key]['organization_profit_'+metric].append(value)
            for label,counts in w['event_conditioned'].items():
                events[key][label].update(counts)
            runs[key].update(w['refusal_run_histogram'])
            recovery[key].update(w['recovery_histogram'])
    assert seen==expected_keys
    assert all(len(v)==1 for v in pairing.values()) and len({next(iter(v)) for v in pairing.values()})==100
    results=paired_results(by_seed,manifest)
    analysis=output/'analysis'
    analysis.mkdir(exist_ok=True)
    from .pilot import write_json
    write_json(analysis/'primary_contrasts.json',results)
    with (analysis/'primary_contrasts.csv').open('w',newline='') as handle:
        fields=['id','family','terms','n','mean','sd','se','ci95_lower_pointwise','ci95_upper_pointwise',
                'p_raw','p_holm','reject_joint_holm_05','nonestimable_reason']
        writer=csv.DictWriter(handle,fieldnames=fields);writer.writeheader()
        for r in results:
            row={k:v for k,v in r.items() if k not in ('ci95_pointwise',)}
            row['terms']=json.dumps(row['terms'],separators=(',',':'))
            row['ci95_lower_pointwise'],row['ci95_upper_pointwise']=r['ci95_pointwise']
            writer.writerow(row)
    cellrows=[]
    for (index,name),metric_values in sorted(values.items()):
        cell=manifest['cells'][index]
        pooled=metrics(sums[index,name])
        # Include undefined conditional metrics as NA, not dropped rows.
        names=set(metric_values)|set(pooled)
        for metric in sorted(names):
            observations=metric_values.get(metric,[])
            stats=estimate(observations) if observations else dict(n=0,mean=None,sd=None,ci95_pointwise=[None,None])
            cellrows.append(dict(cell=index,window=name,**cell,metric=metric,n_defined_replications=stats['n'],
                mean=stats['mean'],sd=stats['sd'],ci95_lower_pointwise=stats['ci95_pointwise'][0],
                ci95_upper_pointwise=stats['ci95_pointwise'][1],pooled_value=pooled.get(metric),
                descriptive_only=True))
    with (analysis/'all_cells_all_windows.csv').open('w',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(cellrows[0]));writer.writeheader();writer.writerows(cellrows)
    descriptive=[]
    for i in range(1,6):
        for e in (0,.05):
            vector=[(by_seed[s][(f'C{i}',.25,0,True,e)][0]-by_seed[s][(f'C{i}',.25,0,False,e)][0])/8000
                    for s in manifest['replication_seeds']]
            stats=estimate(vector)
            descriptive.append(dict(institution=f'C{i}',epsilon=e,migration=.25,turnover=0,
                contrast='Q(Z=1)-Q(Z=0)',**{k:v for k,v in stats.items() if k not in ('p_raw','nonestimable_reason')},
                descriptive_no_primary_multiplicity_claim=True))
    write_json(analysis/'direct_availability_descriptive.json',descriptive)
    diagnostic_rows={}
    for key,counts in sums.items():
        index,name=key
        diagnostic_rows[f'{index:02d}:{name}']=dict(cell=manifest['cells'][index],counts=dict(counts),
            event_conditioned={label:dict(counts=dict(c),funding_rate=c['funded']/c['offers'] if c['offers'] else None,
                success_per_exposed_offer=c['successes']/c['offers'] if c['offers'] else None,
                harm_per_exposed_offer=c['harm']/c['offers'] if c['offers'] else None) for label,c in events[key].items()},
            refusal_run_histogram=dict(runs[key]),recovery_histogram=dict(recovery[key]))
    with gzip.open(analysis/'event_diagnostics.json.gz','wt') as handle:
        json.dump(diagnostic_rows,handle,sort_keys=True,separators=(',',':'),allow_nan=False)
    failures=db.execute('SELECT time,seed,cell,reason FROM failures').fetchall()
    db.close()
    summary=dict(primary_complete=True,full_experiment_complete=False,secondary_executed=False,
        replications=100,cells=80,runs=8000,full_offered_opportunities=80000000,
        primary_offered_opportunities=64000000,transient_offered_opportunities=16000000,
        namespace='production',joint_primary_tests=26,pointwise_intervals_not_simultaneous=True,
        completed_stream_audits=8000,all_paired_uniform_fingerprints_verified=True,
        independently_seeded_fingerprints=100,production_gzip_bytes=total_gzip,
        summed_run_and_audit_seconds=execution_seconds,peak_worker_rss_bytes=peak_worker,
        failure_records=failures,manifest_sha256=digest(output/'frozen_manifest.json'),
        unsupported_secondary=['organizational reset optimizer','simultaneous all-worker replacement pulse'],
        secondary_scope_unchanged=True)
    write_json(analysis/'completion.json',summary)
    lines=['# Frozen primary production results','',
        '**Primary campaign complete; full experiment incomplete.** All 8,000 registered primary runs completed. '
        'Every predeclared secondary analysis remains deferred to a separate campaign. No protocol, seed, '
        'window, horizon, or condition was selected or modified using production outcomes.','',
        '## Design and validation','',
        '100 paired replications (production seeds 0–99), 80 cells, O20/A2/M2, T500, H3, δ=.95. '
        'Primary rounds 101–500; transient 1–100 and full 1–500 also retained. '
        'There are 80 million full-run offers and 64 million post-transient offers. '
        'All 8,000 complete transcripts passed footer/CRC, keyed-event and accounting audits; '
        'all 80 conditions share their five-uniform fingerprint within each replication, '
        'and the 100 seed fingerprints differ. Independent analytical aggregation, all 26 contrast '
        'fixtures, Student-t and Holm tests passed before launch. No interim inference was produced.','',
        'Inference uses one paired difference per replication, sample SD, df=99 Student-t intervals and '
        'two-sided tests. Intervals are **95% pointwise, not simultaneous**. '
        'Holm correction is applied once across all 26 tests. Zero-variance tests retain conservative '
        'p=1 and an explicit reason; a collapsed interval is not evidence that its t test is estimable. '
        'Intervals describe model simulation randomness, not uncertainty about real markets. '
        'The t density and df convention follow the '
        '[NIST distribution reference](https://www.itl.nist.gov/div898/handbook/eda/section3/eda3664.htm).','',
        '## All 26 primary contrasts','',
        'Terms are `[coefficient, institution, r, Z, epsilon]`, always at μ=.25. '
        'The machine-readable JSON/CSV retain all exact terms, SDs, SEs and reasons.','',
        '| ID | Family | Terms | Mean | SD | 95% pointwise CI | Raw p | Joint Holm p | Reject .05 | Note |',
        '|---:|---|---|---:|---:|---|---:|---:|---|---|']
    for row in results:
        lo,hi=row['ci95_pointwise']
        lines.append(f"| {row['id']} | {row['family']} | `{json.dumps(row['terms'],separators=(',',':'))}` | "
          f"{row['mean']:.8g} | {row['sd']:.8g} | [{lo:.8g}, {hi:.8g}] | {row['p_raw']:.6g} | {row['p_holm']:.6g} | "
          f"{row['reject_joint_holm_05']} | {row['nonestimable_reason'] or ''} |")
    lines+=['','## Complete 80-cell post-transient table','',
        'Means over the 100 replications; welfare, harm, evasion, voluntary and involuntary changes '
        'are per offered opportunity. These cell summaries are descriptive, without primary familywise claims. '
        'Full-run/transient counterparts, pointwise cell intervals, conditional denominators, profits, '
        'buyer surplus, signal MSE and normalized efficiency are in `analysis/all_cells_all_windows.csv`.','',
        '| Cell | C | μ | r | Z | ε | Q | Welfare | Buyer harm | Evasion | Voluntary | Involuntary |',
        '|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for index,cell in enumerate(manifest['cells']):
        v=values[index,'primary']
        av=lambda k:fsum(v[k])/len(v[k])
        lines.append(f"| {index} | {cell['institution']} | {cell['migration']} | {cell['involuntary_replacement']} | "
            f"{int(cell['voluntary_replacement_enabled'])} | {cell['experimentation']} | {av('Q'):.8g} | "
            f"{av('welfare_per_offer'):.8g} | {av('buyer_harm'):.8g} | {av('evasion_per_offer'):.8g} | "
            f"{av('voluntary_per_offer'):.8g} | {av('involuntary_per_offer'):.8g} |")
    lines+=['','## Interpretation limits and deliverables','',
        'All null, negative, positive, and nonestimable results remain in the tables. No event-conditioned '
        'reset/migration subgroup is interpreted causally. Voluntary evasion is distinct from forced turnover. '
        'C4 versus C3 also changes worker pooling; the required single-worker secondary is deferred. '
        'Required §10 sweeps and pulse windows are intact; organizational reset and simultaneous pulse '
        'functionality still need validation. Primary completion supplies no claim of full experimental completion.','',
        '`analysis/direct_availability_descriptive.json` gives all ten r=0 voluntary-availability '
        'differences with descriptive pointwise intervals. `analysis/event_diagnostics.json.gz` retains '
        'exposure denominators, newcomer access, recovery/censoring and refusal histograms. '
        '`campaign.sqlite` retains every replication/window, all 20 organizations and audit checksums. '
        '`events/` is the lossless compressed evidence archive; no redundant final-history copies are stored. '
        'Analysis timing conventions are frozen in `source_snapshot/ANALYSIS_CONVENTIONS.md`.','',
        f"Compressed production streams: {total_gzip/1024**2:.2f} MiB. Summed execution and audit time: "
        f"{execution_seconds/3600:.2f} hours; peak worker RSS {peak_worker/1024**2:.1f} MiB. "
        f"Failure records: {len(failures)} (all retained in completion.json). "
        'Resource progress and controller peaks are in progress.json; storage/memory ceilings are 2 GiB.']
    (output/'REPORT.md').write_text('\n'.join(lines)+'\n')
    summary['allocated_campaign_bytes']=allocated(output)
    if summary['allocated_campaign_bytes']>=LIMIT:
        raise RuntimeError('final artifacts exceed storage ceiling')
    write_json(analysis/'completion.json',summary)
