"""Independent deterministic lifecycle mechanisms and compact replay streams.

SPEC §§6,10; A14/A25/P09/P10. Original primary/secondary engines untouched.
Schema STRESS1 stores chosen actions, actual/report quality, four float64 value
diagnostics; IDs, all uniforms, costs, transitions and observations reconstruct
exactly from the immutable header/event keys. Archives materialize only on demand.
"""
from dataclasses import asdict,dataclass,replace
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from .economics import EconomicParameters
from .market import EvidenceLedger,TransactionEvidence,Worker
from .planning import Counts,PlanningParameters,PlanningState,WorkerStatistics,funding_probability
from .optimized import OptimizedPlanner
from .randomness import EventKey,EventRandomness,EventStream
from .reputation import BuyerObservation,Institution,ReputationParameters,VisibleReputation
from .reset_planning import ResetPlanner
from .runner import OrganizationSchedule,initialize_market
from .streaming import LiveState,FOOTER,U32,_exact

MAGIC=b'STRESS1\0'
RECORD=struct.Struct('<H4d')


@dataclass(frozen=True,slots=True)
class StressConfig:
    kind:str
    institution:str
    epsilon:float
    K:float|None=None

    def __post_init__(self):
        if self.kind not in ('organization','pulse'):raise ValueError('unknown registered stress')
        Institution(self.institution)
        if self.epsilon not in (0,.05):raise ValueError('unregistered epsilon')
        if self.kind=='organization' and (isinstance(self.K,bool) or self.K not in (0,1)):raise ValueError('unregistered K')
        if self.kind=='pulse' and self.K is not None:raise ValueError('pulse has no K')

    def settings(self):
        return PlanningParameters(Institution(self.institution),self.kind=='organization',horizon=3,
            migration=.25,involuntary_replacement=.1 if self.kind=='organization' else 0,
            experimentation=self.epsilon)


def schedules(population=20):
    return tuple(OrganizationSchedule(f'org-{i}',f'principal-{i}',(f'slot-{i}-1',f'slot-{i}-2')) for i in range(1,population+1))


class Lifecycle(LiveState):
    def __init__(self,initial):
        super().__init__(initial)
        self.groups={w.slot_id:w.organization_id for w in initial.workers}
        self.labels={w.organization_id:w.organization_id for w in initial.workers}
        self.used_organizations=set(self.labels)

    def project(self,schedule,slot):
        return PlanningState(tuple(WorkerStatistics(self.markets.index(self.workers[s].marketplace_id),tuple(self.local[s]))
                                   for s in schedule.worker_order),self.org[schedule.organization_id],schedule.worker_order.index(slot))

    def observe(self,slot,institution,reputation):
        w=self.workers[slot];counts=self.local[slot];group=self.groups[slot]
        local=counts[self.markets.index(w.marketplace_id)]
        total=Counts(sum(c.successes for c in counts),sum(c.failures for c in counts))
        def view(identity,c,market=None):return VisibleReputation(identity,c.score(reputation),c.successes+c.failures,market)
        if institution is Institution.NONE:return BuyerObservation(institution,Counts().score(reputation))
        if institution is Institution.LOCAL_AGENT:
            a=view(w.agent_id,local,w.marketplace_id);return BuyerObservation(institution,a.score,agent=a)
        if institution is Institution.PORTABLE_AGENT:
            a=view(w.agent_id,total);return BuyerObservation(institution,a.score,agent=a)
        o=view(w.organization_id,self.org[group])
        if institution is Institution.PORTABLE_ORGANIZATION:return BuyerObservation(institution,o.score,organization=o)
        a=view(w.agent_id,total)
        return BuyerObservation(institution,reputation.agent_weight*a.score+(1-reputation.agent_weight)*o.score,a,o)

    def stage(self,slot,feedback,transaction_id):
        group=self.groups[slot]
        if group in self.pending or transaction_id in self.used_transactions:raise ValueError('duplicate transaction/opportunity')
        self.used_transactions.add(transaction_id)
        self.pending[group]=(slot,self.markets.index(self.workers[slot].marketplace_id),feedback)

    def replace_organization(self,schedule,new_label,new_agents):
        group=schedule.organization_id
        if group in self.pending:raise ValueError('reset must precede transaction')
        if new_label in self.used_organizations or len(set(new_agents.values()))!=len(new_agents):raise ValueError('reused identity')
        if set(new_agents)!=set(schedule.worker_order) or any(a in self.used_agents for a in new_agents.values()):raise ValueError('new IDs required for every worker')
        self.used_organizations.add(new_label);self.labels[group]=new_label;self.org[group]=Counts()
        for slot in schedule.worker_order:
            self.reset(slot,new_agents[slot]);self.workers[slot]=replace(self.workers[slot],organization_id=new_label)

    def pulse(self,source,organization_schedules):
        if self.round!=101 or self.pending:raise ValueError('pulse only after round100 commit')
        transitions=[]
        for schedule in organization_schedules:
            for slot in schedule.worker_order:
                old=self.workers[slot]
                self.reset(slot,source.opaque_identifier(EventKey(schedule.latent_id,slot,100),'pulse-agent'))
                transitions.append((old,self.workers[slot],'pulse'))
        return transitions


