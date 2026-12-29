"""Blind preference among already existing outputs. Does not apply Meitu settings."""
import argparse
from collections import Counter
from pathlib import Path
import json
import numpy as np

from study import HERE, ARMS, answers, r, s, roster, check_previous
from choices import digest
from layout import SIDES, draw, schedule, sealed
from review import readballots

ZERO=dict(y=[0,0,0],tied=[0,0,0],overall=0,c=[0,0,0,0])
REASONS = '光亮暗层温彩质近'


def decode(data,side,batch,panels):
    assert side in ('u','v') and 1<=batch<=10
    lines=data.decode('utf-8').splitlines()
    assert len(lines)==30
    result={}
    for k,line in enumerate(lines,1+30*(batch-1)):
        key,code,label,confidence,note=line.split('|')
        assert key==str(k) and note.strip() and len(note.strip())>=5
        order=panels[str(k)]['order'][side]
        n=len(order)
        assert code and code==''.join(sorted(set(code))) and set(code)<=set('1234'[:n])
        assert len(label)==1 and label in REASONS and confidence in ('0','1','2')
        assert (label=='近')==(confidence=='0')==(len(code)==n)
        assert not set(note)&set(';:；：')
        indices=[int(ch)-1 for ch in code]
        result[k]=dict(picks=tuple(sorted(order[i] for i in indices)),
                       pos=indices,k=label,q=int(confidence))
    return result


def ballots(work):
    record=json.loads((work/'layout.json').read_bytes())
    arr={}
    sha={}
    for side in SIDES:
        arr[side]={}
        for i in range(1,11):
            file=work/f'{side}{i:02d}.txt'
            data=file.read_bytes()
            arr[side].update(decode(data,side,i,record['frames']))
            sha[file.name]=digest(data)
        assert sorted(arr[side])==list(range(1,301))
    assert len(set(sha.values()))==20
    return arr,sha


def ordered(data):
    return np.array([1/len(data) if i in data else 0 for i in range(4)])


def first(data,m):
    inputs=[v['tr']['picks'] for v in data]
    seats=np.sum([ordered(v['tr']['pos']) for v in data],axis=0)
    firsts=[ordered(v['tr']['picks'])[0] for v in data]
    selected=Counter('solo' if v==(0,) else 'out' if 0 not in v
                     else 'tie' if len(v)<q['n'] else 'all'
                     for v,q in zip(inputs,data))
    return dict(n=len(data),starts=selected,startVote=np.mean(firsts),uniform=m,
                position=seats,positionsIncluded=[sum(i<v['n'] for v in data) for i in range(4)],
                positionExpected=[sum(1/v['n'] for v in data if i<v['n']) for i in range(4)],
                reasons=Counter(v['tr']['k'] for v in data),
                confidence=np.bincount([v['tr']['q'] for v in data],minlength=3))


def cross(data):
    p=[q['p']for q in data]
    answers=Counter()
    for a,b in p:
        if a==b==(0,): answers['bothFirst']+=1
        if len(a)==len(b)==1:
            answers['singles']+=1
            if a==b: answers['sameSingle']+=1
        if a==b: answers['same']+=1
        if set(a)&set(b):answers['overlap']+=1
        if 0 in a and 0 in b:answers['inBoth']+=1
        if 0 not in a and 0 not in b:answers['inNeither']+=1
        if a==(0,)and 0 not in b or b==(0,) and 0 not in a:answers['opposed']+=1
    return answers


def goal(v,kind):
    n=v['n']
    picked=v['p']
    if kind=='ref':
        return np.array([0]+[1/(n-1)]*(n-1))
    if kind in ('u','v'):
        return ordered(picked[SIDES.index(kind)])[:n]
    return np.mean([ordered(row)[:n] for row in picked],axis=0)


def errors(data,kind):
    if not data:
        return {'n':0}
    weighted=np.array([np.tensordot(goal(v,kind),v['errors'],axes=1) for v in data])
    result={'n':len(data),'mean':weighted.mean(0)}
    # Picture intended by the two unanimous text reviewers against the two visual choices.
    rows=[]
    for item,x in zip(data,weighted):
        if item['chief'] is None:continue
        k=item['chief']
        votes=x[k]
        others=np.delete(x[:3],k,axis=0).mean(0)
        tied=np.abs(x[:3,0]-np.min(x[:3,0]))<1e-8
        rows.append([*votes[:3],*others[:3],tied[k]/tied.sum()])
    result['text']=dict(n=len(rows),means=np.mean(rows,axis=0) if rows else None)
    return result


