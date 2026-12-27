"""Read licensed archive statistics. No photos, raw catalog records or personal fields are written."""
from collections import Counter,defaultdict
from pathlib import Path
from statistics import median
import csv,json,hashlib,sqlite3,re,sys
ROOT=Path(__file__).resolve().parent
def digest(x):return hashlib.sha256(x).hexdigest()
def tab(p):return csv.DictReader(p.open(encoding='utf-8-sig',newline=''))
def table():
    return list(csv.DictReader((ROOT/'inputs.tsv').read_text().splitlines(),delimiter='\t'))
def blocked():
    r={q['sid'] for q in table() if q['group']=='scene'}
    assert len(r)==100
    return r
def open_ro(path):
    assert path.is_file()
    c=sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    c.execute('pragma query_only=on')
    c.execute('pragma temp_store=memory')
    return c
FIELDS='Exposure Brightness Contrast Shadows FillLight HighlightRecovery Vibrance Saturation Temperature Tint WhiteBalance ParametricLights ParametricDarks ParametricShadows ParametricHighlights Clarity ProcessVersion ToneCurveName'.split()
def fields(s):
    return {k:v.strip(' " ') for k,v in re.findall(r'(?:^s = \{|\n) *(\w+) = ("[^"\n]+"|[^,}\n]+)',s) if k in FIELDS}
