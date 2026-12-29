"""Score frozen visual judgments. No photographs, models or network required."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import argparse
import hashlib
import json
from statistics import mean

HERE = Path(__file__).resolve().parent
CLASSES = ('-', '0', '+')
READERS = ('first', 'second')
REFERENCE = ('fixed', 'allPlus', 'allMinus', 'brightnessRule')


def read(name):
    return json.loads((HERE / (name+'.json')).read_text(encoding='utf-8'))


def shuffle(rows):
    def key(p):
        return hashlib.sha256(('Toki-look-3.2'+p['id']).encode()).hexdigest()
    return {f"R{i:02d}":r for i,r in enumerate(sorted(rows,key=key),1)}


def classify(d, margin):
    return '-' if d < -margin else '+' if d > margin else '0'


def unconnected(a,b):
    return a[2]<=b[0] or a[0]>=b[2] or a[3]<=b[1] or a[1]>=b[3]


def verify(pairs, replies):
    for reader in READERS:
        data = replies[reader]
        if set(pairs)!=set(data):
            raise ValueError(f"{reader} missing scene")
        for k,p in pairs.items():
            row=data[k]
            if not all(row.get(x) for x in ('intent','risk','direction')):
                raise ValueError(f"{reader} incomplete response {k}")
            n=len(p['regions'])
            if len(row['direction'])!=n or set(row['direction'])-set(CLASSES):
                raise ValueError(f"{reader} expected {n} signs at {k}")


def comparisons(inputs, measures, replies, margin):
    for k, p in inputs.items():
        m = measures[p['id']]
        assert list(p['regions'])==list(m['regions'])
        for j, (name, bbox) in enumerate(p['regions'].items()):
            before, after = m['regions'][name]
            delta = round(after['y']-before['y'],3)
            low, high = m['deltaY'][name]
            actual=classify(delta, margin)
            # Stored central means have two decimals; the native displacement
            # range has three. Keep both in the conservative test.
            stable = all(classify(v,margin)==actual for v in [low,high])
            guess = {who:replies[who][k]['direction'][j] for who in READERS}
            guess.update(fixed='0', allPlus='+', allMinus='-',
                         brightnessRule='+' if before['y']<85 else '-' if before['y']>210 else '0')
            yield {'id':k, 'case':p['id'], 'target':name,
                   'box':bbox[0] if m['separateBoxes'] else bbox,
                   'actual':actual,'stable':stable,'predicted':guess,
                   'centre':delta,'bounds':[low,high]}


def metrics(all_rows, ids, reader, stable_only):
    def right(r):
        return r['predicted'][reader]==r['actual']
    rows=[r for r in all_rows if not stable_only or r['stable']]
    grouped={key:[r for r in rows if r['id']==key] for key in ids}
    hits={key:[sum(map(right,g)), len(g)] for key,g in grouped.items()}
    by_class={c:[sum(right(r)for r in rows if r['actual']==c),
                 sum(1 for r in rows if r['actual']==c)] for c in CLASSES}
    opposite=[(a,b) for items in grouped.values() for a,b in combinations(items,2)
              if a['stable'] and b['stable'] and {a['actual'],b['actual']}=={'-','+'}
              and unconnected(a['box'],b['box'])]
    pair_counts=Counter(int(right(a))+int(right(b)) for a,b in opposite)
    confusion=[[sum(r['actual']==a and r['predicted'][reader]==g for r in rows)
                for g in CLASSES] for a in CLASSES]
    return {'n':len(rows),'hits':sum(map(right,rows)), 'images':sum(bool(n) for _,n in hits.values()),
            'perImage':round(mean(y/n for y,n in hits.values() if n),6),
            'perClass':round(mean(y/n for y,n in by_class.values() if n),6),
            'classCounts':by_class, 'matrix':confusion,
            'mixedImages':len({a['id'] for a,b in opposite}),
            'opposite':[pair_counts[i] for i in range(3)],
            'byImage':list(hits.values()) if reader in READERS else None}


def compute():
    inputs=shuffle(read('../photo/pairs'))
    measures=read('../photo/measurements')
    replies={r:read(r)for r in READERS}
    verify(inputs,replies)
    names=READERS+REFERENCE
    out={'map':{k:p['id'] for k,p in inputs.items()}, 'order':CLASSES,
         'digest':{k:hashlib.sha256((HERE/(k+'.json')).read_bytes()).hexdigest() for k in READERS},
         'sensitivity':{}, 'comparisons':{}}
    for margin in (3,6,10):
        records=list(comparisons(inputs,measures,replies,margin))
        out['sensitivity'][str(margin)]={
            scope:{r:metrics(records,inputs,r,mode) for r in names} for scope,mode in [('all',False),('stable',True)]}
        if margin==6:
            for k in inputs:
                rows=[r for r in records if r['id']==k]
                result={n:replies[n][k]['direction']for n in READERS}
                result.update(centre=''.join(r['actual'] for r in rows),
                              stable=''.join(r['actual'] if r['stable'] else '?' for r in rows))
                out['comparisons'][k]=result
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    document=json.dumps(compute(),ensure_ascii=False,allow_nan=False,separators=(',',':'))
    if args.check:
        if read('score')!=json.loads(document):
            raise ValueError('Changed inputs or predictions')
        print('首次选稿方向、分组、边界与移框检查一致。')
    else:
        print(document)
