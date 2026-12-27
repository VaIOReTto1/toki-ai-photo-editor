"""Read-only summary of the editing path actually selected in each historical catalog row.
Discard image IDs, paths, event times, white balance labels and raw event strings on export.
"""
import csv, json, re, sys
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path
from statistics import median
from library import blocked, open_ro, ROOT
LIGHT={'Exposure':'Exposure','Brightness':'Brightness','Contrast':'Contrast',
       'Black Clipping':'Shadows','Fill Light':'FillLight','Highlight Recovery':'HighlightRecovery',
       'Light Tones':'ParametricLights','Dark Tones':'ParametricDarks',
       'Highlight Tones':'ParametricHighlights','Shadow Tones':'ParametricShadows'}
COLOUR={'Vibrance':'Vibrance','Saturation':'Saturation'}
TAGS={**LIGHT,**COLOUR}
RESET={'Reset Settings','Synchronize Settings','Camera Raw Settings','Paste Settings','Previous Settings','Auto Tone'}
def family(tag):
    if tag in LIGHT: return 'L'
    if tag in COLOUR or tag in ('Temperature','Tint')or tag.startswith('White Balance:'): return 'C'
    return ''
def numeric(x):
    if x and re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)',x.strip()):
        return float(x)
def path(rows,selected,meta):
    if not selected:return 'noSelected',None
    positions=[j for j,v in enumerate(rows) if selected==v[0]]
    if not positions:return 'unmatched',None
    assert len(positions)==1
    end=positions[0]
    current=rows[:end+1]
    last=max((j for j,r in enumerate(current) if r[2] in RESET),default=-1)
    run=current[last+1:]
    pos=[(j,x[2],x[3],x[1])for j,x in enumerate(run) if x[2] and family(x[2])]
    seq=''.join(k for k,_ in groupby(family(v[1])for v in pos))
    duplicate=any(u[3] is None or u[3]==v[3]for u,v in zip(pos,pos[1:]))
    q=Counter(total=1,suffix=int(end<len(rows)-1),restart=int(last>=0),empty=int(not pos),
              tie=int(duplicate),firstLight=int(seq.startswith('L')),firstColour=int(seq.startswith('C')),
              both=int(len(seq)>=2),back=int(len(seq)>=3),lcl=int('LCL'in seq),clc=int('CLC'in seq),
              backUntied=int(len(seq)>=3 and not duplicate),bothUntied=int(len(seq)>=2 and not duplicate))
    no_wb=''.join(k for k,_ in groupby(family(v[1])for v in pos if v[1]in TAGS))
    q.update(bothSimple=int(len(no_wb)>=2),backSimple=int(len(no_wb)>=3))
    keys={}
    for t,column in TAGS.items():
        tagged=[(j,numeric(v)) for j,k,v,_ in pos if k==t]
        if not tagged:continue
        z=Counter(touched=1)
        keys[t]=z
        x=numeric(meta[column])
        if x is None or any(v is None for _,v in tagged):continue
        if abs(tagged[-1][1]-x)>.00501:continue
        z['verified']+=1
        if len(tagged)<2:continue
        z['again']+=1
        z['changed']+=int(len(set(v for _,v in tagged))>1)
        if not any(tagged[0][0]<j<tagged[-1][0]and k!=t for j,k,_,_ in pos):continue
        z['afterAnother']+=1
        a,b=tagged[0][1],tagged[-1][1]
        z['more']+=int(b>a);z['less']+=int(b<a);z['equal']+=int(b==a)
        z['cross']+=int(b*a<0)
    return 'ok',(q,keys,len(pos))
def walk(root):
    hold=blocked()
    base=root/'pairs'/'fivek'
    c=open_ro(base/'fivek.lrcat')
    with (base/'edits.csv').open(encoding='utf-8-sig',newline='')as f:
        meta={int(t['image']):t for t in csv.DictReader(f)if t['id']not in hold}
    assert len(meta)==24500
    query="""select s.image, s.historySettingsID, f.baseName,c.name
           from Adobe_imageDevelopSettings s
           join Adobe_images i on i.id_local=s.image
           join AgLibraryFile f on f.id_local=i.rootFile
           join AgLibraryCollectionImage a on a.image=i.id_local
           join AgLibraryCollection c on a.collection=c.id_local
           where c.name in ('A','B','C','D','E') and length(s.text)>0 and
           substr(f.baseName,1,5) not in ("""+','.join('?'for _ in hold)+')'
    chosen={}
    for image,key,label,expert in c.execute(query,sorted(hold)):
        assert image not in chosen
        assert (label[:5],expert)==(meta[image]['id'],meta[image]['expert'])
        chosen[image]=key
    assert set(chosen)==set(meta)
    raw=defaultdict(list)
    # Only these five collections, and no held-out session. No proprietary settings leave the cache.
    for i,uuid,date,name,value,row in c.execute(
        """select image,id_global,dateCreated,name,valueString,id_local from Adobe_libraryImageDevelopHistoryStep
           where image in (select image from ("""+query+'))',sorted(hold)):
        assert i in meta
        raw[i].append((uuid,date,name or '',value,row))
    c.close()
    status=Counter();photos=defaultdict(dict)
    stats={e:Counter() for e in 'ABCDE'}
    sizes=defaultdict(list)
    touched={k:Counter()for k in TAGS}
    for i,item in meta.items():
        events=sorted(raw[i],key=lambda r:(r[1]is not None,r[1],r[4]))
        check=[v for v in events if v[2] and not v[2].startswith(('Import','Snapshot:','Export'))]
        assert len(check)==int(item['steps'])
        assert '|'.join(v[2]for v in check)==item['action_order']
        state,info=path(events,chosen[i],item);status[state]+=1
        if info:
            counts,keys,n=info
            expert=item['expert']
            stats[expert].update(counts)
            photos[item['id']][expert]=counts
            sizes[expert].append(n)
            for t,r in keys.items():touched[t].update(r)
    sizes['all']=[k for xs in sizes.values()for k in xs]
    stats['all']=sum(stats.values(),Counter())
    names=['total','suffix','restart','empty','tie','firstLight','firstColour','both','back','lcl','clc','backUntied','bothUntied','bothSimple','backSimple']
    shared=[v for v in photos.values() if len(v)==5]
    match={e:sum([p[e] for p in shared],Counter()) for e in 'ABCDE'}
    return dict(shared={e:{k:v[k] for k in names}for e,v in match.items()},source=len(chosen),steps=sum(map(len,raw.values())),status=dict(status),
                paths={e:{**{k:s[k] for k in names},'median':median(sizes[e])if sizes[e] else None}for e,s in stats.items()},
                by={t:{k:r[k] for k in ('touched','verified','again','changed','afterAnother','more','less','equal','cross')}for t,r in touched.items()})
if __name__=='__main__':
    assert len(sys.argv)==2
    print(json.dumps(walk(Path(sys.argv[1])),indent=2))
