"""After-the-fact reversal of which side supplies the extra candidates."""
from collections import Counter
from pathlib import Path
import json
from score import ROOT,read_tsv
from selection import layout,describe
from audit import entries,obj,lines,valid

def reverse(rows):
    return {(i, 'B' if m=='U' else 'U'):r for (i,m),r in rows.items()}

def positions(rows):
    # Rotate the two predeclared session partitions, permute question order and blind identities again.
    from hashlib import sha256
    def key(*args):
        return sha256(('toki|mirror|01|'+'|'.join(map(str,args))).encode()).hexdigest()
    basis=layout(reverse(rows))
    out=[]
    for phase in (1,2):
        for group in range(1,7):
            subset=[x for x in basis if x['phase']==3-phase and x['group']==group]
            subset.sort(key=lambda r:key('question',phase,r['id']))
            for j,v in enumerate(subset,1):
                i=v['id']
                alts=sorted(v['order'][1:],key=lambda p:key('pixel',i,p))
                out.append(dict(phase=phase,group=group,n=j,id=i,
                          order=v['order'][:1]+(alts if phase==1 else alts[::-1])))
    assert len(out)==600
    return out

def summary(root=ROOT):
    d=reverse(entries(root))
    planned=positions(reverse(d))
    ballots=read_tsv(root/'mirror.tsv')
    assert len(ballots)==len(planned)==600
    assert all(len(r['reason'])>=25 for r in ballots)
    pages=obj(root/'entries'/'mirror-panels.json')
    assert len(pages)==len({s['sha']for s in pages})==120
    for j,s in enumerate(pages):
        assert valid(s['sha'])
        assert (s['phase'],s['group'],s['page'])==(j//60+1,j//10%6+1,j%10+1)
        assert s['images']==[dict(n=p['n'],order=p['order'])for p in planned[5*j:5*j+5]]
    full_b=describe(d,planned,ballots)
    full_u=lines(root/'selection-cases.jsonl')
    cases=lines(root/'cases.jsonl')
    pairs=Counter()
    prior=Counter()
    dropped=Counter()
    comparison=[]
    for x,y,r in zip(full_u,full_b,cases,strict=True):
        assert x['id']==y['id']==r['id']
        picked=x['finalToBaseline']
        b=y['finalToBaseline']
        left={'first':'U','second':'B'}.get(picked,picked)
        right={'first':'B','second':'U'}.get(b,b)
        pairs[left,right]+=1
        if r['primary']in ('U','B'):
            prior[r['primary'],left,right]+=1
        z=set(y['recovered'])
        dropped['originalOnly' if z=={'O'} else 'both' if 'O'in z else 'alternativeOnly' if z else 'neither']+=1
        comparison.append(dict(id=x['id'],primary=r['primary'],fullU=left,fullB=right,
            recoveredB=y['recovered'],ranksB=y['ranks']))
    labels=['U','B','tie','split','same']
    stats=dict(count=len(cases),
        matrix={a:{b:pairs[a,b]for b in labels}for a in labels},
        extraU={l:sum(pairs[l,b]for b in labels)for l in labels},
        extraB={l:sum(pairs[a,l]for a in labels)for l in labels},
        strictlyAheadInAllFour={a:pairs[a,a]for a in ['B','U']},
        alsoWonPrimary={a:prior[a,a,a]for a in ['B','U']},
        recoveredB=dict(dropped))
    assert sum(stats['extraB'].values())==sum(stats['extraU'].values())==300
    return stats,comparison

def check(root=ROOT):
    stats,cases=summary(root)
    assert obj(root/'mirror-report.json')==stats and lines(root/'mirror-cases.jsonl')==cases
    print('Checked two reversed rankings with the other set of alternatives on all 300 photos.')

if __name__=='__main__':
    check()
