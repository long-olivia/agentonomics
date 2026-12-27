import sys,itertools,time; sys.path.insert(0,'/Users/olivialong/Documents/GitHub/agentonomics')
from multiprocessing import Pool
from collections import Counter
from continuous_swarm.market_lab import design,simulate
MK={'noisy':dict(report_error=.15),'churn':dict(turnover=.35,migration=.5),'costly':dict(replacement_cost=.7,turnover=.2),'loose':dict(epsilon=.2)}
VAR=[dict(),dict(horizon=1),dict(horizon=2),dict(delivery_cost=.7),dict(prior_bad=2.)]
I=('C2','C3','C4','C5'); S=(29901,29902,29903)
def job(k):
    m,v,i,s=k; r=simulate(design(dict(institution=i,**MK[m],**VAR[v])),s,40)[0]; return k,(r['buyer_payoff_per_offer'],r['welfare_per_offer'],r['Q'])
if __name__=='__main__':
    t=time.time()
    with Pool(7) as p: R=dict(p.imap_unordered(job,itertools.product(MK,range(len(VAR)),I,S)))
    print('sec',round(time.time()-t))
    for mi,mn in enumerate(('buyer payoff','welfare','delivery')):
        A={}
        for m,v in itertools.product(MK,range(len(VAR))):
            for a,b in itertools.combinations(I,2):
                f=lambda ss:(lambda d:0 if abs(d)<.05 else (1 if d>0 else -1))(sum((R[m,v,a,s][mi]-R[m,v,b,s][mi]) for s in ss)/len(ss))
                A[m,v,a,b]=(f(S),f(S[:1]))
        T=Counter(x[0] for x in A.values()); n=len(A)
        pr=Counter()
        for (m,v,a,b),x in A.items(): pr[(a,b),x[0]]+=1
        best=sum(max(pr[(a,b),k] for k in(-1,0,1)) for a,b in itertools.combinations(I,2))/n
        # answer copied from the same question in another market
        copy=sum(A[m,v,a,b][0]==A[o,v,a,b][0] for (m,v,a,b) in A for o in MK if o!=m)/(3*n)
        print(mn,n,'questions; first/neither/second',T[1],T[0],T[-1],'| one-seed agrees',round(sum(x[0]==x[1] for x in A.values())/n,2),'| best fixed rule by pair',round(best,2),'| copy from another market',round(copy,2))
        print('   by market',{m:tuple(Counter(x[0] for k,x in A.items() if k[0]==m)[j] for j in(1,0,-1)) for m in MK})
