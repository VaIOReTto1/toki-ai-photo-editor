"""Sample ungraded research inputs. No images or absolute paths enter the repository.

python3 enrol.py /licensed/research/root /outside/workdir
Requires the earlier sampling ledgers and raw research thumbnail cache.
"""
from pathlib import Path
import argparse
from collections import Counter,defaultdict
import csv, json, re, sys
import numpy as np

HERE = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(HERE.parent/'selection'))
from sample import sha, load, stats, lock

SEED = "toki/d3ff7f1/light-forecasts-1"
NAMES = ['portrait','scene','mobile']
QUOTAS = {
    'portrait': {'PPR10K':100},
    'scene': {'风光':10,'水景':10,'天气':10,'城市':15,'建筑':12,
              '植物':12,'动物':10,'静物':11,'室内':10},
    'mobile': {'daylight':32,'indoor':35,'sunset/sunrise':30,'night':3}
}
def key(*parts):
    return sha('|'.join(map(str,(SEED,*parts))).encode())

def pool_only(root):
    cache=root/'practice'
    blocked,used,shoots=set(),set(),set()
    vecs=[]
    def add(path,grid):
        if path in blocked:
            assert grid in used
            return
        blocked.add(path)
        used.add(grid)
        if path.startswith('scale/xmp/cache/source/'):
            shoots.add(Path(path).stem.split('_')[0])
        if path.endswith('.npy') and any(x in path for x in
            ('scale/xmp/cache/source/','zeroed_as_shot/','srgb_images/')):
            vecs.append(stats(root/path)[2])
    for ledger in sorted((cache/'metrics').glob('*.jsonl')):
        for line in ledger.open():
            q=json.loads(line)
            add(q['before'],q['signal']['before']['grid'])
    assert len(used)==6938
    anchor=HERE.parent/'sampling'
    assert {json.loads(l)['grid'] for l in (anchor/'excluded.jsonl').open()}==used
    used.update(json.loads(l)['grid'] for l in (anchor/'other-grids.jsonl').open())
    past=load(cache/'selection/population.json')
    archived={r['id']:r for r in csv.DictReader((HERE.parent/'selection/inputs.tsv').open(),delimiter='\t')}
    for name in ('refine/population','relight/population','refine/people-screen','selection/population'):
        for r in load(cache/(name+'.json')):
            add(r['file'],r['grid'])
    assert len(shoots)==1306 and len(past)==len(archived)==600
    assert all(archived[r['id']]['grid']==r['grid'] and archived[r['id']]['pixels']==r['pixels'] for r in past)
    for path in ('inputs.tsv','transfer/inputs.tsv'):
        historic=list(csv.DictReader((HERE/path).open(),delimiter='\t'))
        for r in historic:
            f={'mobile':'scale/s24/cache/'+r['sid'].replace('/','/srgb_images/'),
               'portrait':'scale/xmp/cache/source/'+r['sid'],
               'scene':'pairs/study/zeroed_as_shot/'+r['sid']}[r['group']]+'.npy'
            add(f,r['grid'])
    assert len(shoots)==1506
    print('Old',len(blocked),'inputs',len(vecs),'vectors',len(shoots),'portrait shoots',flush=True)

    changes=load(HERE/'lightroom'/'amendments.json')
    old_lr=list(csv.DictReader((HERE/'lightroom'/'inputs.tsv').open(),delimiter='\t'))
    for r in old_lr+[dict(rec['replacement'],group='portrait')for rec in changes]:
        f={'mobile':'scale/s24/cache/'+r['sid'].replace('/','/srgb_images/'),
           'portrait':'scale/xmp/cache/source/'+r['sid'],
           'scene':'pairs/study/zeroed_as_shot/'+r['sid']}[r['group']]+'.npy'
        add(f,r['grid'])
    previous_count=len(used)
    print('Including prior exercises',len(blocked),len(shoots),previous_count,flush=True)
    seen=set()
    for name in ('pairs/study/looked.csv', 'pairs/fivek/demo.csv', 'scale/experts/profile.csv',
                 'pairs/study/audit-ids.txt', '../skills/film-room/catalog.json'):
        if (root / name).is_file():
            seen.update(re.findall('a[0-9]{4}', (root/name).read_text()))
    pool=defaultdict(list)
    for row in csv.DictReader((cache/'portraits/source_only.csv').open()):
        f='scale/xmp/cache/source/'+row['id']+'.npy'
        if f not in blocked and .07<=float(row['area'])<=.8:
            pool['PPR10K'].append(dict(sid=row['id'],file=f,shoot=row['group']))
    for row in csv.DictReader((root/'pairs/study/topics.csv').open()):
        f='pairs/study/zeroed_as_shot/'+row['id']+'.npy'
        if f not in blocked and row['id'] not in seen:
            pool[row['family']].append(dict(sid=row['id'],file=f))
    for row in load(cache/'mobile/index.json'):
        if row['before'] not in blocked:
            pool[row['scene']].append(dict(sid=row['id'],file=row['before']))
    return pool,vecs,used,shoots

def counts(pool,shoots):
    p={r['shoot']for r in pool['PPR10K']}
    print('unseen groups',len(p-shoots),'all possible groups',len(p),{k:len(v)for k,v in pool.items()},flush=True)

def draw(root,output):
    pool,vecs,used,shoots=pool_only(root)
    counts(pool,shoots)
    selected=defaultdict(list)
    bases=np.zeros((len(vecs)+380, 256))
    bases[:len(vecs)] = vecs
    n=len(vecs)
    sids=set()
    picked_groups=set()
    for phase in ('main','alternate'):
        for group,quotas in QUOTAS.items():
            assert sum(quotas.values())==100
            for name,want in quotas.items():
                limit = want if phase=='main' else (12 if name=='PPR10K' else 0 if name=='night' else 3)
                left=limit
                if not left:continue
                for o in sorted(pool[name],key=lambda r:(r.get('shoot') in shoots,key('g',r.get('shoot','')),key('f',r['sid']))):
                    if o.get('shoot') in picked_groups or (group,o['sid']) in sids:continue
                    grid,pixels,v=stats(root/o['file'])
                    if grid in used:continue
                    other=o.get('shoot') in shoots
                    sim=float(np.max(bases[:n]@v))
                    if sim > (.915 if other else .981):continue
                    bases[n]=v
                    n+=1
                    used.add(grid)
                    if 'shoot' in o:picked_groups.add(o['shoot'])
                    sids.add((group,o['sid']))
                    selected[phase,group].append(dict(**o,grid=grid,pixels=pixels,group=group,pool=name,
                        similarity=round(sim,6),pastShoot=other,draw=n-len(vecs)))
                    left-=1
                    if not left:break
                print(phase,name,'picked',limit-left,'of',limit,flush=True)
                if phase=='main' and left:raise ValueError(name)
    items=[]
    for i in range(10):
        lot=[]
        for g in NAMES:
            entries=sorted(selected['main',g],key=lambda r:key('lot',r['sid']))
            lot.extend(entries[10*i:10*i+10])
        for r in sorted(lot,key=lambda e:key('order',e['sid'])):
            items.append(dict(r,slot=len(items)+1))
    assert len(items)==300
    print('Same historical portrait shoot',sum(r['pastShoot'] for r in items))
    obj=dict(items=items,reserve=[r for g in NAMES for r in selected['alternate',g]])
    raw=json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n'
    print('Original roster',sha(raw.encode()))
    lock(output/'register.json',raw)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    draw(args.root,args.output)
