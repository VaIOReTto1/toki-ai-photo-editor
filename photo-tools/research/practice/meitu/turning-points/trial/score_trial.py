"""Three-way forecast errors and omissions. Never emit an image or an individual answer."""
import argparse
from collections import Counter
import json
from pathlib import Path
import numpy as np
from study import ARMS, FIXED, HERE, r, s, roster, answers, check_previous

BASELINES = ('zero','source','previous')
LABELS = (*ARMS, *BASELINES)


def classify(entry):
    signs = {k for k,_ in entry['fields']}
    high, low = '-高光' in signs, '+暗部' in signs
    return ('both' if high else 'shadows') if low else ('highs' if high else 'other')


def spread(guess, versions):
    # Rows give proposal (tight, neutral, wide), columns the other author's choice.
    p = int(s.direction(guess[2]-guess[0],6))
    x = np.array([q['y'][2]-q['y'][0] for q in versions])
    d = np.sign(x)*(np.abs(x)>=12)
    table = np.zeros((3,3))
    table[p+1,:] = np.bincount(1+d.astype(int), minlength=3)/len(d)
    return table


def stats(rows, prop):
    if not rows:
        return {'n':0}
    cases = [(prop[v['slot']],v['truth']) for v in rows]
    table = np.stack([spread(entry['y'],truth) for entry,truth in cases])
    assert np.allclose(table.sum((1,2)),1)
    return dict(n=len(rows), table=table.sum(0),
                ref=np.mean([np.mean([u['y'] for u in t],axis=0) for _,t in cases],axis=0),
                want=np.mean([entry['y'] for entry,_ in cases],axis=0))


def moves(rows, prop):
    def category(v):
        return classify(prop[v['slot']])
    valid = [v for v in rows if v['truth']]
    return dict(counts=Counter(map(category,rows)), all=stats(valid,prop),
                **{name:stats([v for v in valid if category(v)==name],prop)
                   for name in ('both','shadows','highs','other')})


def compare(rows, a, b):
    def joint(main, extra):
        # Does the change trade a smaller gap error for a larger global shift?
        codes = []
        for row in rows:
            scores = row['eval']
            x,y = (scores[b][k]-scores[a][k] for k in (main,extra))
            codes.append(3*(1+s.direction(x,1e-8))+1+s.direction(y,1e-8))
        return np.bincount(codes,minlength=9).reshape(3,3)
    paired = {}
    for metric in ('pair','direct','overall','tied'):
        val = s.paired(rows,metric,a,b,equal_lots=True)
        val['perImage'] = float(np.mean([q['eval'][b][metric]-q['eval'][a][metric]
                                       for q in rows]))
        for tag in ('photo','batches'):
            val[tag] = val.pop(tag+'BA')
        paired[metric] = val
    return dict(paired=paired, gapOverall=joint('pair','overall'), gapDirect=joint('pair','direct'))


def descriptive(rows, brief=False):
    return dict(n=len(rows), refs=sum(len(v['truth']) for v in rows),
                **{tag:s.desc(rows,tag,'small' if brief else 'full') for tag in LABELS})


def evaluate(rows, proposals, hashes, old):
    good = [v for v in rows if v['truth']]
    groups = {g:[v for v in good if v['group']==g] for g in s.SCENES}
    assert all(len([r for r in vs if r['lot']==i])>=7
               for vs in groups.values() for i in range(1,11))
    previous = {g:s.prior([r for r in old if r['group']==g and r['truth']]) for g in groups}
    source = {(g,i):s.prior([r for r in vs if r['lot']!=i])
              for g,vs in groups.items() for i in range(1,11)}
    for item in good:
        scene,lot = item['group'],item['lot']
        options = {k:proposals[k][item['slot']] for k in ARMS}
        options.update(previous=previous[scene],source=source[scene,lot],
                       zero={'y':[0,0,0],'c':[0,0]})
        item['eval']={tag:s.grade(opt,item['truth'],tag in ('previous','source'))
                      for tag,opt in options.items()}
    table = dict(fixed=FIXED, hashes=hashes, n=len(rows),
                 excluded=Counter(q['pool'] for q in rows if not q['truth']),
                 previous=previous, all=descriptive(good),
                 byGroup={g:descriptive(part) for g,part in groups.items()},
                 lots={i:descriptive([r for r in good if r['lot']==i],True) for i in range(1,11)},
                 figures={g:Counter(len(r['truth']) for r in a) for g,a in groups.items()},
                 fields={m:s.field_counts(rows,prop) for m,prop in proposals.items()},
                 minCorr={g:min(p['corr'] for r in part for p in r['truth']) for g,part in groups.items()})
    table['moves']={g:{m:moves([v for v in rows if g in ('all',v['group'])],p)
                       for m,p in proposals.items()} for g in ('all',*s.SCENES)}
    table['versus']={name:{b+a:compare(part,a,b) for a,b in ('ac','ab','bc')}
                     for name,part in dict(groups,all=good).items()}
    return s.clean(table)


def run(root, previous, work):
    # Seal and validate all three arms before accessing any reference arrays.
    prop, hashes = answers(work)
    check_previous(work,previous)
    old = r.dataset(root,previous)
    assert len([q for q in old if q['truth']])==297
    items = r.dataset(root,work,roster)
    return evaluate(items,prop,hashes,old)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('root','previous','work'):
        p.add_argument(key,type=Path)
    p.add_argument('--check',action='store_true')
    opts=p.parse_args()
    result=run(opts.root,opts.previous,opts.work)
    if opts.check:
        assert result==json.loads((HERE/'results.json').read_text())
        print('All fixed items, proposals and reference scores verified.')
    else:
        print(json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(',',':')))
