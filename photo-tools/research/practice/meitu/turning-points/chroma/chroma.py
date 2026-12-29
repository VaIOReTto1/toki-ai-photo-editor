#!/usr/bin/env python3
"""Read-only local silent-tutorial measurements. Uses recordings/measure.py to verify streams."""
import argparse
import importlib.util
import json
from itertools import product
from pathlib import Path
import subprocess

import numpy as np

HERE = Path(__file__).resolve().parent
PAD = 4
# Regions are the original, previously identified rectangles in panels.json.
CASES = {
    "flower": {
        "regions": ["white", "orchid", "bud"],
        "steps": [4, 5, 6, 7],
        "extra": {"split19": (5, 19)},
        "study": {"temp": ("4a", "4b"), "split19": ("5a", "split19"),
                  "split55short": ("5a", "5b"), "blueH": ("6a", "6b"), "blueS": ("7a", "7b")},
        "handover": [(404, 428), (492, 524), (616, 648), (672, 688), (716, 728)],
        "tiles": {"temp": ["white", "orchid", "bud"], "blueS": ["white", "orchid"]},
    },
    "blossom": {
        "regions": ["petal", "palm", "nail", "sky"],
        "steps": [3, 4, 5],
        "study": {"temp": ("3a", "3b"), "yellowH": ("4a", "4b"),
                  "yellowS": ("5a", "5b"), "yellowHS": ("4a", "5b")},
        "handover": [(196, 212), (235, 257), (276, 282), (302, 311)],
        "tiles": {"temp": ["petal", "palm", "nail", "sky"],
                  "yellowH": ["petal", "palm", "nail"],
                  "yellowS": ["palm", "nail"], "yellowHS": ["petal", "palm", "nail"]},
    },
    "sunset": {
        "regions": ["sky", "roof"],
        "steps": [3, 4],
        "study": {"high": ("3a", "3b"), "temp": ("4a", "4b")},
        "handover": [(454, 490), (547, 628), (694, 723)],
        "tiles": {"high": ["sky"], "temp": ["sky", "roof"]},
    },
}

# D65, IEC sRGB primaries. White point equals the row sums (Y differs from 1 by 1e-7).
MATRIX = np.array([[.4124564, .3575761, .1804375],
                   [.2126729, .7151522, .0721750],
                   [.0193339, .1191920, .9503041]])
WHITE = MATRIX.sum(axis=1)
HALF = ((50 + 16) / 116) ** 3


def curve(t):
    q = 6 / 29
    return np.where(t > q**3, np.cbrt(t), t / (3*q*q) + 4/29)


def features(rgb, transfer="sRGB"):
    x = np.asarray(rgb, dtype=np.float64) / 255
    if transfer == "sRGB":
        lin = np.where(x <= .04045, x/12.92, ((x + .055)/1.055)**2.4)
    elif transfer == "709":
        lin = np.where(x < .081, x/4.5, ((x + .099)/1.099)**(1/.45))
    elif transfer == "gamma22":
        lin = x**2.2
    else:
        raise ValueError(transfer)
    t = (lin @ MATRIX.T) / WHITE
    fx, fy, fz = np.moveaxis(curve(t), -1, 0)
    L, a, b = 116*fy - 16, 500*(fx - fy), 200*(fy - fz)
    # Only dimensionless ratios; no transformed image is created.
    scale = np.divide(HALF, t[..., 1], out=np.zeros_like(L), where=t[..., 1] > 0)
    u, v, w = np.moveaxis(curve(t * scale[..., None]), -1, 0)
    A, B = 500*(u-v), 200*(v-w)
    return np.stack((L, a, b, np.hypot(a,b), A, B, np.hypot(A,B)), axis=-1)


def differences(x, y):
    # For each pair at the same lightness, dA²+dB²=dC²+dH² exactly.
    d = y - x
    p, q = x[..., 4:6], y[..., 4:6]
    cross = p[..., 0]*q[..., 1] - p[..., 1]*q[..., 0]
    dh = np.arctan2(cross, np.sum(p*q, axis=-1))
    chord = 2*np.sqrt(x[..., 6]*y[..., 6])*np.sin(dh/2)
    if not np.allclose(np.sum(d[..., 4:6]**2, axis=-1), d[..., 6]**2 + chord**2, atol=1e-8):
        raise ArithmeticError("Chromatic decomposition failed")
    return np.concatenate([d, chord[...,None], np.degrees(dh)[...,None]], axis=-1)


