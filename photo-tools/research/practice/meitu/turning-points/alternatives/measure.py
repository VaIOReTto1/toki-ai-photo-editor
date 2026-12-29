"""Compare two published alternative looks, neither one is the original."""
from pathlib import Path
import sys
import argparse
import json
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from landmarks import align
sys.path.insert(0, str(HERE.parents[1] / "light-scenes"))
from review_sources import get_frame, tools
sys.path.insert(0, str(HERE.parents[1] / "light-scenes" / "video"))
from measure_texture import features, SHIFTS, rounded, FIELDS
SRC = json.loads((HERE / 'sources.json').read_text(encoding="utf-8"))


def read(folder):
    a,b = (get_frame(folder, SRC['frames'][str(n)]) for n in [3,5])
    ref = [1,1,*SRC['center']]
    pos = align(a @ tools.WEIGHTS,b @ tools.WEIGHTS,SRC,ref,SRC["transformStart"],
                [.043,.043,13.,13.])
    return a,b,pos


def area(im, box, transform):
    mat = np.asarray(box).reshape(2,2)-SRC["center"]
    p = np.rint(mat*transform[:2]+transform[2:]).astype(int)
    x,y = p[0]
    w,h = p[1]-p[0]
    assert x>2 and y>2 and x+w+2<im.shape[1] and y+h+2<im.shape[0]
    native = features(im, [x,y,w,h])
    rb = []
    for i,j in SHIFTS:
        patch = im[y+j:y+j+h,x+i:x+i+w].astype(float)
        rb.append((patch[...,0]-patch[...,2]).mean())
    data = np.column_stack([native,rb])
    return {"box":p.ravel().tolist(),"middle":rounded(data[0]),
            "low":rounded(data.min(0)),"high":rounded(data.max(0))}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory', type=Path)
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    a,b,pos = read(args.directory)
    for p in SRC['anchorFit']+SRC['anchorTest']:
        u,v = (np.asarray(p)-SRC["center"])*pos["transform"][:2]+pos["transform"][2:]
        assert min(u,v,b.shape[0]-v,b.shape[1]-u)>26
    if min(pos["test"])<.80 or np.max(abs(np.array(pos["testNudge"])))>1:
        raise ValueError("Check geometry on unchanged objects")
    out = {"fields":FIELDS+["RminusB"], "position":pos,"regions":{}}
    for n,r in SRC["regions"].items():
        out["regions"][n] = [area(a,r,[1,1,*SRC["center"]]),area(b,r,pos['transform'])]
    if args.check:
        stored = json.loads((HERE / 'readings.json').read_text(encoding="utf-8"))
        if out != stored:
            raise ValueError("Different pixel/registration values")
        print("两个不同风格版本的定位与分区复核一致。")
    else:
        print(json.dumps(out, ensure_ascii=False, separators=(',', ':'), allow_nan=False))


if __name__=='__main__':
    main()
