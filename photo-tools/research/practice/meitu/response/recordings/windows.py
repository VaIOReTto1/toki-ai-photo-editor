#!/usr/bin/env python3
"""Analyze additional same-reading intervals without promoting them to independent trials."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from statistics import median
from measure import HERE, measure


def units(v):
    r, g, b, y, c, _ = v
    return y, c, r-b, g-(r+b)*.5


def report(key, source, path, extra):
    groups = [g for g in extra if g["key"] == key]
    if not groups:
        return []
    cfg = deepcopy(source)
    cfg["checks"] = []
    for g in groups:
        s = cfg["steps"][g["step"]-1]
        assert s["control"] == g["control"]
        first, last = g["first"], g["last"]
        assert last >= first and (last-first)*5 >= cfg["fps"]
        assert len(set(g["frames"])) >= 3 and min(g["frames"]) >= first and max(g["frames"]) <= last
        assert (max(g["frames"])-min(g["frames"]))*5 >= cfg["fps"]
        for n in range(first,last+1):
            if n in dict(s["path"]):
                assert dict(s["path"])[n] == g["value"], (key, n, g)
        s.setdefault("windows", []).append([g["value"], list(range(first,last+1))])
    cfg["steps"] = [s for s in cfg["steps"] if s.get("windows")]
    data = measure(path.resolve(), cfg)
    out = []
    for g in groups:
        spec = source["steps"][g["step"]-1]
        base = spec["path"][0][0]
        first, last = g["first"], g["last"]
        result = {"step":g["step"], "value":g["value"], "interval":[first,last], "base":base, "regions":{}}
        for k in source["regions"]:
            ref = units(data[base][k])
            trajectory = [[a-b for a,b in zip(units(data[f][k]), ref)] for f in range(first,last+1)]
            # all decoded frames, including the first frame. Min/max are ranges, NOT confidence intervals.
            def describe(x):
                return [round(v,2) for v in (median(x), min(x), max(x), x[-1])]
            result["regions"][k] = [describe(x) for x in zip(*trajectory)]
        out.append(result)
    return out


def main():
    sources = json.loads((HERE/"panels.json").read_text(encoding="utf-8"))
    extra = json.loads((HERE/"windows.json").read_text(encoding="utf-8"))
    p = argparse.ArgumentParser(description=__doc__)
    for key in sources:
        p.add_argument("--"+key, type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    if not any(getattr(a,k) for k in sources):
        p.error("Provide local files for the selected recording(s)")
    results = {k:report(k,s,getattr(a,k),extra) for k,s in sources.items() if getattr(a,k)}
    if a.check:
        old = json.loads((HERE/"window-results.json").read_text(encoding="utf-8"))
        for k,values in results.items():
            if old[k]!=values:
                raise ValueError("Window differs in "+k)
            print(k, len(values), "matched")
    else:
        print(json.dumps(results,ensure_ascii=False,separators=(",",":")))


if __name__=="__main__":
    main()
