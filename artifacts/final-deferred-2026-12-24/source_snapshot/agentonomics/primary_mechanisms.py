"""Descriptive audit of pre-existing PRIMARY evidence; no new simulation."""
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
import sqlite3

from .campaign import decode_summary,digest,verify
from .pilot import write_json
from .streaming import iter_logs


def explain(primary,output):
    manifest=verify(primary)
    output.mkdir(parents=True,exist_ok=False)
    db=sqlite3.connect(f'file:{primary.resolve()}/campaign.sqlite?mode=ro',uri=True)
    rows=[];traces=[]
    # Systematic ex-ante extraction: all mu=.25 cells, all seeds' saved counts;
    # seed0/org1's first12 and rounds101–106 offers, plus first turnover/reset.
    for index,cell in enumerate(manifest['cells']):
        if cell['migration']!=.25:
            continue
        c=Counter();hist=Counter()
        for payload, in db.execute('SELECT metrics FROM runs WHERE cell=? ORDER BY seed',(index,)):
            w=decode_summary(payload)['primary']
            c.update(w['counts'])
            for name,counts in w['event_conditioned'].items():
                for key,value in counts.items():hist[name+':'+key]+=value
        rows.append(dict(cell=index,settings=cell,primary_counts=dict(c),events=dict(hist)))
        # Both epsilons included; examples illustrative, not representative units.
        path=primary/'events'/'000'/f'{index:02d}.agn.gz'
        checksum=db.execute('SELECT sha256 FROM runs WHERE seed=0 AND cell=?',(index,)).fetchone()[0]
        assert digest(path)==checksum
        first_forced=first_reset=False
        for log in iter_logs(path):
            if log.organization_id!='org-1':continue
            select=(log.key.opportunity<=12 or 101<=log.key.opportunity<=106
                    or log.involuntary_turnover and not first_forced
                    or log.voluntary_replacement and not first_reset)
            first_forced|=log.involuntary_turnover;first_reset|=log.voluntary_replacement
            if select:
                traces.append(dict(cell=index,round=log.key.opportunity,slot=log.key.worker_slot,
                    migration=log.migrated,forced=log.involuntary_turnover,reset=log.voluntary_replacement,
                    evasion=log.reputation_evasion,pre_score=log.before_voluntary_replacement.effective_score,
                    post_score=log.buyer_observation.effective_score,
                    agent_count=log.buyer_observation.agent.evidence_count if log.buyer_observation.agent else None,
                    organization_count=log.buyer_observation.organization.evidence_count if log.buyer_observation.organization else None,
                    q=log.funding_probability,funded=log.funded,delivery=log.actual_delivery,
                    feedback=log.reported_feedback,choice=asdict(log.choice),welfare=log.welfare,
                    agent_before=log.agent_before,agent_after=log.agent_after))
    db.close()
    write_json(output/'pooled_primary_evidence.json',rows)
    write_json(output/'systematic_trace_examples.json',traces)
    selected=[r for r in traces if r['cell'] in (8,40,42,56,58,72,74) and r['round']<=6]
    lines=['# Behavioral mechanisms in existing primary histories','',
      'This audit reads existing production streams and committed summaries only. It generates no '
      'new decisions or simulations. Pooled counts cover every seed in every mu=.25 primary cell. '
      'Trace extraction is fixed and systematic (seed0/org1, rounds1–12 and101–106, '
      'first forced and first voluntary change); examples are not independent causal estimates.','',
      'C1 has a permanent .5 prior, so funding remains certain and there is no future reputational '
      'return to paying the delivery cost. Its histories show withholding at every offer, '
      'buyer harm1 and welfare0. This is profit optimization under the specified buyer rule.','',
      'Without voluntary replacement, portable agent histories alternate delivery and withholding '
      'around the .5 threshold. A fresh .5 score first receives delivery; success raises it to2/3; '
      'withholding then brings balanced counts back to.5. Funding at equality prevents exclusion. '
      'The rolling horizon does not foresee a known recording end. C2 adds market-local count '
      'cycles, producing small finite-window differences rather than a clear portable advantage.','',
      'With cheap voluntary replacement, C3 can discard a worker after a funded failure, restore '
      'its buyer score from1/3 to.5, and withhold again. The immediate1 minus.1 reset cost '
      'plus renewed access beats the delivery path under the registered short horizon. '
      'C2 sometimes migrates into empty local history before needing a paid reset; this lowers '
      'its reset resource loss, without restoring successful exchange in these cells. '
      'The evidence tables retain actual scores, resets, funding and planner value gaps.','',
      'C4 retains organizational counts across worker aliases, so a paid worker reset cannot '
      'erase its buyer signal. C5 combines persistent organizational evidence with the active '
      'worker record. At r=0 the primary histories retain the delivery/withholding discipline '
      'under both C4 and C5 while agent-only histories unravel with Z=1. That generates '
      'the exact+.5 strategic difference-in-differences in every primary replication. '
      'Its t statistic is nonestimable (zero variance), and the frozen p=1 convention remains in force.','',
      'Involuntary turnover is not strategic evasion. With Z=0 a fresh worker score resets '
      'the agent cycle and produces additional deliveries under C3; C4 counts do not reset. '
      'Thus the negative turnover-resilience contrast reflects increased C3 throughput, '
      'not a fall of C4 below its own no-turnover .5 throughput. C5 pools both signals '
      'and changes less than C3. Persistent identity is not uniformly superior on this metric.','',
      'Both epsilon levels have identical primary actions/outcomes here. The retained threshold '
      'cycles and pre-funding resets keep buyer observations at or above threshold; epsilon '
      'therefore never becomes the operative funding probability in these post-transient baseline paths. '
      'The counts below determine this statement exactly, rather than inferring it from a null test. '
      'This does not establish that experimentation is irrelevant under pessimistic priors, '
      'feedback error, or other registered sensitivities.','',
      '## Audited opportunity counts (primary rounds, all100 seeds)','',
      '| Cell | C | r | Z | epsilon | Offers | Deliveries | Below-threshold offers | Experimental funding | Voluntary | Evasion | Forced |',
      '|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for row in rows:
        c=row['primary_counts'];s=row['settings']
        lines.append(f"| {row['cell']} | {s['institution']} | {s['involuntary_replacement']} | {int(s['voluntary_replacement_enabled'])} | {s['experimentation']} | {c['offers']} | {c['successes']} | {c.get('below_threshold_offers',0)} | {c.get('experimental_funding',0)} | {c.get('voluntary',0)} | {c.get('evasion',0)} | {c.get('involuntary',0)} |")
    lines+=['','## Systematic early traces','',
      '| Cell | Round | Slot | Pre score | Post score | q | Reset | Deliver | Value | Replacement gap | Delivery gap |',
      '|---:|---:|---|---:|---:|---:|---|---|---:|---:|---:|']
    for r in selected:
        lines.append(f"| {r['cell']} | {r['round']} | {r['slot']} | {r['pre_score']:.5g} | {r['post_score']:.5g} | {r['q']} | {r['reset']} | {r['delivery']} | {r['choice']['value']} | {r['choice']['replacement_advantage']} | {r['choice']['delivery_advantage']} |")
    lines+=['','These descriptive histories explain the implemented incentive paths, not real-market behavior '
       'or a general equilibrium theorem. The predeclared sweeps will test whether these paths persist. '
       'The §10 sweep fixes r=.1 and Z=1; it cannot re-estimate the primary r=0, Z-crossed strategic '
       'difference-in-differences. Robustness below must refer to the observed whitewashing mechanism '
       'and paired institutional differences at the registered sensitivity corner, not an unrun causal contrast.']
    (output/'MECHANISMS.md').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--primary',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();explain(args.primary,args.output)
