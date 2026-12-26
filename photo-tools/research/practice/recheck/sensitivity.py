"""Descriptive reassessment of the historical votes. No new test threshold or new scores."""
import json
from pathlib import Path
from collections import Counter
from itertools import product
from math import comb
ROOT=Path(__file__).resolve().parent

def paired(net):
    net=list(net)
    expected=abs(sum(net))
    counts=Counter({0:1})
    for n in net:
        next_row=Counter()
        for total,multiplicity in counts.items():
            for sign in (-1,1):
                next_row[total+n*sign]+=multiplicity
        counts=next_row
    assert sum(counts.values())==2**len(net)
    return sum(c for k,c in counts.items() if abs(k)>=expected)/sum(counts.values())

def single(u,b):
    n=u+b
    return min(1.,2*sum(comb(n,j)for j in range(min(u,b)+1))/2**n) if n else None

def compute(root=ROOT):
    all_positions=[json.loads(s)for p in sorted((root/'records').glob('*.jsonl'))for s in p.read_text(encoding='utf8').splitlines()]
    assert len(all_positions)==len({r['id']for r in all_positions})==540
    def vote(r):
        a,b=r['votes']
        return a if a==b else 'split'
    explicit={'base','own'}
    results=Counter(vote(q) for q in all_positions)
    assert results=={'base':179,'own':130,'split':219,'tie':1,'source':11}
    groups={}
    for code in sorted({q['batch'] for q in all_positions}):
        subset=[q for q in all_positions if q['batch']==code]
        assert len(subset)==20
        row=Counter(vote(q)for q in subset)
        groups[code]=row['own']-row['base']
    totals=list(groups.values())
    assert len(totals)==27 and sum(totals)==-49
    decisive=[q for q in all_positions if vote(q) in explicit]
    by_distance=Counter()
    for q in decisive:
        difference=q['referenceDelta96']
        assert difference!=0
        by_distance['own' if difference<0 else 'base',vote(q)]+=1
    manual=[q for q in decisive if q['self'] in explicit]
    self_correct=sum(q['self']==vote(q)for q in manual)
    def two_sided(r):
        m=r['frame']['frame']
        return m['own']['p10']<m['base']['p10'] and m['own']['p90']>m['base']['p90']
    def context(k):
        keep,other=('P','Q') if k=='base' else ('Q','P')
        pool=[r for r in decisive if vote(r)==k]
        same=[r for r in pool if r['independent']['pick']==k]
        common={}
        for label in ['亮部','暗部','局部反差']:
            old={r['id']for r in same if r['prior']['issue']==label}
            new={r['id']for r in same if r['independent']['issue']==label}
            common[label]=dict(old=len(old),new=len(new),both=len(old&new))
        return dict(n=len(pool),withC=dict(Counter(r['withC']for r in pool)),
                    bothEnds=sum(two_sided(r)for r in pool),reread=len(same),sameLabel=common,
                    sameAndBothRanks=sum(all(g['ranks'][keep]<g['ranks'][other]
                                              for g in r['panels'])for r in same))
    robustness=[paired(totals[:i]+totals[i+1:])for i in range(len(totals))]
    return dict(votes=dict(results),netByTopic=groups,
        alternateContext={k:context(k)for k in sorted(explicit)},
        rounds=[dict(Counter(q['votes'][i]for q in all_positions))for i in range(2)],
        opposed=sum(set(q['votes'])==explicit for q in all_positions),
        signP=single(results['own'],results['base']),
        topicP=paired(totals),omitTopicPRange=[min(robustness),max(robustness)],
        omitTopicNetRange=[sum(totals)-max(totals),sum(totals)-min(totals)],
        directionOnlyP=single(sum(z>0 for z in totals),sum(z<0 for z in totals)),
        selfBothDecisive=dict(n=len(manual),agreements=self_correct,
                              alwaysEarlier=sum(vote(q)=='base'for q in manual)),
        closerGrid=dict(n=len(decisive),agreements=sum(by_distance[k,k]for k in explicit),
                        alwaysEarlier=results['base'],
                        counts={a:{b:by_distance[a,b] for b in sorted(explicit)}for a in sorted(explicit)}))

def verify():
    for trial in ([],[0],[1,-1,0],[-4,-1,-1],[3,2,-3,1,0]):
        n=sum(abs(sum(s*x for s,x in zip(pattern,trial)))>=abs(sum(trial))
              for pattern in product([-1,1],repeat=len(trial)))
        assert paired(trial)==n/2**len(trial)
    out=compute()
    assert out==json.loads((ROOT/'sensitivity.json').read_text())
    print('Recomputed 540 historic verdicts across 27 groups, including all 231 non-decisive cases.')

if __name__=='__main__':
    verify()
