"""Score the two sets of forecasts, without exporting per-image records."""
from collections import Counter
from itertools import product
from pathlib import Path
import argparse
import json
import subprocess

import numpy as np
from records import HERE, DIGESTS, WEIGHTS, dataset, supplement

LABELS = ("a", "b", "zero", "source")
SCENES = ("portrait", "scene", "mobile")


def direction(x, margin):
    x = np.asarray(x)
    return (x > margin).astype(int) - (x < -margin).astype(int)


def differences(x):
    x = np.asarray(x)
    return x[..., [0, 1, 0]] - x[..., [1, 2, 2]]


def fixed_answers(work, extra=False, arms=LABELS[:2]):
    lots = (11,) if extra else range(1, 11)
    paths = [work/f'{arm}{k:02d}.txt' for arm in arms for k in lots]
    output = subprocess.check_output(['node', str(HERE/'forms.cjs'), '--json', *paths],
                                     text=True, encoding='utf-8')
    hashes = {}
    answers = {a:{} for a in arms}
    for ln in output.splitlines():
        form = json.loads(ln)
        name = form['file']
        hashes[name] = form['sha']
        for v in form['result']:
            answers[name[0]][v['id']] = v
    assert len(set(hashes.values())) == len(paths)
    slots = range(301,310) if extra else range(1,301)
    assert all(sorted(rows) == list(slots) for rows in answers.values())
    return answers, hashes


def prior(other):
    # Each input contributes one vote through its median reference change.
    assert len({r['group'] for r in other}) == 1
    return {key:np.median([np.median([t[key] for t in r['truth']], axis=0)
                           for r in other], axis=0) for key in ('y','c')}


def grade(answer, truth, baseline=False):
    expected = np.array(answer['y'])
    actual = np.array([v['y'] for v in truth])
    alternative = np.array([v['tied'] for v in truth])
    glob = np.array([v['overall'] for v in truth])
    errors = expected - actual
    d = differences(actual)
    p = differences(expected)
    r = np.abs(p - d)
    p6 = direction(p, 6)
    use = np.abs(d) >= 12
    hit = (np.sign(d) == p6) & use
    flip = (np.sign(d) == -p6) & use
    gap = use & (p6 == 0)
    assert np.all((hit | flip | gap) == use)
    colors = np.array([v['c'] for v in truth])
    c = direction(answer['c'], 2) if baseline else np.tile(answer['c'], 2)
    cd = direction(colors, 2)
    global_delta = float(expected @ WEIGHTS) - glob
    return dict(pair=r.mean(), tied=np.abs(p-differences(alternative)).mean(),
                direct=np.abs(errors).mean(), overall=np.abs(global_delta).mean(),
                bias=global_delta.mean(), y=expected, offset=errors.mean(axis=0),
                mae=np.abs(errors).mean(axis=0), gapMae=r.mean(axis=0),
                yHits=(direction(actual,6)==direction(expected,6)).mean(),
                relative=np.array([hit.sum(), gap.sum(), flip.sum()])/len(truth),
                compare=np.array([hit.mean(axis=0), gap.mean(axis=0), flip.mean(axis=0)]),
                colors=(cd==c).mean(axis=0), colorFlips=(cd == -c).mean(axis=0)*(c != 0),
                colorGuess=np.array([c[:2] == i for i in (-1,0,1)]).astype(float),
                colorTruth=np.array([(cd[:,:2]==i).mean(axis=0) for i in (-1,0,1)]),
                width=np.abs(p).mean(), targetWidth=np.abs(d).mean())


def score(inputs, answers):
    rows = [r for r in inputs if r['truth']]
    assert all(len([r for r in rows if r['lot']==i])>=25 for i in range(1,11))
    priors = {(g,i):prior([r for r in rows if r['group']==g and r['lot']!=i])
              for g in SCENES for i in range(1,11)}
    for r in rows:
        variants = {a:answers[a][r['slot']] for a in ('a','b')}
        variants.update(zero={'y':[0]*3, 'c':[0]*2}, source=priors[r['group'],r['lot']])
        r['eval'] = {name:grade(v, r['truth'], name=='source') for name,v in variants.items()}
    return rows


def desc(rows, arm, size='full'):
    scores = [r['eval'][arm] for r in rows]
    values = {k:np.mean([s[k] for s in scores], axis=0) for k in scores[0]}
    relative = np.asarray([s['relative'] for s in scores])
    values['relative'] = relative.sum(axis=0)
    v = relative[relative.sum(axis=1)>0]
    values['relN'] = len(v)
    if len(v):
        values['relPerImage'] = (v/v.sum(axis=1)[:,None]).mean(axis=0)
    if size=='small':
        return {k:values[k] for k in ('pair','direct','overall','bias','offset','colors')}
    return values


