"""Independent verification: recover choices from board locations and pixel digests."""
import csv
from pathlib import Path
import json,collections
from scores import scores,stat

ROOT=Path(__file__).resolve().parent

def lines(name):
    with (ROOT/(name+'.jsonl')).open(encoding='utf-8') as stream:
        return [json.loads(l) for l in stream]

def keyed(rows,key='id'):
    items={r[key]:r for r in rows}
    assert len(items)==len(rows)
    return items

def catalog():
    with (ROOT/'inputs.tsv').open(encoding='utf-8') as stream:
        rows=list(csv.DictReader(stream,delimiter='\t'))
    assert [r['id'] for r in rows]==[f'M{i+1:03d}' for i in range(900)]
    assert all(len(set(r[f] for r in rows))==900 for f in ['grid','pixels','sid'])
    with (ROOT.parent/'selection'/'inputs.tsv').open(encoding='utf-8') as stream:
        g=keyed(list(csv.DictReader(stream,delimiter='\t')))
    assert not {r['grid'] for r in rows if r['wave']!='paired'} & {r['grid'] for r in g.values()}
    for i,r in enumerate(rows):
        cell=1+i//24 if i<600 else 26+(i-600)//12
        assert int(r['cell'])==cell
        if i<600: assert r['wave'] in ('new','paired')
        else: assert r['wave']=='reserve'
        if r['wave']=='paired':
            o=g[r['previous']]
            assert all(o[k]==r[k] for k in ('cell','sid','pool','group','pixels','grid'))
        else:
            assert r['previous']=='-' and float(r['similarity'])<=.981
    for wave in ('new','paired','reserve'):
        c=collections.Counter((r['cell'],r['group']) for r in rows if r['wave']==wave)
        assert len(c)==75 and set(c.values())=={4}
    return rows

def ballot(phase,read=lines):
    panels=read('boards/'+phase)
    pages={(b['team'],int(b['step'][1:])):b for b in panels}
    assert len(pages)==len(panels)
    t=collections.defaultdict(list)
    seen=set()
    teamseen=set()
    for r in read('votes/'+phase):
        x=(r['team'],r['page'],r['line'])
        assert x not in seen
        seen.add(x)
        y=(r['team'],r['id'])
        assert y not in teamseen
        teamseen.add(y)
        b=pages[x[:2]]
        assert b['ids'][r['line']-1]==r['id']
        line=b['proof'][r['line']-1]
        cells=[(v['tile'],v['pixels']) for v in line]
        judgement=r['vote']['at']
        if judgement in ['R','T']:
            assert judgement!='R' or len(cells)==2
            answer=judgement
        else:
            answer=cells['ABC'.index(judgement)]
        t[r['ticket']].append((r['pass'],r['id'],cells,answer))
    assert len(seen)==sum(len(p['ids']) for p in panels)
    for values in t.values():
        values.sort()
        assert len(values)==2 and [r[0] for r in values]==[1,2]
        assert values[0][1]==values[1][1]
        assert sorted(values[0][2])==sorted(values[1][2])
        if len(set(values[0][2]))==len(values[0][2]):
            assert all(a!=b for a,b in zip(values[0][2],values[1][2]))
    return t

def reconstruct(q,work,pages,tri,choices):
    id=q['id']
    w=next(r for r in work if r['id']==id)
    before=next(b for b in pages if b['step'].startswith('g') and id in b['ids'])
    assert before['proof'][before['ids'].index(id)][0]['pixels']==q['pixels']
    b=next(b for b in pages if b['step'].startswith('p') and id in b['ids'])
    tiles=[(v['tile'],v['pixels']) for v in b['proof'][b['ids'].index(id)]]
    assert len({v[1] for v in tiles})==3
    pix={k:v['pixels'] for k,v in w['options'].items()}
    assert pix['O']==q['pixels']
    decode={v:k for k,v in pix.items()}
    bykey={decode[v[1]]:v for v in tiles}
    S=tiles['ABC'.index(w['vote']['at'])]
    assert decode[S[1]]==w['S']
    a,b=tri[id]
    assert a[1]==id and sorted(a[2])==sorted(tiles)
    assert all(len({t[1] for t in z})==3 for z in zip(tiles,a[2],b[2]))
    Q=S
    if a[3]==b[3] and a[3]!='T' and len({t[0] for t in tiles})==3:Q=a[3]
    assert decode[Q[1]]==choices[id]['Q']
    bykey.update(Q=Q,S=S)
    return bykey

