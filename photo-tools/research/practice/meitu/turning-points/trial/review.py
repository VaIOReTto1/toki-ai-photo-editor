"""Order, agreement and trade-offs in the separate masked reviews of advice."""
from pathlib import Path
from collections import Counter
import argparse
import json
import numpy as np

import choices as ch
from study import HERE, ARMS, r, s, verified, roster, check_previous, answers

DESIGN = {'choices.py':'df5d35e671520b6c4d8ac59ef4b476ac737ca238ad9e1381b457cf127ac620be',
          'proxy.md':ch.POLICY,
          'reading-plan.md':'1c3afd10bfe08817f03b87232d3ffa31e81448e5c4d209c518892b48a2d385f1'}


def readballots(work):
    # Both displayed copies are identical except for the independently assigned order.
    for file, value in DESIGN.items():
        assert ch.digest((HERE/file).read_bytes())==value
        if file!='reading-plan.md':
            assert ch.digest((work/file).read_bytes())==value
    data={letter:{} for letter in ch.PAIR}
    hashes={}
    for letter in ch.PAIR:
        for b in range(1,11):
            path=work/f'{letter}{b:02d}.txt'
            expected, part=ch.decode(path,letter,b)
            assert not data[letter].keys() & part.keys()
            data[letter].update(part)
            hashes[path.name]=expected
        assert sorted(data[letter])==list(range(1,301))
    assert len(set(hashes.values()))==20
    return data, hashes


def rank(x):
    # Map indices to ascending ranks. Ties divide the available ranks equally.
    x=np.asarray(x)
    return np.array([(np.sort(x)==val)/np.sum(x==val) for val in x])


def points(p):
    return np.array([float(a in p)/max(1,len(p)) for a in ARMS])


def chance(rows):
    # Expected agreement under independent answers within each source group.
    expected=0
    for g in {q['g'] for q in rows}:
        group=[q for q in rows if q['g']==g]
        counts=[Counter(q['choice'][i] for q in group) for i in (0,1)]
        expected+=sum(n*counts[1][v] for v,n in counts[0].items())/len(group)
    return expected/len(rows)


def tabulate(rows,brief=False):
    def selection(i):
        choices=[q['choice'][i]for q in rows]
        detail=dict(n=len(choices),score=np.sum([points(t) for t in choices],axis=0),
                    sole=[choices.count((a,)) for a in ARMS],
                    size=np.bincount([len(t) for t in choices], minlength=4),
                    position=np.sum([q['where'][i] for q in rows],axis=0))
        if brief:
            return detail
        for tag in ('length','count'):
            detail[tag]=np.sum([points(q['choice'][i])@rank(q[tag]) for q in rows],axis=0)
            assert np.allclose(detail[tag].sum(),detail['score'].sum())
        return detail
    sides=[selection(0),selection(1)]
    pairs=[q['choice']for q in rows]
    allsame=sum(p==q for p,q in pairs)
    sole=[(a,b) for a,b in pairs if len(a)==len(b)==1]
    valid=[(a,b) for a,b in pairs if a and b]
    totals=dict(n=len(rows),sides=sides,
                votes=(sides[0]['score']+sides[1]['score'])/2,
                agreement=allsame,expected=chance(rows),
                nonempty=len(valid),overlap=sum(bool(set(u)&set(v)) for u,v in valid),
                sole=len(sole),sameSole=sum(a==b for a,b in sole),
                consensus=[sum(a==b==(l,) for a,b in sole) for l in ARMS])
    if not brief:
        totals['lengths']=np.mean([q['length'] for q in rows],axis=0)
        totals['amounts']=np.mean([q['count'] for q in rows],axis=0)
        totals['positions']=np.mean([v['position'] for v in sides],axis=0)
        totals['response']=Counter(''.join(a) or 'skip' for a,b in pairs if a==b)
        grouped=[]
        for q in rows:
            (a,b)=q['choice']
            if a!=b or len(a)!=1 or q['quality'] is None:continue
            scores=np.asarray(q['quality'])
            picked=ARMS.index(a[0])
            isbest=np.abs(scores-min(scores))<1e-8
            grouped.append([scores[picked],np.delete(scores,picked).mean(),
                            isbest[picked]/isbest.sum(),(scores[picked]-np.delete(scores,picked).mean())<0])
        totals['againstReference']=dict(n=len(grouped),averages=np.mean(grouped,axis=0) if grouped else None)
    return totals


def examine(rows,work,judgements,proposals):
    order=ch.schedule()
    parts={q['slot']:ch.read(work,q['slot']) for q in rows}
    report={}
    both=Counter()
    for col,name in enumerate(('image','return')):
        cards=[]
        for r0 in rows:
            k,g=r0['slot'],r0['group']
            regions=parts[k]
            votes=[judgements[q][k][col]for q in ch.PAIR]
            where=[points(v)[[ARMS.index(a)for a in order[k][q]]]
                   for v,q in zip(votes,ch.PAIR)]
            lengths=[len(''.join(''.join(regions[a][i]for i in ([0,2]if col==0 else [3])).split())) for a in ARMS]
            quantities=[len(proposals[a][k]['fields']) for a in ARMS]
            quality=[float(r0['eval'][a]['pair'])for a in ARMS] if r0['truth'] else None
            cards.append(dict(g=g,batch=r0['lot'],choice=votes,where=where,
                              length=lengths,count=quantities,quality=quality))
        report[name]=dict(all=tabulate(cards),
                          groups={g:tabulate([q for q in cards if q['g']==g])for g in s.SCENES},
                          batches={i:tabulate([q for q in cards if q['batch']==i],True) for i in range(1,11)})
    for q in ch.PAIR:
        for slot,(i,j)in judgements[q].items():
            label=('one' if len(i)==len(j)==1 else 'tieOrSkip')+('Same' if i==j else 'Other')
            both[label]+=1
    report['linked']=both
    return report


def calculate(root, previous,work):
    check_previous(work,previous)
    proposals, hash0=answers(work)
    judgements,hash1=readballots(work)
    rows=r.dataset(root,work,roster)
    for entry in rows:
        if entry['truth']:
            entry['eval']={a:s.grade(proposals[a][entry['slot']],entry['truth']) for a in ARMS}
    calculations=examine(rows,work,judgements,proposals)
    return s.clean(dict(design=DESIGN,proposals=hash0,reviews=hash1,**calculations))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('root','previous','work'):
        p.add_argument(key,type=Path)
    p.add_argument('--check',action='store_true')
    opts=p.parse_args()
    data=calculate(opts.root,opts.previous,opts.work)
    if opts.check:
        assert data==json.loads((HERE/'review.json').read_text())
        print('Verified two masked reviews, aggregate scores and positional checks.')
    else:
        print(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')))