def geometry(x, y, threshold=8):
    return ((np.minimum(x[..., 0], y[..., 0]) >= threshold)
            & (np.maximum(x[..., 0], y[..., 0]) <= 100-threshold)
            & (np.minimum(x[..., 3], y[..., 3]) >= threshold))


def clean(data):
    """Rounded numeric JSON, never NaNs."""
    return np.round(np.asarray(data, dtype=float), 3).tolist()


def sensitive(x, y):
    """Main three reported coordinates plus normalized radial and angular differences."""
    return differences(x, y)[..., [0, 1, 2, 3, 6, 7]]


def subset(img, x=0, y=0):
    return img[PAD+y:y-PAD, PAD+x:x-PAD]


def cells(img, edge, x=0, y=0):
    a = subset(img, x, y)
    h,w = a.shape[:2]
    sy, sx = (h%edge)//2, (w%edge)//2
    return a[sy:sy+h//edge*edge, sx:sx+w//edge*edge].reshape(h//edge, edge, w//edge, edge, 3)


def series(images, frames, x=0, y=0, edge=0):
    if edge:
        patches = np.stack([cells(images[f], edge, x, y) for f in frames])
        rgb = np.median(np.mean(patches, axis=(2,4)), axis=0).reshape(-1,3)
        clipped = ((patches <= 2)|(patches >= 253)).any(axis=(0,2,4,5)).reshape(-1)
        return rgb, clipped
    return np.stack([subset(images[f], x, y).mean(axis=(0,1)) for f in frames])


def pct(mask):
    return float(100*np.mean(mask))


def tile_result(images, start, end, n):
    a, ca = series(images,start,edge=n)
    b, cb = series(images,end,edge=n)
    x, y = features(a), features(b)
    d = differences(x,y)
    ok = geometry(x,y)
    unclipped = ~(ca|cb)
    med = lambda v: np.median(v, axis=0)
    def group(mask):
        if not mask.any():
            return [0]
        z = d[mask]
        return [int(mask.sum()), *clean(med(z[:,[0,1,2,3,6,7]])),
                clean(pct(abs(z[:,7]) > abs(z[:,6]))),
                clean(pct(z[:,2]<0)), clean(pct(z[:,1]>0))]
    near = (x[:,3] <= 4) & (x[:,0]>=8) & (x[:,0]<=92)
    group_stats = {
        "n":len(a), "usable_5_8_12":[int(geometry(x,y,k).sum()) for k in [5,8,12]],
        "noEdge":int(unclipped.sum()), "good":group(ok), "goodNoEdge":group(ok & unclipped),
        "all":clean(med(d[:,:4])), "near":[int(near.sum())]}
    if near.any():
        group_stats["near"] += [*clean(med(x[near,2:4])), *clean(med(y[near,2:4])),
                                int((y[near,2]<-3).sum()), int((y[near,3]>x[near,3]).sum())]
    return group_stats


def angle_bound(rgb):
    """Small deterministic sensitivity test on the three reported means only."""
    q = rgb + np.array(list(product((-1, 0, 1), repeat=3)))
    q = q[((q >= 0) & (q <= 255)).all(axis=1)]
    tested = features(q)
    center = features(rgb)
    if center[3] < 1e-8 or np.min(tested[:, 3]) < 1e-8:
        return None
    turns = np.arctan2(center[1]*tested[:,2] - center[2]*tested[:,1],
                       center[1]*tested[:,1] + center[2]*tested[:,2])
    return clean(np.max(np.abs(np.degrees(turns))))


def strata(images, start, end):
    """Starting-color groups for the pale flower; no filtering by final color."""
    def test(n=8, ix=0, iy=0, dx=0, dy=0, margin=4, curve="sRGB"):
        s,_ = series(images,start,ix,iy,n)
        e,_ = series(images,end,ix+dx,iy+dy,n)
        x,y = features(s,curve),features(e,curve)
        origin = (x[:,0]>=8) & (x[:,0]<=92)
        m = x[:,3] <= margin
        masks = [origin & m, origin & ~m & (x[:,2]>=6), origin & ~m & (x[:,2]<=-6)]
        rows=[]
        for mask in masks:
            if not mask.any():
                rows.append([0])
                continue
            before,after = x[mask],y[mask]
            d = after - before
            ref = np.median(before[:,[2,3]], axis=0)
            last = np.median(after[:,[2,3]], axis=0)
            row = [len(d), *clean(ref), *clean(last), *clean(np.median(d[:,[0,2,3,6]],axis=0)),
                   int(np.sum(d[:,3]>0)), int(np.sum(after[:,2]<-3))]
            rows.append(row)
        return rows

    def bounds(common):
        shifts = [-3,0,3] if common else [-1,0,1]
        trials=[test(ix=x,iy=y) if common else test(dx=x,dy=y)
                for x,y in product(shifts,repeat=2)]
        return [[[min(vals),max(vals)] for vals in zip(*group)] for group in zip(*trials)]

    return {"sizes":{str(n):test(n=n) for n in (6,8,10)},
            "near3":test(margin=3)[0], "near5":test(margin=5)[0],
            "move":bounds(True), "offset":bounds(False),
            "transfer":{key:test(curve=key) for key in ("709","gamma22")}}


def report(images, start, end, tiled):
    a,b = (series(images, f) for f in (start,end))
    pre, post = np.median(a, axis=0), np.median(b,axis=0)
    x,y = features(pre), features(post)
    d = differences(x,y)
    valid = bool(geometry(x,y))
    def pair_rgb(sample):
        return np.stack([np.median(series(images, sample, i, j), axis=0)
                         for i,j in product((-3,0,3),repeat=2)])
    def span(values):
        return clean([values.min(axis=0),values.max(axis=0)])
    common = sensitive(features(pair_rgb(start)),features(pair_rgb(end)))
    offset = sensitive(x,features(np.stack([
        np.median(series(images, end, i, j),axis=0) for i,j in product((-1,0,1),repeat=2)])))
    vary = np.stack([sensitive(features(u),features(v)) for u,v in product(a,b)])
    def same(frames):
        f=features(frames)
        return np.max(abs(sensitive(f[:,None],f[None,:])),axis=(0,1))
    drift = np.maximum(same(a),same(b))
    def clip(frames):
        samples = np.stack([subset(images[f]) for f in frames])
        return pct(np.any((samples <= 2)|(samples >= 253),axis=(0,3)))
    row = {"rgb":clean([pre,post]), "edgePercent":clean([clip(start),clip(end)]),
           "lab":clean([x[:4],y[:4]]),"delta":clean(d[:4]), "usable":valid,
           "drift":clean(drift),"move":span(common),"offset":span(offset),"times":span(vary),
           "transfer":{t:clean(sensitive(features(pre,t),features(post,t))) for t in ("709","gamma22")}}
    row["angleSensitivity"]=[angle_bound(pre),angle_bound(post)]
    if min(x[0],y[0])>=8 and max(x[0],y[0])<=92:
        row["fixed"]=clean([x[4:],y[4:]])
        row["fixedDelta"]=clean(d[4:7])
    if valid:
        row["hue"]=clean(d[7:9])
    else:
        # Never report a direction near gray, black or white as meaningful.
        for k in ("drift","move","offset","times","transfer"):
            obj=row[k]
            def trim(v): return v[:4]
            if isinstance(obj,dict):row[k] = {name:trim(v) for name,v in obj.items()}
            elif k=="drift": row[k] = trim(obj)
            else: row[k]=list(map(trim,obj))
    if tiled:
        row["blocks"]={str(n):tile_result(images,start,end,n) for n in (6,8,10)}
    return row


def samples(plan, key, meta, windows):
    names = {}
    for i in plan["steps"]:
        s=meta["steps"][i-1]
        for tag, side in (("a","startSamples"),("b","endSamples")):
            names[f"{i}{tag}"]=s[side]
    for tag,(i,v) in plan.get("extra",{}).items():
        [w]=[r for r in windows if r["key"]==key and r["step"]==i and r["value"]==v]
        names[tag]=w["frames"]
    return names


def decode(reader, path, source, ids, boxes):
    reader.verify_video(path, source)
    w,h=source["size"]
    metadata=json.loads(reader.command(
        "ffprobe","-v","error","-protocol_whitelist","file,pipe","-show_entries",
        "stream=pix_fmt,color_space,color_primaries,color_transfer,color_range","-of","json",
        str(path)))["streams"][0]
    out={k:{} for k in boxes}
    args=["ffmpeg","-nostdin","-v","error","-threads","2","-filter_threads","1",
          "-protocol_whitelist","file,pipe","-i",str(path),"-map","0:v:0","-an",
          "-vf","select="+reader.selection(ids),"-fps_mode","passthrough",
          "-pix_fmt","rgb24","-f","rawvideo","pipe:1"]
    with subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE) as process:
        for f in ids:
            frame=np.frombuffer(process.stdout.read(w*h*3),dtype=np.uint8).reshape(h,w,3)
            for region,(x,y,sx,sy) in boxes.items():
                p=frame[y-PAD:y+sy+PAD,x-PAD:x+sx+PAD]
                if p.shape!=(sy+2*PAD,sx+2*PAD,3):
                    raise ValueError("Unexpected box")
                out[region][f]=p.copy()
        if process.stdout.read(1) or process.wait()!=0:
            raise RuntimeError("Unexpected decoder output")
    return metadata,out