def archive(root):
    hold=blocked()
    t=root/'pairs/fivek'
    keys=','.join('?' for _ in hold)
    versions={};name={}
    for fname in ['inputs','edits']:
        for row in tab(t/(fname+'.csv')):
            if row['id'] in hold:continue
            k=(row['id'],row['expert'])
            assert k not in versions
            versions[k]=row
            assert row['source'][:5]==k[0]
            if k[1]=='InputAsShotZeroed':
                assert all(row[q]=='0' for q in FIELDS[:4])
                name[k[0]]=row['source']
    assert len(versions)==29400 and len(name)==4900
    seen=set()
    query="""SELECT f.baseName,i.id_local,c.name,s.text FROM AgLibraryFile f
    JOIN Adobe_images i ON i.rootFile=f.id_local
    JOIN AgLibraryCollectionImage j ON j.image=i.id_local
    JOIN AgLibraryCollection c ON j.collection=c.id_local
    JOIN Adobe_imageDevelopSettings s ON s.image=i.id_local
    WHERE c.name IN ('A','B','C','D','E','InputAsShotZeroed') AND length(s.text)>0
    AND substr(f.baseName,1,5) NOT IN ("""+keys+')'
    con=open_ro(t/'fivek.lrcat')
    for label,image,expert,s in con.execute(query,sorted(hold)):
        k=(label[:5],expert)
        row=versions[k]
        assert k not in seen and image==int(row['image']) and name[k[0]]==label==row['source']
        seen.add(k);values=fields(s)
        assert all(values.get(f,'')==row[f] for f in FIELDS)
    assert seen==set(versions)
    con.close()
    records=[r for (sid,e),r in versions.items() if e!='InputAsShotZeroed']
    first=Counter();black=Counter();pairs={}
    def action(r):return r['action_order'].split('|')
    for r in records:
        first.update([next((x for x in action(r)if x in {'Contrast','Saturation','Exposure','Brightness','Black Clipping','Recovery','Fill Light','Vibrance'}),'other')])
    for r in tab(t/'history.csv'):
        if r['id'] in hold or r['control']!='Black Clipping':continue
        pairs[r['id'],r['expert']]=r['value']
    for k,v in pairs.items():
        if re.fullmatch(r'[-+]?\d+(\.\d+)?',v):
            black['numeric']+=1
            black['matched']+=int(float(v)==float(versions[k]['Shadows']))
        else:black['other']+=1
    print('Catalog values matched',len(seen),'legacy rows',dict(black),file=sys.stderr,flush=True)
    stats=defaultdict(list);grid={};dupes=set();valid={};before={}
    for obs in tab(root/'scale/experts/measured.csv'):
        if obs['dataset']!='FiveK' or obs['id'] in hold:continue
        k=(obs['id'],obs['expert'])
        assert k not in valid and k in versions
        assert grid.setdefault(k[0],obs['input_grid'])==obs['input_grid']
        valid[k]=int(obs['used'])
        if not valid[k]:continue
        pair=(obs['input_grid'],obs['output_grid'])
        assert pair[0]!=pair[1] and pair not in dupes
        dupes.add(pair)
        r=versions[k]
        def f(n):return float(obs[n])
        assert f('aspect_error')<=.04501 and f('corr')>=.79999 and f('mae')>=.99999
        before[k[0]]=f('input_mean')
        result=dict(exp=float(r['Exposure']),light=float(r['Brightness']),contrast=float(r['Contrast']),
          blacks=float(r['Shadows']),low=f('d_low'),high=f('d_high'),u=f('input_mean'),
          mean=f('after_mean')-f('input_mean'),colour=f('after_chroma')-f('input_chroma'),
          saturation=None if not r['Saturation'] else float(r['Saturation']),
          direction=f('d_high')-f('d_low'))
        stats[k[0]].append((k[1],result))
    assert len(valid)==24500 and len(stats)<=4900
    rows=[z for cases in stats.values() for _,z in cases]
    def num(z,col):return round(median(r[col] for r in z),2) if z else None
    def describe(z):
        return [len(z),*[num(z,col)for col in 'exp light contrast blacks mean low high direction colour'.split()]]
    summary={}
    for e in 'ABCDE':summary[e]=describe([r for cases in stats.values() for a,r in cases if a==e])
    categories=[
      ('same0',lambda z:z['exp']==0),('same1',lambda z:z['exp']==1),
      ('high',lambda z:z['u']>=160),('dark',lambda z:z['u']<80),
      ('down',lambda z:z['exp']<-.01),('up',lambda z:z['exp']>.01)]
    for n,fn in categories:summary[n]=describe([z for z in rows if fn(z)])
    def multi(ids):
        compare=Counter()
        for cases in stats.values():
            cases=[p for p in cases if p[0] in ids]
            if len(cases)!=len(ids):continue
            compare['all']+=1
            scores=[r for _,r in cases]
            if min(r['exp']for r in scores)<=-.25 and max(r['exp']for r in scores)>=.25: compare['opposite']+=1
            if min(r['mean']for r in scores)<=-5 and max(r['mean']for r in scores)>=5: compare['spread']+=1
            pairs=[(r,s) for r in scores for s in scores if r['exp']>=s['exp']+.5]
            if pairs:
                compare['half']+=1
                compare['allPairs']+=len(pairs)
                compare['reversePairs']+=sum(r['mean']<=s['mean']-5 for r,s in pairs)
                compare['positivePairs']+=sum(r['mean']>=s['mean']+5 for r,s in pairs)
                if all(r['mean']>=s['mean']+5 for r,s in pairs):compare['allPositive']+=1
                far=max(pairs,key=lambda p:p[0]['exp']-p[1]['exp'])
                compare['farReverse']+=int(far[0]['mean']<=far[1]['mean']-5)
                compare['farPositive']+=int(far[0]['mean']>=far[1]['mean']+5)
                if any(r['mean']<=s['mean']-5 for r,s in pairs):compare['reverse']+=1
            close=[(r,s) for j,r in enumerate(scores) for s in scores[:j] if r['exp']==s['exp']]
            if close:
                compare['equal']+=1
                compare['equalPairs']+=len(close)
                compare['differentPairs']+=sum(abs(r['mean']-s['mean'])>=10 for r,s in close)
                if any(abs(r['mean']-s['mean'])>=10 for r,s in close):compare['different']+=1
        return compare
    compare=multi('ABCDE')
    official=multi('ABDE')
    from itertools import combinations
    dyads={''.join(p):multi(p) for p in combinations('ABCDE',2)}
    def count(key,test,contrary):
        return [sum(1 for z in rows if test(z)),sum(1 for z in rows if test(z) and contrary(z))]
    events={
        'brighter':count('',lambda r:r['exp']<=-.25,lambda r:r['mean']>=5),
        'dimmer':count('',lambda r:r['exp']>=.25,lambda r:r['mean']<=-5),
        'lowLight':count('',lambda r:r['mean']>=10,lambda r:r['low']<=0),
        'saturation':count('',lambda r:r['saturation'] is not None and r['saturation']>=5,lambda r:r['colour']<-1),
        'recovery':count('',lambda r:r['exp']>=.25,lambda r:r['high']<0),
        'lighterDark':count('',lambda r:r['blacks']>=10,lambda r:r['low']>=5)}
    mixed=Counter();unique=set()
    for cat in [100,681]:
        source=root/'scale/phase100/pro/LocHDR LR catalog'/f'{cat} images.lrcat'
        con=open_ro(source)
        for label,s in con.execute("""select f.baseName,d.text from Adobe_imageDevelopSettings d
                    join Adobe_images i on i.id_local=d.image join AgLibraryFile f on i.rootFile=f.id_local
                    where substr(f.baseName,1,5) not in ("""+keys+')',sorted(hold)):
            sid=label[:5]
            assert sid not in hold and sid not in unique and sid in name
            unique.add(sid)
            active=re.findall('CorrectionActive = true,(.*?)What = "Correction" }',s,re.S)
            assert len(active)==s.count('CorrectionActive = true')==s.count('What = "Correction"')
            mixed['n']+=1;mixed['blocks']+=len(active)
            for legacy,modern in [('Exposure','Exposure2012'),('Contrast','Contrast2012'),('Shadows','Shadows2012')]:
                ordinary=re.search(r'\b'+legacy+r' = ([-\d.]+)',s)
                new=re.search(r'\b'+modern+r' = ([-\d.]+)',s)
                if ordinary and new:
                    mixed['both'+legacy]+=1
                    if float(ordinary[1])*float(new[1])<0:mixed['opp'+legacy]+=1
            offsets=[float(re.search(r'\bLocalExposure2012 = ([^,]+),',b)[1]) for b in active]
            if min(offsets,default=0)<0<max(offsets,default=0):mixed['directions']+=1
        con.close()
    return dict(held=len(hold),checked=len(versions),source=len(grid),valid=len(dupes),versions=Counter(r['ProcessVersion']for r in records),
                latest=black,first=first,groups=summary,counts=events,within=compare,official=official,dyads=dyads,local=mixed)
if __name__=='__main__':
    assert len(sys.argv)==2
    print(json.dumps(archive(Path(sys.argv[1])),indent=2))
