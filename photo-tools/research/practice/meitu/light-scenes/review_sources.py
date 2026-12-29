"""Read public image files locally. Canonical file names use the study IDs.
No network requests, resizing, alignment warp, exports or changes to the files.
"""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("luoyang_measure", ROOT.parent/"luoyang"/"measure.py")
tools = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tools)


def read(group, table):
    return json.loads((ROOT/group/(table+'.json')).read_text(encoding='utf-8'))


def get_frame(folder, record):
    name = record['id']
    fn = next((p for suffix in ('.raw', '.jpg', '.jpeg', '.png', '.webp', '.JPG')
               if (p := folder / (name + suffix)).is_file()), None)
    if not fn:
        raise FileNotFoundError(f'{name} 缺原版本公开预览')
    data = tools.checked_preview(fn, record)
    if tools.grid_digest(data) != record['grid24']:
        raise ValueError(f'{name} 解码摘要变化')
    return data


def best_match(template, search, p, q, half=20, radius=14):
    # Zero-mean normalized cross correlation of 41 x 41 luma patches.
    # q is a separately noted approximate location in the other frame.
    from scipy.signal import correlate
    u, v = p
    x, y = q
    k = half + radius
    chip = template[v-half:v+half+1, u-half:u+half+1]
    patch = search[y-k:y+k+1, x-k:x+k+1]
    assert chip.shape == (2*half+1,)*2 and patch.shape == (2*k+1,)*2
    chip = chip-chip.mean()
    def valid(c, f):
        return correlate(c, f, mode='valid', method='fft')
    mask = np.ones_like(chip)
    energy = valid(patch*patch, mask) - valid(patch, mask)**2/chip.size
    den = np.sqrt(np.maximum(energy, 0) * (chip**2).sum())
    scores = valid(patch, chip) / np.maximum(den, 1e-8)
    iy, ix = np.unravel_index(scores.argmax(), scores.shape)
    return [int(x+ix-radius), int(y+iy-radius)], round(float(scores[iy,ix]), 4)


def match(data, positions):
    luma = [ar @ tools.WEIGHTS for ar in data]
    result = []
    for points in positions:
        p = points[:2]
        q = points[2:] or p
        end, fwd = best_match(*luma, p, q)
        back, rev = best_match(*reversed(luma), end, p)
        error = max(abs(a-b) for a,b in zip(back,p))
        results = dict(end=end, offset=[b-a for a,b in zip(p,end)],
                       score=[fwd,rev], cycleError=error)
        # The threshold only labels repeatable landmarks. A pair still
        # needs visual identity and publication order checks.
        results['usable'] = min(fwd,rev) >= 0.75 and error <= 2
        result.append(results)
    return result


def mean_range(ar, box, radius):
    """Vary rectangle position without moving pixels or normalizing colors."""
    x,y,r,b = box
    tile = ar[y-radius:b+radius, x-radius:r+radius].astype(float) @ tools.WEIGHTS
    height,width=b-y,r-x
    assert tile.shape == (height+2*radius, width+2*radius)
    values=[tile[j:j+height,i:i+width].mean()
            for j in range(2*radius+1) for i in range(2*radius+1)]
    return min(values), max(values)


def subject(folder, row):
    data = [get_frame(folder, row[side]) for side in ('before','after')]
    checks = match(data, row['landmarks'])
    peak=max(abs(offset) for a in checks if a['usable'] for offset in a['offset'])
    # The two largest geometry changes already use distinct per-object boxes.
    separate=all(len(boxes)==2 for boxes in row['regions'].values())
    assert peak <= 5 or separate
    radius=2 if separate else max(1,peak)
    out,ranges = {},{}
    for name, rects in row['regions'].items():
        boxes = [rects, rects] if len(rects)==4 else rects
        out[name] = [tools.measure(rgb, rect) for rgb,rect in zip(data,boxes)]
        (lo1,hi1),(lo2,hi2) = [mean_range(rgb,rect,radius) for rgb,rect in zip(data,boxes)]
        ranges[name]=[round(float(lo2-hi1),3),round(float(hi2-lo1),3)]
    return dict(anchors=checks, regions=out, shift=radius, separateBoxes=separate, deltaY=ranges)


def review(group, folder, ids=None):
    if group == 'japan':
        pairs = {r['id']:r for r in read(group, 'pairs')}
        return {key:subject(folder, pairs[key]) for key in ids or pairs}
    frames = {r['id']:r for r in read(group, 'frames')}
    boxes = read(group, 'boxes')
    result = {}
    for key in ids or frames:
        rgb = get_frame(folder, frames[key])
        result[key] = {k:tools.measure(rgb,b) for k,b in boxes[key].items()}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=['japan', 'field'])
    parser.add_argument('folder', type=Path)
    parser.add_argument('ids', nargs='*')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    results = review(args.group, args.folder, args.ids)
    if args.check:
        ref = read(args.group, 'measurements')
        for key,entries in results.items():
            if entries != ref[key]:
                raise ValueError(f'{key} 读数或定位检查有变化，请检查原始预览和依赖版本')
        print(f'复核 {args.group} 共 {len(results)} 项，读数一致。')
    else:
        print('{\n' + ',\n'.join('  "'+i+'":'+json.dumps(x, ensure_ascii=False, separators=(',',':'))
                                   for i,x in results.items()) + '\n}')


if __name__ == '__main__':
    main()
