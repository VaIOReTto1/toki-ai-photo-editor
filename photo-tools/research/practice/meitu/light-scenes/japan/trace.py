"""Analyze intermediate published previews of two scenes without changing any images."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from review_sources import get_frame, read, tools, match
sys.path.insert(0,str(HERE.parent/'video'))
from measure_texture import features, FIELDS, rounded


def per_box(ar, rect):
    x,y,r,b = rect
    readings = features(ar, (x,y,r-x,b-y))
    stats = tools.measure(ar, rect)
    assert abs(stats["y"]-readings[0,0])<=0.0051
    return {"rgb":stats["rgb"], "middle":rounded(readings[0]),
            "low":rounded(readings.min(axis=0)), "high":rounded(readings.max(axis=0))}


def scan(directory, src):
    result={}
    series = src['series']
    for i,item in enumerate(series):
        rgb=get_frame(directory, item)
        if not i:
            baseline=rgb
        result[item['id']]={
            "anchors": match([baseline,rgb],src['landmarks']) if i else [],
            "regions": {n:per_box(rgb,b) for n,b in src["regions"].items()}
        }
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dir",type=Path)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    results={"fields":FIELDS}
    for src in read("japan","paths"):
        results[src["id"]]=scan(args.dir,src)
    if args.check:
        if results!=read("japan","trace"):
            raise ValueError("Intermediate files or readings differ")
        print("四段过程复核一致。")
        return
    print("{\n" + ",\n".join('  "' + k + '":' + json.dumps(v, ensure_ascii=False, separators=(',', ':'))
                               for k,v in results.items()) + "\n}")


if __name__=="__main__":
    main()