def recover(inputs,start,end,choose,phase,register,read=lines):
    paired=any(q['wave']=='paired' for q in inputs)
    anchors=keyed(lines('../selection/choices')) if paired else {}
    choices=keyed(read('decisions/'+choose))
    tri=ballot(choose,read)
    comparisons=ballot(phase,read)
    assert set(tri)==set(choices)==set(q['id'] for q in inputs)
    if choose=='d':
        reference_tri=ballot('e',read)
        reference_choices=keyed(read('decisions/e'))
        assert set(reference_tri)==set(reference_choices)==set(choices)
    match={}
    for ticket,rows in comparisons.items():
        q=rows[0][1]
        key=(q,*sorted(c[0] for c in rows[0][2]))
        assert key not in match
        match[key]=ticket
    used=set()
    rebuilt=[]
    for cell in range(start,end+1):
        key=f'{cell:02d}'
        work=read('authors/'+key)
        pages=read('boards/a'+key)
        if choose=='d':
            old_arm=read('control/authors/'+key)
            old_frames=read('control/boards/b'+key)
        older=keyed(lines('../selection/authors/'+key)) if paired and cell<=25 else {}
        for q in [u for u in inputs if int(u['cell'])==cell]:
            id=q['id']
            bykey=reconstruct(q,work,pages,tri,choices)
            if q['wave'] in ('reserve','fresh'):
                assert choose=='d'
                shadow=reconstruct(q,old_arm,old_frames,reference_tri,reference_choices)
                assert shadow['O']==bykey['O']
                bykey.update(U=shadow['S'],B=shadow['Q'])
            if q['wave']=='paired':
                oldq=q['previous']
                old=older[oldq]
                p=anchors[oldq]['P']
                assert q['pixels']==old['source']
                bykey['P']=(old['tiles'][p],old['options'][p]['pixels'])
            for test,pair in register(q).items():
                l,r=[bykey[k] for k in pair]
                same=l[1]==r[1]
                display=not same and l[0]==r[0]
                votes=[]
                ticket=None
                if not same and not display:
                    ticket=match[id,*sorted([l[0],r[0]])]
                    used.add(ticket)
                    for _,ident,columns,chosen in comparisons[ticket]:
                        assert ident==id
                        votes.append(chosen if chosen in ('T','R') else 'W' if chosen[0]==l[0] else 'L')
                row=dict(id=id,test=test,pair=pair,cell=cell,same=same,display=display,ticket=ticket,votes=votes)
                row['result']=stat.result(row)
                rebuilt.append(row)
    assert set(comparisons)==used
    assert rebuilt==read('comparisons/'+phase)
    return rebuilt

def save_or_check(path,doc,record):
    text=json.dumps(doc,ensure_ascii=False,indent=2)+'\n'
    if record and not path.exists():
        with path.open('x',encoding='utf-8') as f:f.write(text)
    else:assert path.read_text(encoding='utf-8')==text,path

def primary(record=False):
    rows=catalog()
    def study(q):
        tests={'new-QO':'QO'} if q['wave']=='new' else {'paired-SP':'SP','paired-QP':'QP'}
        return {**tests,'main-QM':'QM','main-QS':'QS'}
    observations=recover(rows[:600],1,25,'c','j',study)
    result=scores(rows,observations)
    save_or_check(ROOT/'results.json',result,record)
    print('Verified independent re-selection and primary pairs by actual board positions, N =',len(observations))
    for key,z in {**result['primary'],**result['descriptive']}.items():
        print(key,'win/loss',z['w'],z['l'],'net',z['net'],'n',z['n'],'adjusted',z.get('pHolm','exploratory'))

def holdout(record=False):
    from scores import confirmation
    rows=catalog()
    def study(_):
        return {'reserve-'+p:p for p in ['QB','QO','QM','QS','SU','BO']}
    observations=recover(rows[600:],26,50,'d','k',study)
    result=confirmation(rows,observations)
    save_or_check(ROOT/'confirmation.json',result,record)
    print('Verified both arms and reserved comparisons by actual board positions, N =',len(observations))
    for key,z in {**result['primary'],**result['descriptive']}.items():
        print(key,'win/loss',z['w'],z['l'],'net',z['net'],'n',z['n'],'adjusted',z.get('pHolm','exploratory'))

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--record',action='store_true')
    parser.add_argument('--reserve',action='store_true')
    opt=parser.parse_args()
    (holdout if opt.reserve else primary)(opt.record)
