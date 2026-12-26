"""Descriptive checks on the locked choices. These statistics cannot change the trial verdict."""
from collections import Counter,defaultdict
from statistics import median
import json
from audit import entries, lines, obj, valid, check_boards
from selection import evaluate, layout
from score import ROOT, read_tsv, calculate, evaluate as paired_choice, tally

def count(k,rows):
    return dict(sorted(Counter(k(r)for r in rows).items()))

def med(seq):
    return round(median(seq),3)

def option(r,code):
    if code=='L':
        return r['trial']['attempt']
    return next(q for q in r['options']if q['label']==code)

def from_cross(r):
    # The local trial can use a hybrid global as its starting point.
    q=r['trial']['base']if r['final']['from']=='L'else r['final']['from']
    return bool({'01','10'}.intersection(option(r,q).get('variants',[])))

def volume(steps):
    marks=Counter()
    for r in steps:
        marks['edits']+=1
        marks['distinctShown']+=len(r['shuffled'])
        for o in [*r['options'],*([r['trial']['attempt']]if 'attempt'in r['trial']else [])]:
            for q in [o,*o.get('aliases',[])]:
                marks['replayed']+=1
                marks['steps']+=len(q['steps'])
                marks['identityRecipes']+=q['pixels']==r['source']
        marks['triedLocal']+='attempt'in r['trial']
        marks['keptLocal']+=r['final']['from']=='L'
        marks['changedLocal']+=r['trial'].get('coverage',{}).get('changed',0)>0
        marks['fromCross']+=from_cross(r)
        marks['keptOriginal']+=r['final']['pixels']==r['source']
        marks['changedInitial']+=r['initial']['pixels']!=r['final']['pixels']
        marks['switchedAfterMeter']+=r['initial']['pick']!=r['trial']['base']
        marks['switchedGlobal']+=r['initial']['pick']!=(r['trial']['base']if r['final']['from']=='L'else r['final']['from'])
    return dict(marks)

def direction(a,b):
    return 'equal'if a==b else 'U'if a<b else 'B'

def stability(cases,ballots):
    # Descriptive sensitivity only. Never decide which rounds should count.
    withheld={}
    for round_id in (1,2):
        for session in range(1,6):
            omitted={v['id']for v in ballots if (int(v['round']),int(v['session']))==(round_id,session)}
            assert len(omitted)==60
            withheld[f'{round_id}.{session}']=tally(c['primary']for c in cases if c['id']not in omitted)['net']
    pos={(v['id'],int(v['round'])-1):v['left']for v in ballots}
    paired={}
    for a,b in ((0,1),(0,2),(1,2)):
        r=tally(paired_choice([c['normalized'][a],c['normalized'][b]],[],c['same'])for c in cases)
        r['swapped']=sum(pos[c['id'],a]!=pos[c['id'],b]for c in cases)
        paired[f'{a+1}.{b+1}']=r
    held={i:count(lambda c:c['normalized'][2],[c for c in cases if c['primary']==i])
          for i in ['B','U','split','O','T']}
    return dict(dropOneReader=withheld,pairs=paired,thirdByPrimary=held)

def diagnostics(root=ROOT):
    rows=entries(root)
    report,cases=calculate(root)
    second,comparisons=evaluate(root)
    refs=lines(root/'reference.jsonl')
    assert [t['id']for t in refs]==[c['id']for c in cases]==[s['id']for s in comparisons]
    assert all(valid(z['target'])for z in refs)
    panels=obj(root/'entries'/'selection-panels.json')
    assert len(panels)==len({s['sha']for s in panels})==120
    assert all(valid(s['sha'])and len(s['images'])==5 for s in panels)
    q=layout(rows)
    for j,s in enumerate(panels):
        phase,sub,page=1+j//60,1+(j//10)%6,1+j%10
        assert (s['phase'],s['group'],s['page'])==(phase,sub,page)
        for idx,item in enumerate(s['images']):
            v=q[5*j+idx]
            assert v['phase']==phase and v['group']==sub
            assert item=={'n':v['n'],'order':v['order']}
    quantities={m:volume([r for (i,a),r in rows.items()if a==m])for m in 'BU'}
    assert quantities['B']['fromCross']==0
    def subgroup(group):
        data=[r for c,r in zip(cases,refs) if group=='all'or group==c['group']]
        def wider(r):
            a,b=r['against']['U'],r['against']['B']
            return a['p90']-a['p10']>b['p90']-b['p10']
        return dict(n=len(data),minCorrelation=min(z['correlation']for z in data if z['correlation']is not None),
            meanAbsDifferenceBetweenFinals=med(z['between']['maeRGB']for z in data),
            wider=sum(map(wider,data)),
            referenceErrors={k:{a:med(q['against'][a][k]for q in data)for a in 'OBU'}for k in ['maeY','maeRGB','maeRB']},
            closer={k:count(lambda z:direction(z['against']['U'][k],z['against']['B'][k]),data)
               for k in ['maeY','maeRGB','maeRB']},
            movement={a:med(q['movement'][a]['maeRGB']for q in data)for a in 'BU'})
    fairness={}
    for k in ('all','U','B','T','O','same','split'):
        sel=[(c,d,r)for c,d,r in zip(cases,comparisons,refs,strict=True) if k=='all'or c['primary']==k]
        recovery=Counter()
        for c,d,r in sel:
            z=set(d['recovered'])
            kind='both' if 'O'in z and len(z)>1 else 'originalOnly' if 'O'in z else 'alternativeOnly' if z else 'neither'
            recovery[kind]+=1
        assert sum(z for name,z in recovery.items()if name!='neither')==second[k]['recovered']
        fairness[k]=dict(n=len(sel),recovery=dict(recovery),
            rgbCloser=count(lambda x:direction(x[2]['against']['U']['maeRGB'],x[2]['against']['B']['maeRGB']),sel),
            lumaCloser=count(lambda x:direction(x[2]['against']['U']['maeY'],x[2]['against']['B']['maeY']),sel))
    ballots=read_tsv(root/'choices.tsv')
    tests=stability(cases,ballots)
    assert tests['pairs']['1.2']['net']==report['primary']['net']
    return dict(volume=quantities,stability=tests,
        bySource={g:subgroup(g) for g in ['all','portrait','scene','mobile']},
        primaryByOtherEvidence=fairness,
        confidence=count(lambda x:x['confidence'],read_tsv(root/'choices.tsv')),
        votePairs=count(lambda r:r['positions'][0]+r['positions'][1],cases),
        cellNet=[c['net']for c in report['cells'].values()])

if __name__=='__main__':
    print(json.dumps(diagnostics(),indent=2,ensure_ascii=False))
