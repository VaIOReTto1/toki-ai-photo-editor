"""Post-hoc information checks with frozen candidate ordering and restricted inputs."""
import argparse
from pathlib import Path
import json
from collections import Counter
import numpy as np
from study import HERE, ARMS, roster, answers, check_previous, r, s
import choices
from hides import entry, decode, SHOWN, PROMPTS
from review import points, readballots, rank
from visual import goal, weighted_inputs, ballots

SHOW=('full','action','aim')


def masked(work):
    for name,h in PROMPTS.items():
        assert choices.digest((HERE/name).read_bytes())==h
        if name!='masks.md':assert choices.digest((work/name).read_bytes())==h
    for name in ('choices.py','card.py','hides.py'):
        assert (work/name).read_bytes()==(HERE/name).read_bytes()
    ballots={}
    sealed={}
    for side in SHOWN:
        ballots[side]={}
        for i in range(1,11):
            p=work/f'{side}{i:02d}.txt'
            h,d=decode(p)
            sealed[p.name]=h
            ballots[side].update(d)
        assert sorted(ballots[side])==list(range(1,301))
    assert len(set(sealed.values()))==40
    return ballots,sealed


def wrap(rows,props,full,studies,work,view):
    orders=choices.schedule()
    output=[]
    for i,q in enumerate(rows):
        k=q['slot']
        labels=entry(work,k)
        trial=[props[tag][k]for tag in ARMS]
        fields=[dict(t['fields'])for t in trial]
        lengths=np.array(list(map(len,fields)))
        numbers=np.array([sum(map(abs,y.values()))for y in fields])
        dual=np.array(['-高光'in d and '+暗部'in d for d in fields])
        same={tag:np.array([labels[l][col]for l in ARMS])for col,tag in enumerate(SHOW[1:])}
        scores=np.array([[s.grade(p,q['truth'])[name] for name in ('pair','direct','overall')]for p in trial])
        e=np.array([scores])
        if view:
            sample=view[i]
            assert np.allclose(goal(sample,'ref')@sample['errors'][:,:3,0],scores[:,0])
            selected=np.tensordot(goal(sample,'votes'),sample['errors'][:,:3,:3],axes=1)
            assert selected.shape==(3,3)
            e=np.stack([scores,selected])
        options=dict(full=[full[side][k][0]for side in 'xy'],
                     action=[studies[side][k]for side in 'mn'],
                     aim=[studies[side][k]for side in 'rt'])
        output.append(dict(lot=q['lot'],group=q['group'],options=options,errors=e,
                      lengths=lengths,numbers=numbers,dual=dual,same=same,
                      order=[[ARMS.index(a)for a in orders[k][z]]for z in 'xy']))
    return output


def point_totals(rows,tag):
    picks=[q['options'][tag]for q in rows]
    weights=np.array([[points(z) for z in x]for x in picks])
    return weights


def compare(rows,x,y):
    scores=np.stack([point_totals(rows,tag) for tag in (x,y)])
    delta=scores[1].mean(1)-scores[0].mean(1)
    flags=Counter()
    for q in rows:
        for a,b in zip(q['options'][x],q['options'][y]):
            if a==b:flags['same']+=1
            if len(a)==len(b)==1:
                flags['singles']+=1
                if a==b:flags['same1']+=1
            if set(a)&set(b):flags['overlap']+=1
    lots=np.array([delta[[v['lot']==k for v in rows]].mean(0)for k in range(1,11)])
    assert np.allclose(lots.mean(0),delta.mean(0))
    return dict(n=len(rows),counts=flags,delta=lots.mean(0),
                aByLot=lots[:,0],minimum=lots.min(0),maximum=lots.max(0))


def grades(rows,tag,equal_only):
    result=[]
    for q in rows:
        a,b=q['options'][tag]
        if equal_only and (len(a)!=1 or a!=b):continue
        wt=[points(z)for z in (a,b) if z]
        if len(wt)==0:continue
        choice=np.mean(wt,0)
        score=np.einsum('j,ijk->ik',choice,q['errors'])
        result.append(score)
    return dict(n=len(result),errors=np.mean(result,0)if result else None)


