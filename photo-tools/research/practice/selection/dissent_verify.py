"""Re-read earlier ballots, numeric captions and cross-colour comparisons in prior.md."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import json
import re

HERE = Path(__file__).resolve().parent
R, T = HERE.parent / 'relight', HERE.parent / 'blind'


def stream(p):
    for line in p.open():
        yield json.loads(line)


def entries(root):
    return {(d['id'], d['mode']): d for f in (root / 'entries').glob('??.jsonl') for d in stream(f)}


def median(e, label):
    r = next(a for a in e['initial']['readings'] if a['label']==label)
    return int(r['percentiles'].split('/')[1])


def verify_r():
    old = entries(R)
    winners = {r['id']: r['primary'] for r in stream(R / 'cases.jsonl')}
    mapped = defaultdict(list)
    for row in csv.DictReader((R / 'global-check/votes.tsv').open(), delimiter='\t'):
        name, left, pick = (row[k] for k in ('id', 'left', 'choice'))
        actual = {'A': left, 'B': 'AB'.replace(left, '')}.get(pick,pick)
        mapped[name,row['mode']].append(actual)
    decisions, alt, types, direction = {}, set(), Counter(), Counter()
    for row in json.loads((R / 'global-check/cases.json').read_text()):
        i,m = row['id'],row['mode']
        e=old[i,m]
        a=e['initial']['pick']
        assert mapped[i,m]==row['picks'] and len(mapped[i,m])==2 and a==row['initial']
        if a=='O':
            continue
        b = 'AB'.replace(a,'')
        x,y = median(e,a),median(e,b)
        picks = mapped[i,m]
        tag = ('split' if picks[0]!=picks[1] else
               {a:'keep',b:'alternate','T':'tie','O':'original'}[picks[0]])
        types[tag]+=1
        decisions[i,m]=(tag,x,y)
        direction[tag,(y>x)-(y<x)]+=1
        if tag=='alternate':
            alt.add(i)
    assert len(old)==len(mapped)==360
    assert types == Counter(keep=203,alternate=56,original=6,tie=2,split=88)
    assert [direction['keep',k]for k in (1,-1,0)]==[148,53,2]
    assert [direction['alternate',k]for k in (1,-1,0)]==[29,26,1]
    rows=[s.split('|')[1:-1] for s in (HERE/'prior.md').read_text().splitlines() if s.startswith('|R')]
    assert {r[0][:4] for r in rows}==alt and len(alt)==len(rows)==52
    categories=Counter()
    agree=Counter()
    for title, B, V, outcome, note in rows:
        i=title[:4]
        assert outcome.strip()==(winners[i] if winners[i] in ('B','V') else '未决')
        assert len(note.strip())>=10
        together=[]
        for m,field in zip('BV',(B,V)):
            tag,x,y=decisions[i,m]
            assert [int(n)for n in re.findall(r'\d+',field)]==[x,y]
            assert ('→' in field)==(tag=='alternate') and ('留' in field)==(tag=='keep')
            together.append(tag)
            if tag=='keep':
                agree['win' if winners[i]==m else 'loss' if winners[i] in ('B','V') else 'other']+=1
        categories[tuple(sorted(together))]+=1
    assert categories=={('alternate','keep'):32, ('alternate','split'):16, ('alternate','alternate'):4}
    assert agree==Counter(win=25,loss=4,other=3)


def verify_t():
    old=entries(T)
    def which(ranks,start,alt):
        if all(r[start]<r[alt] for r in ranks):return 'keep'
        if all(r[start]>r[alt] for r in ranks):return 'other'
        return 'unclear'
    for mode,file,field in [('B','mirror-cases.jsonl','ranksB'),('U','selection-cases.jsonl','ranks')]:
        counter=Counter()
        cross=defaultdict(list)
        for v in stream(T/file):
            ranks=v[field]
            assert len(ranks)==2
            e=old[v['id'],mode]
            start=e['initial']['pick']
            if start=='O':continue
            if mode=='B':
                alt='AB'.replace(start,'')
            else:
                recipes={o['label']:o['recipe']['global']for o in e['options'] if o['label']!='O'}
                codes={o['variants'][0]:o['label'] for o in e['options'] if o['label']!='O'}
                a,b=next(k for k in codes if codes[k]==start)
                alt,u,w=(codes[''.join(z)] for z in [('01'.replace(a,''),b),(a,'01'.replace(b,'')),
                                                     ('01'.replace(a,''),'01'.replace(b,''))])
                for x,y in [(start,alt),(u,w)]:
                    for key in ('chroma','balance'):
                        assert recipes[x][key]==recipes[y][key]
                for x,y in [(start,u),(alt,w)]:assert recipes[x]['curve']==recipes[y]['curve']
                if which(ranks,start,alt)=='other':
                    cross[which(ranks,u,w)].append(v['id'])
            tag=which(ranks,start,alt)
            counter[tag]+=1
            if median(e,alt)<median(e,start):counter[tag+'Down']+=1
            if median(e,alt)>median(e,start):counter[tag+'Up']+=1
        if mode=='B':
            assert [counter[k]for k in ('keep','other','unclear','otherUp','otherDown')]==[216,35,48,18,17]
        else:
            assert [counter[k]for k in ('keep','other','unclear','otherUp','otherDown')]==[200,43,56,4,39]
            assert (counter['keepDown'],counter['unclearDown'])==(42,33)
            assert len(cross['other'])==33 and len(cross['unclear'])==9 and cross['keep']==['T133']


if __name__=='__main__':
    verify_r()
    verify_t()
    print('Verified 52 prior cases, 720 re-read votes and both historical cross-tone checks.')