def analyze(reader, path, key, source, windows):
    plan=CASES[key]
    regs={name:source["regions"][name] for name in plan["regions"]}
    dat=samples(plan,key,source,windows)
    flow=plan["handover"]
    ids=sorted({f for v in dat.values() for f in v} | {f for pair in flow for f in pair})
    metadata,frames=decode(reader,path,source,ids,regs)
    data={"stream":source["videoSha256"],"tags":metadata,"boxes":regs,"samples":dat}
    data["pairs"]=pairs={}
    for label,(first,last) in plan["study"].items():
        item=pairs[label]={"samples":[first,last],"areas":{}}
        for reg,images in frames.items():
            item["areas"][reg]=report(images,dat[first],dat[last],
                                      reg in plan["tiles"].get(label,()))
    if key == "flower":
        data["paleGroups"]=strata(frames["white"],dat["4a"],dat["4b"])
    data["checks"]={}
    for a,b in flow:
        out={}
        for name,images in frames.items():
            x,y=features(series(images,[a,b]))
            d=sensitive(x,y)
            out[name]=clean(d if geometry(x,y) else d[:4])
        data["checks"][f"{a}→{b}"]=out
    return data


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--recordings",type=Path,required=True,help="Original response/recordings directory")
    for name in CASES:
        p.add_argument("--"+name,type=Path)
    p.add_argument("--check",action="store_true")
    opts=p.parse_args()
    folder=opts.recordings.resolve()
    spec=importlib.util.spec_from_file_location("recording_measure",folder/"measure.py")
    reader=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    panels=json.loads((folder/"panels.json").read_text(encoding="utf-8"))
    windows=json.loads((folder/"windows.json").read_text(encoding="utf-8"))
    results={key:analyze(reader,getattr(opts,key).resolve(),key,panels[key],windows)
             for key in CASES if getattr(opts,key)}
    if not results:
        p.error("Provide at least one local silent recording")
    if opts.check:
        archived=json.loads((HERE/"readings.json").read_text(encoding="utf-8"))
        for name,data in results.items():
            if data != archived[name]:
                raise ValueError(name+" differs; check video, decoder and metadata")
            print(name, "matches", len(data["pairs"]), "comparisons")
    else:
        print(json.dumps(results, ensure_ascii=False, separators=(",",":"),allow_nan=False))


if __name__=="__main__":
    main()
