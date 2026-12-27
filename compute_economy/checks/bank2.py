import sys,random,time,statistics as st; sys.path.insert(0,'/Users/olivialong/Documents/GitHub/agentonomics')
from multiprocessing import Pool
from collections import defaultdict
from continuous_swarm.market_lab import design,simulate
MK={'noisy':dict(report_error=.15),'churn':dict(turnover=.35,migration=.5),'costly':dict(replacement_cost=.7,turnover=.2),'loose':dict(epsilon=.2)}
S=tuple(range(29901,29909)); r=random.Random(5)
free=dict(horizon=[1,2,3],delivery_cost=[.2,.3,.4,.5,.6,.7,.8],prior_bad=[.5,1.,1.5,2.,3.],prior_good=[1.,1.5,2.,3.],discount=[.5,.7,.9,.95])
Q=[]
for m in MK:
    for n in range(30):
        d=dict({k:r.choice(v) for k,v in free.items()},**MK[m]); d['institution']=r.choice(['C2','C3','C5'] if m!='noisy' else ['C2','C3','C4','C5']); Q.append((m,d))
def job(k):
    q,s=k; x=simulate(design(Q[q][1]),s,60)[0]; return k,(x['Q'],x['evasion_per_offer'],x['participation'],x['buyer_payoff_per_offer'])
if __name__=='__main__':
    t=time.time()
    with Pool(7) as p: R=dict(p.imap_unordered(job,[(q,s) for q in range(len(Q)) for s in S],chunksize=4))
    print('sec',round(time.time()-t),'questions',len(Q))
    T=.05
    for i,name in enumerate(('delivery','evasion','participation','buyer payoff')):
        tr=[st.mean(R[q,s][i] for s in S) for q in range(len(Q))]
        four=st.mean(abs(st.mean(R[q,s][i] for s in S[:4])-tr[q])<=T for q in range(len(Q))); one=st.mean(abs(R[q,S[0]][i]-tr[q])<=T for q in range(len(Q)))
        # best single number for each market+institution, chosen with hindsight; nearest other question in the market
        g=defaultdict(list)
        for q,(m,d) in enumerate(Q): g[m,d['institution']].append(tr[q])
        const=sum(max(sum(abs(c-x)<=T for x in v) for c in v) for v in g.values())/len(Q)
        allc=max(sum(abs(c-x)<=T for x in tr) for c in tr)/len(Q)
        def dist(a,b): return (a['institution']!=b['institution'])*3+sum(a[k]!=b[k] for k in free)
        nn=st.mean(abs(tr[min((j for j in range(len(Q)) if j!=q and Q[j][0]==Q[q][0]),key=lambda j:dist(Q[j][1],Q[q][1]))]-tr[q])<=T for q in range(len(Q)))
        print(f'{name:14} one number for all {allc:.2f} | best number per market+institution {const:.2f} | nearest known result {nn:.2f} | 1 seed right {one:.2f} | 4 seeds right {four:.2f} | distinct values {len({round(x,1) for x in tr})}')
    # keep only questions whose answer differs from the group's commonest answer for at least 2 of 3 metrics? report supply of evasion/payoff questions off the mode
    for i,name in ((0,'delivery'),(1,'evasion'),(3,'buyer payoff')):
        tr=[st.mean(R[q,s][i] for s in S) for q in range(len(Q))]; out={}
        for m in MK:
            ids=[q for q in range(len(Q)) if Q[q][0]==m]; mode=max((tr[q] for q in ids),key=lambda c:sum(abs(c-tr[q])<=T for q in ids))
            out[m]=(len(ids),sum(abs(tr[q]-mode)>T for q in ids))
        print(name,'(sampled, not near the market\'s commonest answer)',out)