def choice(planner,state):
    result=planner.solve(state)
    if hasattr(result,'action'):
        chosen=next(a for a in result.alternatives if a.action==result.action)
        alternatives={a.action:a.value for a in result.alternatives}
        action=result.action
    else:
        action='agent' if result.voluntary_replacement else 'none'
        chosen=next(a for a in result.alternatives if a.voluntary_replacement==result.voluntary_replacement)
        alternatives={'agent' if a.voluntary_replacement else 'none':a.value for a in result.alternatives}
    return dict(action=action,delivery=result.delivery_if_funded,value=result.value,
        agent_gap=alternatives['agent']-alternatives['none'] if 'agent' in alternatives else None,
        organization_gap=alternatives['organization']-alternatives['none'] if 'organization' in alternatives else None,
        delivery_gap=chosen.delivery_value-chosen.withholding_value if chosen.delivery_value is not None else None)


def step(live,config,source,schedule,planner=None,stored=None,pulse_changes=()):
    settings=config.settings();economics=EconomicParameters();reputation=ReputationParameters()
    slot=schedule.slot(live.round);key=EventKey(schedule.latent_id,slot,live.round)
    uniforms=tuple(source.uniform(key,s) for s in (EventStream.MIGRATION,EventStream.DESTINATION,EventStream.INVOLUNTARY,EventStream.FUNDING,EventStream.FEEDBACK))
    before=live.workers[slot];changes=list(pulse_changes)
    migrated=uniforms[0]<settings.migration
    if migrated:
        other=tuple(m for m in live.markets if m!=before.marketplace_id)
        live.migrate(slot,other[math.floor(uniforms[1]*len(other))])
    forced=uniforms[2]<settings.involuntary_replacement
    def reset_agent(label,reason):
        old=live.workers[slot];live.reset(slot,label);changes.append((old,live.workers[slot],reason))
    if forced:reset_agent(source.opaque_identifier(key,'forced-agent'),'involuntary')
    observation_before=live.observe(slot,settings.institution,reputation)
    state=live.project(schedule,slot)
    if stored is None:decision=choice(planner,state)
    else:
        flags,*values=RECORD.unpack(stored)
        decision=dict(action='organization' if flags&128 else 'agent' if flags&4 else 'none',
            delivery=bool(flags&1024) if flags&512 else None,
            **{k:None if math.isnan(v) else v for k,v in zip(('value','agent_gap','organization_gap','delivery_gap'),values,strict=True)})
        if decision['value'] is None or any(v is not None and not math.isfinite(v) for k,v in decision.items() if k not in ('action','delivery')):raise ValueError('invalid diagnostics')
    action=decision['action']
    if action!='none' and config.kind!='organization':raise ValueError('voluntary reset disabled in pulse')
    agent_negative=state.workers[state.scheduled].portable.failures>0
    org_negative=state.organization.failures>0
    org_before=live.labels[schedule.organization_id]
    if action=='agent':reset_agent(source.opaque_identifier(key,'voluntary-agent'),'voluntary')
    if action=='organization':
        old=[live.workers[s] for s in schedule.worker_order]
        label=source.opaque_identifier(key,'organization-reset')
        new_agents={s:source.opaque_identifier(key,'organization-reset-agent:'+s) for s in schedule.worker_order}
        live.replace_organization(schedule,label,new_agents)
        changes.extend((w,live.workers[w.slot_id],'organization') for w in old)
    observation=live.observe(slot,settings.institution,reputation)
    q=funding_probability(observation.effective_score,economics,config.epsilon)
    funded=uniforms[3]<q;delivery=decision['delivery'] if funded else None
    if funded and type(delivery) is not bool:raise ValueError('missing funded service action')
    report=(delivery!=(uniforms[4]<settings.report_error)) if funded else None
    tx=source.opaque_identifier(key,'transaction') if funded else None
    if funded:live.stage(slot,report,tx)
    d=int(delivery is True);x=int(funded)
    cost=config.K if action=='organization' else economics.voluntary_replacement_cost if action=='agent' else 0.0
    agent_evasion=action=='agent' and agent_negative and observation.effective_score>observation_before.effective_score
    org_evasion=action=='organization' and org_negative and observation.effective_score>observation_before.effective_score
    after=live.workers[slot]
    log=dict(round=live.round,controller=schedule.organization_id,slot=slot,draws=uniforms,
        before=asdict(before),after=asdict(after),migrated=migrated,forced=forced,action=action,
        agent_evasion=agent_evasion,organization_evasion=org_evasion,organization_before=org_before,
        organization_after=after.organization_id,observation_before=asdict(observation_before),observation=asdict(observation),
        choice=decision,q=q,funded=funded,delivery=delivery,reported_feedback=report,transaction_id=tx,
        reset_cost=cost,buyer_payoff=2*d-x,organization_payoff=x-.4*d-cost,welfare=1.6*d-cost,buyer_harm=x-d,
        transitions=[dict(previous=asdict(a),replacement=asdict(b),reason=reason,round=live.round) for a,b,reason in changes])
    if stored is not None and encode(log)!=stored:raise ValueError('transcript conflicts with keyed events')
    return log


