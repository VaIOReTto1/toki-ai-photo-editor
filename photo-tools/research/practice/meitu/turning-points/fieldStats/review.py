#!/usr/bin/env python3
"""Recompute travel-scene aggregates from the existing FiveK study table only.
Python 3.9+, standard library, no network, image decoding, or model calls.
Run with python3 -B review.py /path/to/paired.csv; output goes beside this file.
"""
import csv
import math
import argparse
import hashlib
import io
from bisect import bisect_left, bisect_right
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
SHA = "9bcf10714514c99b47eaeee451453922bac8123cb39205fbb36eee263acb5579"
NUMBERS = "p05 p50 p95 bright white d_mean d_p50 d_p95 d_low d_mid d_high d_white corr".split()
LABELS = "scene subject time flash family topic keywords".split()
WATER = set("海边 浪花 礁石海岸 海岛 湖泊 镜面倒影 河流 溪水 瀑布 湿地 城市水岸".split())
STREET = set("街角 商业街 老巷 雨夜街景 夜市霓虹 街头市集 居民街区 城市交通".split())
SUBJECTS = {"nature","man_made","people","animals","abstract"}
BASE = ("p05","p50","p95")
DELTAS = ("d_low","d_p50","d_high","d_p95")
MARGINS = {"median":(None, 5, None), "three":(8,5,12), "strict":(4,3,8)}


def read(source):
    assert hashlib.sha256(source.read_bytes()).hexdigest()==SHA
    result = []
    with source.open(encoding="utf-8-sig", newline="") as fp:
        for raw in csv.DictReader(fp):
            if raw["usable"] != "True":
                continue
            r = SimpleNamespace(**{k:float(raw[k]) for k in NUMBERS},
                                **{k:raw[k] for k in LABELS})
            assert all(math.isfinite(getattr(r,k)) for k in NUMBERS)
            assert 0 <= r.p05 <= r.p50 <= r.p95 <= 255.001
            r.out = r.scene == "outdoor"
            r.inside = r.scene == "indoor"
            r.water = r.out and r.topic in WATER
            r.street = r.out and r.topic in STREET
            r.land = r.out and r.subject == "nature" and r.family == "风光"
            r.tagwater = r.out and bool(set(r.keywords.split("|")) & {"water","ocean"})
            r.nature = r.out and r.subject == "nature"
            r.made = r.out and r.subject == "man_made"
            r.afterwhite = round(r.white + r.d_white, 3)
            result.append(r)
    assert len(result) == 5000
    return result


def q(x,p=0.5):
    if not x: return ""
    a = sorted(x)
    pos = p * (len(a) - 1)
    k = math.floor(pos)
    return round(a[k] + (a[math.ceil(pos)] - a[k]) * (pos-k), 3)


def group_lists(rows):
    return {
        "all":rows,
        "water_tag":[r for r in rows if r.tagwater],
        "water_candidate":[r for r in rows if r.water],
        "street_candidate":[r for r in rows if r.street],
        "nature_outdoor":[r for r in rows if r.nature],
        "land_candidate":[r for r in rows if r.land],
        "manmade_outdoor":[r for r in rows if r.made],
        "indoor":[r for r in rows if r.inside],
        **{t:[r for r in rows if r.time==t] for t in ("day","dusk","night")},
    }


def comparisons(rows):
    # Flash must have an explicit zero. Keep only known subjects for exact-subject sets.
    day = [r for r in rows if r.time=="day" and r.flash=="0"]
    outside = [r for r in rows if r.out and r.flash=="0" and r.subject in SUBJECTS]
    control = [r for r in outside if r.time=="day"]
    groups = group_lists(day)
    for t in ("night","dusk"):
        yield t+"_day", [r for r in outside if r.time==t], control, True
    yield "indoor_outdoor", [r for r in day if r.inside and r.subject in SUBJECTS], control, True
    yield "nature_manmade", groups["nature_outdoor"], groups["manmade_outdoor"], False
    yield "water_street", groups["water_candidate"], groups["street_candidate"], False
    yield "land_street", groups["land_candidate"], groups["street_candidate"], False
    yield "water_land", [r for r in groups["water_candidate"] if r.nature], groups["land_candidate"], True
    yield "street_other_made", [r for r in day if r.street and r.made], [r for r in day if r.made and not r.street], True


