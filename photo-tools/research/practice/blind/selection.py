"""Secondary audit only. The primary score is computed without these rankings."""
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import json
from score import ROOT, read_tsv, calculate

def key(*args):
    return sha256(('toki|selection|01|'+'|'.join(map(str,args))).encode()).hexdigest()

def options(u,b):
    """Map all attempted options to the same physical identities in both display orders."""
    outputs={v['label']:v['pixels']for v in u['options']}
    assert outputs['O']==b['source']==u['source']
    if 'attempt'in u['trial']:
        outputs['L']=u['trial']['attempt']['pixels']
    outputs['baseline']=b['final']['pixels']
    return outputs

def layout(rows):
    batches=defaultdict(list)
    for (i,m),r in rows.items():
        if m=='U':
            batches[r['cell']].append(i)
    assert len(batches)==10
    sheets=[]
    for phase in (1,2):
        groups=defaultdict(list)
        for cell in sorted(batches):
            ids=sorted(batches[cell],key=lambda i:key('group',phase,i))
            assert len(ids)==30
            for n,i in enumerate(ids):
                groups[1+n%6].append(i)
        for group in sorted(groups):
            ids=sorted(groups[group],key=lambda i:key('question',phase,i))
            assert len(ids)==50
            for j,i in enumerate(ids,1):
                out=options(rows[i,'U'],rows[i,'B'])
                orig=out['O']
                alts=sorted(set(out.values())-{orig},key=lambda p:key('pixel',i,p))
                order=[orig]+(alts if phase==1 else alts[::-1])
                assert 1<=len(order)<=7
                sheets.append(dict(phase=phase,group=group,n=j,id=i,order=order))
    return sheets

def parse(order,s):
    """Return a dense pixel ranking. Repeated and missing letters are errors."""
    chars='OABCDEF'[:len(order)]
    groups=s.split('>')
    assert all(groups)
    parts=[r.split('=')for r in groups]
    assert sorted(x for grp in parts for x in grp)==sorted(chars), s
    return {order[chars.index(x)]:pos for pos,grp in enumerate(parts) for x in grp}

def vote(row,x,y):
    if x==y:
        return 'same'
    a,b=[(r[x]>r[y])-(r[x]<r[y])for r in row]
    return 'split' if a!=b else ('first' if a<0 else 'second' if a>0 else 'tie')

def headings(rows,q):
    i=q['id']
    x=rows[i,'U']
    b=rows[i,'B']
    p=options(x,b)
    def variants(variants):
        return {o['pixels']for item in x['options']for o in [item,*item.get('aliases',[])]
                if set(o.get('variants',[])) & variants}
    raw=variants({'00','11'})
    hybrids=variants({'01','10'})-raw-{p['O']}
    return dict(outputs=p,final=x['final']['pixels'],base=b['final']['pixels'],
                initial=x['initial']['pixels'],under=p[x['trial']['base']],
                raw=raw,hybrids=hybrids)

def describe(rows,sheets,results):
    ranks=defaultdict(list)
    for q,v in zip(sheets,results,strict=True):
        assert (q['phase'],q['group'],q['n'],q['id'])==(int(v['phase']),int(v['group']),int(v['n']),v['id'])
        assert len(v['reason'])>=15
        ranks[q['id']].append(parse(q['order'],v['ranking']))
    assert len(ranks)==300 and all(len(r)==2 for r in ranks.values())
    details=[]
    for i,vers in sorted(ranks.items()):
        h=headings(rows,{'id':i})
        a,b,f,u=h['initial'],h['base'],h['final'],h['under']
        names=h['outputs']
        def above(z,others):
            return all(vote(vers,z,o)=='first'for o in others)
        def labels(candidates):
            return [k for k,value in names.items() if k!='baseline'and value in candidates]
        rescued={v for v in set(names.values()) if above(v,{b,f})}
        alt=None
        if len(h['raw'])==2 and h['hybrids']:
            alt=labels({p for p in h['hybrids']if above(p,h['raw'])})
        local=vote(vers,names['L'],u) if 'L'in names else 'absent'
        details.append(dict(id=i,recovered=labels(rescued),betterCross=alt,
          finalToInitial=vote(vers,f,a),localToGlobal=local,retained='L'in names and f==names['L']and f!=u,
          finalToBaseline=vote(vers,f,b),ranks=[{k:d[x]for k,x in names.items()}for d in vers]))
    return details

def summary(details,primary):
    def count(g,k):
        return dict(sorted(Counter(v[k]for v in g).items()))
    def sub(g):
        return dict(n=len(g),recovered=sum(bool(r['recovered'])for r in g),
             original=sum('O'in r['recovered']for r in g),
             crossEligible=sum(r['betterCross']is not None for r in g),
             crossPreferred=sum(bool(r['betterCross'])for r in g),
             finalToInitial=count(g,'finalToInitial'),localToGlobal=count(g,'localToGlobal'),
             finalToBaseline=count(g,'finalToBaseline'),
             retainedLocal=count([r for r in g if r['retained']],'localToGlobal'),
             rejectedLocal=count([r for r in g if not r['retained']and r['localToGlobal']not in ('absent','same')],'localToGlobal'))
    all_groups={'all':sub(details)}
    for k in ['B','U','split','T','O','same']:
        all_groups[k]=sub([v for v in details if primary[v['id']]==k])
    return all_groups

def evaluate(root=ROOT):
    from audit import entries
    rows=entries(root)
    sheets=layout(rows)
    primary={c['id']:c['primary']for c in calculate(root)[1]}
    results=read_tsv(root/'selection.tsv')
    details=describe(rows,sheets,results)
    return summary(details,primary),details

if __name__=='__main__':
    print(json.dumps(evaluate()[0],ensure_ascii=False,indent=2))
