"""Uncached rational exhaustive oracle: report tuples, not compact counters."""
from fractions import Fraction as F


def oracle(state,settings,economics,reputation,K,h=None):
    # Convert only at root. Independent transitions below manipulate report
    # lists, independently enumerate shocks and never call production helpers.
    workers=tuple((w.marketplace,tuple((True,)*c.successes+(False,)*c.failures for c in w.local)) for w in state.workers)
    org=(True,)*state.organization.successes+(False,)*state.organization.failures
    frac=lambda x:F(str(x))
    tol=F(1,10**10)
    def solve(workers,org,index,h):
        def future(ws,reports):
            if h==1 or settings.discount==0:return F(0)
            j=(index+1)%len(ws);location=ws[j][0];total=F(0)
            for dest in range(len(ws[j][1])):
                pm=1-frac(settings.migration) if dest==location else frac(settings.migration)/(len(ws[j][1])-1)
                if not pm:continue
                for forced,pr in ((False,1-frac(settings.involuntary_replacement)),(True,frac(settings.involuntary_replacement))):
                    if not pr:continue
                    history=tuple(() for _ in ws[j][1]) if forced else ws[j][1]
                    child=ws[:j]+((dest,history),)+ws[j+1:]
                    total+=pm*pr*solve(child,reports,j,h-1)[0]
            return total
        alternatives=[]
        for action in ['none']+(['agent'] if settings.voluntary_replacement_enabled else [])+['organization']:
            ws=workers;reports=org
            if action=='organization':
                ws=tuple((loc,tuple(() for _ in hist)) for loc,hist in ws);reports=()
            elif action=='agent':ws=ws[:index]+((ws[index][0],tuple(() for _ in ws[index][1])),)+ws[index+1:]
            def score(items):return (frac(reputation.alpha)+sum(items))/(frac(reputation.alpha+reputation.beta)+len(items))
            local=ws[index][1][ws[index][0]];portable=sum(ws[index][1],())
            i=settings.institution.value
            b=score(()) if i=='C1' else score(local) if i=='C2' else score(portable) if i=='C3' else score(reports) if i=='C4' else frac(reputation.agent_weight)*score(portable)+(1-frac(reputation.agent_weight))*score(reports)
            q=F(1) if frac(economics.service_value)*b>=frac(economics.price) else frac(settings.experimentation)
            action_values={}
            if q:
                for deliver in (True,False):
                    continuation=F(0)
                    for flip,prob in ((False,1-frac(settings.report_error)),(True,frac(settings.report_error))):
                        if not prob:continue
                        report=deliver!=flip;loc,hist=ws[index]
                        updated=hist[:loc]+(hist[loc]+(report,),)+hist[loc+1:]
                        child=ws[:index]+((loc,updated),)+ws[index+1:]
                        continuation+=prob*future(child,reports+(report,))
                    action_values[deliver]=frac(economics.price)-frac(economics.delivery_cost)*deliver+frac(settings.discount)*continuation
                delivery=not(action_values[False]>action_values[True]+tol)
                funded=action_values[delivery]
            else:delivery=None;funded=F(0)
            cost=frac(K) if action=='organization' else frac(economics.voluntary_replacement_cost) if action=='agent' else F(0)
            value=-cost+q*funded+(1-q)*frac(settings.discount)*future(ws,reports)
            alternatives.append((value,action,delivery))
        selected=alternatives[0]
        for a in alternatives[1:]:
            if a[0]>selected[0]+tol:selected=a
        return selected
    return solve(workers,org,state.scheduled,settings.horizon if h is None else h)
