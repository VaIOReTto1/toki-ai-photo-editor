"""Order sensitivity in fixed two-picture judgments. No edits or exported imagery."""
import argparse
from collections import Counter
import json
from pathlib import Path
from visual import (ARMS, SIDES, r, s, HERE, ballots, roster, check_previous, answers,
                    readballots, weighted_inputs, errors, REASONS, digest, sealed)


PRESENTER = {
    'twice.py': 'e8935176f6dfd050bbcbb83aba61dbf51018e7ec4e4d51138586add7a8260593',
    'readagain.md': '872dd31b1b2a1e550f7924ff1f8c7fd4c3ecc5b20b7948e21514b125ca407240',
    'repeat.md': '098dbea4fda1a4a947a20afc30d91c9c58ccb0e9964f6d6b4d1dc6871cc4cd60',
    'layout.json': 'eb48fffe0e08076ee0a0a7543b801ae1e00e8f9f31705802ad920e62c9d43c8b',
}
PLAN = '44b0248d40ac63d79a3edcabaf2fc917fcdfeaf7d6a3a4e1eba1b5e5d78ac813'
GROUPS = 'hj'
CATS = ('original', 'reference', 'bothFirst', 'bothLast', 'tie')


def select(work):
    for name,h in PRESENTER.items():
        assert digest((work/name).read_bytes())==h,name
    assert digest((HERE/'opposite.md').read_bytes())==PLAN
    assert digest((HERE/'repeat.md').read_bytes())==PRESENTER['repeat.md']
    raw=json.loads((work/'layout.json').read_bytes())['frames']
    pool=[(k,raw[str(k)])for k in range(1,301) if len(raw[str(k)]['frames'])==2]
    assert len(pool)==200
    for i,(k,panel) in enumerate(pool):
        assert i//20==(k-1)//30
        assert sorted(panel['order']['u'])==[0,1] and panel['order']['u'][::-1]==panel['order']['v']
        for order in panel['order'].values():
            assert Counter(order+order[::-1])=={0:2,1:2}
        assert len({sha for name,sha in panel['frames']})==2
    return pool


def decode(data,side,lot,pool):
    assert 1<=lot<=10 and side in ('h','j')
    lines=data.decode('utf-8').splitlines()
    assert len(lines)==20
    result={}
    for i,line in enumerate(lines,1+20*(lot-1)):
        key,code,label,confidence,note=line.split('|')
        k,panel=pool[i-1]
        order=panel['order'][SIDES[GROUPS.index(side)]]
        assert key==str(i) and code in ('A','B','AB'),i
        assert len(note.strip())>=5 and not set(note)&set(';:；：'),i
        assert len(label)==1 and label in REASONS and confidence in ('0','1','2'),i
        assert (label=='近')==(confidence=='0')==(code=='AB'),i
        indices=['AB'.index(ch) for ch in code]
        result[k]=dict(picks=tuple(sorted(order[q] for q in indices)),
                       pos=indices,k=label,q=int(confidence))
    return result


def category(v):
    a,b=v['p']
    if (0,1) in (a,b):
        return 'tie'
    if a==b:
        return CATS[a[0]]
    first,second=[x['pos'][0] for x in v['decisions']]
    assert first==second
    return CATS[2+first]


def choices(items):
    labels=[category(v) for v in items]
    paired=[v for v,cat in zip(items,labels)if cat in CATS[:2]]
    votes=[d for v in items for d in v['decisions']]
    def counts(votes):
        return dict(n=len(votes),first=sum(v['pos']==[0] for v in votes),
                    second=sum(v['pos']==[1] for v in votes),
                    original=sum(v['picks']==(0,) for v in votes),
                    reference=sum(v['picks']==(1,) for v in votes),
                    tie=sum(len(v['picks'])==2 for v in votes),
                    reasons=Counter(v['k']for v in votes))
    return dict(n=len(items),labels=Counter(labels),counts=counts(votes),
                bySide=[counts([v['decisions'][i]for v in items])for i in range(2)],
                consensus=errors(paired,'selected'),average=errors(items,'selected'))


def describe(both):
    assert both
    before,after=zip(*both)
    same=[]
    transitions={cat:Counter() for cat in CATS}
    for old,new in both:
        x,y=category(old),category(new)
        transitions[x][y]+=1
        if x==y and x in CATS[:2]:
            same.append((old,new))
    steady={}
    for key in ('original','reference','all'):
        sub=[(a,b)for a,b in same if key=='all' or category(a)==key]
        notes=[v['k']for a,b in sub for v in a['decisions']+b['decisions']]
        steady[key]=dict(errors([a for a,b in sub],'selected'),reasons=Counter(notes))
    return dict(n=len(both),before=choices(before),after=choices(after),
                transitions=transitions,allFour=steady)


def calculate(root,previous,work):
    check_previous(work,previous)
    pool=select(work)
    prior=json.loads((HERE/'pictures.json').read_bytes())
    assert prior['shaLayout']==PRESENTER['layout.json']
    assert json.loads((work/'layout.json').read_bytes())['proposals']==sealed(work)
    prop,_=answers(work)
    annotations,text_sha=readballots(work)
    old,forms=ballots(work)
    assert forms==prior['forms'] and text_sha==prior['text']
    new={}
    fingerprints={}
    for side in GROUPS:
        new[side]={}
        for lot in range(1,11):
            file=work/f'{side}{lot:02d}.txt'
            data=file.read_bytes()
            fingerprints[file.name]=digest(data)
            new[side].update(decode(data,side,lot,pool))
        assert sorted(new[side])==[k for k,_ in pool]
    assert len(set(fingerprints.values()))==20
    rows=sorted(r.dataset(root,work,roster),key=lambda v:v['slot'])
    assert list(range(1,301))==[v['slot']for v in rows]
    cases=weighted_inputs(rows,prop,annotations,old)
    assert [i for i,v in enumerate(cases,1)if v['n']==2]==[k for k,_ in pool]
    pairs=[]
    for k,_ in pool:
        row=cases[k-1]
        decisions=[new[side][k] for side in GROUPS]
        pairs.append((row,dict(row,p=[d['picks']for d in decisions],decisions=decisions)))
    assert Counter(a['g']for a,b in pairs)=={'mobile':100,'scene':100}
    full=describe(pairs)
    assert full['before']['labels']==dict(original=22,reference=121,bothFirst=54,bothLast=3)
    return s.clean(dict(plan=PLAN,presenter=PRESENTER,forms=fingerprints,rows=[*ARMS,'zero'],
                        cols=prior['cols'],all=full,
                        groups={g:describe([v for v in pairs if v[0]['g']==g])for g in ('scene','mobile')},
                        batches={lot:describe([v for v in pairs if v[0]['b']==lot])for lot in range(1,11)}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('root','previous','work'):
        p.add_argument(key,type=Path)
    p.add_argument('--check',action='store_true')
    p.add_argument('--files',nargs='+',type=Path)
    args=p.parse_args()
    if args.files:
        pool=select(args.work)
        for path in args.files:
            data=path.read_bytes()
            votes=decode(data,path.stem[0],int(path.stem[1:]),pool)
            print(path.name,digest(data),len(votes))
    else:
        out=calculate(args.root,args.previous,args.work)
        if args.check:
            assert out==json.loads((HERE/'opposite.json').read_text())
            print('Checked two full passes on the same 200 two-picture tasks.')
        else:
            print(json.dumps(out,ensure_ascii=False,allow_nan=False,separators=(',',':')))
