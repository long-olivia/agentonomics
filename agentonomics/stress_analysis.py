"""Offered-opportunity analysis for final predeclared stresses (§§9–10)."""
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import math
import struct

WINDOWS={'full':(1,500),'transient':(1,100),'measurement':(101,500),'pulse10':(101,110),'pulse50':(101,150)}


def ordinary_logs(logs):
    for l in logs:
        yield dict(round=l.key.opportunity,controller=l.organization_id,slot=l.key.worker_slot,
            draws=tuple(asdict(l.draws).values()),funded=l.funded,delivery=l.actual_delivery,
            reported_feedback=l.reported_feedback,action='agent' if l.voluntary_replacement else 'none',
            agent_evasion=l.reputation_evasion,organization_evasion=False,forced=l.involuntary_turnover,
            reset_cost=.1*int(l.voluntary_replacement),welfare=l.welfare,buyer_payoff=l.buyer_payoff,
            organization_payoff=l.organization_payoff,buyer_harm=l.buyer_harm,transitions=(),
            observation=asdict(l.buyer_observation),observation_before=asdict(l.before_voluntary_replacement),
            q=l.funding_probability)


def metrics(c):
    n=c.get('offers',0);x=c.get('funded',0);d=c.get('successes',0)
    ratio=lambda a,b:a/b if b else None
    cost=c.get('agent_cost',0)+c.get('organization_cost',0)
    return dict(offers=n,Q=ratio(d,n),participation=ratio(x,n),refusal=ratio(n-x,n),
        delivery_given_trade=ratio(d,x),conditional_trade_denominator=x,
        welfare=ratio(1.6*d-cost,n),buyer_harm=ratio(x-d,n),
        buyer_payoff=ratio(2*d-x,n),organization_profit=ratio(x-.4*d-cost,n),
        agent_replacement=ratio(c.get('agent_resets',0),n),organization_replacement=ratio(c.get('organization_resets',0),n),
        agent_evasion=ratio(c.get('agent_evasion',0),n),organization_evasion=ratio(c.get('organization_evasion',0),n),
        combined_evasion=ratio(c.get('agent_evasion',0)+c.get('organization_evasion',0),n),
        involuntary=ratio(c.get('forced',0),n),reset_cost=ratio(cost,n),
        score_change_on_organization_reset=ratio(c.get('org_score_delta',0),c.get('organization_resets',0)),
        organization_resets_on_refusal=c.get('org_resets_on_refusal',0),pulse_worker_changes=c.get('pulse_worker_changes',0))


def aggregate(logs,population=20,rounds=500,windows=None):
    windows=windows or WINDOWS
    totals={w:Counter() for w in windows};orgs={w:{} for w in windows};draw_hash=sha256();count=0
    for log in logs:
        if log['round']!=count//population+1 or log['controller']!=f'org-{count%population+1}':raise ValueError('opportunity order mismatch')
        x=int(log['funded']);d=int(log['delivery'] is True);cost=log['reset_cost']
        for actual,expected in ((log['buyer_payoff'],2*d-x),(log['organization_payoff'],x-.4*d-cost),(log['welfare'],1.6*d-cost)):
            if not math.isclose(actual,expected,abs_tol=1e-12):raise ValueError('accounting invariant failed')
        if log['buyer_harm']!=x-d or (log['delivery'] is None)!=(not log['funded']):raise ValueError('quality/accounting mismatch')
        draw_hash.update(struct.pack('<5d',*log['draws']))
        for name,(lo,hi) in windows.items():
            if not lo<=log['round']<=hi:continue
            c=totals[name];o=orgs[name].setdefault(log['controller'],Counter())
            increments=dict(offers=1,funded=x,successes=d,agent_resets=int(log['action']=='agent'),
                organization_resets=int(log['action']=='organization'),agent_evasion=int(log['agent_evasion']),
                organization_evasion=int(log['organization_evasion']),forced=int(log['forced']),
                agent_cost=cost if log['action']=='agent' else 0,organization_cost=cost if log['action']=='organization' else 0,
                org_resets_on_refusal=int(log['action']=='organization' and not log['funded']),
                pulse_worker_changes=sum(t['reason']=='pulse' for t in log['transitions']))
            c.update(increments);o.update(increments)
            if log['action']=='organization':c['org_score_delta']+=log['observation']['effective_score']-log['observation_before']['effective_score']
        count+=1
    if count!=population*rounds:raise ValueError('incomplete stream')
    for name,(lo,hi) in windows.items():
        expected=population*max(0,min(rounds,hi)-max(1,lo)+1)
        if totals[name]['offers']!=expected:raise ValueError('window opportunity denominator mismatch')
    result={w:dict(counts=dict(c),metrics=metrics(c),organizations={o:dict(v) for o,v in orgs[w].items()}) for w,c in totals.items()}
    result['audit']=dict(count=count,draw_sha256=draw_hash.hexdigest(),complete_stream_verified=True)
    return result
