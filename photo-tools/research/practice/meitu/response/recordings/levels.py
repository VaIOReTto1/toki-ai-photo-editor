#!/usr/bin/env python3
"""Observe response by fixed pre-operation Y' strata in the five silent mobile recordings."""
from copy import deepcopy
import argparse
import json
from pathlib import Path
import numpy as np
from analysis import WINDOW, check_stream, Y
from measure import HERE

BANDS = [0, 55, 110, 165, 220, 256]


def grouped_trials(key, source, windows):
    entries = []
    for index, step in enumerate(source['steps'], 1):
        if step['control'].startswith('HSL-') or step['control'] in ('锐化', '结构'):
            continue
        samples = [(v, frames, 'mid') for v,frames in step.get('windows', [])]
        for x in windows:
            if x["key"] == key and index == x['step']:
                if set(step["endSamples"]) & set(range(x['first'],x['last']+1)):
                    continue
                samples.append((x["value"], x["frames"], 'mid'))
        if step["lastReading"] == "held":
            samples.append((step['path'][-1][1], step['endSamples'], 'end'))
        for value, frames, code in sorted(samples, key=lambda t:t[1][0]):
            assert len(set(frames)) >= 3 and (max(frames)-min(frames))*5 >= source["fps"]
            entries.append((index, step["path"][0][0], value, frames, code))
    return entries


def collect(key, source, path, trials):
    cfg = deepcopy(source)
    frames = sorted({f for _,start,_,indices,_ in trials for f in [start,*indices]})
    cfg["steps"] = [{"path":[[n,0]]} for n in frames]
    x, y, w, h = WINDOW[key]
    # Sample the same positions throughout. Ignore the central loading zone of the blossom clip.
    rows, cols = np.mgrid[y+2:y+h-1:3, x+2:x+w-1:3]
    rows, cols = rows.ravel(), cols.ravel()
    if key == "blossom":
        keep = (cols < 332) | (cols >= 760)
        rows, cols = rows[keep], cols[keep]
    tiles = (cols // 24) + 1000 * (rows // 24)
    data = {}
    for n, im in check_stream(cfg, path):
        rgb = im[rows,cols].astype(np.float32)
        data[n] = np.stack((rgb@Y, np.ptp(rgb,axis=1),
                            rgb[:,0]-rgb[:,2],rgb[:,1]-.5*(rgb[:,0]+rgb[:,2])),axis=-1)
    return tiles, data


def observe(key, source, path, windows):
    trials = grouped_trials(key,source,windows)
    tiles, data = collect(key,source,path,trials)
    out = []
    for index, start, value, indices, kind in trials:
        before = data[start]
        record = dict(index=index, start=start, value=value, samples=indices, kind=kind)
        masks = [(before[:,0]>=a)&(before[:,0]<b) for a,b in zip(BANDS,BANDS[1:])]
        rows = []
        for mask in masks:
            n = int(mask.sum())
            n_tiles = int(np.sum(np.unique(tiles[mask],return_counts=True)[1] >= 10))
            # Decline to compare near-empty bands. No claim of independent pixel samples.
            if n<200 or n_tiles<8:
                rows.append([n,n_tiles,None])
                continue
            ref = before[mask]
            v = np.stack([data[j][mask] - ref for j in indices])
            avg = v.mean(axis=1)
            q = np.median(avg,axis=0)
            spread = np.ptp(avg,axis=0)
            result = [ref[:,0].mean(),*q,*spread,*np.percentile(v[-1,:,0],[10,50,90])]
            rows.append([n,n_tiles,np.asarray(result).round(2).tolist()])
        record['groups'] = rows
        out.append(record)
    return out


def main():
    sources = json.loads((HERE/"panels.json").read_text(encoding="utf-8"))
    windows = json.loads((HERE/"windows.json").read_text(encoding="utf-8"))
    p = argparse.ArgumentParser(description=__doc__)
    for key in sources:
        p.add_argument("--"+key, type=Path)
    p.add_argument("--check",action="store_true")
    a = p.parse_args()
    if not any(getattr(a,k) for k in sources):
        p.error("Provide local silent clips")
    results={k:observe(k,s,getattr(a,k).resolve(),windows)
             for k,s in sources.items() if getattr(a,k)}
    if a.check:
        old = json.loads((HERE/"levels.json").read_text(encoding="utf-8"))
        for k,items in results.items():
            if old[k]!=items:
                raise ValueError("Luminance response differs in "+k)
            print(k,len(items),"matches")
    else:
        print(json.dumps(results, ensure_ascii=False, separators=(",",":")))


if __name__=='__main__':
    main()
