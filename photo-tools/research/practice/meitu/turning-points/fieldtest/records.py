"""Read aligned pairs from licensed local caches. Never returns or writes output images."""
from collections import defaultdict
from pathlib import Path
import csv
import hashlib
import json

import numpy as np
from scipy.ndimage import map_coordinates, maximum_filter
from PIL import Image

HERE = Path(__file__).resolve().parent
DIGESTS = {
    'register.json': 'f43a4a749bc029e52a959eee153ba9c3cb8e17f65006f318f4c0a54cb494389a',
    'reserve.json': '7bb8cc3b38e8756c175200975793e743f030cf01b781912f6d64c5f6f487c4e8',
    'supplement.md': 'c309cc4518d743c98dedc749ab79d8f063dcb65fe249aca5b5513d1d3512f6b7',
    'task.md': 'd57a6bebda84e736f518d762eed023e6fd21635eb2b6f97aebf24484a44e8350',
    'arms.md': '9e000e21352b56bc7a7edf38aa952380a507a7b47fcb436ec4e5fe1110a93699',
    'plan.md': '9157060222179f8d4dc030bf9830811c998ec804aa326c5d0cc41181303b5ccc',
    'paired.csv': '9bcf10714514c99b47eaeee451453922bac8123cb39205fbb36eee263acb5579',
    'pairs.csv': '8bf007670b08c7114ba3cc3ab3afdfb02b1602c32e14d380811ddf807a31df42',
    'measured.csv': '941381b461b75e4d69c44b1e4a116f97a91876f2562a3bf3993e6d426b11a4fc',
}
WEIGHTS = np.array([.25, .5, .25])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verified(path):
    if sha(path.read_bytes()) != DIGESTS[path.name]:
        raise ValueError('Archive version mismatch at ' + path.name)
    return path


def roster(work):
    for name in ('task.md', 'arms.md', 'plan.md'):
        verified(HERE / name)
    db = json.loads(verified(work/'register.json').read_bytes())
    fix = json.loads(verified(work/'reserve.json').read_bytes())
    assert len(fix) == len(set(fix.values())) == 8
    rows = {r['slot']: r for r in db['items']}
    for k, idx in fix.items():
        other = db['reserve'][idx]
        assert other['pool'] == rows[int(k)]['pool'] == 'PPR10K'
        rows[int(k)] = dict(other, slot=int(k))
    assert sorted(rows) == list(range(1, 301))
    assert len({r['grid'] for r in rows.values()}) == 300
    assert len({r['shoot'] for r in rows.values() if 'shoot' in r}) == 100
    assert sum(r['pastShoot'] for r in rows.values()) == 46
    for slot, r in rows.items():
        r['lot'] = 1 + (slot - 1) // 30
        assert r['similarity'] <= (.915 if r['pastShoot'] else .981)
    return list(rows.values())


def load(path):
    a = np.load(path, allow_pickle=False)
    assert a.ndim == 3 and a.shape[2] == 3 and a.dtype == np.uint8
    return a


def y(x):
    return .2126*x[..., 0] + .7152*x[..., 1] + .0722*x[..., 2]


def corr(a, b):
    return float(np.corrcoef(a.ravel(), b.ravel())[0, 1])


def check(actual, record, key, tol=.0021):
    if abs(actual - float(record[key])) > tol or not np.isfinite(actual):
        raise ValueError(f'Mismatch for {key} ({actual}, {record[key]})')


def ledger(root, file, ids):
    out = defaultdict(list)
    with verified(root/file).open(encoding='utf-8-sig') as stream:
        for rec in csv.DictReader(stream):
            if rec['id'] in ids:
                out[rec['id']].append(rec)
    assert set(out) == ids
    return out


def portrait(root, r, source, refs):
    assert len(refs) == 3 and len({q['input_pix'] for q in refs}) == 1
    before = y(source)
    seen = set()
    for q in sorted(refs, key=lambda x: x['expert']):
        if q['compatible'] != 'True' or q['same_pixels'] != 'False' or q['comparable'] != '1':
            continue
        if q['output_pix'] in seen:
            continue
        v = load(root/'scale/xmp/cache'/('target'+q['expert'])/(r['sid']+'.npy'))
        assert v.shape == source.shape
        after = y(v)
        rho = corr(before, after)
        check(rho, q, 'corr')
        check(before.mean(), q, 'mean')
        check(after.mean()-before.mean(), q, 'd_mean')
        if rho >= .8:
            seen.add(q['output_pix'])
            yield source, v, rho


def scene(root, r, source, refs):
    # Historical cross-check at its own grid size, evaluation on native research thumbnails.
    q, = refs
    v = load(root/'pairs/study/expertC'/(r['sid']+'.npy'))
    assert v.shape == source.shape
    a, b = [np.asarray(Image.fromarray(t).resize((96, 96), Image.Resampling.BOX),
                       dtype=np.float32) for t in (source, v)]
    assert sha(a.tobytes()) == q['thumb_hash']
    check(corr(y(a), y(b)), q, 'corr')
    check(y(b).mean()-y(a).mean(), q, 'd_mean')
    rho = corr(y(source), y(v))
    if q['usable'] == 'True' and rho >= .8:
        yield source, v, rho


