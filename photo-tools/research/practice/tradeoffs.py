"""Falsification examples for five single-number selection rules. Reads only locked result tables."""
from pathlib import Path
from collections import Counter
import json
import sys

ROOT=Path(__file__).resolve().parent

def tab(p):
    return [json.loads(s) for s in p.read_text(encoding='utf8').splitlines()]

def policy(v,b):
    # Labels are generic so R and T can be compared without adding their totals.
    return 'new' if v<b else 'current' if b<v else 'equal'

def direction(original,x,y):
    if min(x,y)>original:
        return 'bothUp'
    if max(x,y)<original:
        return 'bothDown'
    return 'straddleOrUnchanged'

def middle(entry,original=False):
    key=entry['final']['from']
    if original:
        key='O'
    elif key=='L':
        key=entry['trial']['base']
    q,=[r for r in entry['initial']['readings'] if r['label']==key]
    return int(q['percentiles'].split('/')[1])

def preferences(values):
    result={}
    for key in values['new']:
        result[key]=policy(values['new'][key],values['current'][key])
    return result

def facts(path,arm):
    ballots=tab(path/'cases.jsonl')
    refs=tab(path/'reference.jsonl')
    submitted={(v['id'],v['mode']):v for j in range(1,11) for v in tab(path/'entries'/f'{j:02}.jsonl')}
    assert len(submitted)==len(ballots)*2
    rows=[]
    for r,ref in zip(ballots,refs,strict=True):
        i=r['id']
        assert ref['id']==i
        original=middle(submitted[i,'B'],True)
        assert original==middle(submitted[i,arm],True)
        scores={}
        for m,label in ((arm,'new'),('B','current')):
            f=ref['movement'][m]
            t=ref['against'][m]
            assert (f['p90'],f['p10'])==(t['p90'],t['p10'])
            scores[label]=dict(lowerBase=middle(submitted[i,m]),smallerMove=f['maeRGB'],
                      narrower=f['p90']-f['p10'],closerToRef=t['maeRGB'],
                      noLocal=int(submitted[i,m]['final']['from']=='L'))
        pref=preferences(scores)
        winner={arm:'new','B':'current'}.get(r['primary'],'undecided')
        rows.append(dict(id=i,group=r['group'],winner=winner,picks=pref,
                         direction=direction(original,*(v['lowerBase']for v in scores.values()))))
    assert len({r['id']for r in rows})==len(rows)
    return rows

def count(rows,key):
    c=Counter()
    for row in rows:
        choice=row['picks'][key]
        if row['winner']=='undecided':
            c['noDecision']+=1
        elif choice=='equal':
            c['noSignal']+=1
        else:
            c['match' if choice==row['winner'] else 'contrary']+=1
            c['currentWins']+=int(row['winner']=='current')
            c['picksCurrent']+=int(choice=='current')
    assert sum(c[k]for k in ['noDecision','noSignal','match','contrary'])==len(rows)
    return dict(n=len(rows),**{k:c[k]for k in ['noDecision','noSignal','match','contrary','currentWins','picksCurrent']})

def both(row,x,y):
    a=row['picks'][x]
    b=row['picks'][y]
    return a!='equal' and b!='equal' and a!=b

def summary(rows):
    tests=list(rows[0]['picks'])
    bygroup={group:{key:count([r for r in rows if group=='all'or r['group']==group],key)for key in tests}
             for group in ['all','portrait','scene','mobile']}
    bylight={group:count([r for r in rows if r['direction']==group],'lowerBase')
             for group in ['bothUp','bothDown','straddleOrUnchanged']}
    conflict={}
    for name in ['smallerMove','narrower','closerToRef','noLocal']:
        disagreed=[r for r in rows if both(r,'lowerBase',name)]
        conflict[name]=count(disagreed,'lowerBase')
    return dict(groups=bygroup,byOriginal=bylight,opposedToLower=conflict)

def table(phase):
    path,arm,n={'T':('blind','U',300),'R':('relight','V',180)}[phase]
    rows=facts(ROOT/path,arm)
    assert len(rows)==n
    return summary(rows)

if __name__=='__main__':
    keys=['T'] if '--first-only' in sys.argv else ['T','R']
    for name in keys:
        data=table(name)
        p=ROOT/('tradeoffs-'+name+'.json')
        if '--write' in sys.argv and not p.exists():
            p.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
        assert json.loads(p.read_text(encoding='utf8'))==data
        print('Checked five separate selection rules',name,sum(v['n']for v in data['byOriginal'].values()))
