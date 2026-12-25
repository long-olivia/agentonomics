"""Registered secondary design, generic accounting and reuse proofs (§10)."""
from dataclasses import asdict,replace
import json
from math import isclose
import pytest

from agentonomics.aggregation import aggregate as primary_aggregate
from agentonomics.economics import EconomicParameters
from agentonomics.optimized import OptimizedPlanner
from agentonomics.planning import Counts,OrganizationalPlanner,PlanningParameters,PlanningState,WorkerStatistics
from agentonomics.policies import Policy
from agentonomics.randomness import EventKey,EventRandomness,EventStream
from agentonomics.reputation import Institution,ReputationParameters
from agentonomics.runner import SimulationRunner,initialize_market
from agentonomics.secondary import BASE,SWEEPS,canonical,design,key,parameters,topology
from agentonomics.secondary_aggregation import aggregate,check_economics,metrics
from agentonomics.streaming import StreamingRunner,iter_logs


def test_full_registered_design_no_missing_levels_or_silent_reductions():
    configs,panels=design()
    assert len(configs)==134 and len(panels)==220
    assert sum(e['source']=='new' for e in configs)==124
    assert len({key(e['config']) for e in configs})==134
    for sweep,levels in SWEEPS.items():
        assert len([p for p in panels if p['sweep']==sweep])==len(levels)*10
        for level in levels:
            rows=[p for p in panels if p['sweep']==sweep and p['level']==level]
            assert {(p['institution'],p['epsilon']) for p in rows}=={(i.value,e) for i in Institution for e in (0,.05)}
            for p in rows:
                c=configs[p['config_id']]['config']
                for factor,value in BASE.items():
                    expected=level if factor==sweep else value
                    if factor=='w' and p['institution']!='C5':expected=.5
                    assert c[factor]==expected


@pytest.mark.parametrize('entry',design()[0],ids=lambda entry:str(entry['id']))
def test_every_secondary_parameterization_matches_original_bellman_on_tiny_state(entry):
    # Exact enumeration independent of the reduced planner; H5 full-horizon
    # validation remains in original test_optimized.py. Here every new parameter
    # combination is independently checked at two opportunities.
    config=entry['config'];settings,economics,reputation=parameters(config)
    settings=replace(settings,horizon=min(settings.horizon,2))
    state=PlanningState(tuple(WorkerStatistics(j%2,(Counts(1,1),Counts(0,1))) for j in range(config['A'])),Counts(2,4),0)
    reference=OrganizationalPlanner(settings,economics,reputation)
    reduced=OptimizedPlanner(settings,economics,reputation)
    a=reference.solve(state);b=reduced.solve(state)
    assert (a.voluntary_replacement,a.delivery_if_funded)==(b.voluntary_replacement,b.delivery_if_funded)
    assert a.value==pytest.approx(b.value,abs=1e-10)
    assert state.organization==Counts(2,4)
    reference.clear_cache();reduced.clear_cache()


@pytest.mark.parametrize('institution',list(Institution)[:4])
def test_weight_irrelevance_is_exact_for_entire_logs_except_manifest(institution):
    source=EventRandomness('secondary-validation',0);schedules=topology(2)[:1]
    initial=initialize_market(schedules,('left','right'),source)
    results=[SimulationRunner(PlanningParameters(institution,True,horizon=2,experimentation=.05),
        schedules,source,reputation=ReputationParameters(agent_weight=w)).run(initial,6) for w in (0,.5,1)]
    assert results[0].opportunities==results[1].opportunities==results[2].opportunities
    assert results[0].final_state==results[1].final_state==results[2].final_state


@pytest.mark.parametrize('c,k',[(.1,0),(.8,.5),(.4,.1)])
@pytest.mark.parametrize('deliver',[False,True])
def test_generic_stream_accounting_independent_constant_control(c,k,deliver,tmp_path):
    economics=EconomicParameters(delivery_cost=c,voluntary_replacement_cost=k)
    source=EventRandomness('secondary-validation',0);schedules=topology(1)[:1]
    initial=initialize_market(schedules,('left','right'),source);path=tmp_path/'events.gz'
    runner=StreamingRunner(PlanningParameters(Institution.NONE,False),schedules,source,economics,
        policy=Policy.ALWAYS_DELIVER if deliver else Policy.ALWAYS_WITHHOLD)
    runner.run_to_disk(initial,4,path)
    result=aggregate(iter_logs(path),('org-1',),experimentation=0,economics=economics,rounds=4,transient=2)
    for name,n in (('full',4),('transient',2),('primary',2)):
        m=result[name]['metrics'];d=int(deliver)
        assert m['offers']==m['funded']==n and m['Q']==d
        assert m['welfare_per_offer']==pytest.approx((2-c)*d)
        assert m['organization_profit_per_offer']==pytest.approx(1-c*d)
        assert m['buyer_payoff_per_offer']==2*d-1
        assert m['normalized_efficiency']==d


def test_reset_costs_on_refusal_and_funding_are_hand_counted():
    c=dict(offers=4,funded=2,successes=1,voluntary=3,evasion=2,involuntary=1)
    m=metrics(c,EconomicParameters(delivery_cost=.8,voluntary_replacement_cost=.5))
    assert m['Q']==.25 and m['buyer_harm']==.25
    assert m['organization_profit_total']==pytest.approx(-.3)
    assert m['buyer_payoff_total']==0
    assert m['welfare_total']==pytest.approx(-.3)
    assert m['normalized_efficiency']==pytest.approx(-.3/4.8)