def match(left,right,exact,limits,keys=BASE):
    """One-to-one greedy matching, no reuse. Extra covariates are always explicit."""
    assert len(keys)==len(limits)
    controls = sorted(range(len(right)), key=lambda j:right[j].p50)
    med = [right[j].p50 for j in controls]
    choices=[]
    for i,x in enumerate(left):
        options=[]
        lo = bisect_left(med,x.p50-limits[1]-1e-8)
        hi = bisect_right(med,x.p50+limits[1]+1e-8)
        for j in controls[lo:hi]:
            y=right[j]
            if exact and y.subject!=x.subject: continue
            score=0.
            for k,cut in zip(keys,limits):
                if cut is None: continue
                diff = abs(getattr(x,k)-getattr(y,k))
                if diff>cut+1e-8: break
                score+=(diff/cut)**2
            else:
                options.append((score,j))
        if options:
            options.sort()
            choices.append((len(options), options[0][0], i, options))
    choices.sort()
    used=set()
    pairs=[]
    for _,_,i,options in choices:
        for _,j in options:
            if j not in used:
                used.add(j)
                pairs.append((left[i],right[j]))
                break
    assert len(used)==len(pairs)
    return pairs, len(choices)


def paired_rows(rows):
    for comparison,l,r,exact in comparisons(rows):
        by_frame = {f:match(l,r,exact,limits) for f,limits in MARGINS.items()}
        shared = set.intersection(*({id(x) for x,y in by_frame[f][0]} for f in ("median","three")))
        for f in ("median","three"):
            pairs,n_possible = by_frame[f]
            by_frame[f+"_common"] = ([p for p in pairs if id(p[0]) in shared],n_possible)
        for frame,(pairs,possible) in by_frame.items():
            limits=MARGINS[frame.split("_")[0]]
            out=dict(comparison=comparison,frame=frame,exact_subject=int(exact),
                     left=len(l),right=len(r),left_with_support=possible,n=len(pairs))
            for k,cut in zip(BASE,limits):
                diffs=[abs(getattr(a,k)-getattr(b,k)) for a,b in pairs]
                out[k+"_abs_med"]=q(diffs)
                out[k+"_abs_max"]=max([round(d,3) for d in diffs],default="")
                if cut is not None and pairs: assert max(diffs)<=cut+1e-8
            for k in DELTAS:
                diffs=[round(getattr(a,k)-getattr(b,k),3) for a,b in pairs]
                out[k+"_q25"]=q(diffs,0.25)
                out[k+"_med"]=q(diffs)
                out[k+"_q75"]=q(diffs,0.75)
                out[k+"_gt5"]=sum(d>5 for d in diffs)
                out[k+"_ltm5"]=sum(d< -5 for d in diffs)
            for k in ("d_low","d_high"):
                out[k+"_opposite5"]=sum(min(getattr(a,k),getattr(b,k))< -5 and
                                        max(getattr(a,k),getattr(b,k))>5 for a,b in pairs)
            yield out


