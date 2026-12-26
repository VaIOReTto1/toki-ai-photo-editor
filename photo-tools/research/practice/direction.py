"""Retrospective checks on R. These describe the choices, they never rank the outputs."""
import json
from collections import Counter
import sys
from tradeoffs import tab, middle, ROOT

BASE=ROOT/'relight'

def base(record):
    f=record['final']['from']
    key=record['trial']['base'] if f=='L' else f
    q,=[v for v in record['options'] if v['label']==key]
    return key,q['pixels']

def compare(value,against):
    return 'higher' if value>against else 'lower' if value<against else 'equal'

def countrows(pairs):
    def counts(rows):
        return {k:rows.count(k)for k in ('higher','lower','equal')}
    return {'n':len(pairs),'vsOriginal':counts([s for s,r in pairs]),
            'vsOther':{k:counts([s for s,r in pairs if r==k]) for k in ('higher','lower','equal')}}

def calculate():
    cases=tab(BASE/'cases.jsonl')
    index={(e['id'],e['mode']):e for p in (BASE/'entries').glob('*.jsonl') for e in tab(p)}
    assert len(index)==2*len(cases)==360
    switches=[]
    same=[]
    score={'all':[], 'portrait':[], 'scene':[], 'mobile':[]}
    layers={g:Counter()for g in score}
    third=Counter()
    for q in cases:
        i=q['id']
        pair={k:index[i,k] for k in 'BV'}
        if base(pair['B'])[1]==base(pair['V'])[1]:
            same.append(i)
        start=middle(pair['B'],True)
        assert start==middle(pair['V'],True)
        for k,r in pair.items():
            first=r['initial']['pick']
            layer=r['trial']['base']
            selected=base(r)[0]
            if len({first,layer,selected})>1:
                switches.append([i,k,first,layer,selected])
        w=q['primary']
        decisive=w in ('B','V')
        if decisive:
            opp='B' if w=='V'else 'V'
            winner=middle(pair[w])
            choice=compare(winner,start),compare(winner,middle(pair[opp]))
            for key in ('all',q['group']):
                score[key].append(choice)
            last=q['normalized'][2]
            third['agrees' if last==w else 'opposite' if last==opp else 'neither']+=1
        kept=[k for k,r in pair.items()if r['final']['from']=='L']
        if len(kept)==1:
            for key in ('all',q['group']):
                c=layers[key]
                c['n']+=1
                if decisive:
                    c['local' if w==kept[0]else 'other']+=1
                    c['sameBaseDecisive']+=int(i in same)
                else:
                    c['undecided']+=1
                c['sameBase']+=int(i in same)
    return dict(orderedSwitches=switches,sameBase=same,third=third,
                ofDecisive={k:countrows(v)for k,v in score.items()},oneLocal=layers)

if __name__=='__main__':
    path=BASE/'direction.json'
    data=calculate()
    if '--write'in sys.argv and not path.exists():
        path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
    assert data==json.loads(path.read_text(encoding='utf8'))
    assert data['ofDecisive']['all']['n']==sum(data['third'].values())
    print('Checked base directions and independently chosen layers on all R inputs')
