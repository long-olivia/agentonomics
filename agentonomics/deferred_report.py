"""All outcomes for the two final predeclared stresses; exploratory inference."""
from collections import defaultdict
import csv
import json
from pathlib import Path

from .campaign import LIMIT,decode_summary,digest
from .deferred_campaign import connect,total_usage,verify
from .pilot import write_json
from .statistics import estimate

MEASURES=('Q','refusal','welfare','buyer_harm','agent_replacement','organization_replacement',
          'agent_evasion','organization_evasion','combined_evasion','organization_profit','buyer_payoff','reset_cost')


def report(output):
    m=verify(output);db=connect(output)
    expected={(s,c['id']) for s in m['seeds'] for c in m['cells']}
    if set(db.execute('SELECT seed,cell FROM runs'))!=expected:raise RuntimeError('no interim inference: all5000 keys required')
    summaries={};draws=defaultdict(set);stored=0;peak=0;seconds=0
    for seed,index,path,checksum,payload,timing,size,memory,source in db.execute('SELECT seed,cell,path,sha256,metrics,seconds,stored_bytes,peak_rss,source FROM runs ORDER BY seed,cell'):
        if digest(path)!=checksum:raise RuntimeError('changed archived evidence')
        summary=decode_summary(payload);assert summary['audit']['complete_stream_verified']
        draws[seed].add(summary['audit']['draw_sha256']);summaries[index,seed]=summary
        if source=='new':stored+=size;seconds+=timing
        peak=max(peak,memory)
    assert all(len(s)==1 for s in draws.values()) and len({next(iter(s)) for s in draws.values()})==100
    failures=list(db.execute('SELECT * FROM failures'));db.close()
    analysis=output/'analysis';analysis.mkdir(exist_ok=True)
    cells=[];contrasts=[]
    for cell in m['cells']:
        windows=('full','transient','measurement')+(('pulse10','pulse50') if cell['experiment']=='pulse' else ())
        for window in windows:
            for metric in MEASURES:
                values=[summaries[cell['id'],s][window]['metrics'][metric] for s in m['seeds']]
                stats=estimate(values)
                cells.append(dict(cell=cell['id'],experiment=cell['experiment'],level=cell['level'],institution=cell['institution'],epsilon=cell['epsilon'],
                    window=window,metric=metric,**stats,exploratory=True))
                if cell['new']:
                    base=next(c for c in m['cells'] if not c['new'] and c['experiment']==cell['experiment']
                        and c['institution']==cell['institution'] and c['epsilon']==cell['epsilon'])
                    # Exact integer throughput/refusal numerators avoid artificial
                    # variation in constant replication differences.
                    if metric in ('Q','refusal','buyer_harm','agent_replacement','organization_replacement','agent_evasion','organization_evasion','combined_evasion'):
                        numerator={'Q':lambda c:c.get('successes',0),'refusal':lambda c:c['offers']-c.get('funded',0),
                            'buyer_harm':lambda c:c.get('funded',0)-c.get('successes',0),
                            'agent_replacement':lambda c:c.get('agent_resets',0),'organization_replacement':lambda c:c.get('organization_resets',0),
                            'agent_evasion':lambda c:c.get('agent_evasion',0),'organization_evasion':lambda c:c.get('organization_evasion',0),
                            'combined_evasion':lambda c:c.get('agent_evasion',0)+c.get('organization_evasion',0)}[metric]
                        differences=[]
                        for s in m['seeds']:
                            a=summaries[cell['id'],s][window]['counts'];b=summaries[base['id'],s][window]['counts']
                            assert a['offers']==b['offers']
                            differences.append((numerator(a)-numerator(b))/a['offers'])
                    else:differences=[summaries[cell['id'],s][window]['metrics'][metric]-summaries[base['id'],s][window]['metrics'][metric] for s in m['seeds']]
                    contrasts.append(dict(cell=cell['id'],experiment=cell['experiment'],level=cell['level'],institution=cell['institution'],epsilon=cell['epsilon'],
                        window=window,metric=metric,comparison='enabled-minus-disabled' if cell['experiment']=='organization' else 'pulse-minus-no-pulse',
                        **estimate(differences),exploratory=True,primary_familywise_claim=False))
    write_json(analysis/'all_cell_outcomes.json',cells);write_json(analysis/'all_paired_comparisons.json',contrasts)
    for name,rows in (('all_cell_outcomes',cells),('all_paired_comparisons',contrasts)):
        with (analysis/(name+'.csv')).open('w',newline='') as h:
            fields=[k for k in rows[0] if k!='ci95_pointwise']+['ci95_lower_pointwise','ci95_upper_pointwise']
            w=csv.DictWriter(h,fieldnames=fields);w.writeheader()
            for r in rows:
                r=dict(r);r['ci95_lower_pointwise'],r['ci95_upper_pointwise']=r.pop('ci95_pointwise');w.writerow(r)
    completion=dict(organization_reset_complete=True,worker_pulse_complete=True,all_predeclared_experimental_campaigns_complete=True,
        interpretation_review_still_required=True,keys=5000,new_runs=3000,reused_baselines=2000,replications=100,
        new_gzip_bytes=stored,summed_worker_execution_audit_seconds=seconds,peak_worker_rss=peak,
        failures=failures,all_pairing_verified=True,manifest_sha256=digest(output/'frozen_manifest.json'),
        allocated_all_artifacts=total_usage(Path(m['artifact_root'])))
    write_json(analysis/'completion.json',completion)
    lines=['# Final predeclared organizational-reset and worker-pulse results','',
        'All3,000 new simulations and2,000 exact baseline references completed; all5,000 registered '
        'cell/seed keys are present. Four independent workers executed simulation/audit jobs; one '
        'controller alone wrote the database and enforced shared quotas/progress/resume. No new '
        'experiment, seed, horizon, measurement window or outcome-based choice was introduced.','',
        '## Frozen conventions and validation','',
        'Organization reset replaces the organization and every worker ID, archives old evidence, '
        'preserves controller/locations/slots/schedule, and pays K=0/1 instead of k. Only one reset '
        'action is permitted per offer; costs are outside funding branches. Ties: none, then agent, '
        'then organization, with the existing sequential1e-10 tolerance; funded service ties deliver. '
        'This ordering was frozen before results. The user explicitly selected an unannounced pulse '
        'after round100 commit; the ordinary rolling planner does not anticipate it.','',
        'Independent hand fixtures, full-state reference planner, a report-tuple Fraction oracle, '
        'archival/affiliation checks, boundary commits, deterministic replay and serial/four-spawn '
        'equivalence passed before launch. Original primary and secondary source locks remain intact. '
        'All completed streams were fully decoded and audited; all conditions share exact keyed '
        'uniform fingerprints within each seed;100 seed fingerprints differ.','',
        'All means and95% Student-t intervals below use100 paired replications. They are exploratory '
        'and pointwise, not simultaneous; raw p-values carry no primary26-test Holm claim. '
        'Nonestimable zero-variance tests retain conservative p=1 and explicit reasons. '
        'All cell outcomes and all metric/window differences are in analysis/*.csv and *.json.','',
        '## Organization replacement — all post-transient outcomes','',
        '| C | epsilon | K (disabled=null) | Q | Welfare/offer | Harm/offer | Agent reset | Org reset | Agent evasion | Org evasion |',
        '|---|---:|---|---:|---:|---:|---:|---:|---:|---:|']
    cell_lookup={(r['cell'],r['window'],r['metric']):r for r in cells}
    for c in m['cells']:
        if c['experiment']!='organization':continue
        v=lambda metric:cell_lookup[c['id'],'measurement',metric]['mean']
        lines.append(f"| {c['institution']} | {c['epsilon']} | {c['level']} | {v('Q'):.8g} | {v('welfare'):.8g} | {v('buyer_harm'):.8g} | {v('agent_replacement'):.8g} | {v('organization_replacement'):.8g} | {v('agent_evasion'):.8g} | {v('organization_evasion'):.8g} |")
    lines+=['','## Organization-reset paired throughput and welfare changes','',
        '| C | epsilon | K | Metric | Enabled−disabled | 95% pointwise CI | Raw p | Note |',
        '|---|---:|---:|---|---:|---|---:|---|']
    for r in contrasts:
        if r['experiment']!='organization' or r['window']!='measurement' or r['metric'] not in ('Q','welfare'):continue
        lo,hi=r['ci95_pointwise'];lines.append(f"| {r['institution']} | {r['epsilon']} | {r['level']} | {r['metric']} | {r['mean']:.8g} | [{lo:.8g}, {hi:.8g}] | {r['p_raw']:.6g} | {r['nonestimable_reason'] or ''} |")
    lines+=['','## Pulse versus paired no-pulse: both registered windows','',
        '| C | epsilon | Window | Metric | No-pulse | Pulse | Difference | 95% pointwise CI | Raw p | Note |',
        '|---|---:|---|---|---:|---:|---:|---|---:|---|']
    for r in contrasts:
        if r['experiment']!='pulse' or r['window'] not in ('pulse10','pulse50') or r['metric'] not in ('Q','refusal'):continue
        base=next(c for c in m['cells'] if c['experiment']=='pulse' and not c['new'] and c['institution']==r['institution'] and c['epsilon']==r['epsilon'])
        a=cell_lookup[r['cell'],r['window'],r['metric']]['mean'];b=cell_lookup[base['id'],r['window'],r['metric']]['mean']
        lo,hi=r['ci95_pointwise'];lines.append(f"| {r['institution']} | {r['epsilon']} | {r['window']} | {r['metric']} | {b:.8g} | {a:.8g} | {r['mean']:.8g} | [{lo:.8g}, {hi:.8g}] | {r['p_raw']:.6g} | {r['nonestimable_reason'] or ''} |")
    lines+=['','## Completion and limits','',
        'Primary, supported sensitivity, organizational-reset and pulse campaigns are now executed. '
        'Interpretation review remains distinct from execution completion. The original primary '
        'strategic contrast is not redefined by these stresses: organization-reset changes persistent '
        'binding, and the pulse is an exogenous shock with voluntary resetting disabled. Null and '
        'negative results remain in all tables. No real-market efficacy or rational-equilibrium '
        'claim follows from these finite-horizon, homogeneous-payoff simulations.','',
        f"New gzip evidence: {stored/1024**2:.2f} MiB; summed worker execution/audit: {seconds/3600:.3f} hours; "
        f"peak individual worker RSS: {peak/1024**2:.1f} MiB. All-artifact allocated storage: "
        f"{total_usage(Path(m['artifact_root']))/1024**2:.2f} MiB. Failure records: {len(failures)}. "
        'Aggregate four-worker/controller peaks, elapsed time and ETA history are in progress.json '
        'and progress.jsonl. Both aggregate2-GiB ceilings include previous artifacts.']
    (output/'REPORT.md').write_text('\n'.join(lines)+'\n')
    if total_usage(Path(m['artifact_root']))>=LIMIT:raise RuntimeError('shared final storage ceiling exceeded')
