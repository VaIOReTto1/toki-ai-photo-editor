"""Compact standalone reader for the one-paste study. No thumbnails or raw pixels."""
import json,sys
from collections import Counter
from cards import ROOT,paragraph,KEYS,RM,STAMP,trail,ERRATA
from diagnose import collect,LABEL,keyed,lines
from functools import lru_cache
from compare_reference import verify
from fallback import ADVICE

def load(f):return (ROOT/f).read_text(encoding='utf-8')
TICKET={'new':'new-QO','paired':'paired-QP','reserve':'reserve-QB','transfer':'x-QP'}
@lru_cache(maxsize=1)
def prior():
    return keyed([q for i in range(1,26) for q in lines(f'../selection/authors/{i:02d}')])
def other(q):
    if q['wave']=='new':return '对照使用未调的原片。'
    if q['wave']=='paired':
        old=prior()[q['previous']]
        k=q['choice']['old']
        assert old['source']==q['pixels'] and old['options'][k]['pixels']==q['choice']['key']['P']['pixels']
        initial=old['initial']
        assert initial['at']==k
        return '上轮作者初选 '+initial['at']+'　'+initial['reason']
    ctrl=q['control']
    c=ctrl['Q']
    return '原美图流程保留原片。' if c=='O' else '对照'+KEYS[c]+'　'+ctrl['a']['options'][c]['reason']
def pack(q,notes):
    k=q['Q'];ident=q['id']
    steps=[]
    if k!='O':
        label=KEYS[k]+' '
        steps=[x[1:] for x in trail(q) if x[0].startswith(label)]
        assert len(steps)==len(q['log'][k]['logs'])
    wave='transfer' if ident.startswith('X') else q['wave']
    test=TICKET[wave]
    v=q['tests'][test]
    j='k' if q['wave']=='reserve' else 'j'
    votes=sorted((r for r in q['review'][j] if r['ticket']==v['ticket']),key=lambda z:z['pass'])
    assert len(votes)==(0 if v['ticket'] is None else 2)
    if wave=='transfer':
        reftext='直接与上轮初选比较，未另取参考图'
    else:
        reftext=STAMP[q['group']]+'，'+RM[q['ref']['status']]
    return dict(id=ident,g=wave,kind=LABEL[q['group']],test=q['results'],
        start=q['a']['intent'],first=KEYS[q['S']],end=KEYS[k],other=other(q),
        intentions=[q['a']['options'][h]['reason'] for h in 'MN'],
        quote=q['a']['vote']['reason'],order=' · '.join(KEYS[h] for h in q['a']['order']),
        chosen=q['a']['vote']['at'],comp=q['results'][test],
        positions=[[' · '.join(KEYS[h] for h in z['order']),z['vote']['at'],z['vote']['conf'],z['vote']['reason']] for z in votes],
        paste=paragraph(q,k) if k!='O' else None,steps=steps,
        levels=([[r[0] for r in q['ev']['source']]]+
                [[r[0] for r in q['ev'][k][p]['areas']]for p in ('mild','base','strong')]) if k!='O' else [],
        note=notes.get(ident,[]),ref=reftext)
def bundle():
    rows=sorted(collect()+collect(True),key=lambda q:q['id'])
    refs=verify(rows)
    # Excluded references have a status but no usable pixel-distance record.
    for q in rows:
        q['ref']=refs[q['id']]
    notes={}
    def add(i,t,s):notes.setdefault(i,[]).append([t,s])
    for i,(title,what) in ADVICE.items():add(i,title,what)
    for filename,label in [('second-losses','原片占优'),('second-pairs','同图复看'),('ref-review','参考复看')]:
        for i,s in json.loads(load(filename+'.json')).items():add(i,label,s)
    for record in ERRATA:add(record['id'],'评语勘误',record['note'])
    out=[pack(q,notes) for q in rows]
    assert len(out)==900 and all(x['id']==f'M{j:03d}' for j,x in enumerate(out,1))
    sys.path.insert(0,str(ROOT/'transfer'))
    from writeup import allrows,own_notes
    supplemental=allrows()
    for i,s in own_notes(supplemental).items():add(i,'旧稿对照',s)
    from case_review import checked, caveats
    from small_step import data_for_reader
    post=checked(supplemental)
    assert caveats(post)==json.loads(load('transfer/cautions.json'))
    small=data_for_reader(supplemental)
    for q in supplemental:
        rec=pack(q,notes)
        rec['post']={**post[q['id']], 'small':small.get(q['id'],[])}
        out.append(rec)
    assert len(out)==1200 and len({v['id'] for v in out})==1200
    assert all((r['end']=='原片')==(not r['paste'] and not r['steps']) for r in out)
    for f in ['results','confirmation','transfer/results']:
        score=json.loads(load(f+'.json'))
        for test in score['primary']:
            s=score['primary'][test]
            counts=Counter(x['test'][test] for x in out if test in x['test'])
            assert sum(counts.values())==s['n'] and counts['W']==s['w'] and counts['L']==s['l']
    return out

def assemble(rows):
    html=load('book-template.html')
    source=load('book.js')
    assert html.count('%%DATA%%')==html.count('%%APP%%')==1
    payload=json.dumps(rows,ensure_ascii=False,separators=(',',':'))
    for x in '<>&\u2028\u2029':payload=payload.replace(x,'\\u%04x'%ord(x))
    assert '<' not in payload and '>' not in payload and json.loads(payload)==rows
    assert '</script' not in source.lower()
    result=html.replace('%%APP%%',source).replace('%%DATA%%',payload)
    assert len(result.encode('utf-8'))<4950000
    return result
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--record',action='store_true')
    record=p.parse_args().record
    data=bundle()
    text=assemble(data)
    dest=ROOT/'meitu-book.html'
    if record and not dest.exists():
        with dest.open('x',encoding='utf-8') as f:f.write(text)
    assert text==load(dest.name)
    print('Compared standalone book',len(data),'study cases',sum(x['paste'] is not None for x in data),'parameter blocks',len(text.encode('utf-8')),'bytes')
