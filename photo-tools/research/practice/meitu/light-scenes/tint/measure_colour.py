"""Compare three branches of a single desk photograph, with independent one-pixel shifts."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from review_sources import get_frame, read, match, tools
FIELDS = ('Y', 'C', 'RBminusG', 'RminusB', 'oneHigh')
OFFSETS = [(0,0)] + [(x,y) for x in (-1,0,1) for y in (-1,0,1) if x or y]


def region(ar, coords):
    x,y,r,b=coords
    a=ar[y-1:b+1,x-1:r+1].astype(float)
    assert a.shape==(b-y+2,r-x+2,3)
    R,G,B=a.transpose((2,0,1))
    hi=a.max(axis=2)
    channels=np.dstack((a@tools.WEIGHTS,hi-a.min(axis=2),.5*(R+B)-G,R-B,100*(hi>=250)))
    return np.array([channels[1+j:1+j+b-y,1+i:1+i+r-x].mean(axis=(0,1)) for i,j in OFFSETS])


def compare(a,b):
    diff=b[:,None,:]-a[None,:,:]
    return np.stack((diff[0,0],diff.min((0,1)),diff.max((0,1))),axis=1).round(4).tolist()


def evaluate(folder):
    src=read('tint','sources')['frames']
    old=read('../sliders','sources')['files']
    for name in ['Tone35-31.jpg','warm-31.jpg']:
        assert src['T4']['sha256']==old[name]['sha256']
    area=read('brightness','areas')
    data={}
    for i,row in src.items():
        x,y=row['origin']
        data[i]=get_frame(folder,row)[y:y+492,x:x+739]
    tests={k:match([data['T4'],ar],area['landmarks']) for k,ar in data.items() if k!='T4'}
    assert all(s['usable'] and max(map(abs,s['offset']))<=1 for t in tests.values() for s in t)
    x,y,r,b=area['window']
    same=np.all(data['T5'][y:b,x:r]==data['T6'][y:b,x:r],axis=2)
    out={}
    for name,rect in area['regions'].items():
        values={k:region(ar,rect) for k,ar in data.items()}
        out[name]=dict(middle={k:v[0].round(4).tolist() for k,v in values.items()},
                       versus={a+'-'+b:compare(values[a],values[b])
                               for a,b in [('T4','S'),('T4','W'),('T4','T5'),('S','W'),('W','T5'),('T5','T6')]})
    return dict(fields=list(FIELDS),landmarks=tests,regions=out,
                repeated=dict(size=same.size,exact=int(same.sum())))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    outcome=evaluate(args.folder)
    if args.check:
        if outcome!=read('tint','measurements'):
            raise ValueError('Different screenshot, geometry or measurement')
        print('Desk colour measurements match.')
    else:
        print(json.dumps(outcome,ensure_ascii=False,separators=(',',':')))


if __name__ == '__main__':
    main()
