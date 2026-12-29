"""Study consecutive samples around a keyframe while the slider display stays still."""
import argparse
import json
import numpy as np
from pathlib import Path
from measure_texture import HERE, read, sample, FIELDS


def load(name):
    return json.loads((HERE / (name + '.json')).read_text(encoding='utf-8'))


def select(windows, keys):
    for w in windows:
        if w['kind'] not in ('full', 'endFull'):
            continue
        start, end = w['frames'][0], w['frames'][-1]
        assert w['frames'] == list(range(start,end+1))
        for pivot in range(start+3,end-1):
            if pivot not in keys:
                continue
            others = [j for j in range(start+3,end-1)
                      if not any(j-3<k<=j+2 for k in keys)]
            yield w, pivot, others


def compare(frames, region_idx, field_idx, pivot, others):
    def around(n):
        a, b = np.split(np.stack([frames[j][region_idx,:,field_idx]
                                  for j in range(n-3,n+3)]),2)
        ma, mb = (float(np.median(z[:,0])) for z in (a,b))
        gap = float(max(b.min()-a.max(),a.min()-b.max()))
        return [ma,mb,abs(mb-ma),gap]

    a,b,d,gap = around(pivot)
    diffs = [around(k)[2] for k in others]
    delta = max(diffs) if diffs else None
    return dict(before=round(a,5),after=round(b,5),difference=round(d,5),
                largestOther=None if delta is None else round(delta,5),
                gap=round(gap,5),separate=None if len(diffs)<2 else bool(d>delta and gap>0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directories', type=Path, nargs='+')
    parser.add_argument('--check', action='store_true')
    args=parser.parse_args()
    readings=load('readings')['sources']
    keyframes=load('keyframes')
    tests=[]
    for key, panel in read('panels').items():
        src=readings[key]
        tests_here=list(select(src['windows'],set(map(int,keyframes[key]))))
        if not tests_here:
            continue
        name=panel['url'].split('feed_id=')[-1]+'.mp4'
        path=next((d/name for d in args.directories if (d/name).is_file()),None)
        if path is None:
            raise FileNotFoundError(name)
        frames=sample(path,panel,[f for w,_,_ in tests_here for f in w['frames']])
        for w,pivot,others in tests_here:
            rows={}
            for j,region in enumerate(src['regions']):
                rows[region] = {f:compare(frames,j,FIELDS.index(f),pivot,others)
                                for f in ('d1','Y','d6')}
            tests.append(dict(clip=key,step=w['step'],value=w['value'],pivot=pivot,
                              window=w['frames'],otherPivots=others,readings=rows))
    if args.check:
        if tests!=load('hold_check'):
            raise ValueError('Results changed')
        print('Same-value check matches.')
    else:
        print(json.dumps(tests,ensure_ascii=False,separators=(',',':')))


if __name__ == '__main__':
    main()
