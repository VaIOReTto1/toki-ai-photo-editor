"""Sample ungraded research inputs. No images or absolute paths enter the repository.

python3 sample.py /licensed/research/root /outside/workdir
Requires the earlier sampling ledgers and raw research thumbnail cache.
"""
from pathlib import Path
import argparse
from collections import Counter,defaultdict
import csv, json, re, sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'selection'))
from sample import sha, load, stats, lock

SEED = "toki/meitu/abc3146/one-paste/v1"
NAMES = ['portrait','scene','mobile']
QUOTAS = {
    'portrait': {'PPR10K':100},
    'scene': {'风光':10,'水景':10,'天气':10,'城市':15,'建筑':12,
              '植物':12,'动物':10,'静物':11,'室内':10},
    'mobile': {'daylight':35,'indoor':35,'sunset/sunrise':30}
}
def key(*parts):
    return sha('|'.join(map(str,(SEED,*parts))).encode())

def get_sample(root, output):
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
    print('Old',len(blocked),'inputs',len(vecs),'vectors',len(shoots),'portrait shoots',flush=True)

    seen=set()
    for name in ('pairs/study/looked.csv', 'pairs/fivek/demo.csv', 'scale/experts/profile.csv',
                 'pairs/study/audit-ids.txt', '../skills/film-room/catalog.json'):
        if (root / name).is_file():
            seen.update(re.findall('a[0-9]{4}', (root/name).read_text()))
    pool=defaultdict(list)
    for row in csv.DictReader((cache/'portraits/source_only.csv').open()):
        f='scale/xmp/cache/source/'+row['id']+'.npy'
        if row['group'] not in shoots and .07<=float(row['area'])<=.8:
            pool['PPR10K'].append(dict(sid=row['id'],file=f,shoot=row['group']))
    for row in csv.DictReader((root/'pairs/study/topics.csv').open()):
        f='pairs/study/zeroed_as_shot/'+row['id']+'.npy'
        if f not in blocked and row['id'] not in seen:
            pool[row['family']].append(dict(sid=row['id'],file=f))
    for row in load(cache/'mobile/index.json'):
        if row['before'] not in blocked:
            pool[row['scene']].append(dict(sid=row['id'],file=row['before']))
    bases=np.zeros((len(vecs)+600,256),dtype='float64')
    n=len(vecs)
    bases[:n]=np.array(vecs)
    skips=Counter()
    selection=defaultdict(list)
    for wave in ['new','reserve']:
        for group,quotas in QUOTAS.items():
            assert sum(quotas.values())==100
            for name,want in quotas.items():
                left=want
                for ob in sorted(pool[name],key=lambda r:(key('group',r.get('shoot','')), key('file',r['sid']))):
                    if ob['file'] in blocked or ob.get('shoot') in shoots:continue
                    grid,pixels,v=stats(root/ob['file'])
                    if grid in used:
                        skips['grid']+=1
                        continue
                    sim=float((bases[:n]@v).max())
                    if sim>.981:
                        skips['similar']+=1
                        continue
                    used.add(grid)
                    blocked.add(ob['file'])
                    if 'shoot' in ob:shoots.add(ob['shoot'])
                    bases[n]=v
                    n+=1
                    selection[(wave,group)].append(dict(**ob,grid=grid,pixels=pixels,group=group,pool=name,
                        similarity=round(sim,6),wave=wave,previous='-',draw=n-len(vecs)))
                    left-=1
                    if not left:break
                assert not left,(wave,group,name,left)
            selection[(wave,group)].sort(key=lambda r:key('author',r['sid']))
        print(wave,'registered',n-len(vecs),'skip events',skips,flush=True)
    # Pair with G on old inputs, ignoring results, choices and author identities in the boards.
    rows=[]
    for wave in ['main','reserve']:
        for i in range(25):
            cell=[]
            for group in NAMES:
                batch=selection[('new' if wave=='main' else wave,group)]
                cell.extend(batch[4*i:4*i+4])
                if wave=='main':
                    options=[r for r in past if r['group']==group and r['cell']==i+1]
                    assert len(options)==8
                    for old in sorted(options,key=lambda r:key('previous',r['id']))[:4]:
                        cell.append(dict(**old,wave='paired',previous=old['id']))
            for r in sorted(cell,key=lambda x:key('shuffle',x['sid'])):
                rows.append(dict(r,id=f'M{len(rows)+1:03d}',cell=i+1+(25 if wave=='reserve' else 0)))
    assert len(rows)==len({r['grid'] for r in rows})==len({r['pixels'] for r in rows})==900
    assert len({r['shoot'] for r in rows if 'shoot' in r})==300
    cols='id cell wave group pool sid previous grid pixels similarity draw'.split()
    table='\t'.join(cols)+'\n'+''.join('\t'.join(str(r[k]) for k in cols)+'\n' for r in rows)
    print('max new similarity',max(r['similarity'] for r in rows if r['wave']!='paired'))
    print('table sha',sha(table.encode()))
    lock(output/'inputs.tsv',table)
    lock(output/'population.json',json.dumps(rows,ensure_ascii=False,indent=1)+'\n')

if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('root',type=Path)
    arg.add_argument('output',type=Path)
    a=arg.parse_args()
    get_sample(a.root,a.output)
