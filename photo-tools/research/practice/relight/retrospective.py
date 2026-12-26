"""Describe, only after the registered 180-shot result. Never replace a retained version."""
from collections import Counter
from statistics import median
from study import ROOT, calculate, entries, lines, obj, valid, read_tsv, tally, evaluate

def summary(root=ROOT):
    primary,cases=calculate(root)
    assert primary==obj(root/'report.json')
    refs=lines(root/'reference.jsonl')
    assert [t['id']for t in refs]==[r['id']for r in cases]
    assert all(valid(r['target'])and all(k in r['against']for k in 'OBV')for r in refs)
    results={}
    def describe(group):
        a=[q for q,v in zip(refs,cases,strict=True)if group=='all'or v['group']==group or v['primary']==group]
        if not a:
            return dict(n=0)
        def med(seq):
            return round(median(seq),3)
        def closer(q,k):
            u=q['against']['V'][k]
            b=q['against']['B'][k]
            return 'B'if b<u else 'V'if u<b else 'equal'
        def span(q,k):
            r=q['against'][k]
            return r['p90']-r['p10']
        result=dict(n=len(a),wider=sum(span(q,'V')>span(q,'B')for q in a),
          pairRGBMedian=med(q['between']['maeRGB']for q in a),
          movement={k:med(q['movement'][k]['maeRGB']for q in a)for k in 'BV'})
        result['error']={m:{k:med(q['against'][k][m]for q in a)for k in 'OBV'}
                        for m in ('maeY','maeRGB','maeRB')}
        result['closer']={m:dict(Counter(closer(q,m)for q in a))for m in ('maeY','maeRGB','maeRB')}
        return result
    results['reference']={g:describe(g) for g in ('all','portrait','scene','mobile','B','V','split','O','T','same')}
    results['alignmentCheck']=[v['id'] for v in refs if v['correlation']is None or v['correlation']<.91]
    ballots=read_tsv(root/'choices.tsv')
    excluded={}
    for k in (1,2):
        for j in (1,2,3):
            skip={v['id'] for v in ballots if (v['round'],v['session'])==(str(k),str(j))}
            assert len(skip)==60
            excluded[f'{k}.{j}']=tally(v['primary']for v in cases if v['id']not in skip)['net']
    results['omitOneReaderNet']=excluded
    results['thirdByPrimary']={k:dict(Counter(c['normalized'][2]for c in cases if c['primary']==k))for k in ('V','B','O','T','split')}
    results['roundPairs']={f'{i+1}.{j+1}':tally(evaluate([c['normalized'][i],c['normalized'][j]],[],c['same'])
                             for c in cases)for i,j in [(0,1),(0,2),(1,2)]}
    assert results['roundPairs']['1.2']['net']==primary['primary']['net']
    return results

def verify():
    report=summary()
    assert report==obj(ROOT/'retrospective.json')
    print('Verified post-vote diagnostics and registered-result separation for all 180 extra inputs.')
if __name__=='__main__':
    verify()
