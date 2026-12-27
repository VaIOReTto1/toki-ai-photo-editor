"""Verify enrollment, sources and locked instructions without needing photographs."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import csv, re,json

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
def digest(data):
    return sha256(data).hexdigest()

def load(file,expected):
    assert digest(file.read_bytes())==expected
    return list(csv.DictReader(file.read_text(encoding='utf8').splitlines(),delimiter='\t'))

def check_records(rows,old):
    assert len(rows)==300 and len(old)==1200
    for name in ('grid','pixels'):
        assert all(re.fullmatch('[0-9a-f]{64}',r[name])for r in rows)
        assert len({r[name] for r in rows+old})==1500
    assert len({(r['group'],r['sid'])for r in rows+old})==1500
    shoots=lambda u:[r['sid'].split('_')[0]for r in u if r['group']=='portrait']
    assert len(set(shoots(rows)))==100 and not set(shoots(rows)).intersection(shoots(old))
    assert Counter(q['pool']for q in rows)==dict(PPR10K=100,风光=10,水景=10,天气=10,城市=15,
        建筑=12,植物=12,动物=10,静物=11,室内=10,indoor=35,daylight=35,**{'sunset/sunrise':30})
    assert sorted(int(q['draw'])for q in rows)==list(range(1,301))
    for j,q in enumerate(rows):
        assert q['id']==f'L{j+1:03d}' and int(q['cell'])==1+j//12
        assert q['wave']=='fresh' and q['previous']=='-'
        assert -1<=float(q['similarity'])<=.981
        assert re.fullmatch({'portrait':r'\d+_\d+','scene':r'a\d{4}','mobile':r'(train|test|val)/img_\d+'}[q['group']],q['sid'])
    for i in range(0,300,12):
        assert Counter(q['group']for q in rows[i:i+12])==dict(scene=4,mobile=4,portrait=4)
    return rows

def verify():
    items=(ROOT/'lock.txt').read_text().splitlines()
    assert len(items)==9
    for row in items:
        sha,name=row.split('  ')
        p=(ROOT/name).resolve()
        assert p.is_relative_to(ROOT.parents[3]) and digest(p.read_bytes())==sha
    previous=load(BASE/'inputs.tsv','4e5c202368e03b21ac1c7d3b17370141db02bf60b4a5c517eab02132067b295e')
    previous+=load(BASE/'transfer/inputs.tsv','a41f757008883711b7763b00c628460b668bc3598a667a1ba7c02a5b7fb8fb05')
    initial=load(ROOT/'inputs.tsv','2da821fb0adbcd7acd923e641db47ecaf5083b779865938d77da8e783ac047a8')
    check_records(initial,previous)
    rows=[r.copy()for r in initial]
    fixed=(ROOT/'amendments.json').read_bytes()
    assert digest(fixed)=='7c956256dc67ae64e4e6e8509c5f9c693c98eac36d57cbea25b8f195307602e6'
    changes=json.loads(fixed)
    assert len(changes)==len({r['id']for r in changes})>=1
    assert changes[0]['id']=='L189'
    for j,r in enumerate(changes):
        q=rows[int(r['id'][1:])-1]
        alt=r['replacement']
        assert q['id']==r['id'] and q['sid']==r['original']and q['group']=='portrait'
        assert alt['reserve']==j+1 and alt['sid'].split('_')[0]not in set(shoots['sid'].split('_')[0]for shoots in initial if shoots['group']=='portrait')
        assert r['checks'] and all(re.fullmatch('[0-9a-f]{64}',s)for s in r['checks'].values())
        assert len(set(r['checks'].values()))==1
        assert r['basis']=='pre-render safety'
        for f in ['pixels','grid']:
            assert all(alt[f]!=w[f]for w in initial)
        for k in ('pixels','grid','similarity','sid'):q[k]=alt[k]
    return check_records(rows,previous)

if __name__=='__main__':
    print('Locked cross-application set',len(verify()),'after 1,200 previous items')
