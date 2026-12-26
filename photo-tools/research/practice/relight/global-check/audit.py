"""Secondary paired check of the two existing pre-local choices. Never rescore finals."""
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent

def rows(p):
    with p.open(encoding='utf8') as f:
        return list(csv.DictReader(f,delimiter='\t',quoting=csv.QUOTE_NONE))

def records(p):
    return [json.loads(line)for line in p.read_text(encoding='utf8').splitlines()]

def h(x):
    return hashlib.sha256(('base-review|cf57c8d|'+x).encode()).hexdigest()

def layout():
    batches=defaultdict(list)
    cases=rows(SOURCE/'inputs.tsv')
    for cell in range(1,11):
        def draw(g):
            return sorted([p['id']for p in cases if p['group']==g and int(p['cell'])==cell],key=h)
        scene,portraits=draw('scene'),draw('portrait')
        extra=[item for a in zip(scene[6:],portraits,strict=True)for item in a]
        for j,i in enumerate(draw('mobile')+scene[:6]+extra):
            for a,arm in enumerate('BV'):
                for r in (1,2):
                    # Split one cell into six roughly balanced packets. A given
                    # input always goes to a different session on the other arm.
                    index=j%6
                    if r==2:
                        index=5-index+2*(cell//2)
                    session=(index+cell+a*(1 if r==1 else 5))%6+1
                    left='AB'[(j//6+cell+r)%2]
                    batches[r,session].append((i,arm,left))
    out=[]
    for (r,s),batch in sorted(batches.items()):
        assert len(batch)==len({i for i,_,_ in batch})==60
        assert Counter((a,k)for _,a,k in batch)=={(a,k):15 for a in 'BV'for k in 'AB'}
        order=sorted(batch,key=lambda item:h(str(r)+str(s)+item[0]+item[1]))
        for n,(i,arm,left)in enumerate(order,1):
            out.append(dict(round=r,session=s,n=n,id=i,mode=arm,left=left))
    assert len(out)==720 and len({(r['id'],r['mode'],r['left'])for r in out})==720
    return out

def sources():
    book={(x['id'],x['mode']):x for p in (SOURCE/'entries').glob('*.jsonl')for x in records(p)}
    assert len(book)==360
    for entry in book.values():
        assert [v['label']for v in entry['options']]==list('OAB')
        assert len({v['pixels'] for v in entry['options']})==3
        assert all(not v['recipe']['layers']for v in entry['options'])
    return book

def translate(left,pick):
    assert left in ('A','B')and pick in ('A','B','O','T')
    return left if pick=='A'else ('B'if left=='A'else 'A')if pick=='B'else pick

def tag(before,votes,identical=False):
    x,y=votes
    if identical:
        return 'same'
    if x!=y:
        return 'opposed' if {x,y}=={'A','B'}else 'split'
    if x=='T':
        return 'tie'
    if x=='O':
        return 'original'
    if before=='O':
        return 'edit'
    return 'confirm' if before==x else 'alternate'

def summary(data):
    names=('confirm','alternate','original','edit','tie','opposed','split','same')
    def count(group):
        c=Counter(r['tag']for r in group)
        assert set(c)<=set(names)
        return dict(n=len(group),**{k:c[k]for k in names})
    outcome={}
    for a in ('B','V','all'):
        aa=[r for r in data if a=='all'or r['mode']==a]
        chosen=[r for r in aa if r['initial']!='O']
        outcome[a]=dict(all=count(aa),initialOriginal=count([r for r in aa if r['initial']=='O']),
            initialEdit=count(chosen),byFinal={k:count([r for r in chosen if r['final']==k])for k in ('win','loss','other')},
            byLayer={k:count([r for r in chosen if r['layer']==k])for k in ('kept','notKept','untested')})
    freq=Counter(r['id']for r in data if r['tag']=='alternate')
    outcome['differentInputs']=len(freq)
    outcome['onBothArms']=sum(n==2 for n in freq.values())
    outcome['leftRight']=[dict(Counter(r['shown'][j] for r in data))for j in (0,1)]
    return outcome

def audit():
    book=sources()
    slots=layout()
    ballots=rows(HERE/'votes.tsv')
    main={p['id']:p['primary']for p in records(SOURCE/'cases.jsonl')}
    panels=json.loads((HERE/'panels.json').read_text(encoding='utf8'))
    checks=json.loads((HERE/'tiles.json').read_text(encoding='utf8'))
    assert [checks[k]for k in ('panels','triples','tiles')]==[120,720,2160]
    assert [(p['round'],p['session'],p['page'])for p in panels]==[(r,s,p)for r in (1,2)for s in range(1,7)for p in range(1,11)]
    equal={(e['round'],e['session'],e['n'])for e in checks['equal']}
    answers=defaultdict(list)
    images=[item for page in panels for item in page['images']]
    for slot,vote,im in zip(slots,ballots,images,strict=True):
        assert all(vote[t]==str(v)for t,v in slot.items())
        assert vote['confidence'] in ('高','中','低')and len(vote['reason'].strip())>=25
        key=slot['id'],slot['mode']
        order='O'+slot['left']+translate(slot['left'],'B')
        rgb={r['label']:r['pixels']for r in book[key]['options']}
        assert im=={'n':slot['n'],'order':[rgb[c]for c in order]}
        same=(slot['round'],slot['session'],slot['n'])in equal
        answers[key].append((vote['choice'],translate(slot['left'],vote['choice']),same))
    assert set(answers)==set(book)
    result=[]
    for (i,arm),r in sorted(book.items()):
        shown,translated,equalpic=zip(*answers[i,arm])
        pick=r['initial']['pick']
        status='win' if main[i]==arm else 'loss' if main[i]in ('V','B')else 'other'
        layer='kept' if r['final']['from']=='L' else 'notKept' if 'attempt'in r['trial']else 'untested'
        result.append(dict(id=i,mode=arm,initial=pick,final=status,layer=layer,shown=list(shown),
                         picks=list(translated),tag=tag(pick,translated,any(equalpic))))
    return result

if __name__=='__main__':
    if '--layout'in sys.argv:
        sources()
        print(json.dumps(layout()))
    else:
        data=audit()
        for name,value in [('cases',data),('report',summary(data))]:
            p=HERE/(name+'.json')
            if '--write'in sys.argv and not p.exists():
                p.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
            assert json.loads(p.read_text(encoding='utf8'))==value
        print('Checked 720 votes across 12 sessions of 360 pre-local comparisons')
