"""Noncommercial research, aggregate statistics only.

Use an authorized local PPR10K thumbnail archive with the project ledger.
No network, image processing outputs, fitted parameters or individual records.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import csv
import hashlib
import json
import re
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parent
LEDGER = "941381b461b75e4d69c44b1e4a116f97a91876f2562a3bf3993e6d426b11a4fc"
CFG = {"base":(85,210,False),"wide":(100,200,False),"ends":(70,225,False),
       "inside":(85,210,True)}
# Columns are aggregate measurements computed in memory, never saved by image.
K = ("dHuman","dBack","low","high","any","all","inHuman","inBack","loIn","hiIn")


def source(root):
    ledger = root/'measured.csv'
    if hashlib.sha256(ledger.read_bytes()).hexdigest()!=LEDGER:
        raise ValueError("This study requires the measured.csv ledger cited in the report")
    rows=defaultdict(list)
    taken=set()
    with ledger.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            k = r["id"]
            assert re.fullmatch(r"[0-9]+_[0-9]+",k) and r['expert'] in ('a','b','c')
            assert k.split('_')[0]==r['group']
            p = (r['input_pix'],r['output_pix'])
            assert (p[0]==p[1])==(r['same_pixels']=='True')
            ok = r['compatible']=='True' and int(r['comparable'])==1
            used = r['used']=='True'
            if used:
                assert ok and p not in taken
                taken.add(p)
            rows[k].append((r["expert"],used,ok,p[0],p[1],
                           [float(r[q]) if r[q] else np.nan
                            for q in ('person','bg','human_pct','bg_pct','d_person','d_bg','d_mean','corr')]))
    assert len(rows)==11161 and len(taken)==31909
    assert all(len(g)==3 and len({r[0]for r in g})==3 and len({r[3]for r in g})==1 for g in rows.values())
    trip_ids={}
    for k, members in sorted(rows.items()):
        if all(r[2] for r in members) and len({r[4] for r in members})==3:
            trip_ids.setdefault(members[0][3], k)
    assert len(trip_ids)==10126
    return rows,set(trip_ids.values())


def luminance(rgb):
    a=rgb.astype(np.float32)
    return .2126*a[:,:,0]+.7152*a[:,:,1]+.0722*a[:,:,2]


def interior(a):
    pad=np.pad(a,1)
    h,w=a.shape
    return np.logical_and.reduce([pad[i:i+h,j:j+w] for i in range(3)for j in range(3)])


def read(root, k, section):
    x=np.load(root/'cache'/section/(k+'.npy'),allow_pickle=False)
    if x.dtype!=np.uint8 or max(x.shape)>144 or min(x.shape)<1:
        raise ValueError("Unexpected archive format")
    return x


def support(mask, inside):
    return int(mask.sum())>=max(45, .03*int(inside.sum()))


def limits(x):
    return [100*(x.max(axis=1)>=250).mean(),100*(x.min(axis=1)>=250).mean()]


def measure(arg):
    root,k,members,trip=arg
    x=read(root,k,'source')
    mask=read(root,k,'360p')
    assert mask.ndim==2
    if x.shape!=mask.shape+(3,):
        # The original ledger excluded incompatible masks before comparing regions.
        assert not trip and all(not r[1] and not r[2] for r in members)
        return []
    a=luminance(x)
    person=mask>=224
    bg=mask<=31
    inside=interior(person)
    outside=interior(bg)
    groups=[]
    for lo,hi,inner in CFG.values():
        h=inside if inner else person
        z=outside if inner else bg
        if h.mean()<.03 or z.mean()<.03:
            groups.append(None)
            continue
        low = h & (a<lo)
        high = h & (a>=hi)
        l, r = support(low,h), support(high,h)
        base = np.asarray(limits(x[high])) if r else None
        regions=(h,z,low if l else None,high if r else None)
        means=[float(a[m].mean()) if m is not None else np.nan for m in regions]
        groups.append((regions,means,base))
    out=[]
    for expert,used,ok,pair,_,target in sorted(members):
        y=read(root,k,'target'+expert)
        assert y.shape==x.shape
        b=luminance(y)
        if not (used or trip):
            continue
        assert ok and groups[0] is not None
        corr = np.corrcoef(a.ravel(),b.ravel())[0,1]
        check = np.array([a[person].mean(),a[bg].mean(),100*person.mean(),100*bg.mean(),
                          b[person].mean()-a[person].mean(),b[bg].mean()-a[bg].mean(),
                          b.mean()-a.mean(),corr])
        if not np.all(np.abs(check-target)<.0021):
            raise ValueError("Mean, coverage or correlation does not match the original ledger "+k)
        samples=[]
        for entry in groups:
            if entry is None:
                samples.append([np.nan]*len(K))
                continue
            (h,z,low,high),means,base=entry
            # Compare exactly the original positions, including the originally bright group.
            dh=float(b[h].mean())-means[0] if h is not person else float(check[4])
            db=float(b[z].mean())-means[1] if z is not bg else float(check[5])
            dl=float(b[low].mean())-means[2] if low is not None else np.nan
            dr=float(b[high].mean())-means[3] if high is not None else np.nan
            bound=np.asarray(limits(y[high]))-base if high is not None else [np.nan,np.nan]
            samples.append([dh,db,dl,dr,*bound,*means])
        out.append((int(k.split('_')[0]),pair,k,expert,used,trip,samples))
    return out


def scan(root, workers, take=None):
    rows,trip=source(root)
    queue=[(root,k,rows[k],k in trip) for k in sorted(rows)]
    if take:queue=queue[:take]
    start=time.monotonic()
    out=[]
    with ThreadPoolExecutor(workers) as pool:
        for i,values in enumerate(pool.map(measure,queue),1):
            out.extend(values)
            if i%500==0 or i==len(queue):
                print(f"checked {i} of {len(queue)} image IDs in {time.monotonic()-start:.1f}s",file=sys.stderr,flush=True)
    return out

def classify(v, margin):
    return np.where(v>margin,2,np.where(v< -margin,0,1))


def profile(flag, data, groups, col, margin):
    idx=flag & np.isfinite(data[:,col])
    group=groups[idx]
    peers=data[idx]
    if not len(peers):
        return None
    labels=classify(peers[:,col],margin)
    cnt=np.bincount(labels,minlength=3)
    sizes=np.bincount(group)
    weight=1/sizes[group]
    balanced = np.bincount(labels,weights=weight,minlength=3)
    vals=peers[:,col]
    return {'n':len(peers),'count':cnt.tolist(), 'shoots':int((sizes>0).sum()),
            'equalShoot':np.round(balanced / balanced.sum(),6).tolist(),
            'q':np.round(np.percentile(vals,[10,50,90]),3).tolist()}


def triple(data, groups, margin, aim=1):
    # One input per original pixel digest. Use only IDs with three distinct eligible outcomes.
    by=data.reshape(-1,3,len(K))
    key=groups.reshape(-1,3)
    assert np.all(key[:,0:1]==key)
    all_up=np.all(aim*by[:,:,0]>margin,axis=1)
    target=3 if aim>0 else 2
    valid=all_up & np.all(np.isfinite(by[:,:,target]),axis=1)
    v=by[valid,:,target]
    pick=key[valid,0]
    cats=classify(v,margin)
    all_same = np.ptp(cats,axis=1)==0
    opposed = np.ptp(cats,axis=1)==2
    support_n=np.bincount(pick)
    weights=1/support_n[pick]
    return {'allMatchedDirection':int(all_up.sum()), 'n':len(v),
            'allSame':np.bincount(cats[all_same,0],minlength=3).tolist(),
            'oneOrMoreDifferent':int((~all_same).sum()),'opposite':int(opposed.sum()),
            'equalShootOpposite':round(float(weights[opposed].sum()/weights.sum()),6) if len(weights) else None}


def analyze(rows):
    use=np.array([r[4] for r in rows])
    triples=np.array([r[5] for r in rows])
    subjects=[r[1] for r in rows if r[4]]
    groups=np.array([r[0] for r in rows])
    experts=np.array([r[3] for r in rows])
    values=np.asarray([r[6] for r in rows])
    assert use.sum()==31909 and triples.sum()==3*10126
    ids=[r[2] for r in rows if r[5]]
    assert all(len(set(ids[i:i+3]))==1 for i in range(0,len(ids),3))
    assert np.all(experts[triples].reshape(-1,3)==['a','b','c'])
    result={'inputIDs':11161,'measured':int((triples|use).sum()),'uniquePairs':int(use.sum()),
            'groups':len(np.unique(groups[use])),'sources':len(set(subjects)),
            'triples':int(triples.sum()//3),'ledgerSha256':LEDGER,
            'columns':K,'order':['down','within','up'],'results':{}}
    for index,(key,cfg) in enumerate(CFG.items()):
        sample=values[:,index,:]
        for margin in ((3,6,10) if key=='base' else (6,)):
            valid=use & np.isfinite(sample[:,0])
            up=valid & (sample[:,0]>margin)
            down=valid & (sample[:,0]< -margin)
            both=np.isfinite(sample[:,2]) & np.isfinite(sample[:,3])
            result['results'][key+str(margin)]=cur={
                'config':cfg,'margin':margin,'valid':int(valid.sum()),
                'meanCounts':np.bincount(classify(sample[valid,0],margin),minlength=3).tolist(),
                'upBright':profile(up,sample,groups,3,margin),
                'downDark':profile(down,sample,groups,2,margin),
                'bothUpBright':profile(up&both,sample,groups,3,margin),
                'bothUpDark':profile(up&both,sample,groups,2,margin),
                'bothDownDark':profile(down&both,sample,groups,2,margin),
                'bothDownBright':profile(down&both,sample,groups,3,margin),
                'any250GivenUp':profile(up,sample,groups,4,2),
                'all250GivenUp':profile(up,sample,groups,5,2),
                'bothAny250GivenUp':profile(up&both,sample,groups,4,2),
                'bothAll250GivenUp':profile(up&both,sample,groups,5,2),
                'tripleUp':triple(sample[triples], groups[triples], margin),
                'tripleDown':triple(sample[triples], groups[triples], margin,-1)}
            select=up&both
            x=classify(sample[select,2],margin)
            y=classify(sample[select,3],margin)
            cur['matrixWhenUp']=np.bincount(x*3+y,minlength=9).reshape(3,3).tolist()
            if key=='base' and margin==6:
                sep=sample[:,0]-sample[:,1]
                delta=np.column_stack([sample,sep])
                for name, m in (('up',up),('down',down)):
                    cur[name+'Relative']=profile(m,delta,groups,len(K),margin)
                cur['downButSeparated']=int((down & (sep>margin)).sum())
                cur['upButLessSeparated']=int((up & (sep< -margin)).sum())
                cur['upByStart']={}
                for edge in [210,225,240]:
                    sel=up & (sample[:,9]>=edge) & (sample[:,9] < (edge+15 if edge<240 else 256))
                    cur['upByStart'][str(edge)]=profile(sel,sample,groups,3,margin)
                cur['upByTarget']={e:profile(up & (experts==e),sample,groups,3,margin) for e in 'abc'}
                cur["tripleRange"]={}
                for e in range(3):
                    v=sample[triples].reshape(-1,3,len(K))[:,e,:]
                    g=groups[triples].reshape(-1,3)[:,e]
                    cur["tripleRange"]["abc"[e]]=profile(v[:,0]>margin,v,g,3,margin)
    # Sanity check the historical published >5 result separately.
    check=values[use,0]
    h=np.round(check[:,0],4)>5
    b=np.round(check[:,1],4)>5
    assert h.sum()==18567 and (h&b).sum()==16064
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root",type=Path,help="Authorized archive with measured.csv and cache/")
    ap.add_argument("--workers",type=int,default=4,choices=range(1,9))
    ap.add_argument("--check",action="store_true")
    args=ap.parse_args()
    out=analyze(scan(args.root,args.workers))
    doc=json.dumps(out,allow_nan=False,ensure_ascii=False,separators=(',',':'))
    if args.check:
        if json.loads(doc)!=json.loads((ROOT/'summary.json').read_text(encoding='utf-8')):
            raise ValueError("PPR10K aggregate readings differ")
        print("Portrait highlight archive verified")
    else:
        print(doc)


if __name__=="__main__":
    main()