def condition(rows,tag):
    w=point_totals(rows,tag)
    vote=w.mean(axis=1).sum(0)
    pos=np.zeros((2,3))
    only=np.zeros((2,3))
    active=Counter()
    totals=Counter()
    mods=Counter()
    measure={'lengths':np.zeros(3),'numbers':np.zeros(3)}
    for j,q in enumerate(rows):
        a,b=q['options'][tag]
        if a==b:active['same']+=1
        if set(a)&set(b):active['overlap']+=1
        if len(a)==len(b)==1:
            active['solo']+=1
            if a==b:active['sameSolo']+=1
        if not a and not b:active['empty']+=1
        for coord,z in enumerate((a,b)):
            vec=w[j,coord]
            if not z:active['skip']+=1
            pos[coord]+=vec[q['order'][coord]]
            if len(z)==1:only[coord]+=vec
            for field in measure:measure[field]+=(vec@rank(q[field]))/2
            if tag in q['same']:
                seen=q['same'][tag]
                if len(set(seen))<3:
                    totals['withTwin']+=1
                    if any(not np.all(vec[seen==word]==vec[ix]) for ix,word in enumerate(seen)):
                        totals['split']+=1
            if not z:continue
            if 0<np.sum(q['dual'])<3:
                mods['n']+=1
                mods['expected']+=np.mean(q['dual'])
                mods['weight']+=vec@q['dual']
                if sum(q['dual'])==1:
                    mods['one']+=1
                    mods['onePicked']+=vec@q['dual']
    assert np.isclose(vote.sum(),len(rows)-active['skip']/2)
    return dict(n=len(rows),score=vote,pos=pos,unique=only,agreement=active,identical=totals,
                dual=mods,ranks=measure,all=grades(rows,tag,False),agreed=grades(rows,tag,True))

def measure(rows):
    return dict(conditions={k:condition(rows,k)for k in SHOW},
                comparison={k+'-'+j:compare(rows,j,k)for j,k in
                            (('full','action'),('full','aim'),('action','aim'))})


def calculate(root,previous,work,with_view=True):
    check_previous(work,previous)
    props,sha=answers(work)
    full,h=readballots(work)
    added,extra=masked(work)
    reg=json.loads((HERE/'review.json').read_bytes())
    assert reg['proposals']==sha and reg['reviews']==h
    rows=r.dataset(root,work,roster)
    assert all(t['truth'] for t in rows)
    view=None
    if with_view:
        record=json.loads((HERE/'pictures.json').read_bytes())
        looks,d=ballots(work)
        assert record['forms']==d
        view=weighted_inputs(rows,props,full,looks)
    data=wrap(rows,props,full,added,work,view)
    result=dict(sha=extra,
            errorAxes=['allReferences','visualChoices'] if view else ['allReferences'],
            metrics=['pair','direct','overall'],
            overall=measure(data),
            source={k:measure([r for r in data if r['group']==k])for k in s.SCENES})
    for key,q in [('all',result['overall']),*result['source'].items()]:
        ref=reg['image']['all']if key=='all'else reg['image']['groups'][key]
        again=q['conditions']['full']
        assert np.allclose(again['score'],ref['votes'])
        assert again['agreed']['n']==ref['sameSole']
        assert np.isclose(again['agreed']['errors'][0,0],ref['againstReference']['averages'][0])
    return s.clean(result)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('root','previous','work'):
        parser.add_argument(k,type=Path)
    parser.add_argument('--check',action='store_true')
    opts=parser.parse_args()
    out=calculate(opts.root,opts.previous,opts.work)
    if opts.check:
        assert out==json.loads((HERE/'masked.json').read_bytes())
        print('Checked masked proposals, preferences, and paired comparisons.')
    else:print(json.dumps(out,ensure_ascii=False,allow_nan=False,separators=(',',':')))