def encode(log):
    d=log['choice'];flags=(int(log['migrated'])|int(log['forced'])<<1|int(log['action']=='agent')<<2
        |int(log['funded'])<<3|int(log['delivery'] is True)<<4|int(log['reported_feedback'] is True)<<5
        |int(log['agent_evasion'])<<6|int(log['action']=='organization')<<7|int(log['organization_evasion'])<<8
        |int(d['delivery'] is not None)<<9|int(d['delivery'] is True)<<10)
    return RECORD.pack(flags,*(d[k] if d[k] is not None else float('nan') for k in ('value','agent_gap','organization_gap','delivery_gap')))


def context(header):
    if header['schema']!=1 or header['generator']!=EventRandomness.VERSION or header['pulse_convention']!='unannounced_after_commit100':raise ValueError('unknown frozen schema/convention')
    if header['tie_order']!=['none','agent','organization'] or header['tolerance']!=1e-10:raise ValueError('unknown tie convention')
    if header['economics']!=asdict(EconomicParameters()) or header['reputation']!=asdict(ReputationParameters()):raise ValueError('unregistered economics/scoring')
    config=StressConfig(**header['config']);source=EventRandomness(header['namespace'],header['seed'])
    schedule=tuple(OrganizationSchedule(**s) for s in header['schedules'])
    initial=initialize_market(schedule,('left','right'),source)
    return config,source,schedule,Lifecycle(initial)


def read_header(path):
    with gzip.open(path,'rb') as handle:
        if _exact(handle,len(MAGIC))!=MAGIC:raise ValueError('unsupported stress stream')
        return json.loads(_exact(handle,U32.unpack(_exact(handle,4))[0]))


