"""Read the four original public mobile screenshots. No media is written."""
import argparse
from pathlib import Path
import io, hashlib, json, subprocess
from itertools import product

import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
SOURCE=json.loads((HERE/"sources.json").read_text(encoding="utf8"))


def fetch(row):
    raw=subprocess.check_output(["curl","-fsSL","--proto","=https","--proto-redir","=https",
       "--max-filesize","50000","--max-time","35",row["url"]],stdin=subprocess.DEVNULL)
    if len(raw)!=row["bytes"] or hashlib.sha256(raw).hexdigest()!=row["sha256"]:
        raise ValueError("The public figure changed")
    with Image.open(io.BytesIO(raw)) as im:
        if im.format!="JPEG" or im.size!=(253,450) or im.mode!="RGB":
            raise ValueError("Unexpected file format")
        return np.asarray(im)


def patch(img,box,x=0,y=0):
    x1,y1,x2,y2=box
    v=img[y1+y:y2+y,x1+x:x2+x]
    if v.shape[:2]!=(y2-y1,x2-x1):raise ValueError("Invalid coordinates")
    return v.astype(float)


def yprime(rgb):
    return rgb[...,0]*.2126+rgb[...,1]*.7152+rgb[...,2]*.0722


def grad(img,box,x,y):
    a=yprime(patch(img,box,x,y))
    return np.concatenate([(a[1:-1,2:]-a[1:-1,:-2]).ravel(),(a[2:,1:-1]-a[:-2,1:-1]).ravel()])


def align(ref,img,box,dy):
    v=grad(ref,box,0,0)
    data=[]
    for x,y in product(range(-3,4),range(dy-4,dy+5)):
        u=grad(img,box,x,y)
        s=(v*u).sum()/np.sqrt((u*u).sum()*(v*v).sum())
        data.append([float(s),x,y])
    best,second=sorted(data,reverse=True)[:2]
    return [*best[1:],round(best[0],5),round(second[0],5)]


def stats(im,box,delta,x=0,y=0):
    p=patch(im,box,x,delta+y)
    l=yprime(p)
    r,g,b=p.transpose(2,0,1)
    c=np.ptp(p,axis=-1)
    def slope(d):
        dv=np.abs(l[4:-4,4+d:l.shape[1]-4+d]-l[4:-4,4:-4])
        dh=np.abs(l[4+d:l.shape[0]-4+d,4:-4]-l[4:-4,4:-4])
        return .5*(dv.mean()+dh.mean())
    one,four=slope(1),slope(4)
    green=g-.5*(r+b)
    separation=.5*abs(r-b)
    extra=c-green-separation
    if np.any(extra < -1e-9):
        raise ValueError("Channel decomposition failed")
    return np.array([l.mean(),c.mean(),(b-r).mean(),green.mean(),
                     np.ptp(np.percentile(l,[10,90])),one,four,one/four,
                     100*((p>=253)|(p<=2)).any(axis=2).mean(),
                     separation.mean(),extra.mean(),100*(g>=np.maximum(r,b)).mean(),
                     100*(b<=r).mean(),r.mean(),g.mean(),b.mean()])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    images={f["figure"]:fetch(f) for f in SOURCE["images"]}
    offset={f["figure"]:f["dy"] for f in SOURCE["images"]}
    pairs=[(7,8),(8,9),(9,10),(7,10)]
    results={"geometry":{},"regions":{}}
    for k in [8,9,10]:
        results["geometry"][str(k)]={name:align(images[7],images[k],box,offset[k])
                                      for name,box in SOURCE["anchors"].items()}
    for name,box in SOURCE["regions"].items():
        if box[1]-2<121 or box[3]+2>248:raise ValueError("Box near overlay")
        def sample(k,x,y):
            return stats(images[k],box,offset[k],x,y)
        base={k:sample(k,0,0) for k in images}
        out={"state":{str(k):np.round(v,4).tolist() for k,v in base.items()}}
        for f,g in pairs:
            def span(sync):
                t=2 if sync else 1
                d=np.stack([sample(g,x,y)-(sample(f,x,y) if sync else base[f])
                            for x,y in product((-t,0,t),repeat=2)])
                return np.round([d.min(axis=0),d.max(axis=0)],4).tolist()
            out[f"{f}→{g}"]={"change":np.round(base[g]-base[f],4).tolist(),
                               "move":span(True),"offset":span(False)}
        results["regions"][name]=out
    if args.check:
        if results!=json.loads((HERE/"readings.json").read_text(encoding="utf8")):
            raise ValueError("Check source bytes and RGB decoder")
        print("All four JPEGs and seven regions match.")
    else:
        print(json.dumps(results,ensure_ascii=False,separators=(",",":"),allow_nan=False))


if __name__=="__main__":main()
