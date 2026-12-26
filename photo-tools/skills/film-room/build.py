"""Build the portable field guide from an explicit allowlist of research notes."""
from pathlib import Path
import json
here=Path(__file__).resolve().parent
rows=[]
def add(i,group,name,keys,note,parts,links=(),refs=''):
    rows.append(dict(id=i,group=group,title=name,keys=keys,note=note,
                     parts=[[k,v.strip()] for k,v in parts if v.strip()],
                     links=[(name,url) for name,url in links if url.startswith(('https://','http://'))],
                     refs=refs.split()))
for line in (here/'cards.tsv').read_text().splitlines():
    if not line.strip():continue
    i,title,keys,how,alt,stop,src,refs=line.split('\t')
    add(i,'判断卡' if i[0]=='D' else '技能',title,keys,src,
        [('先试',how),('换个方向',alt),('边界',stop)],refs=refs)
for line in (here/'sources.jsonl').read_text().splitlines():
    item=json.loads(line)
    add(item['id'],item['group'],item['title'],item['keys'],item['note'],item['parts'],item['links'],' '.join(item['refs']))
ids={r['id'] for r in rows}
assert len(rows)==len(ids)
for row in rows:
    assert not set(row['refs'])-ids,row
    assert row['parts'] and row['title']
data=json.dumps(rows,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
(here/'catalog.json').write_text(data)
page=(here/'page.html').read_text().replace('/*ENGINE*/',(here/'search.js').read_text()).replace('/*ROWS*/',data)
tones=json.loads((here/'tone-comparison.json').read_text())
assert len(tones)==7 and all(len(t)==4 and all(-100<=x<=100 for x in t[1:]) for t in tones)
page=page.replace('/*TONES*/',json.dumps(tones,ensure_ascii=False).replace('<','\\u003c'))
(here/'暗房查阅.html').write_text(page)
from collections import Counter
print(len(rows),Counter(r['group'] for r in rows))
