"""Register original thumbnails only. Optional input audit for a licensed research cache.

python3 sample.py ROOT/containing/practice OUTSIDE_REPOSITORY
No reference files, finished pictures, or network access are needed.
"""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import re

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
SEED = 'toki/select/b10c759/1'
QUOTAS = {
    'portrait': {'PPR10K': 200},
    'scene': {'风光': 22, '水景': 22, '天气': 22, '城市': 28, '建筑': 24,
              '植物': 22, '动物': 20, '静物': 20, '室内': 20},
    'mobile': {'daylight': 70, 'indoor': 70, 'sunset/sunrise': 54, 'night': 6},
}


def sha(x):
    return hashlib.sha256(x).hexdigest()


def order(kind, sid):
    return sha(f'{SEED}|{kind}|{sid}'.encode())


def load(p):
    return json.loads(p.read_text())


def lock(p, content):
    if p.exists():
        assert p.read_text() == content, p
    else:
        with p.open('x') as f:
            f.write(content)


def stats(p):
    x = np.load(p, allow_pickle=False)
    assert x.ndim == 3 and x.shape[2] == 3 and x.dtype == np.uint8
    im = Image.fromarray(x)
    thumb = im.resize((16, 16), Image.Resampling.BOX)
    y = np.asarray(thumb, dtype='float64') @ [0.2126, 0.7152, 0.0722]
    v = y.ravel() - y.mean()
    return (sha(im.resize((96, 96), Image.Resampling.BOX).tobytes()), sha(x.tobytes()),
            v / max(0.001, np.linalg.norm(v)))


def main(root, work):
    pr = root / 'practice'
    prior = set()
    blocked = set()
    shoots = set()
    vectors = []
    for p in sorted((pr / 'metrics').glob('*.jsonl')):
        for line in p.open():
            q = json.loads(line)
            prior.add(q['signal']['before']['grid'])
            f = q['before']
            blocked.add(f)
            if f.startswith('scale/xmp/cache/source/'):
                shoots.add(Path(f).stem.split('_')[0])
            if f.endswith('.npy') and any(s in f for s in
                    ('scale/xmp/cache/source/', 'zeroed_as_shot/', 'srgb_images/')):
                vectors.append(stats(root / f)[2])
    old = HERE.parent / 'sampling'
    assert len(prior) == 6938 and prior == {json.loads(l)['grid'] for l in (old / 'excluded.jsonl').open()}
    assert len(shoots) == 1106
    used = prior | {json.loads(l)['grid'] for l in (old / 'other-grids.jsonl').open()}
    for name in ('refine', 'relight'):
        for row in load(pr / name / 'population.json'):
            used.add(row['grid'])
            blocked.add(row['file'])
            vectors.append(stats(root / row['file'])[2])
    for row in load(pr / 'refine/people-screen.json'):
        if row['file'] not in blocked:
            used.add(row['grid'])
            blocked.add(row['file'])
            vectors.append(stats(root / row['file'])[2])
    seen = set()
    for name in ('pairs/study/looked.csv', 'pairs/fivek/demo.csv', 'scale/experts/profile.csv',
                 'pairs/study/audit-ids.txt', '../skills/film-room/catalog.json'):
        if (root / name).is_file():
            seen.update(re.findall('a[0-9]{4}', (root / name).read_text()))
    pool = collections.defaultdict(list)
    for row in csv.DictReader((pr / 'portraits/source_only.csv').open()):
        f = 'scale/xmp/cache/source/' + row['id'] + '.npy'
        if row['group'] not in shoots and 0.07 <= float(row['area']) <= 0.8:
            pool['PPR10K'].append(dict(sid=row['id'], file=f, shoot=row['group']))
    for row in csv.DictReader((root / 'pairs/study/topics.csv').open()):
        f = 'pairs/study/zeroed_as_shot/' + row['id'] + '.npy'
        if f not in blocked and row['id'] not in seen:
            pool[row['family']].append(dict(sid=row['id'], file=f))
    for row in load(pr / 'mobile/index.json'):
        if row['before'] not in blocked:
            pool[row['scene']].append(dict(sid=row['id'], file=row['before']))
    counts = collections.Counter()
    data = []
    bases = np.zeros((len(vectors) + 600, 256))
    bases[:len(vectors)] = np.array(vectors)
    initial = len(vectors)
    picked = set()
    for group, quotas in QUOTAS.items():
        assert sum(quotas.values()) == 200
        for name, n in quotas.items():
            left = n
            for row in sorted(pool[name], key=lambda r: (
                    order('shoot', r.get('shoot', '')), order('frame', r['sid']))):
                if row.get('shoot') in picked:
                    continue
                grid, pixels, vec = stats(root / row['file'])
                if grid in used:
                    counts['grid'] += 1
                    continue
                similarity = (bases[:initial + len(data)] @ vec).max()
                if similarity > .981:
                    counts['similar'] += 1
                    continue
                if 'shoot' in row:
                    picked.add(row['shoot'])
                used.add(grid)
                bases[initial + len(data)] = vec
                data.append(dict(**row, grid=grid, pixels=pixels, group=group,
                                 pool=name, similarity=round(float(similarity), 6), draw=len(data)+1))
                left -= 1
                if left == 0:
                    break
            assert left == 0, (name, left)
    ordered = []
    for c in range(25):
        group_rows = []
        for group in QUOTAS:
            rows = sorted((x for x in data if x['group'] == group), key=lambda r: order('cell', r['sid']))
            group_rows.extend(rows[c*8:c*8+8])
        for q in sorted(group_rows, key=lambda r: order('page', r['sid'])):
            ordered.append(dict(**q, id=f'G{len(ordered)+1:03d}', cell=c+1))
    assert len(ordered) == len({x['pixels'] for x in ordered}) == 600 and len(picked) == 200
    lock(work / 'population.json', json.dumps(ordered, ensure_ascii=False, indent=1) + '\n')
    cols = 'id cell group pool sid grid pixels similarity draw'.split()
    table = '\t'.join(cols) + '\n' + ''.join('\t'.join(str(v[k]) for k in cols)+'\n' for v in ordered)
    lock(work / 'inputs.tsv', table)
    print('Ordered grids', sha(''.join(x['grid']+'\n' for x in ordered).encode()))
    print('Original vectors', initial, 'previous shoots', len(shoots), 'new shoots', len(picked),
          'max similarity', max(r['similarity'] for r in ordered), 'skipped', dict(counts))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('root', type=Path)
    ap.add_argument('work', type=Path)
    args = ap.parse_args()
    main(args.root, args.work)
