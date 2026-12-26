"""Paired vote analysis. No dependencies outside the Python standard library."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from itertools import product
import json
from math import comb, sqrt
from pathlib import Path

ROOT=Path(__file__).resolve().parent
TREATMENTS=('B','U')
OUTCOMES=('U','B','O','T','same','split')

def number(z):
    return round(z,7)

def sign_test(u,b):
    n=u+b
    if not n:
        return None
    return min(1., 2*sum(comb(n,k) for k in range(min(u,b)+1))/(2**n))

def wilson(u,b):
    n=u+b
    if not n:
        return None
    z=1.959963984540054
    p=u/n
    denom=1+z*z/n
    center=(p+z*z/(2*n))/denom
    radius=z*sqrt((p*(1-p)+z*z/(4*n))/n)/denom
    return [number(max(0,center-radius)),number(min(1,center+radius))]

def by_cluster(deltas):
    if not deltas:
        return None
    target=abs(sum(deltas))
    extreme=sum(abs(sum(sign*x for sign,x in zip(signs,deltas)))>=target
                for signs in product((-1,1),repeat=len(deltas)))
    return extreme/(2**len(deltas))

def treatment(v):
    assert v['left'] in TREATMENTS and v['choice'] in ('O','A','B','T')
    if v['choice']=='A':
        return v['left']
    if v['choice']=='B':
        return 'B' if v['left']=='U' else 'U'
    return v['choice']

def normalize(v,equals,credit=False):
    if v in equals:
        v='O'
    if v=='O' and credit and len(equals)==1:
        return next(iter(equals))
    return v

def evaluate(raw,eq,same,credit=False):
    if same:
        return 'same'
    votes=[normalize(x,eq,credit) for x in raw]
    c=Counter(votes)
    winners=[k for k,v in c.items() if v*2>len(votes)]
    return winners[0] if winners else 'split'

def tally(items):
    votes=Counter(items)
    assert set(votes)<=set(OUTCOMES)
    n=sum(votes.values())
    u,b=votes['U'],votes['B']
    return {'n':n,**{k:votes[k] for k in OUTCOMES},'net':u-b,
            'netShare':number((u-b)/n) if n else None,
            'decisive':u+b,'uShareOfDecisive':number(u/(u+b)) if u+b else None}

def metrics(cases):
    assert len({r['id'] for r in cases})==len(cases)
    main=tally(r['primary'] for r in cases)
    assert main['n']==300
    cells={str(c):tally(r['primary']for r in cases if r['cell']==c)for c in range(1,11)}
    assert all(s['n']==30 for s in cells.values())
    d=[s['net'] for s in cells.values()]
    u,b=main['U'],main['B']
    p=sign_test(u,b)
    cluster=by_cluster(d)
    significant=p is not None and p<.05 and cluster<.05
    verdict=('improved' if u>b else 'declined') if significant else 'inconclusive'
    main.update(wilson=wilson(u,b),signP=p,flipP=cluster,decision=verdict)
    scenes={}
    for key in ('group','pool'):
        scenes[key]={g:tally(r['primary']for r in cases if r[key]==g)for g in sorted({r[key]for r in cases})}
    return dict(primary=main,cells=cells,**scenes,
        omitOneCellNet=[sum(d)-v for v in d],
        eachRound=[tally('same' if r['same'] else r['normalized'][i] for r in cases)for i in range(3)],
        positions=[dict(Counter(r['positions'][i]for r in cases))for i in range(3)],
        creditRetention=tally(r['credit'] for r in cases),
        majority=tally(r['majority'] for r in cases),
        equalToSource={m:sum(m in r['equals']for r in cases) for m in TREATMENTS},
        crossTab=dict(sorted(Counter('/'.join(r['normalized'][:2])for r in cases if not r['same']).items())),
        directSplit=sum(r['primary']=='split' and set(r['normalized'][:2])=={'B','U'} for r in cases))

def read_tsv(p):
    with p.open(encoding='utf-8')as f:
        return list(csv.DictReader(f,delimiter='\t',quoting=csv.QUOTE_NONE))

def calculate(folder=ROOT):
    population=read_tsv(folder/'inputs.tsv')
    by_id={p['id']:p for p in population}
    assert len(population)==len(by_id)==300
    evidence={}
    for file in sorted((folder/'entries').glob('*.jsonl')):
        for row in map(json.loads,file.read_text(encoding='utf8').splitlines()):
            i=row['id']
            assert int(by_id[i]['cell'])==row['cell'] and row['mode'] in TREATMENTS
            key=(i,row['mode'])
            assert key not in evidence
            evidence[key]=row
    assert len(evidence)==600
    all_votes=read_tsv(folder/'choices.tsv')
    assert len(all_votes)==900
    assignments,seen,reviewers=defaultdict(list),defaultdict(set),defaultdict(list)
    order=[]
    for v in all_votes:
        i=v['id']
        assert i in by_id and v['confidence'] in ('高','中','低')
        assert len(v['reason'])>=15
        k,j,n=map(int,(v['round'],v['session'],v['n']))
        assert 1<=k<=3 and 1<=j<=5 and 1<=n<=60
        assert n not in seen[k,j]
        seen[k,j].add(n)
        reviewers[k,j].append(v)
        assignments[i].append(v)
        order.append(f"{k}\t{j}\t{n}\t{i}\t{v['left']}\n")
    digest=sha256(''.join(order).encode('utf8')).hexdigest()
    assert digest==(folder/'assignment.txt').read_text().strip()
    assert len(seen)==15
    for votes in reviewers.values():
        assert len(votes)==60 and len({v['id']for v in votes})==60
        assert Counter((by_id[v['id']]['group'],v['left']) for v in votes)=={
            (name,m):10 for name in ['portrait','scene','mobile']for m in TREATMENTS}
    cases=[]
    for p in population:
        i=p['id']
        votes=assignments[i]
        assert [v['round']for v in votes]==['1','2','3']
        assert votes[0]['left']!=votes[1]['left']
        a,b=(evidence[i,m] for m in TREATMENTS)
        assert a['source']==b['source'] and a['width']==b['width'] and a['height']==b['height']
        same=a['final']['pixels']==b['final']['pixels']
        eq=[r['mode'] for r in [a,b] if r['source']==r['final']['pixels']]
        v=[treatment(row)for row in votes]
        cases.append(dict(id=i,group=p['group'],cell=int(p['cell']),pool=p['pool'],
            positions=[r['choice']for r in votes],equals=eq,same=same,
            normalized=[normalize(x,eq)for x in v],primary=evaluate(v[:2],eq,same),
            credit=evaluate(v[:2],eq,same,True),majority=evaluate(v,eq,same)))
    return metrics(cases),cases

if __name__=='__main__':
    report,_=calculate()
    print(json.dumps(report,indent=2,ensure_ascii=False))
