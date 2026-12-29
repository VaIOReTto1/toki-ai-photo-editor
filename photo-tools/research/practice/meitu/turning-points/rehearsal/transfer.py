"""Relative and absolute judgments on a separate set. Local, no network or images."""
from pathlib import Path
import argparse
import hashlib
from itertools import combinations
import json
from statistics import mean
from score import classify, unconnected, read, CLASSES

HERE = Path(__file__).resolve().parent
EXISTING = HERE.parents[1]/'light-scenes'/'japan'
PEOPLE=('third','fourth')


def inputs():
    data=json.loads((EXISTING/'pairs.json').read_text(encoding='utf8'))
    def key(row):
        return hashlib.sha256(('Second-7.1'+row['id']).encode()).hexdigest()
    return {f'L{i:02d}':p for i,p in enumerate(sorted(data,key=key),1)}


def cases(panels, measures, guesses):
    out={}
    for k,p in panels.items():
        m=measures[p['id']]
        assert list(m['regions'])==list(p['regions'])
        n=len(p['regions'])
        for d in guesses.values():
            v=d[k]['change']
            assert len(v)==n and all(type(x) is int and -255<=x<=255 for x in v)
            assert d[k]['intent'] and d[k]['risk']
        results=[]
        for i,(name,r) in enumerate(p['regions'].items()):
            b,a=m['regions'][name]
            x,y=m['deltaY'][name]
            v=round(a['y']-b['y'],4)
            assert x-.011<=v<=y+.011
            pred={w:g[k]['change'][i] for w,g in guesses.items()}
            pred.update(noChange=0, allPlus=20,allMinus=-20, darkerFirst=-b['y'],
                        lighterFirst=b['y'], rule=20 if b['y']<85 else -20 if b['y']>210 else 0)
            results.append(dict(name=name,lo=min(v,x),hi=max(v,y),delta=v,est=pred,
                                box=r[0] if m['separateBoxes'] else r))
        out[k]=results
    return out


def by_item(scene,margin,stable,reader):
    matrix=[[0]*3 for _ in range(3)]
    sub=[]
    for rows in scene.values():
        n=right=0
        for r in rows:
            truth=classify(r['delta'],margin)
            if stable and any(classify(r[t],margin)!=truth for t in ('lo','hi')):
                continue
            guess=classify(r['est'][reader],margin)
            n+=1
            right+=int(truth==guess)
            matrix[CLASSES.index(truth)][CLASSES.index(guess)]+=1
        sub.append([right,n])
    return {'hit':sum(a for a,b in sub), 'n':sum(b for a,b in sub),
            'perImage':round(mean(a/b for a,b in sub if b),6),
            'perClass':round(mean(row[i]/sum(row) for i,row in enumerate(matrix) if sum(row)),6),
            'byImage':sub if reader in PEOPLE else None, 'matrix':matrix}


def pair_list(items, gate):
    for i,j in combinations(range(len(items)),2):
        a,b = items[i],items[j]
        if not unconnected(a['box'],b['box']):
            continue
        if a['lo']-b['hi']>gate:
            yield i,j
        elif b['lo']-a['hi']>gate:
            yield j,i


def ordering(scenes, gate, reader):
    grouped=[]
    for data in scenes.values():
        y=tie=n=0
        for i,j in pair_list(data,gate):
            left,right=data[i]['est'][reader],data[j]['est'][reader]
            n+=1
            y+=int(left>right)
            tie+=int(left==right)
        grouped.append([y,tie,n])
    return dict(hit=sum(a for a,t,b in grouped),tie=sum(t for a,t,b in grouped),
                n=sum(b for a,t,b in grouped),images=sum(bool(b) for a,t,b in grouped),
                perImage=round(mean((a+t/2)/b for a,t,b in grouped if b),6),
                byImage=grouped if reader in (*PEOPLE,'darkerFirst') else None)


def evaluate():
    panels=inputs()
    answers={key:read(key) for key in PEOPLE}
    measurements=json.loads((EXISTING/'measurements.json').read_text(encoding='utf-8'))
    assert all(set(v)==set(panels) for v in answers.values())
    scenes=cases(panels,measurements,answers)
    out={'map':{k:p['id'] for k,p in panels.items()},
         'digest':{k:hashlib.sha256((HERE/(k+'.json')).read_bytes()).hexdigest() for k in PEOPLE},
         'direction':{},'order':{},'classes':CLASSES}
    for margin in (3,6,10):
        out['direction'][str(margin)]={scope:{key:by_item(scenes,margin,only,key)
            for key in (*PEOPLE,'noChange','allPlus','allMinus','rule')}
            for scope,only in (('all',False),('stable',True))}
    for gap in (6,12,20):
        out['order'][str(gap)]={key:ordering(scenes,gap,key)
            for key in (*PEOPLE,'noChange','darkerFirst','lighterFirst')}
    return out


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check',action='store_true')
    opts=ap.parse_args()
    raw=json.dumps(evaluate(),ensure_ascii=False,separators=(',',':'))
    if opts.check:
        if read('transfer')!=json.loads(raw):
            raise ValueError('Mismatch in judgments or comparison')
        print('第二组方向和相对排序一致。')
    else:
        print(raw)