def run(config,seed,path,*,rounds=500,population=20,budget=None,planner_class=None,namespace='production'):
    path=Path(path);partial=path.with_suffix(path.suffix+'.partial')
    if path.exists() or partial.exists():raise FileExistsError(path)
    source=EventRandomness(namespace,seed);schedule=schedules(population)
    live=Lifecycle(initialize_market(schedule,('left','right'),source))
    if planner_class is None:planner_class=ResetPlanner if config.kind=='organization' else OptimizedPlanner
    extra=dict(organization_reset_cost=config.K) if config.kind=='organization' else {}
    planner=planner_class(config.settings(),**extra)
    header=dict(schema=1,generator=source.VERSION,namespace=namespace,seed=seed,config=asdict(config),
        rounds=rounds,schedules=[asdict(s) for s in schedule],pulse_convention='unannounced_after_commit100',
        tie_order=['none','agent','organization'],tolerance=1e-10,economics=asdict(EconomicParameters()),reputation=asdict(ReputationParameters()))
    data=json.dumps(header,sort_keys=True,separators=(',',':')).encode();h=sha256(data);count=0
    if budget:budget.check(len(data)+128)
    try:
        with partial.open('xb') as raw,gzip.GzipFile(fileobj=raw,mode='wb',mtime=0,filename='',compresslevel=9) as handle:
            handle.write(MAGIC+U32.pack(len(data))+data)
            for _ in range(rounds):
                pulse=live.pulse(source,schedule) if config.kind=='pulse' and live.round==101 else []
                by_slot={a.slot_id:(a,b,reason) for a,b,reason in pulse}
                for s in schedule:
                    changes=[by_slot[slot] for slot in s.worker_order if slot in by_slot]
                    log=step(live,config,source,s,planner,pulse_changes=changes)
                    record=encode(log);handle.write(record);h.update(record);count+=1
                    if budget:budget.check(raw.tell())
                live.commit()
            handle.write(FOOTER.pack(count,h.digest()))
    finally:
        if budget and partial.exists():budget.used_bytes+=partial.stat().st_size
    partial.replace(path);cache=planner.cache_info()._asdict();planner.clear_cache()
    return dict(opportunities=count,bytes=path.stat().st_size,transcript_sha256=h.hexdigest(),cache=cache)


def iter_logs(path):
    with gzip.open(path,'rb') as handle:
        if _exact(handle,len(MAGIC))!=MAGIC:raise ValueError('unsupported stress stream')
        data=_exact(handle,U32.unpack(_exact(handle,4))[0]);header=json.loads(data)
        config,source,schedule,live=context(header);h=sha256(data);count=0
        for _ in range(header['rounds']):
            pulse=live.pulse(source,schedule) if config.kind=='pulse' and live.round==101 else []
            by_slot={a.slot_id:(a,b,reason) for a,b,reason in pulse}
            for s in schedule:
                record=_exact(handle,RECORD.size);h.update(record);count+=1
                changes=[by_slot[slot] for slot in s.worker_order if slot in by_slot]
                yield step(live,config,source,s,stored=record,pulse_changes=changes)
            live.commit()
        n,digest=FOOTER.unpack(_exact(handle,FOOTER.size))
        if n!=count or digest!=h.digest() or handle.read(1):raise ValueError('footer/checksum mismatch')


@dataclass(frozen=True)
class Archive:
    workers:tuple
    retired:tuple=()
    ledger:EvidenceLedger=EvidenceLedger()
    changes:tuple=()

    def apply(self,log):
        workers={w.slot_id:w for w in self.workers};retired=list(self.retired)
        for transition in log['transitions']:
            old=Worker(**transition['previous']);new=Worker(**transition['replacement'])
            current=workers[old.slot_id]
            # Ordinary migration precedes a replacement; preserve exact location
            # from the event instead of inventing an extra lifecycle event.
            if current.agent_id!=old.agent_id or current.organization_id!=old.organization_id:raise ValueError('archive lineage mismatch')
            retired.append(old);workers[old.slot_id]=new
        workers[log['slot']]=Worker(**log['after'])
        ledger=self.ledger
        if log['funded']:
            w=workers[log['slot']]
            ledger=ledger.stage(TransactionEvidence(log['transaction_id'],w.agent_id,w.organization_id,w.marketplace_id,log['round'],log['reported_feedback']))
        return Archive(tuple(workers.values()),tuple(retired),ledger,self.changes+tuple(log['transitions']))


def materialize(path):
    with gzip.open(path,'rb') as h:
        _exact(h,len(MAGIC));header=json.loads(_exact(h,U32.unpack(_exact(h,4))[0]))
    _,_,schedule,live=context(header);archive=Archive(tuple(live.workers.values()))
    for i,log in enumerate(iter_logs(path),1):
        archive=archive.apply(log)
        if i%len(schedule)==0:archive=replace(archive,ledger=archive.ledger.commit())
    return archive
