"""Locked primary outcomes. Each row is one source, including unchanged choices."""
from collections import Counter
from math import comb, sqrt
MODES=('H','D')
STAGES=('base','final')
N=600


def result(trial):
    # Identical submitted RGB or identical displayed image: structural zero.
    if trial['same']:
        assert trial['votes'] == []
        return 'same'
    if trial['display']:
        assert trial['votes'] == []
        return 'display'
    a,b=trial['votes']
    assert {a,b} <= {'W','L','T','R'}
    return a if a==b else 'split'


def sign(w,l):
    n=w+l
    return min(1.,2*sum(comb(n,i) for i in range(min(w,l)+1))/(1<<n))


def cluster(deltas):
    hist=Counter({0:1})
    for x in deltas:
        buf=Counter()
        for i,m in hist.items():
            buf[i+x]+=m
            buf[i-x]+=m
        hist=buf
    return sum(m for i,m in hist.items() if abs(i)>=abs(sum(deltas)))/(1<<len(deltas))


def wilson(w,l):
    n=w+l
    if not n:return None
    p=w/n
    z=1.959963984540054
    b=1+z*z/n
    c=(p+z*z/(2*n))/b
    e=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/b
    return [max(0,c-e),min(1,c+e)]


def summarize(subset):
    outcomes=[result(row) for row in subset]
    data=Counter(outcomes)
    w,l=data['W'],data['L']
    score={'W':1,'L':-1}
    ds=Counter()
    for row,verdict in zip(subset,outcomes):
        ds[row['cell']]+=score.get(verdict,0)
    blocks=[ds[i] for i in sorted(ds)]
    p1,p2=sign(w,l),cluster(blocks)
    return dict(n=len(subset),same=data['same'],display=data['display'],
        shown=len(subset)-data['same']-data['display'],
        w=w,l=l,tie=data['T'],reject=data['R'],split=data['split'],net=w-l,
        rate=(w-l)/len(subset),decisive=w+l,wilson=wilson(w,l),cells=blocks,
        pSign=p1,pCluster=p2,p=max(p1,p2))


def holm(tests):
    last=0
    for j,k in enumerate(sorted(tests,key=lambda q:tests[q]['p'])):
        r=tests[k]
        last=max(last,min(1.,(len(tests)-j)*r['p']))
        r['pHolm']=last
        r['decision']='inconclusive' if last>=.05 else ('better' if r['net']>0 else 'worse')


def primary(records):
    t={}
    for stage in STAGES:
        for mode in MODES:
            rows=[q for q in records if q['stage']==stage and q['mode']==mode]
            assert len(rows)==N and {r['id']for r in rows}=={f'G{i+1:03d}'for i in range(N)}
            assert all(r['cell']==(int(r['id'][1:])-1)//24+1 for r in rows)
            t[f'{mode}-{stage}']=summarize(rows)
    assert len(records)==N*4
    holm(t)
    return t
