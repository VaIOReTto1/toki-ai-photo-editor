#!/usr/bin/env python3
"""Check published screenshot bytes and reproduce comparisons without writing files."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).parent
SOURCES = json.loads((HERE / 'sources.json').read_text(encoding='utf8'))
FIGURES = {f'{key}.{fig}': meta for key, doc in SOURCES.items()
           for fig, meta in doc['figures'].items()}
OFFSETS = list(itertools.product(range(-2, 3), repeat=2))
SCENES = {
    'street': ('night.entry', 'night.fix', 0, (8, 62, 352, 490), {
        '面部': (139, 206, 162, 228), '上衣': (128, 275, 179, 309),
        '裤腿': (116, 394, 139, 443), '门上纸牌': (240, 189, 256, 201),
        '右侧木门': (271, 202, 293, 261), '左侧玻璃': (54, 198, 93, 239),
        '左下地砖': (12, 474, 42, 495), '白灯中央': (102, 77, 121, 134),
        '黄色灯笼': (27, 122, 41, 151)}),
    'portrait': ('night.flash', 'night.flash', 311, (123, 27, 324, 296), {
        '面颊': (248, 140, 267, 156), '左侧墙面': (129, 36, 153, 70),
        '右侧墙面': (307, 44, 326, 77), '左侧头发': (168, 162, 186, 198),
        '颈部': (220, 205, 243, 228), '左侧肩臂': (136, 242, 151, 264)}),
    'combined': ('recipe.pair', 'recipe.pair', 540, (16, 12, 524, 669), {
        '面颊': (202, 270, 248, 333), '头发': (156, 508, 198, 610),
        '左侧深色背景': (11, 207, 40, 375), '右侧灰背景': (502, 215, 526, 357),
        '唇部': (245, 360, 304, 385), '浅色衣物': (255, 641, 280, 667)}),
}
GRIDS = ((112, 390, 160, 470), (4, 384, 68, 416))


def y10k(a):
    return a.astype(np.int32) @ np.array([2126, 7152, 722], dtype=np.int32)


def read_inputs(root, required):
    # Read only supplied ordinary, first-level files. Never follow symlinks.
    wanted = {FIGURES[key]['sha256']: key for key in required}
    decoded = {}
    for path in sorted(root.iterdir()):
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 2000000:
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest not in wanted:
            continue
        key = wanted.pop(digest)
        with Image.open(path) as im:
            if list(im.size) != FIGURES[key]['size'] or im.mode not in ('RGB', 'RGBA'):
                raise ValueError(f'{key} dimensions or mode changed')
            if 'labelRects' in FIGURES[key] or any(key in case[:2] for case in SCENES.values()):
                decoded[key] = np.asarray(im)[..., :3]
    if wanted:
        raise ValueError('Missing or altered: ' + ', '.join(sorted(wanted.values())))
    return decoded


def samples(a, box, dx=0, dy=0):
    x, y, u, v = box
    out = a[y + dy:v + dy, x + dx:u + dx]
    if out.shape[:2] != (v-y, u-x):
        raise ValueError('Outside image')
    return out


def align(a, b, box, guess):
    # Use only neighboring original samples. Clip gradient components, not images.
    def gradients(img):
        x = img[1:-1, 2:] - img[1:-1, :-2]
        y = img[2:, 1:-1] - img[:-2, 1:-1]
        return np.clip(np.stack((x, y), -1).astype(float) / 10000, -12, 12)

    ga, gb = gradients(a), gradients(b)

    def fit(region):
        x, y, u, v = region
        # One-pixel index shift after taking the centered difference.
        inner = x-1, y-1, u-1, v-1
        left = samples(ga, inner)
        power = np.sum(left * left)
        scores = []
        for dx, dy in itertools.product(range(guess - 4, guess + 5), range(-4, 5)):
            right = samples(gb, inner, dx, dy)
            score = np.sum(left * right) / np.sqrt(power * np.sum(right * right))
            scores.append((float(score), dx, dy))
        first, second = sorted(scores, reverse=True)[:2]
        if first[1:] != (guess, 0):
            raise ValueError(f'Unexpected best alignment for {region}: {first}')
        return [first[1], first[2], round(first[0], 4), round(second[0], 4)]

    x, y, u, v = box
    mx, my = (x+u)//2, (y+v)//2
    boxes = ((x,y,mx,my), (mx,y,u,my), (x,my,mx,v), (mx,my,u,v))
    return {'box': list(box), 'best': fit(box), 'quadrants': [fit(r) for r in boxes]}


def measure(rgb_a, rgb_b, a, b, box, dx=0):
    def window(img, off):
        return np.stack([samples(img, box, off+i, j).ravel() for i, j in OFFSETS])

    before = window(a, 0)
    after = window(b, dx)
    all_delta = np.median(after[:, None] - before[None, :], axis=-1) / 10000
    mid = OFFSETS.index((0, 0))
    rc = (samples(rgb_a, box), samples(rgb_b, box, dx))
    return {
        'box': list(box), 'n': int(before.shape[1]),
        'rgb': [np.median(c, axis=(0, 1)).tolist() for c in rc],
        'y': [round(float(np.median(c[mid])) / 10000, 4) for c in (before, after)],
        'dy': float(all_delta[mid, mid]),
        'dy_range': [float(all_delta.min()), float(all_delta.max())],
        'range_rgb': [float(np.median(np.ptp(c, axis=-1))) for c in rc],
        'near250_percent': [round(100 * float((c.max(axis=-1) >= 250).mean()), 3) for c in rc],
    }


def tiles(bounds, size):
    x,y,u,v = bounds
    for j in range(y, v-size+1, size):
        for i in range(x, u-size+1, size):
            yield (i, j, i+size, j+size)


def matched_blocks(images, size):
    # Exploratory hand-picked areas. Within them pairing uses only the first image.
    left, right = [[measure(*images, r) for r in tiles(area, size)] for area in GRIDS]
    def dist(l, r):
        return max(abs(m-n) for m,n in zip(l['rgb'][0], r['rgb'][0]))
    pairs = sorted((dist(l, r), i, j) for i,l in enumerate(left)
                   for j,r in enumerate(right))
    d, i, j = pairs[0]
    report = {'areas': [list(r) for r in GRIDS], 'size': size,
              'counts': [len(left), len(right)], 'best': [d, left[i], right[j]],
              'by_tolerance': {}}
    for lim in (1, 3, 5):
        matches = [(i,j) for diff,i,j in pairs if diff <= lim]
        if not matches:
            continue
        ranges = [(left[i]['dy_range'][0], right[j]['dy_range'][1]) for i, j in matches]
        report['by_tolerance'][str(lim)] = {
            'pairs': len(matches), 'unique': [len(set(ids)) for ids in zip(*matches)],
            'opposed_over_5': sum(lo > 5 and hi < -5 for lo,hi in ranges),
            'min_separation': round(min(lo-hi for lo,hi in ranges), 5)
        }
    return report


def label_counts(files):
    # Count red pixels in label text only, outside editorial outlines.
    out = {}
    for key, rgb in files.items():
        if 'labelRects' not in FIGURES[key]:
            continue
        out[key] = {}
        for label, rect in FIGURES[key]['labelRects'].items():
            c = samples(rgb, rect).astype(np.int16)
            excess = c[..., 0] - c[..., 1:].max(axis=-1)
            out[key][label] = [int((excess > t).sum()) for t in (20, 35, 50)]
    return out


def compute(files, cases):
    out = {'labels': label_counts(files)}
    for name in cases:
        a,b,dx,box,regions = SCENES[name]
        first, second = files[a], files[b]
        ya, yb = y10k(first), y10k(second)
        images = first, second, ya, yb
        res = {'files': [a, b], 'alignment': align(ya, yb, box, dx),
               'regions': {label: measure(*images, r, dx) for label,r in regions.items()}}
        if name == 'street':
            res['matching'] = [matched_blocks(images, size) for size in (16, 12, 8)]
        out[name] = res
    return out


def self_test(expected):
    if len(set(meta['sha256'] for meta in FIGURES.values())) != len(FIGURES):
        raise ValueError('Duplicate file')
    for key, case in SCENES.items():
        if expected[key]['files'] != list(case[:2]):
            raise ValueError('Stale source pair')
        for name, region in case[-1].items():
            if list(region) != expected[key]['regions'][name]['box']:
                raise ValueError('Stale region')
    # Synthetic numeric arrays test signed luma and all 625 translations.
    a = np.full((12,12,3), 20, dtype=np.uint8)
    b = np.full((12,12,3), 10, dtype=np.uint8)
    test = measure(a, b, y10k(a), y10k(b), (2,2,10,10))
    if test['dy_range'] != [-10., -10.] or test['n'] != 64:
        raise ValueError('Signed median or shift error')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path, nargs='?')
    p.add_argument('--self-test', action='store_true')
    p.add_argument('--all', action='store_true', help='Verify every listed reference and all pairs')
    p.add_argument('--emit', action='store_true', help='Print measurements without comparing')
    args = p.parse_args()
    if not args.emit:
        expected = json.loads((HERE / 'measurements.json').read_text(encoding='utf8'))
        self_test(expected)
    if args.self_test and not args.emit:
        print('Record structure and signed differences OK. No image files checked.')
        return
    if args.folder is None:
        p.error('Supply a directory holding the original public figures')
    cases = list(SCENES) if args.all else ['street']
    required = list(FIGURES) if args.all else list(SCENES['street'][:2])
    got = compute(read_inputs(args.folder, required), cases)
    if args.emit:
        print(json.dumps(got, indent=2, ensure_ascii=False))
        return
    check = dict(expected)
    if not args.all:
        check['labels'] = {k: expected['labels'][k] for k in required}
    for key, result in got.items():
        if result != check[key]:
            raise ValueError(f'Measurements differ for {key}. Use --emit to inspect.')
    print(f'OK: {len(required)} SHA-256 matches, {len(cases)} pairs, '
          f'{sum(len(got[k]["regions"]) for k in cases)} regions.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        raise SystemExit(str(error)) from error
