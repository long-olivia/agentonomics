"""Independent analytic fixtures for SPEC §8's 26 paired contrasts/P08."""
from fractions import Fraction as F
from math import atan, exp, isclose, lgamma, pi, sqrt, tan

import pytest

from agentonomics.length_benchmark import primary_cells, primary_contrasts
from agentonomics.primary_report import paired_results
from agentonomics.statistics import cell_key, contrast_counts, estimate, holm, t_critical, t_two_sided


@pytest.mark.parametrize('df,critical',[(1,1/tan(pi/40)),(2,sqrt(2*.95**2/(1-.95**2))),
                                      (4,2.7764451051977987),(99,1.9842169515086827)])
def test_student_t_critical_known_quantiles(df,critical):
    assert t_critical(df)==pytest.approx(critical,abs=2e-10)


@pytest.mark.parametrize('t',[0,.25,1,3,10])
def test_t_tails_independent_cauchy_and_df2_identities(t):
    assert t_two_sided(t,1)==pytest.approx(1-2*atan(t)/pi,abs=2e-13)
    assert t_two_sided(t,2)==pytest.approx(1-t/sqrt(t*t+2),abs=2e-13)


@pytest.mark.parametrize('df,t',[(4,.7),(30,2),(99,1.9842169515086827),(99,3)])
def test_t_tail_independent_simpson_density_quadrature(df,t):
    # Integrate NIST's PDF independently; no incomplete-beta implementation.
    steps=20000
    h=t/steps
    normalizer=exp(lgamma((df+1)/2)-lgamma(df/2))/sqrt(df*pi)
    pdf=lambda x:normalizer*(1+x*x/df)**(-(df+1)/2)
    integral=h/3*(pdf(0)+pdf(t)+sum((4 if j%2 else 2)*pdf(j*h) for j in range(1,steps)))
    assert t_two_sided(t,df)==pytest.approx(1-2*integral,abs=5e-12)


def test_mean_sd_ci_p_independent_hand_calculations():
    a=estimate([0,2])
    assert a['mean']==1 and a['sd']==pytest.approx(sqrt(2))
    assert a['p_raw']==pytest.approx(.5)
    assert a['ci95_pointwise']==pytest.approx([1-12.706204736432095,1+12.706204736432095])
    b=estimate([0,1,2])
    assert b['mean']==1 and b['sd']==1
    assert b['p_raw']==pytest.approx(1-sqrt(3/5))
    assert b['ci95_pointwise']==pytest.approx([1-4.302652729911275/sqrt(3),1+4.302652729911275/sqrt(3)])


@pytest.mark.parametrize('constant',[0,.3,1/3,-.2])
def test_nonestimable_constant_tests_remain_conservative(constant):
    a=estimate([constant]*100)
    assert a['sd']==0 and a['p_raw']==1
    assert a['ci95_pointwise']==[constant,constant]
    assert a['nonestimable_reason']=='zero_replication_variance'


def test_joint_holm_manual_family_and_ties():
    assert holm([.01,.04,.03])==pytest.approx([.03,.06,.06])
    assert holm([.001,.01,.05]+[1]*23)==pytest.approx([.026,.25,1]+[1]*23)
    assert holm([.01,.01,.2])==pytest.approx([.03,.03,.2])


def fixture_counts():
    # Independent polynomial potential outcomes, exact rational counts. Each
    # coefficient determines a closed-form contrast without summing its terms.
    cells=primary_cells()
    by_seed={}
    for seed in range(100):
        sign=1 if seed%2 else -1
        counts={}
        for c in cells:
            i=int(c['institution'][1]);R=int(c['involuntary_replacement']!=0)
            Z=int(c['voluntary_replacement_enabled']);E=int(c['experimentation']!=0)
            q=i*F(1,20)+i*R*F(1,100)+i*Z*F(1,50)+i*E*F(3,100)+i*R*Z*F(1,25)+i*Z*E*F(1,200)+sign*i*(1+R+Z+E)*F(1,1000)
            counts[cell_key(c)]=(int(q*1000000),1000000)
        by_seed[seed]=counts
    return by_seed


def test_all_26_contrasts_and_replication_uncertainty_independent_polynomial_fixture():
    m=dict(cells=primary_cells(),primary_contrasts=primary_contrasts(),replication_seeds=list(range(100)))
    results=paired_results(fixture_counts(),m)
    assert len(results)==26
    for row in results:
        first=row['terms'][0]
        Z=int(first[3]);E=int(first[4]!=0);i=int(first[1][1])
        if row['family']=='portability':
            expected=.05+.02*Z+.03*E+.005*Z*E
            amplitude=.001*(1+Z+E)
        elif row['family']=='turnover':
            expected=(i-3)*(.01+.04*Z);amplitude=(i-3)*.001
        elif row['family']=='strategic':
            expected=(i-3)*(.02+.005*E);amplitude=(i-3)*.001
        else:
            expected=i*(.03+.005*Z);amplitude=i*.001
        assert row['mean']==pytest.approx(expected,abs=1e-14)
        assert row['sd']==pytest.approx(amplitude*sqrt(100/99),abs=1e-14)
        half=1.9842169515086827*amplitude/sqrt(99)
        assert row['ci95_pointwise']==pytest.approx([expected-half,expected+half],abs=1e-13)
        assert row['n']==100
    # A missing seed/cell is not silently replaced or used for interim inference.
    missing=fixture_counts();missing.pop(99)
    with pytest.raises(ValueError,match='all and only frozen seeds'):
        paired_results(missing,m)
    missing=fixture_counts();missing[0].pop(next(iter(missing[0])))
    with pytest.raises(ValueError,match='all and only frozen cells'):
        paired_results(missing,m)


def test_invalid_inference_inputs():
    with pytest.raises(ValueError):estimate([])
    with pytest.raises(ValueError):estimate([float('nan')])
    with pytest.raises(ValueError):holm([1.01])
    with pytest.raises(ValueError):t_two_sided(1,0)
    with pytest.raises(ValueError):contrast_counts({('C3',.25,0,False,0):(2,1)},[dict(terms=[[1,'C3',0,False,0]])])


def test_all_26_null_and_negative_fixtures_are_retained():
    m=dict(cells=primary_cells(),primary_contrasts=primary_contrasts(),replication_seeds=list(range(100)))
    counts=fixture_counts()
    positive=paired_results(counts,m)
    negative=paired_results({s:{k:(n-d,n) for k,(d,n) in cells.items()} for s,cells in counts.items()},m)
    for a,b in zip(positive,negative,strict=True):
        assert b['mean']==pytest.approx(-a['mean'],abs=1e-14)
        assert b['sd']==pytest.approx(a['sd'],abs=1e-14)
        assert b['p_raw']==pytest.approx(a['p_raw'])
        assert b['ci95_pointwise']==pytest.approx([-a['ci95_pointwise'][1],-a['ci95_pointwise'][0]])
    null=paired_results({s:{cell_key(c):(2000,8000) for c in m['cells']} for s in range(100)},m)
    assert len(null)==26
    assert all(r['mean']==0 and r['p_raw']==r['p_holm']==1 and not r['reject_joint_holm_05'] for r in null)
