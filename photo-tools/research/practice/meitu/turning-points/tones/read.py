"""Measure original files under the displayed public image links, with no network."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from landmarks import align
sys.path.insert(0, str(HERE.parent/'fieldtest'))
from records import color, y

ORDER = (2,3,5,6)
SPEC = json.loads((HERE/'sources.json').read_text())
DELTA = (0, -2, 2)


def read(folder, n):
    record = SPEC['frames'][str(n)]
    f = folder/f'X1_5-{n+1}.jpg'
    assert hashlib.sha256(f.read_bytes()).hexdigest() == record['sha256']
    with Image.open(f) as im:
        assert list(im.size)==record['size']
        pixels = np.asarray(im.convert('RGB'))
        assert hashlib.sha256(pixels.tobytes()).hexdigest()==record['rgb']
    return pixels.astype('float64')


def patch(im, coef, rect):
    xy = np.array(rect).reshape(2,2) - SPEC['center']
    left, top, right, bottom = np.rint(xy*coef[:2]+coef[2:]).astype(int).ravel()
    assert min(left,top)>2 and bottom+2<im.shape[0] and right+2<im.shape[1]
    numbers=[]
    for j in DELTA:
        for i in DELTA:
            pts=im[top+j:bottom+j,left+i:right+i].reshape(-1,3)
            u=y(pts)
            q=np.percentile(u,[10,90])
            numbers.append([u.mean(),q[1]-q[0],*color(pts),*pts.mean(axis=0)])
    vals=np.array(numbers)
    return dict(box=[int(x)for x in [left,top,right,bottom]],
        base=vals[0].round(4).tolist(),lo=vals.min(0).round(4).tolist(),
        hi=vals.max(0).round(4).tolist())


def examine(folder):
    images={n:read(folder,n)for n in ORDER}
    base=[1.,1.,*SPEC['center']]
    raw=y(images[2])
    result={'order':ORDER,'fields':['Y','span','bStar','cStar','R-B','range','R','G','B'],
            'alignment':{},'areas':{}}
    for n,image in images.items():
        factor=image.shape[1]/raw.shape[1]
        start=[factor,factor,*(factor*np.asarray(SPEC['center']))]
        fit=align(raw, y(image), SPEC, base, start,[.018,.018,5.,5.],snap=True)
        result['alignment'][str(n)]=fit
        for label,rect in SPEC['regions'].items():
            result['areas'].setdefault(label,[]).append(patch(image,fit['transform'],rect))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    doc=json.dumps(examine(args.folder),ensure_ascii=False,separators=(',',':'),allow_nan=False)
    if args.check:
        assert json.loads(doc)==json.loads((HERE/'readings.json').read_text())
        print('All four displays, anonymous regions and geometry agree.')
    else:
        print(doc)
