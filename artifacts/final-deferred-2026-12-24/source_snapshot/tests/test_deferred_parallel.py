from dataclasses import replace
from pathlib import Path
import time
import pytest

from agentonomics.deferred_campaign import create_workers,close_workers,worker,design,QUOTA
from agentonomics.stress_stream import StressConfig,iter_logs,run
from agentonomics.stress_analysis import aggregate,ordinary_logs
from agentonomics.reset_planning import ResetPlanner,ReferenceResetPlanner
from agentonomics.planning import Counts,PlanningParameters,PlanningState,WorkerStatistics
from agentonomics.reputation import Institution
from reset_oracle import oracle


def test_registered_final_design_has_no_new_experiments():
    cells=design()
    assert len(cells)==50 and sum(c['new'] for c in cells)==30
    assert sum(c['new'] and c['experiment']=='organization' for c in cells)==20
    assert sum(c['new'] and c['experiment']=='pulse' for c in cells)==10
    assert {c['level'] for c in cells if c['experiment']=='organization'}=={None,0,1}


@pytest.mark.parametrize('i',list(Institution))
@pytest.mark.parametrize('K',[0,1])
def test_full_H3_reference_and_independent_oracle(i,K):
    settings=PlanningParameters(i,True,horizon=3,migration=0,involuntary_replacement=0)
    state=PlanningState((WorkerStatistics(0,(Counts(),Counts())),WorkerStatistics(1,(Counts(),Counts()))),Counts(),0)
    a=ResetPlanner(settings,organization_reset_cost=K);b=ReferenceResetPlanner(settings,organization_reset_cost=K)
    x=a.solve(state);y=b.solve(state);z=oracle(state,settings,a.economics,a.reputation,K)
    assert x.value==pytest.approx(y.value,abs=1e-10)
    assert x.value==pytest.approx(float(z[0]),abs=1e-10)
    assert (x.action,x.delivery_if_funded)==(y.action,y.delivery_if_funded)==(z[1],z[2])
    a.clear_cache();b.clear_cache()


def test_four_spawn_workers_match_serial_trajectories_and_full_streams(tmp_path):
    fixtures=[dict(kind='organization',institution='C2',epsilon=0,K=0),
              dict(kind='organization',institution='C5',epsilon=.05,K=1),
              dict(kind='pulse',institution='C3',epsilon=0,K=None),
              dict(kind='pulse',institution='C4',epsilon=.05,K=None)]
    tasks=[];serial=[]
    for i,config in enumerate(fixtures):
        path=tmp_path/f'serial-{i}.gz'
        task=dict(cell={},seed=0,fixture=config,rounds=103 if config['kind']=='pulse' else 8,population=1,path=str(path))
        serial.append(worker(task));tasks.append(dict(task,path=str(tmp_path/f'parallel-{i}.gz')))
    slots=create_workers()
    try:
        for slot,task in zip(slots,tasks,strict=True):slot['task']=task;slot['pipe'].send(task)
        for slot,expected in zip(slots,serial,strict=True):
            assert slot['pipe'].poll(40),'validation worker timeout'
            result=slot['pipe'].recv();slot['task']=None
            assert result['ok'],result
            actual=result['result']
            assert actual['logs']==expected['logs']
            assert Path(actual['path']).read_bytes()==Path(expected['path']).read_bytes()
    finally:close_workers(slots)


def test_new_accounting_cost_not_double_charged_and_partial_checks(tmp_path):
    p=tmp_path/'events.gz';run(StressConfig('organization','C4',0,1),0,p,rounds=8,population=1,namespace='deferred-validation')
    result=aggregate(iter_logs(p),population=1,rounds=8,windows={'fixture':(1,8)})
    c=result['fixture']['counts'];m=result['fixture']['metrics']
    assert m['welfare']==pytest.approx((1.6*c['successes']-c['agent_cost']-c['organization_cost'])/8)
    assert c['offers']==8
    with pytest.raises(ValueError,match='incomplete'):aggregate(list(iter_logs(p))[:-1],population=1,rounds=8,windows={'fixture':(1,8)})


def test_shared_quota_counts_old_artifacts_and_all_live_leases():
    from agentonomics.deferred_campaign import admit,LIMIT,RESERVE
    admit(300*1024**2,3*QUOTA)
    with pytest.raises(RuntimeError,match='shared storage'):admit(LIMIT-RESERVE-4*QUOTA,3*QUOTA)


def test_orphan_wrong_namespace_or_shape_is_not_adopted(tmp_path):
    path=tmp_path/'tiny.gz';run(StressConfig('organization','C4',0,0),0,path,rounds=2,population=1,namespace='deferred-validation')
    task=dict(cell=dict(new=True,experiment='organization',institution='C4',epsilon=0,level=0,id=0),seed=0,path=str(path),lease_bytes=QUOTA)
    with pytest.raises(RuntimeError,match='orphan provenance'):worker(task)


def test_final_all_5000_key_report_on_independent_null_summaries(tmp_path,monkeypatch):
    import json
    from agentonomics import deferred_report
    from agentonomics.deferred_campaign import connect
    from agentonomics.campaign import digest,encode_summary
    from agentonomics.stress_analysis import metrics,WINDOWS
    m=dict(cells=design(),seeds=list(range(100)),artifact_root=str(tmp_path))
    monkeypatch.setattr(deferred_report,'verify',lambda _:m)
    (tmp_path/'frozen_manifest.json').write_text('{}')
    evidence=tmp_path/'fixture';evidence.write_bytes(b'analytical summaries only')
    summary={}
    for name,(lo,hi) in WINDOWS.items():
        n=20*(hi-lo+1);c=dict(offers=n,funded=n,successes=n//2,agent_cost=0,organization_cost=0)
        summary[name]=dict(counts=c,metrics=metrics(c),organizations={})
    db=connect(tmp_path)
    for seed in range(100):
        summary['audit']=dict(count=10000,draw_sha256=f'fixture-seed-{seed}',complete_stream_verified=True)
        payload=encode_summary(summary)
        db.executemany('INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?)',[(seed,c['id'],str(evidence),digest(evidence),payload,0,32,1024,'{}','new' if c['new'] else 'primary') for c in m['cells']])
    db.commit();db.close()
    deferred_report.report(tmp_path)
    results=json.loads((tmp_path/'analysis/all_paired_comparisons.json').read_text())
    assert len(results)==(20*3+10*5)*12
    assert all(r['n']==100 and r['mean']==0 and r['p_raw']==1 for r in results)
    assert json.loads((tmp_path/'analysis/completion.json').read_text())['all_predeclared_experimental_campaigns_complete']
