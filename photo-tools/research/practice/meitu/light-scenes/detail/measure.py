"""Recheck the same desk in three public mobile tutorials. No image changes."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / 'sources.json').read_text(encoding='utf-8'))
RESULTS = HERE / 'readings.json'
BASE = ['A4', 'A5', 'B5', 'C5']
PAIRS = [('A4', 'A5'), ('A4', 'B5'), ('A4', 'C5'), ('A5', 'B5'), ('B5', 'C5')]
METRICS = ('Y', 'D1', 'D6')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def image_from(key, folder):
    import numpy as np
    from PIL import Image
    info = SOURCES['frames'][key]
    if folder:
        raw = (folder / (key + '.jpg')).read_bytes()
    else:
        if not info['url'].startswith('https://bj.bcebos.com/exp-picture/'):
            raise ValueError(key)
        raw = subprocess.check_output([
            'curl', '--fail', '--silent', '--show-error', '--location',
            '--proto', '=https', '--max-time', '25', '--max-filesize', '500000', info['url']
        ])
    if (sha(raw), len(raw)) != (info['sha256'], info['bytes']):
        raise ValueError(key + ' 文件摘要或大小不符')
    with Image.open(io.BytesIO(raw)) as im:
        if list(im.size) != info['size'] or im.size != (739, 1600):
            raise ValueError(key + ' 预览尺寸不符')
        return np.asarray(im.convert('RGB'))


def crop(array, rect, dx=0, dy=0):
    x0, y0, x1, y1 = rect
    return array[y0+dy:y1+dy, x0+dx:x1+dx]


def values(region):
    import numpy as np
    def detail(d):
        right = np.abs(region[:, d:] - region[:, :-d])
        down = np.abs(region[d:, :] - region[:-d, :])
        return float((right.sum() + down.sum()) / (right.size + down.size))
    return float(region.mean()), detail(1), detail(6)


def measure(y, region):
    readings = [values(crop(y, region, dx, dy)) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
    return {name: [round(v, 6) for v in (vals[4], min(vals), max(vals))]
            for name, vals in zip(METRICS, zip(*readings))}


def position(left, right, rect):
    import numpy as np
    x0, y0, x1, y1 = rect
    rows, cols = np.mgrid[y0+8:y1-8:3, x0+8:x1-8:3]
    def direction(y, dx, dy):
        r, c = rows + dy, cols + dx
        v = np.stack([y[r, c+3] - y[r, c-3], y[r+3, c] - y[r-3, c]])
        return v / math.sqrt(float(np.square(v).sum()))
    ref = direction(left, 0, 0)
    scores = [(float((ref * direction(right, dx, dy)).sum()), dx, dy)
              for dx in range(-4, 5) for dy in range(-4, 5)]
    scores.sort(reverse=True)
    s, dx, dy = scores[0]
    return {'shift': [dx, dy], 'best': round(s, 6), 'runnerUp': round(scores[1][0], 6)}


def changes(summary):
    result = {}
    for a, b in PAIRS:
        regions = {}
        for region in summary[a]:
            diff = {}
            for name in METRICS:
                front, low, high = summary[a][region][name]
                back, lower, upper = summary[b][region][name]
                diff[name] = [round(x, 6) for x in (back-front, lower-high, upper-low)]
            regions[region] = diff
        result[a + '-' + b] = regions
    return result


def evaluate(folder):
    import numpy as np
    window = SOURCES['window']
    rgb = {k: image_from(k, folder) for k in SOURCES['frames']}
    preview = {k: crop(img, window) for k, img in rgb.items()}
    digest = {k: sha(part.tobytes()) for k, part in preview.items()}
    checks = {}
    for a, b in [('A4', 'B4'), ('A4', 'C4'), ('A5', 'A6'), ('B5', 'B6'), ('C5', 'C6')]:
        checks[a+'-'+b] = int(np.any(preview[a] != preview[b], axis=2).sum())
    y = {key: rgb[key].astype(float) @ np.array([0.2126, 0.7152, 0.0722]) for key in BASE}
    geometry = {a+'-'+b: position(y[a], y[b], window) for a, b in PAIRS}
    stats = {k: {name: measure(y[k], rect) for name, rect in SOURCES['regions'].items()}
             for k in BASE}
    return dict(previewSha256=digest, differentPixels=checks, geometry=geometry,
                regions=stats, changes=changes(stats))


def validate(data):
    src = SOURCES['frames']
    assert len(src) == 9 and len({r['sha256'] for r in src.values()}) == 7
    assert len({src[k+'4']['sha256'] for k in 'ABC'}) == 1
    assert all(s['size'] == [739, 1600] for s in src.values())
    assert set(data['previewSha256']) == set(src) and len(set(data['previewSha256'].values())) == 4
    assert data['differentPixels'] == {k: 0 for k in ('A4-B4', 'A4-C4', 'A5-A6', 'B5-B6', 'C5-C6')}
    for pair, value in data['differentPixels'].items():
        a, b = pair.split('-')
        assert value == 0 and data['previewSha256'][a] == data['previewSha256'][b]
    assert set(data['geometry']) == {a+'-'+b for a, b in PAIRS}
    for geo in data['geometry'].values():
        assert geo['shift'] == [0, 0] and geo['best'] > geo['runnerUp']
    x0, y0, x1, y1 = SOURCES['window']
    for name, (x, y, xx, yy) in SOURCES['regions'].items():
        assert x0 < x < xx < x1 and y0 < y < yy < y1 and min(xx-x, yy-y) > 6
        for k in BASE:
            assert set(data['regions'][k][name]) == set(METRICS)
            for current, low, high in data['regions'][k][name].values():
                assert 0 <= low <= current <= high <= 255
    assert data['changes'] == changes(data['regions'])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group()
    group.add_argument('--folder', type=Path, help='包含 A4.jpg 至 C6.jpg 的同版本文件夹')
    group.add_argument('--fetch', action='store_true', help='在内存核对公开预览')
    ap.add_argument('--print-json', action='store_true', help='输出本次复算结果，不改动读数')
    options = ap.parse_args()
    new = options.folder is not None or options.fetch
    data = evaluate(options.folder) if new else json.loads(RESULTS.read_text(encoding='utf-8'))
    validate(data)
    if options.print_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    if new:
        assert data == json.loads(RESULTS.read_text(encoding='utf-8'))
    print(('原始预览复算' if new else '离线结构及差值复核') + '通过。9 份插图，4 个画面状态，9 个区域。')


if __name__ == '__main__':
    main()
