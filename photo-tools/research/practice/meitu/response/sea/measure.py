#!/usr/bin/env python3
"""重测已列 SHA-256 的公开美图手机教程截图。仅读取，不生成图片。"""
import os, argparse, json, hashlib, io, re
from pathlib import Path
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["OMP_NUM_THREADS"]="1"
import numpy as np
from scipy import ndimage as nd, optimize
from PIL import Image
ROOT=Path(__file__).resolve().parent
SRC=json.loads((ROOT/'sources.json').read_text())
W=np.array([.2126,.7152,.0722])
# 文件、预览左、上、宽、高。坐标按原图像素中心，矩形为左闭右开。
# 布局裁去了 T、A 的 a 底部，T 的 d 右缘，拟合时以同篇 c 的内区为准。
PANEL={
'Ga':('G2',0,68,473,671),'Gb':('G3',0,68,473,671),'Gh':('G4',0,68,473,671),
'Gs':('G5',0,68,473,671),'Gl':('G6',0,68,473,671),
'Pa':('P2',0,77,494,742),'Pb':('P2',531,21,492,737),'Pc':('P3',0,77,494,742),
'Pd':('P3',530,49,494,742),'Pe':('P4',0,28,504,758),
'Ta':('T2',0,115,496,633),'Tb':('T2',528,56,496,661),'Tc':('T3',0,116,495,661),
'Td':('T3',541,89,483,660),
'Wa':('W2',0,104,503,671),'Wb':('W2',521,45,503,670),'Wc':('W3',0,31,525,701),
'Da':('D2',0,130,482,643),'Db':('D2',542,73,482,643),'Dc':('D3',0,128,482,643),
'Dd':('D3',542,83,482,643),
'Aa':('A3',0,106,499,640),'Ab':('A3',523,46,501,668),'Ac':('A4',0,108,498,667),
'Ad':('A4',524,80,500,667),
'Vb':('V3',0,97,473,631),'Vc':('V4',0,110,458,611),'Vd':('V4',561,43,463,617),
'Cb':('C3',0,254,473,316),'Cc':('C4',0,313,470,313),'Cd':('C4',556,253,468,313),
'Mc':('M3',0,108,500,667),'Md':('M3',524,78,500,668),'Me':('M4',0,6,552,736),
'Fc':('F3',0,126,521,694),'Fd':('F3',559,97,521,694)}
# 每篇所有比较，包括换页与跨步核对，同图使用同一网格。M、F 已在旧表。
PAIRS={'G':'ab bh bs bl','P':'ab bc ac cd de ce ae','T':'ab bc ac cd ad',
'W':'ab bc ac','D':'ab bc ac cd ad','A':'ab bc ac cd ad','V':'bc cd bd',
'C':'bc cd bd','M':'cd de ce','F':'cd'}
# 框与排除区用参考面板所在 JPEG 的绝对坐标；G 参考 b，其余一律 c。
AREA={
'G':[(8,82,457,680),(387,105,457,186)],
'P':[(14,160,469,747)],'T':[(12,195,470,722)],
'W':[(16,120,504,707),(215,610,312,699)],
'D':[(10,217,466,753)],'A':[(11,191,479,733),(211,671,301,732),(10,680,88,733)],
'V':[(11,204,443,668)],'C':[(9,324,460,615)],'M':[(14,191,482,751)],'F':[(16,211,502,799)]}
ROI={
'G':dict(steps=[20,631,77,680],leaves=[295,205,367,238],shade=[351,339,430,414],
          face=[226,325,242,342],dress=[206,391,266,525],grass=[83,263,112,295]),
'P':dict(hair=[173,211,202,242],cheek=[237,269,272,290],arm=[150,363,180,439],
          lace=[264,460,331,546],skirt=[157,609,284,733],bokeh=[58,295,92,329],
          hedge=[14,451,76,509],leaf=[390,648,438,719]),
'T':dict(hair=[298,387,328,450],cheek=[274,344,304,369],arm=[351,462,374,512],
          shirt=[240,502,274,553],table=[58,677,188,715],hedge=[70,207,177,309]),
'W':dict(shirt=[215,486,243,520],cheek=[239,377,251,386],tiles=[38,618,173,690],
           machine=[412,430,440,498],wall=[85,132,137,225],shoe=[405,667,440,688]),
'D':dict(cup=[360,463,390,503],chair=[105,352,168,430],cake=[223,628,302,654],
          wall=[165,238,302,315],window=[14,221,50,251],reflection=[15,604,80,688]),
'A':dict(hair=[200,241,253,280],cheek=[246,336,279,359],arm=[361,525,392,599],
          shirt=[248,546,319,594],phone=[152,694,191,726],wall=[65,257,143,304],collar=[247,470,265,477]),
'V':dict(sky=[32,224,310,298],cheek=[214,404,231,419],shirt=[223,491,282,636],
          shade=[63,621,137,662],hair=[259,384,290,440]),
'C':dict(glass=[66,518,177,545],wall=[305,390,365,474],menu=[146,388,278,465],
          apron=[181,481,207,502],counter=[111,569,310,605],window=[423,391,456,434]),
'M':dict(hair=[177,316,195,363],cheek=[210,349,232,373],jeans=[167,656,271,737],
          wall=[354,463,445,557]),'F':dict(hair=[206,476,227,504],cheek=[229,520,244,532],
          sky=[287,212,450,243],grass=[60,360,212,411])}
