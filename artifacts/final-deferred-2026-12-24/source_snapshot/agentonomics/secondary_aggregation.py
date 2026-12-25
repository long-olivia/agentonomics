"""Generalized accounting for predeclared costs/priors/report errors (§10).

Frozen primary aggregation remains unchanged. Actual service drives money;
reported feedback alone drives reputation. Uses approved window conventions.
"""
from collections import Counter
from hashlib import sha256
from math import fsum, isclose, sqrt
import struct

from .aggregation import Window,ratio


def metrics(c,economics):
    n=c.get('offers',0);x=c.get('funded',0);d=c.get('successes',0);z=c.get('voluntary',0)
    p,v,cost,k=(economics.price,economics.service_value,economics.delivery_cost,economics.voluntary_replacement_cost)
    welfare=(v-cost)*d-k*z
    return dict(offers=n,successes=d,funded=x,Q=ratio(d,n),participation=ratio(x,n),
        delivery_given_trade=ratio(d,x),delivery_denominator=x,refusal=ratio(n-x,n),
        buyer_harm=ratio(x-d,n),buyer_harm_count=x-d,buyer_payoff_total=v*d-p*x,
        buyer_payoff_per_offer=ratio(v*d-p*x,n),organization_profit_total=p*x-cost*d-k*z,
        organization_profit_per_offer=ratio(p*x-cost*d-k*z,n),welfare_total=welfare,
        welfare_per_offer=ratio(welfare,n),normalized_efficiency=ratio(welfare,(v-cost)*n),
        voluntary_per_offer=ratio(z,n),evasion_per_offer=ratio(c.get('evasion',0),n),
        involuntary_per_offer=ratio(c.get('involuntary',0),n),
        voluntary_after_previous_nondelivery=ratio(c.get('voluntary_after_previous_nondelivery',0),z),
        score_change_on_voluntary=ratio(c.get('score_change_sum',0),z),
        funding_probability_change_on_voluntary=ratio(c.get('funding_probability_change_sum',0),z),
        experimental_funding_per_offer=ratio(c.get('experimental_funding',0),n),
        signal_MSE_given_trade=ratio(c.get('signal_squared_error',0),x),
        report_error_given_trade=ratio(c.get('flipped_reports',0),x),
        reported_success_per_offer=ratio(c.get('reported_successes',0),n))


class EconomicWindow(Window):
    def __init__(self,start,end,orgs,economics):
        super().__init__(start,end,orgs)
        self.economics=economics

    def add(self,log,context):
        super().add(log,context)
        if self.start<=log.key.opportunity<=self.end:
            self.counts['reported_successes']+=int(log.reported_feedback is True)
            self.counts['flipped_reports']+=int(log.feedback_flipped is True)

    def finish(self):
        # Parent only finalizes diagnostic spells; replace all monetary metrics.
        result=super().finish()
        result['metrics']=metrics(self.counts,self.economics)
        profits=sorted(metrics(c,self.economics)['organization_profit_per_offer'] for c in self.org.values())
        average=fsum(profits)/len(profits);decile=max(1,len(profits)//10)
        result['metrics']['organization_profit_distribution']=dict(min=profits[0],max=profits[-1],
            sd=sqrt(fsum((p-average)**2 for p in profits)/(len(profits)-1)) if len(profits)>1 else None,
            worst_decile_mean=fsum(profits[:decile])/decile)
        return result


def check_economics(log,economics):
    x=int(log.funded);d=int(log.actual_delivery is True);z=int(log.voluntary_replacement)
    expected=(economics.service_value*d-economics.price*x,
        economics.price*x-economics.delivery_cost*d-economics.voluntary_replacement_cost*z,
        (economics.service_value-economics.delivery_cost)*d-economics.voluntary_replacement_cost*z)
    for actual,value in zip((log.buyer_payoff,log.organization_payoff,log.welfare),expected,strict=True):
        if not isclose(actual,value,rel_tol=1e-12,abs_tol=1e-12):raise ValueError('economic invariant failed')
    if log.settlement.buyer_transfer+log.settlement.organization_transfer!=0:raise ValueError('transfer conservation failed')
    if not isclose(log.welfare,log.buyer_payoff+log.organization_payoff,abs_tol=1e-12):raise ValueError('welfare identity failed')
    if (log.actual_delivery is None)!=(not log.funded):raise ValueError('service after refusal')
    if log.buyer_harm!=x-d:raise ValueError('harm identity failed')


def aggregate(logs,orgs,*,experimentation,economics,rounds=500,transient=100):
    if economics.price!=1 or economics.service_value!=2:raise ValueError('unregistered threshold')
    if not 0<=experimentation<=1 or not 1<=transient<rounds or not orgs or len(set(orgs))!=len(orgs):raise ValueError('invalid aggregate inputs')
    windows={'full':EconomicWindow(1,rounds,orgs,economics),'transient':EconomicWindow(1,transient,orgs,economics),
             'primary':EconomicWindow(transient+1,rounds,orgs,economics)}
    previous={};last_org={};local={};observed=0;draw_digest=sha256()
    for log in logs:
        check_economics(log,economics)
        draw_digest.update(struct.pack('<5d',log.draws.migration,log.draws.destination,log.draws.involuntary,log.draws.funding,log.draws.feedback))
        if log.key.opportunity!=observed//len(orgs)+1 or log.organization_id!=orgs[observed%len(orgs)]:raise ValueError('unexpected opportunity order')
        slot=log.key.worker_slot;old=previous.get(slot)
        if slot not in local or log.involuntary_turnover:local[slot]=Counter()
        context=dict(previous_nondelivery=int(bool(old and old.actual_delivery is False)),
            previous_refusal=bool(old and not old.funded),previous_org_refusal=bool(last_org.get(log.organization_id) and not last_org[log.organization_id].funded),
            previous_worker_round=old.key.opportunity if old else 0,
            previous_org_round=last_org[log.organization_id].key.opportunity if log.organization_id in last_org else 0,
            previous_below=bool(old and old.agent_after==log.agent_after and old.market_after==log.market_after and old.buyer_observation.effective_score<.5),
            local_count=local[slot][log.market_after],newcomer=old is None or old.agent_after!=log.agent_after,
            origin='voluntary' if log.voluntary_replacement else 'forced' if log.involuntary_turnover else 'initial',
            unchanged_worker=bool(old and old.agent_after==log.agent_after),
            sibling_nondelivery=bool(last_org.get(log.organization_id) and last_org[log.organization_id].key.worker_slot!=slot and last_org[log.organization_id].actual_delivery is False),
            q_before=1 if log.before_voluntary_replacement.effective_score>=.5 else experimentation)
        for window in windows.values():window.add(log,context)
        if log.voluntary_replacement:local[slot]=Counter()
        if log.funded:local[slot][log.market_after]+=1
        previous[slot]=log;last_org[log.organization_id]=log;observed+=1
    if observed!=len(orgs)*rounds:raise ValueError('incomplete opportunity transcript')
    result={name:window.finish() for name,window in windows.items()}
    result['audit']=dict(opportunities=observed,draw_sha256=draw_digest.hexdigest(),complete_footer_and_accounting_audit=True)
    return result
