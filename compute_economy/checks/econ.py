import random,statistics as st
SET,RUN,CERT,STAKE,PAY,END=30,6,8,40,40,100
N,M,W=5,4,3
def deal(r):
    # 3 waves of 2 per agent; market drawn at random, no repeat within a wave
    return [[r.sample(range(M),2) for _ in range(W)] for _ in range(N)]
def run(mode,f=0.,price=16,seed=0):
    r=random.Random(seed); D=deal(r); bal=[END]*N; own=[set() for _ in range(N)]; ans=0; bad=0; setups=0; trades=0
    for w in range(W):
        order=list(range(N)); r.shuffle(order)
        for a in order:
            for m in D[a][w]:
                sellers=[b for b in range(N) if b!=a and m in own[b]]
                future=sum(m in x for x in D[a][w:])
                if m in own[a]: cost=RUN; wrong=False
                elif mode!='autarky' and sellers:
                    fee=CERT if mode=='cert' else 0
                    if bal[a]<price+fee+STAKE: continue
                    b=r.choice(sellers); bal[a]-=price+fee; bal[b]+=price-RUN; trades+=1
                    wrong=mode=='trust' and r.random()<f; cost=0
                else:
                    if mode=='autarky' and future*(PAY-RUN)<=SET: continue
                    if bal[a]<SET+RUN+STAKE: continue
                    own[a].add(m); setups+=1; cost=SET+RUN; wrong=False
                bal[a]-=cost; ans+=1
                if wrong: bal[a]-=STAKE; bad+=1
                else: bal[a]+=PAY
    return sum(bal)/N-END,ans,bad,setups,trades
for name,mode,f in [('autarky','autarky',0),('honest trade','trust',0),('certify all','cert',0),*[(f'trust, {int(100*f)}% false','trust',f) for f in (.05,.1,.2,.3,.5)]]:
    x=[run(mode,f,seed=s) for s in range(4000)]
    print(f'{name:18} gain/agent {st.mean(v[0] for v in x):6.1f} sd {st.pstdev([v[0] for v in x]):5.1f} answered {st.mean(v[1] for v in x):5.1f}/30 wrong {st.mean(v[2] for v in x):4.1f} setups {st.mean(v[3] for v in x):4.1f} trades {st.mean(v[4] for v in x):4.1f}')
print('guess 1/3:',PAY/3-STAKE*2/3,'break-even belief',STAKE/(STAKE+PAY),'certify if P(false)>',CERT/(PAY+STAKE))