def load(folder,online=False):
    m={}; files={**SRC['files'],**SRC['reused']}
    for key,f in files.items():
        url=f['url']
        if online:
            import subprocess
            pat=r'https://(?:photofleem\.com/wp-content/uploads/2024/06/Meitu-|(?:live|farm5|farm8)\.staticflickr\.com/[0-9]+/)[A-Za-z0-9_-]+\.jpg'
            if re.fullmatch(pat,url) is None: raise ValueError(url)
            raw=subprocess.check_output(['curl','--disable','--proto','=https','--max-time','45','--retry','2','--max-filesize','500000','-fsS',url])
        else:
            p=folder/(key+'.jpg')
            raw=(p if p.is_file() else folder/Path(url).name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=f['sha256']: raise ValueError(key+' SHA 不符')
        im=Image.open(io.BytesIO(raw))
        if im.size!=(f['w'],f['h']) or im.mode!='RGB' or im.format!='JPEG': raise ValueError(key+' 类型或尺寸不符')
        m[key]=np.asarray(im)
    return {k:m[f][y:y+h,x:x+w] for k,(f,x,y,w,h) in PANEL.items()}
def inside(x,y,box):
    a,b,c,d=box
    return (x>=a)&(x<c)&(y>=b)&(y<d)
def coordinates(key):
    masks=AREA[key]
    a,b,c,d=masks[0]
    y,x=np.mgrid[b:d,a:c].reshape(2,-1)
    for box in masks[1:]:
        ok=~inside(x,y,box);x,y=x[ok],y[ok]
    roi={k:inside(x,y,box) for k,box in ROI[key].items()}
    assert all(m.sum()>=100 for m in roi.values())
    return x,y-PANEL[key+('b' if key=='G' else 'c')][2],roi
def texture(a,sigma):
    # 仅用局部纹理求空间配准，颜色、明暗读数全部读取最近的原始像素。
    y=a@W
    h=nd.gaussian_filter(y,sigma)-nd.gaussian_filter(y,sigma*4)
    return h/(4+nd.gaussian_filter(h*h,4*sigma))**.5
def at(a,x,y):
    return nd.map_coordinates(a,(y,x),order=1,prefilter=False,mode='nearest')
def warp(t,x,y):return x*t[2]+t[0],y*t[3]+t[1]
def align(ref,other,x,y,label):
    # 锚定一张图，通过 4 像素网格交错留出一半；非等比的宽高仅补偿截图拼接。
    step=(x%4==0)&(y%4==0)
    odd=(x//4+y//4)%2==1
    fit=step&odd;test=step&~odd
    ux,uy=x[fit],y[fit]
    s=1. if label in ('Ta','Td','Aa') else other.shape[0]/ref.shape[0]
    t=[0.,0.,s,s]
    for sig in (2.5,1.0):
        f=texture(ref,sig);g=texture(other,sig*s)
        if label[0]=='G':continue
        target=f[uy,ux]
        def error(v):return at(g,*warp(v,ux,uy))-target
        t=optimize.least_squares(error,t,loss='soft_l1',f_scale=.28,x_scale=[1,1,.002,.002],max_nfev=35).x
    xp,yp=x[test],y[test];v,w=warp(t,xp,yp);z=f[yp,xp]
    ncc=np.corrcoef(z,at(g,v,w))[0,1]
    offsets=[]
    for i in range(4):
        for j in range(5):
            m=(((xp-xp.min())*4//(np.ptp(xp)+1)==i)&((yp-yp.min())*5//(np.ptp(yp)+1)==j))
            if m.sum()<50 or np.std(z[m])<.14:continue
            def local(d):return at(g,v[m]+d[0],w[m]+d[1])-z[m]
            d=optimize.least_squares(local,[0.,0.],loss='soft_l1',f_scale=.28,bounds=(-3,3),max_nfev=18).x
            offsets.append(np.linalg.norm(d))
    return t,dict(transform=t,ncc=ncc,blocks=len(offsets),offset50_90_max=np.percentile(offsets,[50,90,100]))
def hsl(rgb):
    top=rgb.max(axis=1); bot=rgb.min(axis=1);delta=top-bot
    r,g,b=rgb.T
    h=np.select([top==r,top==g],[(g-b)/np.maximum(1,delta),2+(b-r)/np.maximum(1,delta)],4+(r-g)/np.maximum(1,delta))
    return h*60%360,100*delta/np.maximum(255-np.abs(top+bot-255),1),50*(top+bot)/255
def gather(img,x,y):
    x=np.rint(x).astype(int);y=np.rint(y).astype(int)
    assert x.min()>1 and y.min()>1 and x.max()<img.shape[1]-2 and y.max()<img.shape[0]-2
    p=img[y,x].astype(float); l=p@W
    spread=np.ptp(p,axis=1);rb=p[:,0]-p[:,2]
    f=img@W
    flat=(nd.maximum_filter(f,3)-nd.minimum_filter(f,3))[y,x]<=12
    shifts=[]
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
        q=img[y+dy,x+dx].astype(float)
        shifts.append([q@W-l,np.ptp(q,axis=1)-spread,q[:,0]-q[:,2]-rb])
    return dict(rgb=p,Y=l,C=spread,RB=rb,hsl=hsl(p),flat=flat,shifts=np.asarray(shifts))
def summary(a,b,mask,colour=False):
    n=int(mask.sum())
    if n<1:return dict(n=0)
    y=a['Y'][mask];z=b['Y'][mask]
    out=dict(n=n,Y0=y.mean(),dY=(z-y).mean(),dC=(b['C'][mask]-a['C'][mask]).mean(),
             dRB=(b['RB'][mask]-a['RB'][mask]).mean(),
             shift1=np.abs(b['shifts'][:,:,mask].mean(2)).max(0))
    if colour:
        p=a['rgb'][mask];q=b['rgb'][mask];h,s,l=a['hsl'];h1,s1,l1=b['hsl']
        good=mask&(a['C']>=18)&(b['C']>=18)
        dh=(h1[good]-h[good]+180)%360-180
        out.update(rgb0=p.mean(0),dRGB=(q-p).mean(0),C0=a['C'][mask].mean(),
            nHue=int(good.sum()),dH=dh.mean() if len(dh)>50 else None,
            S0=s[mask].mean(),dS=(s1[mask]-s[mask]).mean(),dL=(l1[mask]-l[mask]).mean(),
            span=[np.ptp(np.percentile(v,[10,90])) for v in [y,z]],p10med90=np.percentile(z-y,[10,50,90]),
            maeRGB=np.abs(p-q).mean(),over8=(np.abs(p-q).max(1)>8).sum())
    return out
def evaluate(a,b,rois,green):
    allpix=np.ones(len(a['Y']),bool)
    row=dict(overall=summary(a,b,allpix,True),roi={k:summary(a,b,m,True) for k,m in rois.items()})
    for name,base in [('tone',allpix),('flatTone',a['flat'])]:
        row[name]={}
        for lo,hi in [(0,55),(55,110),(110,165),(165,220),(220,256)]:
            m=base&(a['Y']>=lo)&(a['Y']<hi)
            row[name][str(lo)]=summary(a,b,m)
    if green:
        h,s,l=a['hsl']
        row['bins']={}
        for lo in range(0,360,20):
            m=(a['C']>=18)&(l>=8)&(l<=92)&(h>=lo)&(h<lo+20)
            if m.sum()>200: row['bins'][str(lo)]=summary(a,b,m,True)
    return row
def cell_stats(a,b,step,flat):
    # RGB 各通道分宽 step 的等宽箱，并维持粗亮度档。避免仅按大档比较不同起点。
    idx=np.arange(len(a['Y']))
    if flat:idx=idx[a['flat']]
    rgb=a['rgb'][idx].astype('i4')
    tone=(a['Y'][idx]//55).astype('i4')
    cells=np.column_stack((tone,rgb//step))
    labels,inverse,n=np.unique(cells,axis=0,return_inverse=True,return_counts=True)
    vectors=np.stack([a['Y'][idx],b['Y'][idx]-a['Y'][idx],b['C'][idx]-a['C'][idx],
                      *[z[idx] for z in b['shifts'][:,0]]])
    values=np.stack([np.bincount(inverse.ravel(),weights=v)/n for v in vectors],axis=1)
    return {tuple(k):(int(size),v) for k,size,v in zip(labels,n,values) if size>=20}
def matched(tab1,tab2):
    keys=sorted(tab1.keys()&tab2.keys())
    out={}
    for lo in [-1,0,1,2,3,4]:
        take=[k for k in keys if lo<0 or k[0]==lo]
        if not take:continue
        w=np.array([min(tab1[k][0],tab2[k][0]) for k in take])
        def row(tab):
            v=np.average([tab[k][1] for k in take],axis=0,weights=w)
            return dict(Y0=v[0],dY=v[1],dC=v[2],shift1Y=max(abs(v[3:])))
        out['all' if lo<0 else str(lo*55)]=dict(nCells=len(w),mass=w.sum(),left=row(tab1),right=row(tab2))
    return out
def tiles(a,b,x,y):
    """原图 4×4 块。每次删去一块，重算共同颜色及对应权重。"""
    tile=((y-y.min())*4//(np.ptp(y)+1))*4+((x-x.min())*4//(np.ptp(x)+1))
    idx=a['flat']; x0=a['rgb'][idx].astype(int)//8
    label=(a['Y'][idx]//55).astype('i4')*(32**3)+x0@np.array([1024,32,1])
    unique,inverse=np.unique(label,return_inverse=True)
    cell=inverse.ravel()*16+tile[idx]
    n=np.bincount(cell,minlength=16*len(unique)).reshape(-1,16)
    dy=np.bincount(cell,weights=(b['Y']-a['Y'])[idx],minlength=16*len(unique)).reshape(-1,16)
    return unique,n,dy
def leave_out(left,right):
    keys,ii,jj=np.intersect1d(left[0],right[0],return_indices=True)
    def tab(t,subset):
        count=t[1][subset]; total=t[2][subset]
        N=count.sum(1);T=total.sum(1)
        def delete(i):
            n=N-count[:,i] if i is not None else N
            s=T-total[:,i] if i is not None else T
            return n,s/np.maximum(n,1)
        return delete
    l=tab(left,ii);r=tab(right,jj)
    def compare(i,j,band):
        nl,yl=l(i);nr,yr=r(j);weights=np.minimum(nl,nr)
        ok=(weights>=20)
        if band>=0:ok &= (keys//(32**3)==band)
        if not ok.any():return None
        return np.average(yl[ok]-yr[ok],weights=weights[ok]),int(weights[ok].sum())
    out={}
    for band in [-1,0,1,2,3,4]:
        ref=compare(None,None,band)
        if ref is None:continue
        rows=[compare(i,None,band) for i in range(16)]+[compare(None,i,band) for i in range(16)]
        a=np.array([q for q in rows if q is not None])
        out[str(55*band) if band>=0 else 'all']=dict(delta=ref[0],mass=ref[1],trials=len(a),
            dRange=[a[:,0].min(),a[:,0].max()],massRange=[int(a[:,1].min()),int(a[:,1].max())])
    return out
def pink(data):
    # 仅按 c 的平坦处和起始 Y′ 分档，直比每一步对原来同一批位置的贡献。
    c,d,e=(data[k] for k in 'cde')
    rows={}
    for lo in [0,55,110,165,220]:
        idx=((c['Y']//55)==lo//55)&c['flat']
        def shift(frame):return np.abs(frame['shifts'][:,0,idx].mean(1)).max()
        rows[str(lo)]=dict(n=idx.sum(),Y=[p['Y'][idx].mean() for p in (c,d,e)],
            added=[(u['Y'][idx]-v['Y'][idx]).mean() for v,u in ((c,d),(d,e),(c,e))],
            shift1DE=[shift(d),shift(e)])
    return rows
def green(data,roi):
    # 将相同的起点色带和实物框投到每张分支，比较趋近中性的点。
    b=data['b'];h,s,l=b['hsl'];out={}
    for name,box in {**roi,'green':(h>=80)&(h<160),'yellow':(h>=40)&(h<60)}.items():
        subset={}
        for threshold in [12,18,24]:
            m=box&(b['C']>=threshold)&(l>=8)&(l<=92)
            if m.sum()<100:continue
            row={'n':m.sum()}
            for k in 'ahsl':
                y=data[k]
                diff=(y['rgb']-b['rgb'])[m]
                ok=m&(y['C']>=threshold)
                dh=(y['hsl'][0][ok]-h[ok]+180)%360-180
                row[k]=dict(dY=(y['Y']-b['Y'])[m].mean(),dC=(y['C']-b['C'])[m].mean(),
                  nLost=m.sum()-ok.sum(),over8=(np.abs(diff).max(1)>8).sum(),nHue=ok.sum(),
                  dH=dh.mean() if ok.sum()>=100 else None)
            subset[str(threshold)]=row
        out[name]=subset
    return out

def plain(o):
    if isinstance(o,dict):return {str(k):plain(v) for k,v in o.items()}
    if isinstance(o,(tuple,list,np.ndarray)):return [plain(v) for v in o]
    if isinstance(o,(float,np.floating)):return round(float(o),6)
    if isinstance(o,np.integer):return int(o)
    return o
def reproduce(folder=None,online=False):
    ims=load(folder,online)
    result={'registration':{},'pairs':{},'matching':{}}
    cells={}; parts={};result["leaveOut"]={}
    for key,pairs in PAIRS.items():
        x,y,roi=coordinates(key)
        ref=key+('b' if key=='G' else 'c')
        data={}
        for name,img in ims.items():
            if name[0]!=key:continue
            t=[0.,0.,1.,1.]
            if name!=ref:
                t,check=align(ims[ref],img,x,y,name)
                result['registration'][name]=check
            data[name[1]]=gather(img,*warp(t,x,y))
        if key=='G':result['green']=green(data,roi)
        if key=='P':result['pink']=pink(data)
        for pair in pairs.split():
            a,b=(data[state] for state in pair)
            name=key+pair; result['pairs'][name]=evaluate(a,b,roi,key=='G')
            if name in ('Acd','Mde','Pcd','Fcd','Tcd','Mcd'):
                parts[name]=tiles(a,b,x,y)
                cells[name]={str(step)+('_flat' if flat else ''):cell_stats(a,b,step,flat)
                             for step,flat in [(8,True),(16,True),(8,False)]}
        print('已测',key,flush=True)
    for L,R in [('Acd','Mde'),('Pcd','Fcd'),('Tcd','Mcd')]:
        result['leaveOut'][L+'_'+R]=leave_out(parts[L],parts[R])
        result['matching'][L+'_'+R]={k:matched(cells[L][k],cells[R][k]) for k in cells[L]}
    return plain(result)
def report(data):
    print('组别  点数       ΔR      ΔG      ΔB      ΔY      ΔC    ±1 px 亮度偏差')
    for name,row in data['pairs'].items():
        f=row['overall']
        print(name,'%7d'%f['n'],' '.join('%7.2f'%v for v in f['dRGB']+[f['dY'],f['dC'],f['shift1'][0]]))
def verify(data):
    trials=SRC['trials'];files={**SRC['files'],**SRC['reused']}
    reads=json.loads((ROOT/'readings.json').read_text())
    assert set(files)=={p[0] for p in PANEL.values()}
    assert len(SRC['files'])==20 and len(SRC['reused'])==3
    assert all(re.fullmatch(r'[0-9a-f]{64}',f['sha256']) for f in files.values())
    assert all(x>=0 and y>=0 and x+w<=files[f]['w'] and y+h<=files[f]['h'] for f,x,y,w,h in PANEL.values())
    assert {p['urls'][0] for p in trials}=={q['page'] for q in SRC['files'].values()}
    for name,row in reads.items():
        assert row[0]==PANEL[name][0]
        f=files[row[0]]
        for pos in row[3:6]:
            if pos is None:continue
            for x,y in (pos if isinstance(pos[0],list) else [pos]):
                assert 0<=x<f['w'] and 0<=y<f['h']
    for trial in trials:
        pair=trial['id'][4:]
        assert trial['urls']==[files[PANEL[pair[0]+pair[-1]][0]]['page']]
        value=reads[pair[0]+pair[-1]][2]
        values=value if isinstance(value,list) else [value]
        assert len(values)==len(trial['tags'])
        for n,tag in zip(values,trial['tags']):
            assert int(n)!=0 and ('+' if n>0 else '-')==tag[0]
            assert ('+'+str(n) if n>0 else '−'+str(-n)) in trial['setting']
    assert len(files)==len({f['sha256'] for f in files.values()})==23
    assert len(set(r['id'] for r in trials))==len(trials)==11
    assert {r['id'][4:] for r in trials}==set('Gbh Gbs Gbl Pcd Pde Tcd Wbc Acd Dcd Vcd Ccd'.split())
    assert set(data['pairs'])=={k+s for k,v in PAIRS.items() for s in v.split()}
    assert set(data['registration'])==set(PANEL)-{'Gb'}-{k+'c' for k in PAIRS if k!='G'}
    for name,row in data['registration'].items():
        assert row['ncc']>.94 and row['offset50_90_max'][1]<.45,name
    for k,r in data['pairs'].items():
        assert r['overall']['n']==sum(t['n'] for t in r['tone'].values())
        assert set(r['roi'])==set(ROI[k[0]])
        assert abs(np.array(r['overall']['dRGB'])@W-r['overall']['dY'])<.00001
    for key,chain in [('P','cde'),('P','ace'),('M','cde'),('A','acd'),('D','acd'),('C','bcd'),('V','bcd')]:
        u,v,w=chain
        x,y,z=[data['pairs'][key+p] for p in (u+v,v+w,u+w)]
        for label in ['overall',*ROI[key]]:
            sections=[row[label] if label=='overall' else row['roi'][label] for row in (x,y,z)]
            for metric in ['dY','dC','dRB']:
                i,j,k=(p[metric] for p in sections)
                assert abs(i+j-k)<.00001
    for box,levels in data['green'].items():
        for threshold,row in levels.items():
            for state in 'ahsl':
                assert row[state]['nLost']+row[state]['nHue']==row['n']
                assert 0<=row[state]['over8']<=row['n']
    for band,row in data['pink'].items():
        assert abs(sum(row['added'][:2])-row['added'][2])<.00001
        for k,j in [('Pcd',0),('Pce',2)]:
            p=data['pairs'][k]['flatTone'][band]
            assert p['n']==row['n'] and abs(row['added'][j]-p['dY'])<.00001
    for name,row in data['matching'].items():
        for band,aux in data['leaveOut'][name].items():
            t=row['8_flat'][band]
            assert t['mass']==aux['mass']
            assert abs(t['left']['dY']-t['right']['dY']-aux['delta'])<.00001
        for mode,rec in row.items():
            for side in ['left','right']:
                for metric in ('Y0','dY','dC'):
                    weighted=sum(v['mass']*v[side][metric] for k,v in rec.items() if k!='all')/rec['all']['mass']
                    assert abs(weighted-rec['all'][side][metric])<.00001
            assert rec['all']['mass']==sum(v['mass'] for k,v in rec.items() if k!='all')
def main():
    arg=argparse.ArgumentParser(description=__doc__)
    inp=arg.add_mutually_exclusive_group()
    inp.add_argument('--folder',type=Path,help='按文件号.jpg 或原文件名读取')
    inp.add_argument('--public',action='store_true',help='只从清单取公开 JPEG，内存读取、核验 SHA')
    arg.add_argument('--out',type=Path,help='另存重测数值，不覆盖现有文件')
    opt=arg.parse_args()
    ref=ROOT/'measurements.json'
    if opt.folder or opt.public:
        d=reproduce(opt.folder,opt.public);verify(d)
        if opt.out:
            with opt.out.open('x') as f:json.dump(d,f,ensure_ascii=False,separators=(',',':'),allow_nan=False)
        if ref.is_file() and opt.out!=ref:
            old=json.loads(ref.read_text())
            for k,r in d['pairs'].items():
                for where in ['overall',*ROI[k[0]]]:
                    p,q=(x['overall'] if where=='overall' else x['roi'][where] for x in (r,old['pairs'][k]))
                    np.testing.assert_allclose(p['dRGB'],q['dRGB'],atol=.12,rtol=0,err_msg=k+' '+where)
        print('已重测原始截图')
    else:
        if opt.out:arg.error('输出需要指定 --folder 或 --public')
        d=json.loads(ref.read_text());verify(d);print('仅复核数字和分区，不读取外部图')
    report(d)
if __name__=='__main__':main()
