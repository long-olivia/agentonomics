"""Final-only descriptive secondary inference; never primary claims (§10)."""
from collections import Counter,defaultdict
import csv
import gzip
import json
from math import fsum
from pathlib import Path

from .campaign import LIMIT,decode_summary,digest
from .pilot import write_json
from .secondary import BASE,canonical,connect,key,parameters,usage,verify
from .secondary_aggregation import metrics
from .statistics import estimate

MEASURES=('Q','welfare_per_offer','buyer_harm','evasion_per_offer','voluntary_per_offer',
          'involuntary_per_offer','participation','organization_profit_per_offer','buyer_payoff_per_offer')


def descriptive(values):
    values=[v for v in values if v is not None]
    return estimate(values) if values else dict(n=0,mean=None,sd=None,ci95_pointwise=[None,None],p_raw=None,nonestimable_reason='undefined_denominator')


def write_csv(path,rows):
    rows=iter(rows)
    first=next(rows)
    with path.open('w',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(first));writer.writeheader();writer.writerow(first);writer.writerows(rows)


def report(output):
    m=verify(output);primary=Path(m['primary_path']);db=connect(output)
    expected={(seed,e['id']) for seed in m['seeds'] for e in m['configs']}
    actual=set(db.execute('SELECT seed,config FROM runs').fetchall())
    if actual!=expected:raise RuntimeError('no interim inference: all13400 unique keys required')
    analysis=output/'analysis';analysis.mkdir(exist_ok=True)
    config_metrics={};all_metric_rows={};pooled_diagnostics={};draws=defaultdict(set)
    new_bytes=0;new_seconds=0;peak=0;failures=db.execute('SELECT * FROM failures').fetchall()
    for entry in m['configs']:
        index=entry['id'];config=entry['config'];settings,economics,reputation=parameters(config)
        observations=defaultdict(lambda:defaultdict(list));totals=defaultdict(Counter)
        events=defaultdict(lambda:defaultdict(Counter));spells=defaultdict(Counter);recovery=defaultdict(Counter)
        seed_metrics={}
        for seed,path,checksum,payload,draw_hash,seconds,stored_bytes,peak_rss,source in db.execute(
            'SELECT seed,path,sha256,metrics,draw_sha256,seconds,stored_bytes,peak_rss,source FROM runs WHERE config=? ORDER BY seed',(index,)):
            if digest(path)!=checksum:raise RuntimeError('evidence changed before analysis')
            summary=decode_summary(payload)
            if not summary['audit']['complete_footer_and_accounting_audit']:raise RuntimeError('unaudited summary')
            draws[seed,config['A']].add(draw_hash)
            if source=='new':new_bytes+=stored_bytes;new_seconds+=seconds
            peak=max(peak,peak_rss)
            for window in ('full','transient','primary'):
                w=summary[window];c=w['counts']
                if source=='primary':
                    c=dict(c,reported_successes=c['successes'],flipped_reports=0)
                metric=metrics(c,economics)
                totals[window].update(c)
                for name,value in metric.items():observations[window][name].append(value)
                for name,value in w['metrics']['organization_profit_distribution'].items():observations[window]['organization_profit_'+name].append(value)
                for label,counts in w['event_conditioned'].items():events[window][label].update(counts)
                spells[window].update(w['refusal_run_histogram']);recovery[window].update(w['recovery_histogram'])
                if window=='primary':seed_metrics[seed]=metric
        if set(seed_metrics)!=set(m['seeds']):raise RuntimeError('incomplete replication set')
        config_metrics[index]=seed_metrics
        for window,obs in observations.items():
            pooled=metrics(totals[window],economics)
            all_metric_rows[index,window]=dict()
            for metric,vector in obs.items():
                s=descriptive(vector)
                all_metric_rows[index,window][metric]=dict(metric=metric,n_defined=s['n'],mean=s['mean'],sd=s['sd'],
                    ci95_lower_pointwise=s['ci95_pointwise'][0],ci95_upper_pointwise=s['ci95_pointwise'][1],pooled_value=pooled.get(metric),
                    conditional_mean_excludes_undefined=len([v for v in vector if v is None]))
            pooled_diagnostics[f'{index}:{window}']=dict(counts=dict(totals[window]),event_conditioned={label:dict(c) for label,c in events[window].items()},
                refusal_run_histogram=dict(spells[window]),recovery_histogram=dict(recovery[window]))
    if any(len(v)!=1 for v in draws.values()):raise RuntimeError('unpaired uniforms')
    assert all(len({next(iter(draws[s,a])) for s in m['seeds']})==100 for a in (1,2))
    db.close()
    def cell_rows():
        for panel in m['panels']:
            for window in ('full','transient','primary'):
                for metric,row in all_metric_rows[panel['config_id'],window].items():
                    yield dict(sweep=panel['sweep'],level=json.dumps(panel['level']),institution=panel['institution'],epsilon=panel['epsilon'],
                        config_id=panel['config_id'],reused_irrelevant_weight=panel['ignored_weight_override'],window=window,**row,exploratory=True)
    write_csv(analysis/'all_sweeps_all_windows.csv',cell_rows())
    lookup={key(e['config']):e['id'] for e in m['configs']}
    panel_lookup={(p['sweep'],json.dumps(p['level']),p['institution'],p['epsilon']):p['config_id'] for p in m['panels']}
    contrast_rows=[];change_rows=[];robustness=[]
    for panel in m['panels']:
        base_id=lookup[key(dict(BASE,institution=panel['institution'],epsilon=panel['epsilon']))]
        id=panel['config_id']
        for metric in MEASURES:
            vector=[config_metrics[id][s][metric]-config_metrics[base_id][s][metric] for s in m['seeds']]
            change_rows.append(dict(sweep=panel['sweep'],level=panel['level'],institution=panel['institution'],epsilon=panel['epsilon'],metric=metric,
                                   **estimate(vector),exploratory=True,confirmatory_familywise_claim=False))
    for sweep,levels in m['supported_sweeps'].items():
        for level in levels:
            for e in (0,.05):
                for high,low in (('C4','C3'),('C5','C3'),('C3','C2')):
                    a=panel_lookup[sweep,json.dumps(level),high,e];b=panel_lookup[sweep,json.dumps(level),low,e]
                    for metric in MEASURES:
                        # Q/harm/reset contrasts use integer counts divided by the
                        # common8000-offer denominator to preserve exact ties.
                        if metric in ('Q','buyer_harm','evasion_per_offer','voluntary_per_offer','involuntary_per_offer','participation'):
                            vectors=[(round(config_metrics[a][s][metric]*8000)-round(config_metrics[b][s][metric]*8000))/8000 for s in m['seeds']]
                        else:vectors=[config_metrics[a][s][metric]-config_metrics[b][s][metric] for s in m['seeds']]
                        stats=estimate(vectors)
                        contrast_rows.append(dict(sweep=sweep,level=level,epsilon=e,contrast=high+'-'+low,metric=metric,**stats,
                            exploratory=True,confirmatory_familywise_claim=False))
                        if metric=='Q' and high in ('C4','C5'):
                            mean=lambda config_id,name:fsum(config_metrics[config_id][s][name] for s in m['seeds'])/100
                            robustness.append(dict(sweep=sweep,level=level,epsilon=e,organization_layer=high,
                                Q_agent=mean(b,'Q'),Q_organization=mean(a,'Q'),Q_difference=stats['mean'],
                                ci95_pointwise=stats['ci95_pointwise'],evasion_agent=mean(b,'evasion_per_offer'),
                                evasion_organization=mean(a,'evasion_per_offer'),
                                welfare_agent=mean(b,'welfare_per_offer'),welfare_organization=mean(a,'welfare_per_offer'),
                                original_strategic_DID_not_estimable_from_fixed_r_Z_sweeps=True))
    write_json(analysis/'paired_institutional_differences.json',contrast_rows)
    write_json(analysis/'paired_changes_from_baseline.json',change_rows)
    write_json(analysis/'whitewashing_robustness.json',robustness)
    # Human-readable exhaustive throughput comparisons, not favorable screening.
    with gzip.open(analysis/'event_diagnostics.json.gz','wt') as handle:json.dump(pooled_diagnostics,handle,sort_keys=True,separators=(',',':'))
    write_json(analysis/'completion.json',dict(supported_secondary_complete=True,full_experiment_complete=False,
        configurations=134,new_runs=12400,reused_primary_runs=1000,panel_seed_results=22000,failures=failures,
        new_gzip_bytes=new_bytes,new_execution_and_audit_seconds=new_seconds,peak_worker_rss=peak,
        all_common_topology_pairing_verified=True,primary_strategic_contrast_reestimated=False,
        deferred=m['deferred'],allocated_including_primary=usage(output,primary)))
    lines=['# Supported secondary campaign results','',
        '**Supported sweeps complete; full experiment incomplete.** All22,000 predeclared panel/seed results '
        'are accounted for by13,400 unique audited records:12,400 newly executed and1,000 exact primary '
        'references. Baseline overlap and institution-irrelevant weight endpoints are referenced, never '
        'copied or counted as independent replication. All100 seeds,500 rounds and both epsilons retained.','',
        '## Scope and inference','',
        'Eight one-factor sweeps exactly match SPECIFICATION.md §10. Each fixes O20, mu=.25, r=.1, Z=1; '
        'all other economic defaults stay fixed. A=1 changes only topology/schedule, retaining one offer '
        'per organization-round. Primary measurement remains101–500, with full/transient outcomes retained. '
        'No parameters, cells, horizons, priors or seeds were selected by outcomes. All saved transcript '
        'checksums, accounting audits, and common-topology paired fingerprints passed.','',
        'Every table here is **secondary/exploratory**. Paired100-replication means and95% Student-t '
        'intervals are pointwise, not simultaneous. Raw p-values in machine-readable files carry no '
        'primary26-test Holm protection. Zero-variance tests retain p=1 and a nonestimable reason. '
        'These sweeps do not cross r=0/Z=0, so the original strategic difference-in-differences is '
        '**not re-estimated**. Robustness concerns the whitewashing mechanism and organizational '
        'throughput/welfare differences at the registered sensitivity corner.','',
        '## All cell outcomes (post-transient means)','',
        '| Sweep | Level | C | epsilon | Q | Welfare/offer | Harm/offer | Evasion/offer | Voluntary/offer | Refusal |',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for p in m['panels']:
        v=all_metric_rows[p['config_id'],'primary'];mean=lambda name:v[name]['mean']
        lines.append(f"| {p['sweep']} | {json.dumps(p['level'])} | {p['institution']} | {p['epsilon']} | {mean('Q'):.7g} | {mean('welfare_per_offer'):.7g} | {mean('buyer_harm'):.7g} | {mean('evasion_per_offer'):.7g} | {mean('voluntary_per_offer'):.7g} | {mean('refusal'):.7g} |")
    lines+=['','## All organizational-versus-agent throughput robustness comparisons','',
        '| Sweep | Level | epsilon | Layer | Agent Q | Layer Q | Difference | 95% pointwise CI | Agent evasion | Layer evasion |',
        '|---|---|---:|---|---:|---:|---:|---|---:|---:|']
    for row in robustness:
        lo,hi=row['ci95_pointwise']
        lines.append(f"| {row['sweep']} | {json.dumps(row['level'])} | {row['epsilon']} | {row['organization_layer']} | {row['Q_agent']:.7g} | {row['Q_organization']:.7g} | {row['Q_difference']:.7g} | [{lo:.7g}, {hi:.7g}] | {row['evasion_agent']:.7g} | {row['evasion_organization']:.7g} |")
    positive=[r for r in robustness if r['Q_difference']>0];negative=[r for r in robustness if r['Q_difference']<0];zero=[r for r in robustness if r['Q_difference']==0]
    lines+=['','## Outcome-neutral assessment','',
        f"Across all88 organizational comparisons (including predeclared overlapping baseline panels), "
        f"{len(positive)} throughput differences are positive, {len(negative)} negative and {len(zero)} exactly zero. "
        'These are dependent descriptive comparisons, not88 independent confirmations. Inspect the complete '
        'table and paired intervals; favorable cases cannot substitute for failures or ties. '
        'The primary+.5 strategic DID remains the previously observed primary result, not a quantity '
        'reproduced by this fixed-r/Z campaign. A universal robustness claim is unwarranted if any '
        'registered setting removes the organizational advantage, eliminates underlying evasion, or '
        'makes all institutions uncooperative. No result changes the protocol.','',
        f"New compressed evidence: {new_bytes/1024**2:.2f} MiB; summed new execution/audit time: "
        f"{new_seconds/3600:.2f} hours; peak worker RSS: {peak/1024**2:.1f} MiB. "
        f"Failure records: {len(failures)}. Primary+secondary allocated storage: {usage(output,primary)/1024**2:.2f} MiB. "
        'Both shared2-GiB ceilings were enforced. Resource controller progress is in progress.json.','',
        '## Preserved deferred tasks','',
        'Organizational identity replacement requires separate action/cost/state transitions and exact '
        'optimization validation at K=0/1. Simultaneous worker replacement requires a separate pulse '
        'implementation afterB=100 and validation of paired windows101–110/101–150. Neither is '
        'implemented or executed here. Persistence robustness remains conditional on the existing '
        'organizational binding. All raw histories, score/value diagnostics, actual/report distinctions, '
        'and event-conditioned denominators are retained. Full experimental completion is not claimed.','',
        '`analysis/all_sweeps_all_windows.csv` reports every metric/window; '
        '`paired_institutional_differences.json` reports all C4−C3/C5−C3/C3−C2 paired differences; '
        '`paired_changes_from_baseline.json` reports every matched change; '
        '`whitewashing_robustness.json` and `event_diagnostics.json.gz` retain the full robustness/event '
        'results. SQLite retains all per-seed/per-organization window summaries. '
        '`primary_mechanisms/MECHANISMS.md` explains primary mechanisms from existing histories.']
    (output/'REPORT.md').write_text('\n'.join(lines)+'\n')
    if usage(output,primary)>=LIMIT:raise RuntimeError('shared storage ceiling exceeded in final analysis')
