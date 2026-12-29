"""Read the two Meitu Quality Restoration screenshots and their public WebP previews."""
import argparse
from itertools import product
from pathlib import Path
import hashlib
import io
import json
import subprocess

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE / "sources.json").read_text(encoding="utf8"))["quality"]
BORDER = 14


def rects(fmt):
    w,h = next(row["size"] for row in SPEC["images"] if row["id"] == fmt+"3")
    return {name:[round(x * k) for x,k in zip(box,(w/496,h/1024,w/496,h/1024))]
            for name,box in {**SPEC["anchors"], **SPEC["regions"]}.items()}


def read(row, boxes):
    raw=subprocess.check_output(["curl","-fsSL","--proto","=https","--proto-redir","=https",
        "--max-filesize","130000","--max-time","55",row["url"]],stdin=subprocess.DEVNULL)
    if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("Figure bytes changed: " + row["id"])
    out = {}
    with Image.open(io.BytesIO(raw)) as im:
        if im.format != row["format"] or im.mode != "RGB" or list(im.size) != row["size"]:
            raise ValueError("Unexpected image format")
        p = im.load()
        for name,(x,y,u,v) in boxes.items():
            if min(x,y,im.width-u,im.height-v)<0:
                raise ValueError("Outside preview")
            # Read only existing pixels. No resampling or synthesized images.
            left,top=max(x-BORDER,0),max(y-BORDER,0)
            right,bottom=min(im.width,u+BORDER),min(im.height,v+BORDER)
            a=np.array([[p[i,j] for i in range(left,right)] for j in range(top,bottom)],dtype=np.uint8)
            out[name]=(a,(x-left,y-top,u-x,v-y),x,y)
        metadata={}
        if im.format=="JPEG":
            metadata={"sampling":[list(e) for e in im.layer],
                      "quantization":hashlib.sha256(json.dumps(im.quantization,sort_keys=True).encode()).hexdigest()}
    return out,metadata


def sample(piece, dx,dy):
    a,(x,y,w,h),_,_=piece
    p=a[y+dy:y+dy+h,x+dx:x+dx+w]
    if p.shape!=(h,w,3):
        raise ValueError("Insufficient border")
    return p


def yprime(p):
    return p[:,:,0]*.2126 + p[:,:,1]*.7152 + p[:,:,2]*.0722


def vectors(p, step):
    y=yprime(p)
    return np.concatenate(((y[:-step,step:]-y[:-step,:-step]).ravel(),
                           (y[step:,:-step]-y[:-step,:-step]).ravel()))


def register(a,b,step):
    ref=vectors(sample(a,0,0),step)
    den=(ref*ref).sum()
    scores=[]
    for x,y in product(range(-step,step+1),repeat=2):
        v=vectors(sample(b,x,y),step)
        score=float((ref*v).sum() / np.sqrt(den*(v*v).sum()))
        scores.append((score,x,y))
    scores.sort(reverse=True)
    return [*scores[0][1:],round(scores[0][0],4),round(scores[1][0],4)]


def statistics(piece, dx,dy, steps, grid):
    p = sample(piece,dx,dy)
    y = yprime(p)
    d,r = steps
    z=y[:-r,:-r]
    cols=np.arange(z.shape[1])+piece[2]+dx
    rows=np.arange(z.shape[0])+piece[3]+dy
    diffs=[]
    for s in steps:
        h=np.abs(y[:-r,s:s+z.shape[1]]-z)
        v=np.abs(y[s:s+z.shape[0],:-r]-z)
        diffs.append([h.mean(),v.mean()])
        if grid:
            diffs[-1].append(.5*(h[:,cols%8 < 8-r].mean()+v[rows%8 < 8-r].mean()))
    detail=np.asarray(diffs)
    short,long=detail[:,:2].mean(axis=1)
    ans=[y.mean(),np.ptp(p,axis=2).mean(),np.ptp(np.percentile(y,[10,90])),
         short,long,short/long,*list(detail[0]/detail[1])]
    # Expose horizontal / vertical support and incidence of flat starting areas.
    gap=.5*(h+v)
    ans += [*list(detail[0,:2]),*list(detail[1,:2]),
            float(100*(gap<.5).mean()),float(np.median(gap)),float(np.percentile(gap,90))]
    return np.asarray(ans)


def clean(a):
    return np.round(a,5).tolist()


def analyze(fmt):
    jpeg=fmt=="J"
    steps = (1,4) if jpeg else (2,6)
    both = 3 if jpeg else 5
    one = 2 if jpeg else 3
    boxes=rects(fmt)
    (before,m1),(after,m2)=[read(row,boxes) for row in SPEC["images"] if row["id"][0]==fmt]
    registration={k:register(before[k],after[k],steps[1]) for k in SPEC["anchors"]}
    shift=np.rint(np.median([v[:2] for v in registration.values()],axis=0)).astype(int)
    data={"steps":list(steps),"boxes":boxes,"jpeg":[m1,m2],"registration":registration,
          "medianShift":shift.tolist(),"regions":{}}
    for name in SPEC["regions"]:
        def first(x,y):
            return statistics(before[name],x,y,steps,jpeg)
        def last(x,y):
            return statistics(after[name],x+shift[0],y+shift[1],steps,jpeg)
        a,b=first(0,0),last(0,0)
        def bounds(common):
            lim=both if common else one
            trial=np.stack([last(x,y)-(first(x,y) if common else a)
                            for x,y in product((-lim,0,lim),repeat=2)])
            return clean(np.array([trial.min(axis=0),trial.max(axis=0)]))
        data["regions"][name]={"start":clean(a),"end":clean(b),"change":clean(b-a),
                               "move":bounds(True),"offset":bounds(False)}
    return data


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    p.add_argument("--format",choices=["J","W","both"],default="both")
    opts=p.parse_args()
    formats=["J","W"] if opts.format=="both" else [opts.format]
    data={f:analyze(f) for f in formats}
    if opts.check:
        prior=json.loads((HERE/"quality.json").read_text(encoding="utf8"))
        for f in formats:
            if prior[f]!=data[f]:
                raise ValueError("Check the source and image decoder: "+f)
            print(f,"matches",len(data[f]["regions"]),"regions.")
    else:
        print(json.dumps(data,separators=(",",":"),ensure_ascii=False,allow_nan=False))


if __name__=="__main__":
    main()
