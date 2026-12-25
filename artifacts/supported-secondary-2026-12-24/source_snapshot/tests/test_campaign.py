"""Campaign transaction/resume tests use dummy files, never production runs."""
from dataclasses import asdict
import json
from pathlib import Path

import pytest

from agentonomics import campaign
from agentonomics.economics import EconomicParameters
from agentonomics.length_benchmark import primary_cells,primary_contrasts
from agentonomics.planning import PlanningParameters
from agentonomics.policies import Policy
from agentonomics.reputation import Institution,ReputationParameters


def approved():
    return dict(namespace='production',replication_seeds=list(range(100)),organizations=20,
        workers_per_organization=2,rounds=500,planning_horizon=3,marketplaces=['left','right'],
        transient_rounds=[1,100],primary_rounds=[101,500],full_run_rounds=[1,500],
        cells=primary_cells(),primary_contrasts=primary_contrasts(),price=1,service_value=2,
        delivery_cost=.4,replacement_cost=.1,discount=.95,alpha=1,beta=1,agent_weight=.5,
        report_error=0,runs=8000,opportunities=80000000,policy='optimizer',
        execution=dict(concurrency=1,cache_capacity=32768),storage=dict(ceiling_bytes=2*1024**3))


def test_manifest_freeze_and_tamper_detection(tmp_path):
    src=tmp_path/'approved.json';src.write_text(json.dumps(approved()))
    out=tmp_path/'campaign'
    campaign.freeze(src,out)
    m=campaign.verify(out)
    assert m['status']=='FROZEN_PRIMARY_USER_APPROVED'
    assert m['primary_contrasts']==primary_contrasts()
    assert (out/'frozen_manifest.sha256').read_text().strip()==campaign.digest(out/'frozen_manifest.json')
    frozen=out/'frozen_manifest.json'
    frozen.chmod(0o644);frozen.write_text(frozen.read_text()+' ')
    with pytest.raises(RuntimeError,match='manifest changed'):campaign.verify(out)


@pytest.mark.parametrize('key,value',[('replication_seeds',[0]),('rounds',499),('planning_horizon',5)])
def test_unapproved_design_changes_rejected(key,value):
    m=approved();m[key]=value
    with pytest.raises(AssertionError):campaign.validate_manifest(m)


def test_orphan_adoption_resume_idempotence_and_missing_evidence(tmp_path,monkeypatch):
    m=approved();m['cells']=m['cells'][:1]  # Dummy unit test only; verify stubbed.
    monkeypatch.setattr(campaign,'verify',lambda _:m)
    path=tmp_path/'events'/'000'/'00.agn.gz';path.parent.mkdir(parents=True);path.write_bytes(b'fixture')
    schedules=[dict(organization_id=f'org-{i}',latent_id=f'principal-{i}',
                    worker_order=[f'slot-{i}-1',f'slot-{i}-2']) for i in range(1,21)]
    header=dict(namespace='production',replication=0,rounds=500,settings=asdict(PlanningParameters(Institution.NONE,False,migration=0,involuntary_replacement=0)),
        markets=['left','right'],schedules=schedules,economics=asdict(EconomicParameters()),
        reputation=asdict(ReputationParameters()),policy=Policy.OPTIMIZER.value,initial=dict(kind='keyed-empty'))
    monkeypatch.setattr(campaign,'read_header',lambda _:header)
    monkeypatch.setattr(campaign,'iter_logs',lambda _:iter(()))
    calls=[]
    summary={name:dict(counts=dict(offers=n)) for name,n in (('full',10000),('transient',2000),('primary',8000))}
    summary['audit']=dict(draw_sha256='fixture')
    monkeypatch.setattr(campaign,'aggregate',lambda *a,**kw:calls.append(kw) or summary)
    monkeypatch.setattr(campaign.StreamingRunner,'run_to_disk',lambda *a,**kw:pytest.fail('orphan must be adopted without a simulation'))
    campaign.run_seed(tmp_path,0)
    campaign.run_seed(tmp_path,0)
    assert len(calls)==1
    db=campaign.connect(tmp_path)
    assert db.execute('SELECT COUNT(*) FROM runs').fetchone()[0]==1
    assert campaign.decode_summary(db.execute('SELECT metrics FROM runs').fetchone()[0])==summary
    db.close()
    path.unlink()
    with pytest.raises(RuntimeError,match='evidence missing or changed'):campaign.run_seed(tmp_path,0)


def test_final_report_forbids_interim_inference(tmp_path,monkeypatch):
    from agentonomics.primary_report import report
    monkeypatch.setattr(campaign,'verify',lambda _:approved())
    db=campaign.connect(tmp_path);db.close()
    with pytest.raises(RuntimeError,match='no interim inference'):report(tmp_path)


def test_final_8000_key_report_pipeline_on_null_summary_fixtures(tmp_path,monkeypatch):
    # These are hand-written database summaries, not simulation executions.
    # Exercise final-only CSV/JSON/report paths before the actual campaign.
    from agentonomics.aggregation import metrics
    from agentonomics.primary_report import report
    m=approved()
    monkeypatch.setattr(campaign,'verify',lambda _:m)
    evidence=tmp_path/'fixture.evidence';evidence.write_bytes(b'fixture evidence')
    (tmp_path/'frozen_manifest.json').write_text(json.dumps(m))
    db=campaign.connect(tmp_path)
    for seed in range(100):
        summary={}
        for name,n in (('full',10000),('transient',2000),('primary',8000)):
            c=dict(offers=n,funded=n//2,successes=n//4,voluntary=0,evasion=0,involuntary=0)
            met=metrics(c)
            met['organization_profit_distribution']=dict(min=.4,max=.4,sd=0,worst_decile_mean=.4)
            summary[name]=dict(counts=c,metrics=met,event_conditioned={},refusal_run_histogram={},recovery_histogram={})
        summary['audit']=dict(draw_sha256=f'fixture-seed-{seed}',complete_footer_and_accounting_audit=True)
        payload=campaign.encode_summary(summary)
        db.executemany('INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?)',
            [(seed,c,'fixture.evidence',campaign.digest(evidence),payload,f'fixture-seed-{seed}',0,16,1024,'{}') for c in range(80)])
    db.commit();db.close()
    report(tmp_path)
    contrasts=json.loads((tmp_path/'analysis'/'primary_contrasts.json').read_text())
    assert len(contrasts)==26
    assert all(c['n']==100 and c['mean']==0 and c['p_holm']==1 for c in contrasts)
    completion=json.loads((tmp_path/'analysis'/'completion.json').read_text())
    assert completion['primary_complete'] and not completion['full_experiment_complete']
    assert (tmp_path/'analysis'/'all_cells_all_windows.csv').exists()
