"""Exact organizational-reset extension, SPEC §§6–7/P09; original untouched.

Tie order, frozen before results: none, agent, organization; candidates only
replace the incumbent above 1e-10, followed by funded delivery preference.
"""
from dataclasses import dataclass,replace
from math import fsum,isfinite

from .optimized import OptimizedPlanner
from .planning import Counts,OrganizationalPlanner,funding_probability,future_branches,report_branches


@dataclass(frozen=True,slots=True)
class ResetAlternative:
    action:str
    value:float
    funding_probability:float
    delivery_if_funded:bool|None
    withholding_value:float|None
    delivery_value:float|None


@dataclass(frozen=True,slots=True)
class ResetDecision:
    value:float
    action:str
    delivery_if_funded:bool|None
    funding_probability:float
    alternatives:tuple


def choose(alternatives,tolerance):
    chosen=alternatives[0]
    for candidate in alternatives[1:]:
        if candidate.value>chosen.value+tolerance:chosen=candidate
    if not isfinite(chosen.value):raise ValueError('nonfinite planning value')
    return ResetDecision(chosen.value,chosen.action,chosen.delivery_if_funded,chosen.funding_probability,tuple(alternatives))


def empty_organization(state):
    return replace(state,organization=Counts(),workers=tuple(replace(w,local=tuple(Counts() for _ in w.local)) for w in state.workers))


def validate_cost(cost):
    if isinstance(cost,bool) or not isinstance(cost,(int,float)) or not isfinite(cost) or cost<0:raise ValueError('K must be finite/nonnegative')


@dataclass(frozen=True,slots=True)
class ReferenceResetPlanner(OrganizationalPlanner):
    organization_reset_cost:float=0.0

    def __post_init__(self):
        validate_cost(self.organization_reset_cost)
        super(ReferenceResetPlanner,self).__post_init__()

    def _solve_uncached(self,state,horizon):
        alternatives=[]
        actions=['none']+(['agent'] if self.parameters.voluntary_replacement_enabled else [])+['organization']
        for action in actions:
            candidate=empty_organization(state) if action=='organization' else state.reset_agent() if action=='agent' else state
            cost=self.organization_reset_cost if action=='organization' else self.economics.voluntary_replacement_cost if action=='agent' else 0
            q=funding_probability(candidate.score(self.parameters.institution,self.reputation),self.economics,self.parameters.experimentation)
            def future(s):
                if horizon==1 or self.parameters.discount==0:return 0.0
                return fsum(branch.probability*self._solve(branch.state,horizon-1).value for branch in future_branches(s,self.parameters))
            values={}
            if q>0:
                for delivery in (False,True):
                    continuation=fsum(b.probability*future(candidate.record_report(b.outcome)) for b in report_branches(delivery,self.parameters.report_error))
                    values[delivery]=self.economics.price-self.economics.delivery_cost*delivery+self.parameters.discount*continuation
                deliver=not(values[False]>values[True]+self.TIE_TOLERANCE)
                funded=values[deliver]
            else:deliver=None;funded=0.0
            refused=self.parameters.discount*future(candidate) if q<1 else 0.0
            alternatives.append(ResetAlternative(action,-cost+q*funded+(1-q)*refused,q,deliver,values.get(False),values.get(True)))
        return choose(alternatives,self.TIE_TOLERANCE)


@dataclass(frozen=True,slots=True)
class ResetPlanner(OptimizedPlanner):
    organization_reset_cost:float=0.0

    def __post_init__(self):
        validate_cost(self.organization_reset_cost)
        super(ResetPlanner,self).__post_init__()

    def _reset_organization(self,node):
        if self._kind=='local':
            markets=node[0];block=1+2*markets
            return (markets,)+tuple(value for offset in range(1,len(node),block) for value in (node[offset],)+(0,)*(2*markets))
        return (0,)*len(node)

    def _evaluate(self,node,horizon):
        keep=self._candidate(node,horizon)
        values={node:keep}
        alternatives=[ResetAlternative('none',keep.value,keep.funding_probability,keep.delivery_if_funded,keep.withholding_value,keep.delivery_value)]
        actions=([('agent',self._reset(node),self.economics.voluntary_replacement_cost)] if self.parameters.voluntary_replacement_enabled else [])
        actions.append(('organization',self._reset_organization(node),self.organization_reset_cost))
        for action,successor,cost in actions:
            if successor not in values:values[successor]=self._candidate(successor,horizon)
            a=values[successor]
            alternatives.append(ResetAlternative(action,a.value-cost,a.funding_probability,a.delivery_if_funded,a.withholding_value,a.delivery_value))
        return choose(alternatives,self.TIE_TOLERANCE)