def aggregate(rows, size='full'):
    return dict(n=len(rows), refs=sum(len(r['truth']) for r in rows),
                **{a:desc(rows,a,size) for a in LABELS})


def paired(rows, key, base='a', test='b', equal_lots=False):
    delta = np.array([r['eval'][test][key] - r['eval'][base][key] for r in rows])
    lot = np.array([r['lot'] for r in rows])
    sums = np.bincount(lot,weights=delta,minlength=11)[1:]
    counts = np.bincount(lot,minlength=11)[1:]
    assert (counts>0).all()
    effects = sums/counts/10 if equal_lots else sums/len(rows)
    estimate = effects.sum() if equal_lots else delta.mean()
    null = np.array(list(product([-1,1],repeat=10))) @ effects
    return dict(delta=estimate, size=counts, diffByLot=sums/counts,
                photoBA=np.bincount(1+direction(delta,1e-8), minlength=3),
                batchesBA=np.bincount(1+direction(sums,1e-8), minlength=3),
                extremes=int((np.abs(null) >= abs(estimate)-1e-8).sum()),
                signs=len(null))


def field_counts(rows, answers):
    # Proposal frequency is not evidence of actual application behavior.
    def by(group):
        codes = [answers[r['slot']]['fields'] for r in group]
        fields = [tag for code in codes for tag,val in code]
        chiefs = [code[0][0] if code else '0' for code in codes]
        return dict(n=len(group),fields=Counter(fields),first=Counter(chiefs),
                    length=np.bincount(list(map(len,codes)),minlength=6))
    return {name:by(rows if name=='all' else [r for r in rows if r['group']==name])
            for name in ('all', *SCENES)}


def summed(all_rows, answers, hashes):
    rows = score(all_rows, answers)
    groups = {g:[r for r in rows if r['group']==g] for g in SCENES}
    lots = {k:aggregate([r for r in rows if r['lot']==k], 'small') for k in range(1,11)}
    past = {str(int(b)):aggregate([r for r in groups['portrait'] if r['pastShoot']==b], 'small')
            for b in (False, True)}
    sub = {g:aggregate([r for r in rows if r['pool']==g], 'small')
           for g in sorted({r['pool'] for r in rows if r['group']!='portrait'})}
    return dict(fixed=DIGESTS, hashes=hashes, n=len(all_rows), excluded=Counter(
        r['pool'] for r in all_rows if not r['truth']),
        figures={g:Counter(len(r['truth']) for r in a) for g,a in groups.items()},
        paired={key:paired(rows,key) for key in ('pair','direct','overall','tied')},
        all=aggregate(rows), byGroup={k:aggregate(a) for k,a in groups.items()},
        lots=lots, pastShoot=past, subsets=sub,
        fields={arm:field_counts(all_rows,answer) for arm,answer in answers.items()},
        minCorr={g:min(p['corr'] for r in part for p in r['truth']) for g,part in groups.items()})


def appendix(ground, extra, answers, hashes):
    comparison = prior([r for r in ground if r['group']=='mobile' and r['truth']])
    valid=[r for r in extra if r['truth']]
    for r in valid:
        variants={k:answers[k][r['slot']] for k in ('a','b')}
        variants.update(zero={'y':[0]*3, 'c':[0]*2},source=comparison)
        r['eval']={k:grade(v,r['truth'],k=='source')for k,v in variants.items()}
    return dict(hashes=hashes,n=len(extra),excluded=Counter(
        r['pool'] for r in extra if not r['truth']), all=aggregate(valid) if valid else None,
        fields={k:field_counts(extra,v)['all'] for k,v in answers.items()})


def clean(obj):
    if isinstance(obj,dict):
        return {str(k):clean(v) for k,v in obj.items()}
    if isinstance(obj,(list,tuple,np.ndarray)):
        return [clean(v) for v in obj]
    if isinstance(obj,(float,np.floating)):
        return round(float(obj),6)
    if isinstance(obj,np.integer):
        return int(obj)
    return obj


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('work', type=Path)
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    answers, hashes = fixed_answers(args.work)
    extra_answers, extra_hashes = fixed_answers(args.work, extra=True)
    base = dataset(args.archive, args.work)
    table = clean(summed(base, answers, hashes))
    extra = supplement(args.archive, args.work)
    table['supplement'] = clean(appendix(base, extra, extra_answers, extra_hashes))
    output = json.dumps(table,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    if args.check:
        assert table == json.loads((HERE/'results.json').read_text())
        print('Verified two reviews for each input, aggregate scores and digests.')
    else:
        print(output)


if __name__ == '__main__':
    main()