def mobile(root, r, source, refs):
    # Old S24 coordinate transform for measuring valid pixels only. No rendering.
    q, = refs
    group, name = r['sid'].split('/')
    base = root/'scale/s24/cache'/group
    blur = load(base/'blur_masks'/(name+'.npy'))
    v = load(base/'srgb_images_style_0'/(name+'.npy'))
    assert v.shape == source.shape == blur.shape and r['pool'] == q['scene']
    scale, dy, dx = [np.float32(q[k]) for k in ('scale','dy','dx')]
    h, w = source.shape[:2]
    grid = np.indices((h,w), dtype='float32')
    center = np.array([h-1,w-1], dtype='float32')[:,None]*.5
    xy = ((grid.reshape(2,-1)-center)*scale+center+np.array([dy,dx])[:,None]).reshape(grid.shape)
    mask = maximum_filter(blur[:,:,0], size=7) == 0
    mask[:7,:] = mask[-7:,:] = mask[:,:7] = mask[:,-7:] = False
    assert mask.sum() == int(q['n']) and mask.sum() >= 1000
    a = source.astype('float32')
    before = np.stack([map_coordinates(a[:,:,c], xy[:,mask], order=1) for c in range(3)], -1)
    after = v[mask].astype('float32')
    rho = corr(y(before), y(after))
    check(rho, q, 'corr')
    check(np.median(y(after)) - np.median(y(before)), q, 'd50')
    check(np.abs(y(after)-y(before)).mean(), q, 'mean_abs')
    if q['eligible'] == 'True' and rho >= .8:
        yield before, after, rho


def tone(a, b):
    # Integer RGB ties are exact via integer coefficients. Float positions use the same scale.
    u = a @ [2126.,7152.,722.]
    d = ((b-a) @ [2126.,7152.,722.])/10000
    order = np.argsort(u, kind='stable')
    x, t = u[order], d[order]
    n = len(t)
    cuts = np.array([0, n//4, n-n//4, n])
    pred = [t[l:h].mean() for l, h in zip(cuts, cuts[1:])]
    # Redistribute changes across tied values at a boundary without changing segment sizes.
    for edge in cuts[1:3]:
        if x[edge-1] == x[edge]:
            group = np.searchsorted(x, x[edge], 'left'), np.searchsorted(x, x[edge], 'right')
            t[slice(*group)] = t[slice(*group)].mean()
    alt = [t[l:h].mean() for l, h in zip(cuts, cuts[1:])]
    assert abs(np.dot(pred, np.diff(cuts)/n) - d.mean()) < 1e-8
    return pred, alt, d.mean()


def color(a):
    rgb = a/255
    linear = np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)
    xyz = linear @ np.array([[.4124564,.3575761,.1804375],
                              [.2126729,.7151522,.0721750],
                              [.0193339,.1191920,.9503041]]).T
    z = xyz / [.95047,1.,1.08883]
    f = np.where(z > (6/29)**3, np.cbrt(z), (29/6)**2*z/3 + 4/29)
    x, y0, z = f.T
    aa, bb = 500*(x-y0), 200*(y0-z)
    return np.array([bb.mean(), np.hypot(aa,bb).mean(),
                     (a[:,0]-a[:,2]).mean(), np.ptp(a, axis=-1).mean()])


def measure(before, after, rho):
    a, b = [x.astype('float64').reshape(-1,3) for x in (before, after)]
    pred, alt, global_y = tone(a, b)
    return dict(y=pred, tied=alt, overall=global_y, c=color(b)-color(a), corr=rho)


def dataset(root, work, roster_fn=roster):
    results = roster_fn(work)
    for name, source, fn in [('portrait','scale/xmp/measured.csv',portrait),
                             ('scene','pairs/study/paired.csv',scene),
                             ('mobile','scale/s24/pairs.csv',mobile)]:
        selected = [r for r in results if r['group'] == name]
        assert len(selected) == 100
        refs = ledger(root, source, {r['sid'] for r in selected})
        for r in selected:
            x = load(root/r['file'])
            assert sha(x.tobytes()) == r['pixels']
            r['truth'] = [measure(*pair) for pair in fn(root, r, x, refs[r['sid']])]
    return results


def supplement(root, work):
    verified(HERE/'supplement.md')
    db = json.loads(verified(work/'register.json').read_bytes())
    rows = [r for r in db['reserve'] if r['group']=='mobile']
    assert len(rows)==9
    assert not ({r['grid'] for r in db['items']} & {r['grid'] for r in rows})
    refs = ledger(root, 'scale/s24/pairs.csv', {r['sid'] for r in rows})
    for i, r in enumerate(rows,301):
        x=load(root/r['file'])
        assert sha(x.tobytes())==r['pixels']
        r['slot'],r['lot'] = i, 11
        r['truth']=[measure(*t) for t in mobile(root,r,x,refs[r['sid']])]
    return rows


if __name__ == '__main__':
    from collections import Counter
    import sys
    data = dataset(*map(Path, sys.argv[1:]))
    print(Counter((r['group'],len(r['truth'])) for r in data))
    print('min correlation',min(t['corr'] for r in data for t in r['truth']))