def profile(rows):
    """Nested counts. A low near-white gain does not certify detail retention."""
    return dict(n=len(rows),
                p50_up=sum(r.d_p50>5 for r in rows),
                all3_up=sum(min(r.d_low,r.d_mid,r.d_high)>5 for r in rows),
                low_down=sum(r.d_low< -5 for r in rows),
                low_up=sum(r.d_low>5 for r in rows),
                high_up=sum(r.d_high>5 for r in rows),
                high_down=sum(r.d_high< -5 for r in rows),
                p95_up=sum(r.d_p95>5 for r in rows),
                p95_down=sum(r.d_p95< -5 for r in rows),
                p95_down_high_up=sum(r.d_p95< -5 and r.d_high>5 for r in rows),
                low_down_high_up=sum(r.d_low< -5 and r.d_high>5 for r in rows),
                high_lags_p50=sum(round(r.d_high-r.d_p50,3)< -5 for r in rows),
                p95_lags_p50=sum(round(r.d_p95-r.d_p50,3)< -5 for r in rows),
                white_gt0=sum(r.d_white>0 for r in rows),
                white_gt05=sum(r.d_white>0.5 for r in rows),
                white_gt1=sum(r.d_white>1 for r in rows),
                white_gt2=sum(r.d_white>2 for r in rows),
                white_gt1_high_not_up=sum(r.d_white>1 and r.d_high<=5 for r in rows),
                final_white_lt5=sum(r.afterwhite<4.995 for r in rows),
                **{k+"_med":q([getattr(r,k) for r in rows])
                   for k in ("p05","p50","p95","d_low","d_mid","d_high","d_p50","d_p95","d_white")})


def scene_rows(rows):
    for g,part in group_lists(rows).items():
        for subset,sel in (("all",part),("p50_up",[r for r in part if r.d_p50>5])):
            yield dict(group=g,subset=subset,**profile(sel))


def lift_rows(rows):
    bands={"all":lambda r: True,
           "le130":lambda r: r.p95<=130,
           "130_170":lambda r: 130<r.p95<=170,
           "170_206":lambda r: 170<r.p95<=206,
           "206_247":lambda r: 206<r.p95<=247,
           "gt247":lambda r: r.p95>247,
           "gt206":lambda r:r.p95>206}
    selectors={"p50_gt5":lambda r:r.d_p50>5, "p50_gt10":lambda r:r.d_p50>10,
               "mean_gt5":lambda r:r.d_mean>5,
               "three_gt5":lambda r:min(r.d_low,r.d_mid,r.d_high)>5}
    for method,is_up in selectors.items():
        for band,admit in bands.items():
            yield dict(lift=method,start_p95=band,**profile([r for r in rows if is_up(r) and admit(r)]))


def bounds_rows(rows):
    # Purely algebraic checks for Y' = clip(Y + delta,0,255).
    # Strict margins exceed cumulative 0.001-level CSV rounding.
    for test,delta,band in (
        ("p95_base",5,0.01), ("p95_lift10",10,0.01), ("p95_buffer2",5,2),
        ("bright_area",41,0.01)):
        if test.startswith("p95"):
            pool = [r for r in rows if r.d_p50>delta and r.p95<=247-band and r.p95+r.d_p50>247+band]
            bound = lambda r:5
        else:
            pool = [r for r in rows if r.d_p50>delta+band and r.bright>1+band]
            bound = lambda r:r.bright
        for stratum,sel in (("all",pool), ("three_gt5",[r for r in pool if min(r.d_low,r.d_mid,r.d_high)>5])):
            yield dict(test=test,subset=stratum,
                       below_bound=sum(r.afterwhite < bound(r)-0.005 for r in sel),
                       below_by_gt1=sum(r.afterwhite < bound(r)-1.005 for r in sel),
                       below_and_high_up=sum(r.afterwhite < bound(r)-0.005 and r.d_high>5 for r in sel),
                       below_and_white_gt1=sum(r.afterwhite < bound(r)-0.005 and r.d_white>1 for r in sel),
                       **profile(sel))


