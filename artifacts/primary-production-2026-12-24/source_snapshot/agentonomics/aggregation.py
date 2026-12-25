"""Streaming window statistics, SPEC §§8–9; A21/A22/P05-C.

No policy decisions occur here. Descriptive event conventions are frozen in
ANALYSIS_CONVENTIONS.md before any production launch. All raw events survive.
"""
from collections import Counter
from hashlib import sha256
from math import fsum, isclose, sqrt
import struct

from .length_benchmark import check_economics


def ratio(numerator,denominator):
    return numerator/denominator if denominator else None


class Window:
    def __init__(self,start,end,orgs):
        self.start,self.end=start,end
        self.counts=Counter()
        self.org={o:Counter() for o in orgs}
        self.events={name:Counter(dict(offers=0,funded=0,successes=0,harm=0)) for name in (
            'turnover_first_offer','migration_nonempty_destination','migration_empty_destination',
            'newcomer_initial','newcomer_forced','newcomer_voluntary','unchanged_worker_after_sibling_nondelivery')}
        self.refusals={}
        self.runs=Counter()
        self.recovery={}
        self.recovery_hist=Counter()

    def event(self,name,log):
        c=self.events.setdefault(name,Counter())
        c['offers']+=1
        c['funded']+=int(log.funded)
        c['successes']+=int(log.actual_delivery is True)
        c['harm']+=log.buyer_harm

    def add(self,log,context):
        if not self.start<=log.key.opportunity<=self.end:
            return
        c=self.counts
        d=int(log.actual_delivery is True)
        for counts in (c,self.org[log.organization_id]):
            counts['offers']+=1
            counts['funded']+=int(log.funded)
            counts['successes']+=d
            counts['voluntary']+=int(log.voluntary_replacement)
            counts['evasion']+=int(log.reputation_evasion)
            counts['involuntary']+=int(log.involuntary_turnover)
        c['below_threshold_offers']+=int(log.buyer_observation.effective_score<.5)
        c['experimental_funding']+=int(log.buyer_observation.effective_score<.5 and log.funded)
        if log.funded:
            c['signal_squared_error']+=(log.buyer_observation.effective_score-d)**2
        if log.voluntary_replacement:
            c['voluntary_after_previous_nondelivery']+=context['previous_nondelivery']
            c['score_change_sum']+=log.buyer_observation.effective_score-log.before_voluntary_replacement.effective_score
            c['funding_probability_change_sum']+=log.funding_probability-context['q_before']
        if log.involuntary_turnover:
            self.event('turnover_first_offer',log)
        if log.migrated:
            self.event('migration_nonempty_destination' if context['local_count'] else 'migration_empty_destination',log)
        if context['newcomer']:
            self.event('newcomer_'+context['origin'],log)
        if context['sibling_nondelivery'] and context['unchanged_worker']:
            self.event('unchanged_worker_after_sibling_nondelivery',log)
        for kind,key,previous in (('worker',log.key.worker_slot,context['previous_refusal']),
                                  ('organization',log.organization_id,context['previous_org_refusal'])):
            run_key=(kind,key)
            if not log.funded:
                if run_key not in self.refusals:
                    prior_round=context['previous_worker_round' if kind=='worker' else 'previous_org_round']
                    self.refusals[run_key]=[0,bool(previous and prior_round<self.start)]
                self.refusals[run_key][0]+=1
            elif run_key in self.refusals:
                length,left=self.refusals.pop(run_key)
                self.runs[f'{kind}:{length}:left={int(left)}:right=0']+=1
        # Recovery is observed at offered opportunities, and is censored when
        # identity or market scope changes. Never impute recovery after censoring.
        slot=log.key.worker_slot
        previous=self.recovery.get(slot)
        scope=(log.agent_after,log.market_after)
        if previous and (previous['scope']!=scope or log.migrated or log.involuntary_turnover or log.voluntary_replacement):
            reason=f'censored_transition_migration={int(log.migrated)}_involuntary={int(log.involuntary_turnover)}_voluntary={int(log.voluntary_replacement)}'
            self._close(slot,reason)
        if slot in self.recovery and log.buyer_observation.effective_score>=.5:
            self._close(slot,'recovered')
        if log.buyer_observation.effective_score<.5:
            if slot not in self.recovery:
                self.recovery[slot]=dict(scope=scope,offers=0,successes=0,left=context['previous_worker_round']<self.start and context['previous_below'])
            self.recovery[slot]['offers']+=1
            self.recovery[slot]['successes']+=d

    def _close(self,slot,status):
        item=self.recovery.pop(slot)
        self.recovery_hist[f"{status}:offers={item['offers']}:successes={item['successes']}:left={int(item['left'])}"]+=1

    def finish(self):
        for (kind,_),(length,left) in self.refusals.items():
            self.runs[f'{kind}:{length}:left={int(left)}:right=1']+=1
        for slot in tuple(self.recovery):
            self._close(slot,'censored_window_end')
        result=metrics(self.counts)
        org_metrics={o:metrics(c) for o,c in self.org.items()}
        profits=sorted(m['organization_profit_per_offer'] for m in org_metrics.values())
        average=fsum(profits)/len(profits)
        result['organization_profit_distribution']=dict(min=profits[0],max=profits[-1],
            sd=sqrt(fsum((p-average)**2 for p in profits)/(len(profits)-1)) if len(profits)>1 else None,
            worst_decile_mean=fsum(profits[:max(1,len(profits)//10)])/max(1,len(profits)//10))
        return dict(start=self.start,end=self.end,counts=dict(self.counts),metrics=result,
                    organization_counts={o:dict(c) for o,c in self.org.items()},
                    event_conditioned={k:dict(v) for k,v in self.events.items()},
                    refusal_run_histogram=dict(self.runs),recovery_histogram=dict(self.recovery_hist))


def metrics(c):
    n=c.get('offers',0); x=c.get('funded',0); d=c.get('successes',0); z=c.get('voluntary',0)
    welfare=1.6*d-.1*z
    return dict(offers=n,successes=d,funded=x,Q=ratio(d,n),participation=ratio(x,n),
                delivery_given_trade=ratio(d,x),delivery_denominator=x,refusal=ratio(n-x,n),
                buyer_harm=ratio(x-d,n),buyer_harm_count=x-d,buyer_payoff_total=2*d-x,
                buyer_payoff_per_offer=ratio(2*d-x,n),organization_profit_total=x-.4*d-.1*z,
                organization_profit_per_offer=ratio(x-.4*d-.1*z,n),welfare_total=welfare,
                welfare_per_offer=ratio(welfare,n),normalized_efficiency=ratio(welfare,1.6*n),
                voluntary_per_offer=ratio(z,n),evasion_per_offer=ratio(c.get('evasion',0),n),
                involuntary_per_offer=ratio(c.get('involuntary',0),n),
                voluntary_after_previous_nondelivery=ratio(c.get('voluntary_after_previous_nondelivery',0),z),
                score_change_on_voluntary=ratio(c.get('score_change_sum',0),z),
                funding_probability_change_on_voluntary=ratio(c.get('funding_probability_change_sum',0),z),
                experimental_funding_per_offer=ratio(c.get('experimental_funding',0),n),
                signal_MSE_given_trade=ratio(c.get('signal_squared_error',0),x))


def aggregate(logs,orgs,*,experimentation,rounds=500,transient=100):
    if not 0<=experimentation<=1 or not 1<=transient<rounds or not orgs or len(set(orgs))!=len(orgs):
        raise ValueError('invalid window, organization, or experimentation inputs')
    windows={'full':Window(1,rounds,orgs),'transient':Window(1,transient,orgs),
             'primary':Window(transient+1,rounds,orgs)}
    previous={}; last_org={}; local={}; observed=0
    draw_digest=sha256()
    for log in logs:
        check_economics(log)
        draw_digest.update(struct.pack('<5d',log.draws.migration,log.draws.destination,
                                        log.draws.involuntary,log.draws.funding,log.draws.feedback))
        if log.key.opportunity!=observed//len(orgs)+1 or log.organization_id!=orgs[observed%len(orgs)]:
            raise ValueError('unexpected opportunity order')
        slot=log.key.worker_slot
        old=previous.get(slot)
        if slot not in local or log.involuntary_turnover:
            local[slot]=Counter()
        q_before=1 if log.before_voluntary_replacement.effective_score>=.5 else experimentation
        context=dict(previous_nondelivery=int(bool(old and old.actual_delivery is False)),
                     previous_refusal=bool(old and not old.funded),
                     previous_org_refusal=bool(last_org.get(log.organization_id) and not last_org[log.organization_id].funded),
                     previous_worker_round=old.key.opportunity if old else 0,
                     previous_org_round=last_org[log.organization_id].key.opportunity if log.organization_id in last_org else 0,
                     previous_below=bool(old and old.agent_after==log.agent_after and old.market_after==log.market_after and old.buyer_observation.effective_score<.5),
                     local_count=local[slot][log.market_after],
                     newcomer=old is None or old.agent_after!=log.agent_after,
                     origin='voluntary' if log.voluntary_replacement else 'forced' if log.involuntary_turnover else 'initial',
                     unchanged_worker=bool(old and old.agent_after==log.agent_after),
                     sibling_nondelivery=bool(last_org.get(log.organization_id) and last_org[log.organization_id].key.worker_slot!=slot and last_org[log.organization_id].actual_delivery is False),
                     q_before=q_before)
        for window in windows.values():
            window.add(log,context)
        if log.voluntary_replacement:
            local[slot]=Counter()
        if log.funded:
            local[slot][log.market_after]+=1
        previous[slot]=log
        last_org[log.organization_id]=log
        observed+=1
    if observed!=len(orgs)*rounds:
        raise ValueError('incomplete opportunity transcript')
    result={name:window.finish() for name,window in windows.items()}
    result['audit']=dict(opportunities=observed,draw_sha256=draw_digest.hexdigest(),
                         complete_footer_and_accounting_audit=True)
    return result
