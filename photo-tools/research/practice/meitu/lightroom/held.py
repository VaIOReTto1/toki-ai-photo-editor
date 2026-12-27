"""Private in-memory check of held-out C settings and decoded reference grids. Post-lock only."""
from pathlib import Path
import csv,json,sys,re
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from library import blocked,open_ro,fields,FIELDS
from frame import verify as table

def c_values(root,held):
    assert len(held)==100
    p=root/'pairs/fivek'
    ids=','.join('?'for _ in held)
    pairs={}
    con=open_ro(p/'fivek.lrcat')
    query="""select f.baseName,i.id_local,s.text from AgLibraryFile f
      join Adobe_images i on i.rootFile=f.id_local
      join AgLibraryCollectionImage j on j.image=i.id_local
      join AgLibraryCollection c on j.collection=c.id_local
      join Adobe_imageDevelopSettings s on s.image=i.id_local
      where c.name='C' and length(s.text)>0 and substr(f.baseName,1,5) in ("""+ids+')'
    for name,i,s in con.execute(query,sorted(held)):
        sid=name[:5]
        assert sid in held and sid not in pairs
        pairs[sid]=(name,i,fields(s))
    con.close()
    assert set(pairs)==held
    copied=['Exposure','Brightness','Contrast','Saturation']
    out={}
    with (p/'edits.csv').open(encoding='utf-8-sig',newline='')as f:
        for row in csv.DictReader(f):
            k=row['id']
            if k not in held or row['expert']!='C':continue
            name,i,raw=pairs[k]
            assert k not in out and row['source']==name and int(row['image'])==i
            assert all(raw.get(u,'')==row[u] for u in FIELDS)
            item={u:row[u] for u in copied if row[u]!=''}
            assert all(re.fullmatch(r'[-+]?\d+(\.\d+)?',z) for z in item.values())
            out[k]={'known':item,'omitted':[u for u in FIELDS if u not in copied and row[u]!='']}
    assert set(out)==held
    return out

def read(root,batch):
    for name in ('results.json','review-plan.json','receipt.json','comparisons/k.jsonl'):
        assert (HERE/name).is_file(),'Missing locked stage '+name
    sys.path.insert(0,str(HERE.parents[1]/'selection'))
    from sample import stats
    frame={q['id']:q for q in table()}
    assert len(batch)==len(frame)==300
    assert len((HERE/'comparisons/k.jsonl').read_text().splitlines())==1800
    assert json.loads((HERE/'results.json').read_text())['primary']['QB']['n']==300
    assert len(json.loads((HERE/'receipt.json').read_text())['checks'])==50
    old=c_values(root,blocked())
    out={}
    for key,p in batch:
        assert key in frame and key not in out
        r=frame[key]
        sid=r['sid']
        expected={'portrait':'scale/xmp/cache/targetc/'+sid,'scene':'pairs/study/expertC/'+sid,
           'mobile':'scale/s24/cache/'+sid.replace('/','/srgb_images_style_0/')}[r['group']]+'.npy'
        assert p==expected
        file=(root/p).resolve()
        assert file.is_relative_to(root)
        grids=None
        if file.is_file():
            grid,pixels,_=stats(file)
            grids=[grid,pixels]
        out[key]={'reference':grids}
        if r['group']=='scene':out[key]['settings']=old[sid]
    assert set(out)==set(frame)
    return out

if __name__=='__main__':
    print(json.dumps(read(Path(sys.argv[1]).resolve(),json.load(sys.stdin))))
