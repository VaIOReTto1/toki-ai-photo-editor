"""Select another untouched set by identity, prior eligibility flags and original-only screening."""
import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'fieldtest'))
import importlib.util
spec = importlib.util.spec_from_file_location('older',HERE.parent/'fieldtest'/'enrol.py')
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
from records import verified

PREFIX = 'toki/light-intent/transfer-02'
QUOTAS = {'portrait':{'PPR10K':100},
          'scene':{'风光':7,'天气':3,'水景':3,'城市':16,'建筑':16,'植物':13,
                   '动物':12,'静物':13,'室内':17},
          'mobile':{'night':3,'daylight':30,'indoor':33,'sunset/sunrise':34}}


def key(*parts):
    return old.sha('|'.join(map(str,(PREFIX,*parts))).encode())


def allowed(root):
    # Only IDs and eligibility flags. Never consult target changes or which proposal wins.
    def read(name):
        with verified(root/name).open(encoding='utf-8-sig') as fp:
            yield from csv.DictReader(fp)
    return {
        'portrait':{r['id'] for r in read('scale/xmp/measured.csv') if r['compatible']=='True'
                  and r['same_pixels']=='False' and r['comparable']=='1'},
        'scene':{r['id'] for r in read('pairs/study/paired.csv') if r['usable']=='True'},
        'mobile':{r['id'] for r in read('scale/s24/pairs.csv') if r['eligible']=='True'}
    }


def draw(root,work,dest):
    pool,vecs,used,shoots=old.pool_only(root)
    last=json.loads(verified(work/'register.json').read_bytes())
    prior=set()
    for rec in last['items']+last['reserve']:
        grid,px,v=old.stats(root/rec['file'])
        assert grid==rec['grid'] and px==rec['pixels'] and grid not in used
        used.add(grid)
        vecs.append(v)
        if 'shoot' in rec:
            shoots.add(rec['shoot'])
            prior.add(rec['shoot'])
    print('Including all previous trial slots and reserves',len(used),len(vecs),len(shoots),flush=True)
    suitable=allowed(root)
    bases=np.zeros((len(vecs)+360,256))
    bases[:len(vecs)]=vecs
    picked=set()
    main={g:[]for g in QUOTAS}
    reserve=[]
    counts=Counter()
    n=len(vecs)

    def take(g,category,number,into):
        nonlocal n
        ct=0
        for r in sorted(pool[category], key=lambda t:(t.get('shoot') in prior,
                    t.get('shoot') in shoots,key('batch',t.get('shoot','')),key('object',t['sid']))):
            if r.get('shoot') in picked or r['sid'] not in suitable[g]:
                continue
            grid,px,v=old.stats(root/r['file'])
            if grid in used:
                continue
            sim=float(np.max(bases[:n]@v))
            past=r.get('shoot') in shoots
            if sim>(.915 if past else .981):
                continue
            bases[n]=v
            n+=1
            if 'shoot'in r:
                picked.add(r['shoot'])
            used.add(grid)
            into.append(dict(**r,grid=grid,pixels=px,group=g,pool=category,
                similarity=round(sim,6),pastShoot=past,draw=n-len(vecs)))
            ct+=1
            if ct>=number:
                break
        counts['reserve' if into is reserve else category]+=ct

    for g,goals in QUOTAS.items():
        assert sum(goals.values())==100
        for name,number in goals.items():
            take(g,name,number,main[g])
        if len(main[g])<100:
            # Replace rare, unavailable strata within their own source.
            take(g,{'mobile':'daylight','scene':'城市','portrait':'PPR10K'}[g],
                 100-len(main[g]),main[g])
        assert len(main[g])==100
        print(counts,flush=True)
    take('portrait','PPR10K',30,reserve)
    assert len(reserve)==30 and len(picked)==130 and not (picked&prior)
    print('Same historical shoot',sum(r['pastShoot']for r in main['portrait']),flush=True)
    items=[]
    for i in range(10):
        group=[]
        for name,rows in main.items():
            group.extend(sorted(rows,key=lambda r:key(name,r['sid']))[10*i:10*i+10])
        for rec in sorted(group,key=lambda r:key('presentation',r['sid'])):
            items.append(dict(**rec,slot=len(items)+1))
    assert len(items)==300
    raw=json.dumps(dict(items=items,reserve=reserve),ensure_ascii=False,separators=(',',':'))+'\n'
    print('Trial roster',old.sha(raw.encode()),flush=True)
    old.lock(dest/'register.json',raw)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('root','work','dest'):
        p.add_argument(name,type=Path)
    args=p.parse_args()
    draw(args.root,args.work,args.dest)
