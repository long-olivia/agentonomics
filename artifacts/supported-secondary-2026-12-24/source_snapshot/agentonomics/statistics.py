"""Paired-replication Student-t inference and one joint Holm family.

SPEC §8; A22/P08. No normal approximation, transaction-level replication,
effect-dependent stopping, or exclusion of nonestimable tests.
"""
from functools import lru_cache
from math import exp, fsum, isfinite, lgamma, log, log1p, sqrt


def _beta_fraction(a, b, x):
    tiny = 1e-300
    def safe(v):
        return v if abs(v) >= tiny else tiny
    c, d = 1.0, 1 / safe(1 - (a+b)*x/(a+1))
    value = d
    for m in range(1, 10001):
        for numerator in (m*(b-m)*x/((a+2*m-1)*(a+2*m)),
                          -(a+m)*(a+b+m)*x/((a+2*m)*(a+2*m+1))):
            d = 1 / safe(1 + numerator*d)
            c = safe(1 + numerator/c)
            delta = d*c
            value *= delta
        if abs(delta-1) < 3e-14:
            return value
    raise ArithmeticError("incomplete beta fraction did not converge")


def regularized_beta(x, a, b):
    if not (0 <= x <= 1 and a > 0 and b > 0):
        raise ValueError("invalid beta arguments")
    if x in (0, 1):
        return float(x)
    factor = exp(lgamma(a+b)-lgamma(a)-lgamma(b)+a*log(x)+b*log1p(-x))
    if x < (a+1)/(a+b+2):
        return factor*_beta_fraction(a,b,x)/a
    return 1-factor*_beta_fraction(b,a,1-x)/b


def t_two_sided(t, df):
    if type(df) is not int or df < 1 or not isfinite(t):
        raise ValueError("finite t and positive integer df required")
    return min(1.0, max(0.0, regularized_beta(df/(df+t*t), df/2, .5)))


@lru_cache(maxsize=128)
def t_critical(df, alpha=.05):
    if not 0 < alpha < 1:
        raise ValueError("invalid alpha")
    lo, hi = 0.0, 1.0
    while t_two_sided(hi, df) > alpha:
        hi *= 2
    for _ in range(80):
        mid=(lo+hi)/2
        if t_two_sided(mid,df) > alpha:
            lo=mid
        else:
            hi=mid
    return (lo+hi)/2


def estimate(values):
    values=tuple(values)
    if not values or any(not isfinite(x) for x in values):
        raise ValueError("nonempty finite observations required")
    n=len(values)
    constant=all(x==values[0] for x in values)
    mean=values[0] if constant else fsum(values)/n
    sd=(0.0 if constant else sqrt(fsum((x-mean)**2 for x in values)/(n-1))) if n>1 else None
    se=sd/sqrt(n) if sd is not None else None
    interval=[mean-t_critical(n-1)*se,mean+t_critical(n-1)*se] if n>1 else [None,None]
    # A constant vector has no estimable Student-t statistic, even when its
    # mean is nonzero. Keep conservative p=1 in all 26 tests (SPEC §8).
    reason="fewer_than_two_replications" if n<2 else "zero_replication_variance" if sd==0 else None
    p=1.0 if reason else t_two_sided(mean/se,n-1)
    return dict(n=n,mean=mean,sd=sd,se=se,ci95_pointwise=interval,p_raw=p,nonestimable_reason=reason)


def holm(pvalues):
    pvalues=tuple(pvalues)
    if any(not isfinite(p) or not 0<=p<=1 for p in pvalues):
        raise ValueError("p-values must be in [0,1]")
    adjusted=[None]*len(pvalues)
    previous=0.0
    for rank,index in enumerate(sorted(range(len(pvalues)),key=lambda j:(pvalues[j],j))):
        previous=max(previous,min(1.0,(len(pvalues)-rank)*pvalues[index]))
        adjusted[index]=previous
    return adjusted


def cell_key(cell):
    return (cell['institution'],cell['migration'],cell['involuntary_replacement'],
            cell['voluntary_replacement_enabled'],cell['experimentation'])


def contrast_counts(cell_counts, contrasts):
    """Integer numerator contrasts prevent spurious floating zero variance.

    Inputs contain success/offer counts per cell for ONE replication. Every
    scheduled organization has the same opportunity denominator (SPEC §§3,8).
    """
    results=[]
    for contrast in contrasts:
        numerator=0
        denominator=None
        for coefficient,institution,r,z,e in contrast['terms']:
            successes,offers=cell_counts[(institution,.25,r,z,e)]
            if type(successes) is not int or type(offers) is not int or not 0<=successes<=offers or offers<1:
                raise ValueError("valid integer success/offer counts required")
            if denominator is not None and denominator!=offers:
                raise ValueError("paired cells must have equal offer denominators")
            denominator=offers
            numerator+=coefficient*successes
        results.append(numerator/denominator)
    return results