def summarize(data,brief=False):
    m=np.mean([1/v['n'] for v in data])
    sides={side:first([dict(tr=v['decisions'][i],n=v['n']) for v in data],m)
           for i,side in enumerate(SIDES)}
    solo=[v for v in data if v['p'][0]==v['p'][1] and len(v['p'][0])==1]
    chosen=[v for v in solo if 0 not in v['p'][0]]
    result=dict(n=len(data),sizes=Counter(q['n']for q in data),sides=sides,
                agreement=cross(data),startVote=np.mean([p['startVote']for p in sides.values()]),
                average=errors(data,'selected'), source=errors(data,'ref'))
    if not brief:
        result.update(solo=errors(solo,'selected'),professionalSolo=errors(chosen,'selected'),
                      alt={side:errors(data,side) for side in SIDES},
                      first=errors([q for q in solo if 0 in q['p'][0]],'selected'),
                      stable=errors([q for q in solo if min(v['q']for v in q['decisions'])==2],'selected'),
                      bySize={n:cross([q for q in data if q['n']==n])for n in {v['n']for v in data}})
    return result

def weighted_inputs(rows,prop,annotations,assessments):
    data=[]
    for item in rows:
        k=item['slot']
        candidates=[ZERO,*item['truth']]
        n=len(candidates)
        assert 2<=n<=4
        pred=[prop[letter][k]for letter in ARMS]+[{'y':[0,0,0],'c':[0,0]}]
        def detail(guess,end):
            grade=s.grade(guess,[end])
            return [grade['pair'],grade['direct'],grade['overall'],*grade['colors'][:2]]
        errors=np.array([[detail(guess,end)for guess in pred] for end in candidates])
        a,b=[annotations[side][k][0] for side in 'xy']
        chief=ARMS.index(a[0]) if len(a)==1 and a==b else None
        vals=[assessments[side][k] for side in SIDES]
        picks=[t['picks'] for t in vals]
        data.append(dict(n=n,g=item['group'],b=item['lot'],p=picks,
                         decisions=vals,chief=chief,errors=errors))
    return data


def calculate(root,previous,work):
    check_previous(work,previous)
    hashes=sealed(work)
    record=(work/'layout.json').read_bytes()
    inp=json.loads(record)
    assert inp['proposals']==hashes
    prop,_=answers(work)
    annotations,text_shas=readballots(work)
    selections,attention=ballots(work)
    rows=r.dataset(root,work,roster)
    expected=schedule({v['slot']:(v['group'],len(v['truth'])+1)for v in rows})
    assert all(inp['frames'][str(k)]['order']==w for k,w in expected.items())
    assert json.loads(json.dumps(draw(root,rows)))==inp['frames']
    cases=weighted_inputs(rows,prop,annotations,selections)
    result=dict(shaLayout=digest(record),text=text_shas,forms=attention,
                rows=[*ARMS,'zero'],cols=['pair','direct','overall','bStarHit','cStarHit'],
                all=summarize(cases),
                groups={g:summarize([v for v in cases if v['g']==g])for g in s.SCENES},
                batches={b:summarize([v for v in cases if v['b']==b],True)for b in range(1,11)})
    scores=json.loads((HERE/'results.json').read_text())
    assert scores['hashes']==hashes
    for key,v in [('all',result['all']),*result['groups'].items()]:
        pool=scores['all'] if key=='all' else scores['byGroup'][key]
        for tag,z in zip(result['rows'],v['source']['mean']):
            x=pool[tag]
            assert np.allclose(z,[x['pair'],x['direct'],x['overall'],*x['colors'][:2]],rtol=0,atol=1e-6)
    return s.clean(result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('root','previous','work'):
        p.add_argument(key,type=Path)
    p.add_argument('--check',action='store_true')
    p.add_argument('--files',nargs='+',type=Path)
    args=p.parse_args()
    if args.files:
        panels=json.loads((args.work/'layout.json').read_bytes())['frames']
        for path in args.files:
            d=path.read_bytes()
            votes=decode(d,path.stem[0],int(path.stem[1:]),panels)
            print(path.name,digest(d),len(votes))
    else:
        out=calculate(args.root,args.previous,args.work)
        if args.check:
            assert out==json.loads((HERE/'pictures.json').read_text())
            print('Checked preference judgments against the registered visual candidates.')
        else:
            print(json.dumps(out,ensure_ascii=False,allow_nan=False,separators=(',',':')))
