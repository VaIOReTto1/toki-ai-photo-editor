"""A post-hoc look at the retained base, before local work, separately from the final image."""
from statistics import median
from audit import entries,lines,obj
from score import ROOT,read_tsv
import json

def base_levels(r):
    selected=r['final']['from']
    if selected=='L':
        selected=r['trial']['base']
    code=next(v for v in r['initial']['readings']if v['label']==selected)
    return tuple(map(int,code['percentiles'].split('/')))

def distribution(vals):
    return dict(n=len(vals),higher=sum(x>0 for x in vals),equal=sum(x==0 for x in vals),
        lower=sum(x<0 for x in vals),median=round(median(vals),3)if vals else None)

def global_summary(rows,cases,other='U'):
    def one(sub):
        diffs=[[x-y for x,y in zip(base_levels(rows[i,other]),base_levels(rows[i,'B']),strict=True)]for i in sub]
        return {k:distribution([d[j]for d in diffs])for j,k in enumerate(['p05','p50','p95'])}
    out={}
    for family in ['all','portrait','scene','mobile']:
        pool=[r for r in cases if family=='all'or r['group']==family]
        out[family]={k:one([r['id']for r in pool if k=='all'or r['primary']==k])for k in ['all','B',other,'split','T','O','same']}
    return out

def read_people(root=ROOT):
    records=lines(root/'people.jsonl')
    inputs=[q['id']for q in read_tsv(root/'inputs.tsv') if q['group']=='portrait']
    assert [p['id']for p in records]==inputs and len(inputs)==100
    assert len({r['note']for r in records})==100
    return records

def summary(root=ROOT):
    rows=entries(root)
    cases=lines(root/'cases.jsonl')
    out=global_summary(rows,cases)
    people=read_people(root)
    for r in people:
        assert r['kind']in ['面','动作','局部']
        assert len(r['points'])==len({p['label']for p in r['points']})==3
        for p in r['points']:
            assert 2<=p['x']<=98 and 2<=p['y']<=98 and p['n']>0
        v=r['versions']
        assert set(v)=={'O','B','U'}|{k+'g' for k in 'BU' if rows[r['id'],k]['final']['from']=='L'}
        assert all(len(coords)==3 and all(len(x)==5 and 0<=x[0]<=255 and -255<=x[1]<=255 for x in coords)for coords in v.values())
    primary={q['id']:q['primary']for q in cases}
    def detail(sub):
        base,final,side,keep,chroma,local=[],[],[],[],[],[]
        all_up=0
        for r in sub:
            x=r['versions']
            def subval(k,j,t=0):
                return x[k][j][t]
            d=[subval('U',j)-subval('B',j)for j in range(3)]
            dg=x.get('Ug',x['U'])[0][0]-x.get('Bg',x['B'])[0][0]
            base.append(dg)
            final.append(d[0])
            side.append(d[1])
            keep.append(d[2])
            local.append(round(d[0]-dg,3))
            chroma.append(subval('U',0,3)-subval('B',0,3))
            all_up+=min(d)>0
        return dict(base=distribution(base),target=distribution(final),second=distribution(side),third=distribution(keep),
            localDifference=distribution(local),colourSpan=distribution(chroma),allThreeBrighter=all_up)
    points={g:{k:detail([r for r in people if (g=='all'or r['kind']==g)
          and(k=='all'or primary[r['id']]==k)])for k in ['all','B','U','split','O','T','same']}
          for g in ['all','面','动作','局部']}
    return dict(globalLevels=out,portraitReadings=points)

def verify(root=ROOT):
    assert summary(root)==obj(root/'tone.json')
    people={r['id']:r for r in read_people(root)}
    choices={r['id']:r['recovered'] for r in lines(root/'selection-cases.jsonl')
             if r['id'] in people and r['recovered']}
    alternates=lines(root/'people-alternates.jsonl')
    assert [r['id']for r in alternates]==list(choices)
    for row in alternates:
        ident=row['id']
        assert list(row['other'])==choices[ident]
        for label,values in row['other'].items():
            assert len(values)==3
            for pt,v in zip(people[ident]['points'],values,strict=True):
                assert len(v)==5 and 0<=v[0]<=255 and -255<=v[1]<=255 and 0<=v[3]<=255 and 0<=v[4]<=pt['n']
            if label=='O':
                assert values==people[ident]['versions']['O']
    print('Verified the base tone of 600 entries and 300 retrospective locations on the people subset.')
    print('Checked alternate labels and measurements for',len(choices),'of the 100 people-related cases.')

if __name__=='__main__':
    verify()
