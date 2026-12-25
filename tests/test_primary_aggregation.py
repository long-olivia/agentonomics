"""Independent explicit event/payoff fixtures; no optimizer or simulation runs."""
from types import SimpleNamespace as S
from math import sqrt
import pytest

from agentonomics.aggregation import aggregate,metrics


def event(t,slot,agent,funded,delivery,*,org='org',voluntary=False,forced=False,
          migrated=False,market='left',score=.5,before_score=None,epsilon=.05):
    # All monetary numbers here are explicit elementary hand calculations.
    d=int(delivery is True);z=int(voluntary);x=int(funded)
    before_score=score if before_score is None else before_score
    return S(key=S(opportunity=t,worker_slot=slot),organization_id=org,agent_after=agent,
             actual_delivery=delivery,funded=funded,voluntary_replacement=voluntary,
             involuntary_turnover=forced,migrated=migrated,market_after=market,
             reputation_evasion=voluntary and score>before_score,
             reported_feedback=delivery,buyer_payoff=2*d-x,organization_payoff=x-.4*d-.1*z,
             welfare=1.6*d-.1*z,buyer_harm=x-d,
             settlement=S(buyer_transfer=-x,organization_transfer=x),
             buyer_observation=S(effective_score=score),
             before_voluntary_replacement=S(effective_score=before_score),
             funding_probability=1 if score>=.5 else epsilon,
             draws=S(migration=.7,destination=.2,involuntary=.3,funding=.8,feedback=.4))


def test_hand_counted_windows_refusal_reset_harm_costs_and_censoring():
    logs=[event(1,'s1','a',True,True),event(2,'s2','b',True,False),
          event(3,'s1','a',False,None,score=.4),
          event(4,'s2','c',True,False,voluntary=True,before_score=1/3),
          event(5,'s1','d',True,True,forced=True),
          event(6,'s2','c',False,None,score=.4,migrated=True,market='right')]
    result=aggregate(iter(logs),('org',),experimentation=.05,rounds=6,transient=2)
    a=result['primary'];m=a['metrics']
    assert (m['offers'],m['funded'],m['successes'])==(4,2,1)
    assert m['Q']==.25 and m['participation']==.5 and m['delivery_given_trade']==.5
    assert m['buyer_harm']==.25 and m['buyer_payoff_total']==0
    assert m['organization_profit_per_offer']==pytest.approx(.375)
    assert m['welfare_per_offer']==pytest.approx(.375)
    assert m['normalized_efficiency']==pytest.approx(.375/1.6)
    assert m['voluntary_per_offer']==m['evasion_per_offer']==m['involuntary_per_offer']==.25
    assert m['voluntary_after_previous_nondelivery']==1
    assert m['score_change_on_voluntary']==pytest.approx(1/6)
    assert m['funding_probability_change_on_voluntary']==pytest.approx(.95)
    assert m['signal_MSE_given_trade']==.25
    assert result['transient']['metrics']['Q']==.5
    assert result['transient']['metrics']['welfare_per_offer']==.8
    assert result['full']['metrics']['Q']==pytest.approx(1/3)
    assert result['full']['metrics']['welfare_total']==pytest.approx(3.1)
    assert a['event_conditioned']['newcomer_voluntary']==dict(offers=1,funded=1,successes=0,harm=1)
    assert a['event_conditioned']['turnover_first_offer']['successes']==1
    assert a['event_conditioned']['migration_empty_destination']['offers']==1
    assert a['refusal_run_histogram']['worker:1:left=0:right=1']==1
    assert any(k.startswith('censored_transition_migration=0_involuntary=1_voluntary=0') for k in a['recovery_histogram'])


def test_no_trades_NA_and_refusal_left_right_censoring():
    logs=[event(t,'s1' if t%2 else 's2','a' if t%2 else 'b',False,None,score=.4) for t in range(1,5)]
    result=aggregate(logs,('org',),experimentation=0,rounds=4,transient=2)
    p=result['primary']
    assert p['metrics']['delivery_given_trade'] is None
    assert p['metrics']['delivery_denominator']==0
    assert p['metrics']['Q']==p['metrics']['welfare_per_offer']==0
    assert p['refusal_run_histogram']['worker:1:left=1:right=1']==2
    assert p['refusal_run_histogram']['organization:2:left=1:right=1']==1
    assert p['recovery_histogram']['censored_window_end:offers=1:successes=0:left=1']==2


def test_all_organizations_retained_in_profit_spread_and_worst_decile():
    orgs=tuple(f'o{i}' for i in range(20))
    logs=[event(t,f's{i}',f'a{i}',True,i<10,org=org) for t in (1,2) for i,org in enumerate(orgs)]
    p=aggregate(logs,orgs,experimentation=0,rounds=2,transient=1)['primary']
    distribution=p['metrics']['organization_profit_distribution']
    assert len(p['organization_counts'])==20
    assert distribution['min']==distribution['worst_decile_mean']==pytest.approx(.6)
    assert distribution['max']==1
    assert distribution['sd']==pytest.approx(.2*sqrt(20/19))
    assert p['metrics']['Q']==.5


def test_invalid_order_incomplete_or_bad_economics_rejected():
    a=event(1,'s','a',True,True)
    with pytest.raises(ValueError,match='incomplete'):aggregate([a],('org',),experimentation=0,rounds=2,transient=1)
    with pytest.raises(ValueError,match='order'):aggregate([event(2,'s','a',True,True)],('org',),experimentation=0,rounds=2,transient=1)
    a.welfare=100
    with pytest.raises(AssertionError):aggregate([a],('org',),experimentation=0,rounds=2,transient=1)


@pytest.mark.parametrize('deliver',[False,True])
def test_stream_decoder_integration_against_analytic_control(deliver,tmp_path):
    from agentonomics.planning import PlanningParameters
    from agentonomics.policies import Policy
    from agentonomics.randomness import EventRandomness
    from agentonomics.reputation import Institution
    from agentonomics.runner import OrganizationSchedule,initialize_market
    from agentonomics.streaming import StreamingRunner,iter_logs
    schedules=(OrganizationSchedule('org','latent',('s1','s2')),)
    source=EventRandomness('aggregation-fixture',0)
    initial=initialize_market(schedules,('left','right'),source)
    policy=Policy.ALWAYS_DELIVER if deliver else Policy.ALWAYS_WITHHOLD
    path=tmp_path/'events.gz'
    StreamingRunner(PlanningParameters(Institution.NONE,False),schedules,source,policy=policy).run_to_disk(initial,4,path)
    result=aggregate(iter_logs(path),('org',),experimentation=0,rounds=4,transient=2)
    for name,n in (('full',4),('transient',2),('primary',2)):
        m=result[name]['metrics']
        assert m['offers']==m['funded']==n
        assert m['Q']==int(deliver)
        assert m['welfare_per_offer']==pytest.approx(1.6*int(deliver))
        assert m['buyer_harm']==1-int(deliver)