def test_baseline_aggregation_matches_frozen_primary(tmp_path):
    schedules=topology(2)[:1];source=EventRandomness('secondary-validation',0)
    path=tmp_path/'baseline.gz'
    StreamingRunner(PlanningParameters(Institution.COMBINED,True),schedules,source).run_to_disk(
        initialize_market(schedules,('left','right'),source),6,path)
    original=primary_aggregate(iter_logs(path),('org-1',),experimentation=0,rounds=6,transient=2)
    new=aggregate(iter_logs(path),('org-1',),experimentation=0,economics=EconomicParameters(),rounds=6,transient=2)
    for window in ('full','transient','primary'):
        for name,value in original[window]['metrics'].items():
            assert new[window]['metrics'][name]==value
        assert new[window]['event_conditioned']==original[window]['event_conditioned']
        assert new[window]['recovery_histogram']==original[window]['recovery_histogram']
    assert new['audit']==original['audit']


def test_report_error_changes_evidence_not_actual_payoff(tmp_path):
    schedules=topology(1)[:1];source=EventRandomness('secondary-validation',0)
    path=tmp_path/'flips.gz'
    # Explicit deterministic all-flip fixture independently checks distinction;
    # production still uses only registered e=.1.
    runner=StreamingRunner(PlanningParameters(Institution.NONE,False,report_error=1),schedules,source,
        policy=Policy.ALWAYS_WITHHOLD)
    runner.run_to_disk(initialize_market(schedules,('left','right'),source),4,path)
    result=aggregate(iter_logs(path),('org-1',),experimentation=0,economics=EconomicParameters(),rounds=4,transient=2)
    m=result['primary']['metrics']
    assert m['Q']==0 and m['buyer_harm']==1 and m['welfare_per_offer']==0
    assert m['reported_success_per_offer']==m['report_error_given_trade']==1


def test_single_worker_retains_one_offer_and_common_event_keys():
    one=topology(1);two=topology(2)
    assert len(one)==len(two)==20
    assert all(len(s.worker_order)==1 for s in one)
    assert one[0].slot(1)==two[0].slot(1)==one[0].slot(2)
    source=EventRandomness('production',7)
    assert source.uniform(EventKey('principal-1','slot-1-1',3),EventStream.FUNDING)==source.uniform(EventKey('principal-1','slot-1-1',3),EventStream.FUNDING)


def test_secondary_report_forbids_interim_inference(tmp_path,monkeypatch):
    from agentonomics import secondary_report
    from agentonomics.secondary import connect
    configs,panels=design()
    monkeypatch.setattr(secondary_report,'verify',lambda _:dict(primary_path=str(tmp_path/'primary'),seeds=list(range(100)),configs=configs,panels=panels))
    connect(tmp_path).close()
    with pytest.raises(RuntimeError,match='no interim inference'):secondary_report.report(tmp_path)


def test_complete_secondary_report_pipeline_independent_null_database(tmp_path,monkeypatch):
    # Synthetic count summaries, not simulations: all expected keys must pass
    # through final report before the real campaign is authorized to launch.
    from agentonomics import secondary_report
    from agentonomics.secondary import connect
    from agentonomics.campaign import digest,encode_summary
    configs,panels=design();primary=tmp_path/'primary';primary.mkdir()
    manifest=dict(primary_path=str(primary),seeds=list(range(100)),configs=configs,panels=panels,
                  supported_sweeps=SWEEPS,deferred=['organizational identity replacement','simultaneous worker replacement'])
    monkeypatch.setattr(secondary_report,'verify',lambda _:manifest)
    evidence=tmp_path/'fixture';evidence.write_bytes(b'count fixture only')
    summary={}
    for window,n in (('full',10000),('transient',2000),('primary',8000)):
        summary[window]=dict(counts=dict(offers=n,funded=n//2,successes=n//4,voluntary=0,evasion=0,involuntary=0),
            metrics=dict(organization_profit_distribution=dict(min=.3,max=.3,sd=0,worst_decile_mean=.3)),
            event_conditioned={},refusal_run_histogram={},recovery_histogram={})
    db=connect(tmp_path)
    for seed in range(100):
        summary['audit']=dict(complete_footer_and_accounting_audit=True)
        payload=encode_summary(summary)
        db.executemany('INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)',[
            (seed,entry['id'],str(evidence),digest(evidence),payload,f'fixed-seed-{seed}-A{entry["config"]["A"]}',0,24,1024,'{}',entry['source']) for entry in configs])
    db.commit();db.close()
    secondary_report.report(tmp_path)
    contrasts=json.loads((tmp_path/'analysis/paired_institutional_differences.json').read_text())
    assert len(contrasts)==22*2*3*9
    assert all(r['n']==100 and r['mean']==0 and r['p_raw']==1 for r in contrasts)
    robustness=json.loads((tmp_path/'analysis/whitewashing_robustness.json').read_text())
    assert len(robustness)==88 and all(r['Q_difference']==0 for r in robustness)
    done=json.loads((tmp_path/'analysis/completion.json').read_text())
    assert done['supported_secondary_complete'] and not done['full_experiment_complete']
