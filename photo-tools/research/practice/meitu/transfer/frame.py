"""Remaining half of G. No source pixels, reference images, grades or prior preferences."""
import csv,hashlib,io,sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent
MEITU=ROOT.parent
def digest(obj):return hashlib.sha256(obj).hexdigest()
def inputs(path,expected):
    assert digest(path.read_bytes())==expected
    return list(csv.DictReader(path.read_text(encoding='utf8').splitlines(),delimiter='\t'))
def create():
    earlier=inputs(MEITU.parent/'selection/inputs.tsv','723ba65ab3273de435755228cbe1e188f5b8def9da0c7c4b2f8d596a3a5c5da5')
    seen=inputs(MEITU/'inputs.tsv','4e5c202368e03b21ac1c7d3b17370141db02bf60b4a5c517eab02132067b295e')
    used={i['previous'] for i in seen if i['wave']=='paired'}
    assert len(earlier)==600 and len(seen)==900 and len(used)==300
    rows=[]
    for cell in range(1,26):
        remaining=[i for i in earlier if int(i['cell'])==cell and i['id'] not in used]
        assert Counter(i['group'] for i in remaining)==dict(portrait=4,scene=4,mobile=4)
        for r in sorted(remaining,key=lambda z:digest(('meitu-transfer/1/'+z['id']).encode())):
            rows.append(dict(r,id='X%03d'%(len(rows)+1),previous=r['id'],wave='paired'))
    assert {r['previous'] for r in rows}|used=={r['id'] for r in earlier}
    for col in ('pixels','grid'):assert len({r[col] for r in rows+seen})==1200
    for name,sha in [('author.md','aa3b1f1d6f615cb6d185aa28c41315ce0adcdd632fcdd897e62029f28ada1bf7'),
                     ('new-guide.md','00b99ef24d70da073154bf10cc998d1e5d57ae2d9c610dfbc6586583fd46ba39')]:
        assert digest((MEITU/name).read_bytes())==sha
    return rows
def dump(rows):
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames='id cell wave group pool sid previous grid pixels similarity draw'.split(),delimiter='\t',lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return s.getvalue()
def verify():
    rows=create()
    assert dump(rows)==(ROOT/'inputs.tsv').read_text(encoding='utf8')
    return rows
if __name__=='__main__':
    mode=sys.argv[1:]
    if mode==['--record']:
        with (ROOT/'inputs.tsv').open('x',encoding='utf8') as f:f.write(dump(create()))
    else:assert mode==[]
    assert len(verify())==300
    print('Fixed 300 complementary G items',digest((ROOT/'inputs.tsv').read_bytes()))