def variation_rows(rows):
    """Descriptive only: condition on observed change as well as the input."""
    pool = [r for r in rows if r.out and r.time=="day" and r.flash=="0" and r.subject in SUBJECTS]
    keys = BASE+("d_p50",)
    for split in (1,2,5):
        l=[r for i,r in enumerate(pool) if (i//split)%2==0]
        h=[r for i,r in enumerate(pool) if (i//split)%2==1]
        for level,limits in (("three_plus",(8,5,12,5)),("strict_plus",(4,3,8,3))):
            pairs,_=match(l,h,True,limits,keys)
            for sub,sel in (("all",pairs),("both_up",[(a,b) for a,b in pairs if min(a.d_p50,b.d_p50)>5])):
                stats=dict(split=split,level=level,subset=sub,left=len(l),right=len(h),n=len(sel))
                for k,cut in zip(keys,limits):
                    diffs=[round(abs(getattr(a,k)-getattr(b,k)),3) for a,b in sel]
                    assert max(diffs)<=cut
                    stats[k+"_abs_med"]=q(diffs)
                    stats[k+"_abs_max"]=max(diffs)
                for k in ("d_low","d_high","d_p95"):
                    diffs=[round(abs(getattr(a,k)-getattr(b,k)),3) for a,b in sel]
                    stats[k+"_abs_med"]=q(diffs)
                    for threshold in (5,10,15):
                        stats[k+f"_abs_gt{threshold}"]=sum(d>threshold for d in diffs)
                    stats[k+"_opposite5"]=sum(min(getattr(a,k),getattr(b,k))< -5 and
                                                max(getattr(a,k),getattr(b,k))>5 for a,b in sel)
                stats["either_abs_gt10"]=sum(max(round(abs(a.d_low-b.d_low),3),
                                                  round(abs(a.d_high-b.d_high),3))>10 for a,b in sel)
                yield stats


def lift_match_rows(rows):
    """Compare lifted and stable cases with similar inputs; not a causal estimate."""
    pool = [r for r in rows if r.out and r.time=="day" and r.flash=="0" and r.subject in SUBJECTS]
    keys=BASE+("white",)
    for band,threshold in (("all",-1),("gt170",170),("gt206",206)):
        left=[r for r in pool if abs(r.d_p50)<=5 and r.p95>threshold]
        right=[r for r in pool if r.d_p50>5 and r.p95>threshold]
        for level,limits in (("three_white",(8,5,12,0.5)),("strict_white",(4,3,8,0.25))):
            pairs,support=match(left,right,True,limits,keys)
            # Report lifted minus stable despite matching the rarer stable group first.
            stats=dict(band=band,level=level,stable=len(left),lifted=len(right),support=support,n=len(pairs))
            for k,cut in zip(keys,limits):
                d=[round(abs(getattr(a,k)-getattr(b,k)),3) for a,b in pairs]
                assert not d or max(d)<=cut
                stats[k+"_abs_med"]=q(d)
            for k in DELTAS+("d_white",):
                diffs=[round(getattr(b,k)-getattr(a,k),3) for a,b in pairs]
                cut=1 if k=="d_white" else 5
                stats[k+"_med"]=q(diffs)
                stats[k+"_higher"]=sum(d>cut for d in diffs)
                stats[k+"_lower"]=sum(d< -cut for d in diffs)
            for k in ("0.5","1","2"):
                stats["white_over_"+k+"_lifted"]=sum(b.d_white>float(k) for a,b in pairs)
                stats["white_over_"+k+"_stable"]=sum(a.d_white>float(k) for a,b in pairs)
            yield stats


def write(name,rows,check):
    rows=list(rows)
    with io.StringIO(newline="") as fp:
        writer=csv.DictWriter(fp,fieldnames=rows[0].keys(),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        buf=fp.getvalue().encode("utf-8")
    if check:
        assert (HERE/name).read_bytes()==buf, name
    else:
        (HERE/name).write_bytes(buf)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ledger",type=Path)
    ap.add_argument("--check",action="store_true")
    opt=ap.parse_args()
    rows=read(opt.ledger)
    assert sum(r.d_p50>5 for r in rows)==3993  # Legacy totals.txt
    assert [sum(r.time==t for r in rows) for t in ("day","dusk","night")]==[3294,210,129]
    assert sum(r.corr<0.8 for r in rows)==1
    write("scenes.csv", scene_rows(rows),opt.check)
    write("lift.csv", lift_rows(rows),opt.check)
    write("bounds.csv", bounds_rows(rows),opt.check)
    write("matched.csv", paired_rows(rows),opt.check)
    write("variation.csv", variation_rows(rows),opt.check)
    write("lift_matched.csv", lift_match_rows(rows),opt.check)
