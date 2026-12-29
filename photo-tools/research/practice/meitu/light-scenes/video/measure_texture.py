"""Read five existing silent tutorial streams. No rendering, network or preset fitting."""
from pathlib import Path
import argparse
import json
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
RECORDINGS = HERE.parents[1] / "response" / "recordings"
sys.path.insert(0, str(RECORDINGS))
from measure import selection, verify_video

FIELDS = ['Y', 'spread', 'd1', 'd6', 'colour', 'oneHigh', 'allHigh', 'allLow']
SHIFTS = [(0, 0)] + [(x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y]
# These pairs show an unchanged displayed value, or a change of panel without
# an identified adjustment. Include possible lag as a conservative challenge.
# Exclude hat 895->906 and sunset 1063->1066 (possible real setting changes).
EXCLUDE = {'hat': {(895, 906)}, 'sunset': {(1063, 1066)}}


def read(name):
    return json.loads((RECORDINGS / (name + '.json')).read_text(encoding='utf-8'))


def lengths(src):
    return [[a, b] for a, b, _ in read('panels')[src]['checks']
            if (a, b) not in EXCLUDE.get(src, set())]


def features(rgb, box):
    x, y, w, h = box
    assert min(w, h) > 6 and x > 0 and y > 0
    chunk = rgb[y-1:y+h+1, x-1:x+w+1]
    assert chunk.shape == (h+2, w+2, 3)
    bright = np.max(chunk, axis=2)
    dark = np.min(chunk, axis=2)
    lum = chunk[..., 0]*0.2126 + chunk[..., 1]*0.7152 + chunk[..., 2]*0.0722
    aux = [lum, bright-dark, bright >= 250, dark >= 250, bright <= 5]
    def all_windows(a, height=h, width=w):
        return np.stack([a[1+j:1+j+height, 1+i:1+i+width] for i,j in SHIFTS])
    def avg(a):
        return all_windows(a).mean(axis=(1,2))
    def distance(d):
        # Weight horizontal and vertical valid pairs by their counts.
        horiz = all_windows(np.abs(lum[:,d:]-lum[:,:-d]), h, w-d)
        vert = all_windows(np.abs(lum[d:,:]-lum[:-d,:]), h-d, w)
        return (horiz.sum(axis=(1,2)) + vert.sum(axis=(1,2))) / ((w-d)*h + w*(h-d))
    p, q = np.percentile(all_windows(lum), [10,90], axis=(1,2), method='linear')
    return np.column_stack([avg(aux[0]), q-p, distance(1), distance(6),
                            avg(aux[1]), *[100*avg(a) for a in aux[2:]]])


def sample(path, source, ids):
    verify_video(path, source)
    w, h = source['size']
    ids = sorted(set(ids))
    assert min(ids)>=0 and max(ids)<source['frameCount']
    command = ['ffmpeg','-nostdin','-v','error','-threads','2','-filter_threads','1',
               '-protocol_whitelist','file,pipe','-i',str(path),'-map','0:v:0','-an',
               '-vf','select='+selection(ids),'-fps_mode','passthrough','-pix_fmt','rgb24',
               '-f','rawvideo','pipe:1']
    result = {}
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE) as p:
        for i in ids:
            raw = p.stdout.read(3*w*h)
            if len(raw) != 3*w*h:
                raise ValueError(f'Short frame {i}')
            rgb = np.frombuffer(raw,dtype=np.uint8).reshape(h,w,3)
            result[i] = np.stack([features(rgb, box) for box in source['regions'].values()])
        if p.stdout.read(1) or p.wait():
            raise ValueError('Frame selection changed')
    return result


def rounded(v):
    return np.round(v, 4).tolist()


def analyze(src, path):
    panel = read('panels')[src]
    holds = read('holds')[src]
    seams = lengths(src)
    layout = []
    for item in holds:
        number = item['step']
        start = panel['steps'][number-1]['startSamples']
        layout.append((number, 0, 'base', start))
        layout.extend((number, s['value'], s['kind'], s['frames']) for s in item['holds'])
    ids = {k for _,_,_,seq in layout for k in seq} | {k for pair in seams for k in pair}
    frames = sample(path, panel, ids)
    regions = list(panel['regions'])
    # Validate central Y' readings against the previous, independently rounded ledger.
    for item in holds:
        for k, name in enumerate(regions):
            if abs(frames[item['zero']][k,0,0] - item['anchor'][name][0]) > .001:
                raise ValueError(f'{src} step {item["step"]}, unmatched initial Y in {name}')
            for s in item['holds']:
                y = np.median([frames[n][k,0,0] for n in s['frames']])
                if abs(y - item['anchor'][name][0] - s['regions'][name][0][0])>.002:
                    raise ValueError(f'{src} step {item["step"]}, unmatched held Y in {name}')
    rows = []
    for number, value, kind, indices in layout:
        samples = np.stack([frames[i] for i in indices])
        central = samples[:,:,0,:]
        # The central reading is the time median in the original rectangle.
        # The bounds include every time sample and every one-pixel displacement.
        rows.append(dict(step=number, value=value, kind=kind, frames=indices,
                         middle=rounded(np.median(central,axis=0)),
                         low=rounded(np.min(samples,axis=(0,2))),
                         high=rounded(np.max(samples,axis=(0,2)))))
    # Unchanged-setting and panel-change checks are challenges, not repeat trials.
    comparisons = [np.abs(frames[a][:,0,:]-frames[b][:,0,:]) for a,b in seams]
    return dict(regions=regions, frames=len(ids), checks=seams,
                driftMax=rounded(np.max(comparisons,axis=0)), windows=rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directories', type=Path, nargs='+', help='folders with silent <Meitu ID>.mp4')
    parser.add_argument('--check', action='store_true')
    args=parser.parse_args()
    table={'fields':FIELDS,'sources':{}}
    for src,panel in read('panels').items():
        media=panel['url'].split('feed_id=')[-1]+'.mp4'
        path=next((p/media for p in args.directories if (p/media).is_file()),None)
        if path is None:
            raise FileNotFoundError(media)
        table['sources'][src]=analyze(src,path)
        print(src,len(table['sources'][src]['windows']),flush=True,file=sys.stderr)
    if args.check:
        if table!=json.loads((HERE/'readings.json').read_text(encoding='utf-8')):
            raise ValueError('readings.json differs, check decoder and source')
        print('All five streams match.')
    else:
        print(json.dumps(table,ensure_ascii=False,separators=(',',':')))


if __name__=='__main__':
    main()
