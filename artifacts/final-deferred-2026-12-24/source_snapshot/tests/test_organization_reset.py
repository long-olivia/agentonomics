from dataclasses import replace
import pytest

from agentonomics.economics import EconomicParameters
from agentonomics.planning import Counts,PlanningParameters,PlanningState,WorkerStatistics
from agentonomics.reputation import Institution,ReputationParameters
from agentonomics.randomness import EventRandomness
from agentonomics.runner import initialize_market
from agentonomics.reset_planning import ResetPlanner,ReferenceResetPlanner,empty_organization
from agentonomics.stress_stream import Archive,Lifecycle,StressConfig,iter_logs,materialize,run,schedules
from reset_oracle import oracle


def state():return PlanningState((WorkerStatistics(0,(Counts(1,2),Counts())),WorkerStatistics(1,(Counts(),Counts(1,1)))),Counts(3,4),0)


@pytest.mark.parametrize('i',list(Institution))
@pytest.mark.parametrize('K',[0,1])
@pytest.mark.parametrize('epsilon',[0,.05])
def test_organization_reset_reference_and_independent_fraction_oracle(i,K,epsilon):
    settings=PlanningParameters(i,True,horizon=2,experimentation=epsilon,report_error=.1)
    s=state();a=ResetPlanner(settings,organization_reset_cost=K);b=ReferenceResetPlanner(settings,organization_reset_cost=K)
    x=a.solve(s);y=b.solve(s);z=oracle(s,settings,a.economics,a.reputation,K)
    assert x.value==pytest.approx(y.value,abs=1e-10)
    assert x.value==pytest.approx(float(z[0]),abs=1e-10)
    assert (x.action,x.delivery_if_funded)==(y.action,y.delivery_if_funded)==(z[1],z[2])
    assert s==state();a.clear_cache();b.clear_cache()


def test_hand_h1_fresh_reset_funding_equality_and_ties():
    s=PlanningState((WorkerStatistics(0,(Counts(0,1),Counts())),),Counts(0,1),0)
    settings=PlanningParameters(Institution.PORTABLE_ORGANIZATION,True,horizon=1,migration=0,involuntary_replacement=0)
    cheap=ResetPlanner(settings,organization_reset_cost=0).solve(s)
    assert (cheap.action,cheap.value,cheap.delivery_if_funded)==('organization',1,False)
    costly=ResetPlanner(settings,organization_reset_cost=1).solve(s)
    assert (costly.action,costly.value,costly.delivery_if_funded)==('none',0,None)
    # Equal agent/organization value: avoid the broader reset.
    settings=replace(settings,institution=Institution.PORTABLE_AGENT)
    tied=ResetPlanner(settings,organization_reset_cost=.1).solve(s)
    assert tied.action=='agent' and tied.value==pytest.approx(.9)
    fresh=ResetPlanner(settings,organization_reset_cost=0).solve(empty_organization(s))
    assert fresh.action=='none' and fresh.value==1


@pytest.mark.parametrize('epsilon',[0,.05])
def test_reset_cost_outside_refusal_funding_branches(epsilon):
    settings=PlanningParameters(Institution.PORTABLE_ORGANIZATION,True,horizon=1,experimentation=epsilon)
    result=ResetPlanner(settings,reputation=ReputationParameters(1,3),organization_reset_cost=1).solve(empty_organization(state()))
    alternative=next(a for a in result.alternatives if a.action=='organization')
    assert alternative.funding_probability==epsilon
    assert alternative.value==pytest.approx(-1+epsilon)


def test_organization_transition_retires_every_alias_preserves_locations_and_archive():
    s=schedules(1)[0];source=EventRandomness('deferred-validation',0)
    initial=initialize_market((s,),('left','right'),source);live=Lifecycle(initial)
    live.stage(s.worker_order[0],False,'old-report');live.commit()
    before=dict(live.workers);oldcounts=live.org[s.organization_id]
    live.replace_organization(s,'new-org',dict(zip(s.worker_order,('new1','new2'))))
    assert oldcounts==Counts(0,1) and live.org[s.organization_id]==Counts()
    for slot in s.worker_order:
        assert live.workers[slot].organization_id=='new-org'
        assert live.workers[slot].marketplace_id==before[slot].marketplace_id
        assert all(c==Counts() for c in live.local[slot])
        assert before[slot].agent_id in live.used_agents
    with pytest.raises(ValueError):live.replace_organization(s,'new-org',dict(zip(s.worker_order,('n3','n4'))))


@pytest.mark.parametrize('i',list(Institution))
def test_stream_reference_trajectory_archive_replay_and_costs(i,tmp_path):
    config=StressConfig('organization',i.value,.05,0)
    a=tmp_path/'optimized.gz';b=tmp_path/'reference.gz';c=tmp_path/'replay.gz'
    for p,cls in ((a,None),(b,ReferenceResetPlanner),(c,None)):
        run(config,0,p,rounds=8,population=1,planner_class=cls,namespace='deferred-validation')
    actual=list(iter_logs(a));reference=list(iter_logs(b))
    for x,y in zip(actual,reference,strict=True):
        for k in ('value','agent_gap','organization_gap','delivery_gap'):
            if x['choice'][k] is not None:assert x['choice'][k]==pytest.approx(y['choice'][k],abs=1e-10)
        x=dict(x,choice={k:v for k,v in x['choice'].items() if k in ('action','delivery')})
        y=dict(y,choice={k:v for k,v in y['choice'].items() if k in ('action','delivery')})
        assert x==y
    assert a.read_bytes()==c.read_bytes()
    archive=materialize(a)
    assert len(archive.ledger.committed)==sum(l['funded'] for l in actual)
    assert not archive.ledger.pending
    for l in actual:
        assert l['reset_cost']==(0 if l['action']=='organization' else .1 if l['action']=='agent' else 0)
        assert l['welfare']==pytest.approx(l['buyer_payoff']+l['organization_payoff'])
        if l['action']=='organization':
            assert len([t for t in l['transitions'] if t['reason']=='organization'])==2
            assert l['organization_before']!=l['organization_after']
        for obs in (l['observation'],l['observation_before']):
            if i.value in ('C1','C2','C3'):assert obs['organization'] is None
            if i.value in ('C1','C4'):assert obs['agent'] is None


def test_corruption_and_archived_report_labels(tmp_path):
    path=tmp_path/'reset.gz';run(StressConfig('organization','C4',0,0),0,path,rounds=6,population=1,namespace='deferred-validation')
    logs=list(iter_logs(path));archive=materialize(path)
    assert len({r.organization_id for r in archive.ledger.committed})>1
    assert len(archive.retired)>0
    old_reports=archive.ledger.committed
    assert all(r.organization_id==l['organization_after'] for r,l in zip(old_reports,(l for l in logs if l['funded']),strict=True))
    damaged=tmp_path/'bad.gz';damaged.write_bytes(path.read_bytes()[:-5])
    with pytest.raises((EOFError,ValueError)):list(iter_logs(damaged))
