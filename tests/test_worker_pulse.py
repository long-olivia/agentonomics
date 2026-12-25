import pytest
from dataclasses import replace
from agentonomics.market import MarketState
from agentonomics.planning import Counts
from agentonomics.randomness import EventKey,EventRandomness
from agentonomics.reputation import Institution,ReputationParameters
from agentonomics.runner import SimulationRunner,initialize_market
from agentonomics.stress_stream import Lifecycle,StressConfig,iter_logs,materialize,run,schedules


def test_pulse_is_exactly_once_costless_and_evidence_free():
    schedule=schedules(2);source=EventRandomness('deferred-validation',0)
    initial=initialize_market(schedule,('left','right'),source);live=Lifecycle(initial)
    live.stage(schedule[0].worker_order[0],False,'old-evidence');live.commit()
    live.round=101;before=dict(live.workers);organization=dict(live.org)
    transitions=live.pulse(source,schedule)
    assert len(transitions)==4 and live.org==organization and not live.pending
    for slot,w in live.workers.items():
        assert w.agent_id!=before[slot].agent_id
        assert (w.organization_id,w.marketplace_id)==(before[slot].organization_id,before[slot].marketplace_id)
        assert all(c==Counts() for c in live.local[slot])
    # Same deterministic IDs are retired permanently and cannot be issued twice.
    with pytest.raises(ValueError):live.pulse(source,schedule)
    live.round=100
    with pytest.raises(ValueError):live.pulse(source,schedule)


@pytest.mark.parametrize('i',list(Institution))
@pytest.mark.parametrize('epsilon',[0,.05])
def test_pulse_ordinary_reference_planner_and_trajectory_agree(i,epsilon,tmp_path):
    config=StressConfig('pulse',i.value,epsilon);source=EventRandomness('deferred-validation',0)
    schedule=schedules(1);initial=initialize_market(schedule,('left','right'),source)
    reference=SimulationRunner(config.settings(),schedule,source).run(initial,100)
    # Independent full-ledger boundary replacement. Identity events are logged
    # by stress archive; old reports stay attached to their authentic old IDs.
    workers=tuple(replace(w,agent_id=source.opaque_identifier(EventKey(schedule[0].latent_id,w.slot_id,100),'pulse-agent')) for w in reference.final_state.workers)
    after=MarketState(reference.final_state.marketplaces,workers,101,reference.final_state.ledger,
                      reference.final_state.retired_workers+reference.final_state.workers,reference.final_state.identity_changes)
    continued=SimulationRunner(config.settings(),schedule,source).run(after,3)
    path=tmp_path/'pulse.gz';again=tmp_path/'again.gz'
    run(config,0,path,rounds=103,population=1,namespace='deferred-validation')
    run(config,0,again,rounds=103,population=1,namespace='deferred-validation')
    assert path.read_bytes()==again.read_bytes()
    logs=list(iter_logs(path));assert len(logs)==103
    for log,ref in zip(logs,reference.opportunities+continued.opportunities,strict=True):
        assert log['funded']==ref.funded and log['delivery']==ref.actual_delivery
        assert log['after']['agent_id']==ref.agent_after
        assert log['q']==ref.funding_probability
        assert log['observation']['effective_score']==ref.buyer_observation.effective_score
        assert log['choice']['value']==pytest.approx(ref.choice.value,abs=1e-10)
        assert log['welfare']==pytest.approx(ref.welfare)
        assert log['reset_cost']==0
    assert sum(t['reason']=='pulse' for log in logs for t in log['transitions'])==2
    assert not any(log['transitions'] for log in logs if log['round']!=101)
    archive=materialize(path)
    assert archive.ledger.committed[:100]==reference.final_state.ledger.committed
    assert len(archive.retired)==2 and not archive.ledger.pending
    assert archive.ledger.committed==continued.final_state.ledger.committed


@pytest.mark.parametrize('i',[Institution.NONE,Institution.PORTABLE_ORGANIZATION])
def test_institutional_pulse_score_and_action_invariance(i,tmp_path):
    config=StressConfig('pulse',i.value,0);source=EventRandomness('deferred-validation',0);schedule=schedules(1)
    baseline=SimulationRunner(config.settings(),schedule,source).run(initialize_market(schedule,('left','right'),source),103)
    path=tmp_path/'pulse.gz';run(config,0,path,rounds=103,population=1,namespace='deferred-validation')
    logs=list(iter_logs(path))
    assert [(x['funded'],x['delivery'],x['observation']['effective_score']) for x in logs]==[(x.funded,x.actual_delivery,x.buyer_observation.effective_score) for x in baseline.opportunities]
