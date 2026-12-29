#!/usr/bin/env python3
"""公开手机教程截图的同图测量。默认只检查本地摘要。不保存图，不编辑图。"""
from pathlib import Path
from io import BytesIO
import argparse, json, hashlib, os
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["OMP_NUM_THREADS"]="1"
import numpy as np
import scipy.ndimage as nd
import scipy.optimize as so
from PIL import Image
ROOT=Path(__file__).resolve().parent
SRC=json.loads((ROOT/'sources.json').read_text())
# 以公开 JPEG 左上角为原点，整数代表像素中心。
# 名称 -> [图 ID, 预览左 x, 顶 y, 估计完整宽, 高]。
PANELS={
 'Fa':('F2',0,125,521,695),'Fb':('F2',559,63,521,695),
 'Fc':('F3',0,126,521,694),'Fd':('F3',559,97,521,694),
 'Fe':('F4',0,94,522,696),'Ff':('F4',558,94,522,696),
 'Fg':('F5',0,9,582,789),
 'Fh':('F6',0,44,522,696),'Fi':('F6',558,44,522,696)}
PAIRS=['Fde','Fef','Ffg','Fgh','Fhi','Fcd','Fab','Fbc',
       'Fce','Fcf','Fdf','Ffi','Fgi','Fci','Fai','Fac','Ffh']
# 预览内归一化矩形，避开右上角比较键、M2 的 60% 浮字、下方控件。
BOX=(.035,.047,.88,.84)
W=np.array([.2126,.7152,.0722])
def read(files):
    out={}
    for key,src in SRC.items():
        raw=files[key]
        if hashlib.sha256(raw).hexdigest()!=src['sha256']: raise ValueError(key+' SHA-256 不符')
        im=Image.open(BytesIO(raw))
        if im.size!=(src['w'],src['h']) or im.mode!='RGB': raise ValueError(key+' 尺寸或通道不符')
        out[key]=np.asarray(im)
    return out
def field(ims,id):
    key,x,y,w,h=PANELS[id]
    return ims[key][y:y+h,x:x+w].astype(float)
def lookup(M,x,y):
    return nd.map_coordinates(M,[y,x],order=1,prefilter=False,mode='nearest')
def sample(M,x,y):
    return np.stack([lookup(i,x,y) for i in np.moveaxis(M,2,0)],-1)
def feature(I,sig):
    y=I@W
    g=nd.gaussian_filter(y,sig)-nd.gaussian_filter(y,4*sig)
    return g/np.sqrt(4+nd.gaussian_filter(g*g,4*sig))
def mapxy(v,u,t):
    return t[0]+t[2]*v, t[1]+t[3]*u
def corr(a,b):
    return np.corrcoef(a.ravel(),b.ravel())[0,1]
def grid(img,step=1):
    h,w=img.shape[:2]
    l,t,r,b=BOX
    yy,xx=np.mgrid[round(h*t):round(h*b):step,round(w*l):round(w*r):step]
    return xx.ravel(),yy.ravel()
def registration(a,b):
    h,w=a.shape[:2]; H,V=b.shape[:2]
    init=np.array([.5*V/w-.5,.5*H/h-.5,V/w,H/h])
    x,y=grid(a,4)
    # 预览内尺度和位移。由粗至细最小化局部标准化结构的差。
    t=init
    for s in [2.3,.95]:
        f=feature(a,s); g=feature(b,s*V/w)
        keep=(np.arange(len(x))%2==0)
        x1,y1=x[keep],y[keep]
        target=f[y1,x1]
        def error(z):
            return lookup(g,*mapxy(x1,y1,z))-target
        t=so.least_squares(error,t,loss='soft_l1',f_scale=.3,x_scale=[1,1,.002,.002],
                           max_nfev=32,ftol=1e-7).x
    # 余点全局相关及分块残余位移。仅用于核验，不做局部形变。
    x2,y2=x[~keep],y[~keep]
    u,v=mapxy(x2,y2,t); target=f[y2,x2]
    checks=[]
    for j in range(5):
        for i in range(4):
            mask=(np.floor((x2/w-BOX[0])*4/(BOX[2]-BOX[0]))==i)&(np.floor((y2/h-BOX[1])*5/(BOX[3]-BOX[1]))==j)
            if mask.sum()<40 or np.std(target[mask])<.13: continue
            ux,vy,truth=u[mask],v[mask],target[mask]
            def local(z):
                return lookup(g,ux+z[0],vy+z[1])-truth
            shift=so.least_squares(local,[0.,0.],loss='soft_l1',f_scale=.25,bounds=(-3,3),max_nfev=16).x
            checks.append([i,j,*shift,corr(truth,lookup(g,ux,vy))])
    off=np.linalg.norm(np.array(checks)[:,2:4],axis=1)
    return t,dict(initial=init,fit=t,ncc=corr(target,lookup(g,u,v)),blocks=checks,
                  shift_med90max=[*np.percentile(off,[50,90]),off.max()])
def pair(ims,code):
    a,b=(code[0]+k for k in code[1:])
    return field(ims,a),field(ims,b)
# 所有区域以 a 面板的预览左上角为原点，然后按预览长宽归一到每组的前图。
# 不用人物分割或人脸识别。框内允许肤色阴影和少量背景混合。
REGIONS={'F':dict(
  sky=[287,36,450,117],cloud=[153,86,220,123],grass=[60,234,212,285],
  leaf=[22,93,103,166],lower_water=[307,498,444,578],
  reflection=[371,386,449,451],bridge=[352,197,390,207],
  cloth=[155,542,222,575],hair=[206,350,227,378],
  cheek=[229,394,244,406],back=[166,458,182,475],arm=[245,482,261,528])}
def getpoints(a,code,step=1):
    # F5 的预览右侧略裁切。根据 522 × 1.1328 拟合得完整宽度约 591。
    aw=591 if code[1]=='g' else a.shape[1]
    if aw!=a.shape[1]:
        x,y=grid(np.empty((a.shape[0],aw),dtype='uint8'),step)
    else:
        x,y=grid(a,step)
    w,h=PANELS[code[0]+'a'][-2:]
    masks={}
    for name,box in REGIONS[code[0]].items():
        l,t,r,b=np.array(box)*np.array([aw/w,a.shape[0]/h]*2)
        masks[name]=(x>=l)&(x<r)&(y>=t)&(y<b)
    return x,y,masks
def features(rgb):
    y=rgb@W
    spread=np.ptp(rgb,axis=-1)
    # 假定 RGB 近似 sRGB、D65。只作相对诊断。
    u=rgb/255
    lin=np.where(u<=.04045,u/12.92,((u+.055)/1.055)**2.4)
    xyz=lin@np.array([[.4124564,.3575761,.1804375],
                      [.2126729,.7151522,.0721750],
                      [.0193339,.1191920,.9503041]]).T
    tmp=xyz/[.95047,1.,1.08883]
    d=6/29
    f=np.where(tmp>d**3,np.cbrt(tmp),tmp/(3*d*d)+4/29)
    aa=500*(f[:,0]-f[:,1]); bb=200*(f[:,1]-f[:,2])
    return np.column_stack([rgb,y,spread,np.hypot(aa,bb),aa,bb])
METRICS=['R','G','B','Yp','spread','Cstar','astar','bstar']
def summaries(pre,post):
    dy=post[:,3]-pre[:,3]
    return dict(n=len(pre),start=pre.mean(axis=0),delta=(post-pre).mean(axis=0),
                dy_med=np.median(dy),dy_p10p90=np.percentile(dy,[10,90]),
                y_sd=[pre[:,3].std(),post[:,3].std()],
                y_p90p10=[np.ptp(np.percentile(a[:,3],[10,90])) for a in (pre,post)])
def hsl(rgb):
    # 标准显示 RGB 的圆柱 HSL。S 和 L 用百分数，H 用角度。
    top=rgb.max(axis=1)
    low=rgb.min(axis=1)
    diff=top-low
    r,g,b=rgb.T
    h=np.select([top==r,top==g],[(g-b)/np.maximum(diff,1e-6),
          2+(b-r)/np.maximum(diff,1e-6)],4+(r-g)/np.maximum(diff,1e-6))
    sat=100*diff/np.maximum(255-np.abs(top+low-255),1e-6)
    return h*60%360,sat,(top+low)*50/255
def color_response(p,q,f,g,masks):
    h,s,l=hsl(p)
    h2,s2,l2=hsl(q)
    def row(ix):
        hue=ix&(f[:,4]>=18)&(g[:,4]>=18)
        dh=(h2[hue]-h[hue]+180)%360-180
        return dict(n=int(ix.sum()),n_hue=int(hue.sum()),
              n_dSgt2=int((s2[ix]-s[ix]>2).sum()),
              dH=np.mean(dh) if len(dh)>60 else None,
              S_before=s[ix].mean(),dS=(s2[ix]-s[ix]).mean(),
              dL=(l2[ix]-l[ix]).mean(),dY=(g[ix,3]-f[ix,3]).mean(),
              dSpread=(g[ix,4]-f[ix,4]).mean(),
              dCstar=(g[ix,5]-f[ix,5]).mean())
    sampled=(f[:,4]>=18)&(l>=8)&(l<=92)
    hue_bins={}
    for lo in range(0,360,20):
        ix=sampled&(h>=lo)&(h<lo+20)
        if ix.sum()>=200: hue_bins[str(lo)]=row(ix)
    return dict(hue20=hue_bins,roi={k:row(ix) for k,ix in masks.items()})
def difference(a,b,t,code):
    x,y,masks=getpoints(a,code)
    u,v=mapxy(x,y,t)
    assert np.all((u>2)&(u<b.shape[1]-3)&(v>2)&(v<b.shape[0]-3))
    # 等效尺度匹配的低通采样，减少 JPEG 色度抽样和重采样对 C* 的偏差。
    # 图只在内存中解码，低通用于统计量计算，不保存任何画面。
    p=nd.gaussian_filter(a,(1.35,1.35,0))[y,x]
    post=nd.gaussian_filter(b,(1.35*t[3],1.35*t[2],0))
    q=sample(post,u,v)
    f,g=features(p),features(q)
    out=summaries(f,g)
    if code in ('Fbc','Ffg','Fgh','Fhi','Fgi','Ffi','Ffh'):
        out['hsl_derived']=color_response(p,q,f,g,masks)
    out['roi']={k:summaries(f[ix],g[ix]) for k,ix in masks.items()}
    out['tone']={}
    for lo,hi in [(0,55),(55,110),(110,165),(165,220),(220,256)]:
        ix=(f[:,3]>=lo)&(f[:,3]<hi)
        if ix.sum()>100:
            out['tone'][str(lo)]=summaries(f[ix],g[ix])
    out['color']={}
    for lo,hi in [(0,10),(10,25),(25,45),(45,160)]:
        ix=(f[:,5]>=lo)&(f[:,5]<hi)
        if ix.sum()>100:
            out['color'][str(lo)]=summaries(f[ix],g[ix])
    out['raw_delta']=(sample(b,u,v)-a[y,x]).mean(axis=0)
    # 刻意把落点左右上下平移 0.5 px，记录相对标称变化的最大绝对偏差。
    # 只在子网格重算完整和局部的 RGB、Y' 与通道差，不充当统计置信区间。
    ix=(x%2==0)&(y%2==0)
    def dtest(dx,dy):
        yq=sample(post,u[ix]+dx,v[ix]+dy)
        base=q[ix]
        delta=np.column_stack([yq-base,(yq-base)@W,np.ptp(yq,axis=1)-np.ptp(base,axis=1)])
        return np.vstack([delta.mean(axis=0)]+[delta[t0[ix]].mean(axis=0) for t0 in masks.values()])
    stress=np.max(np.abs(np.stack([dtest(dx,dy) for dx,dy in [(.5,0),(-.5,0),(0,.5),(0,-.5)]])),axis=0)
    out['stress_halfpx']=dict(zip(['all',*masks],stress))
    return out
def basic(value):
    if isinstance(value,dict): return {k:basic(v) for k,v in value.items()}
    if isinstance(value,(list,tuple,np.ndarray)): return [basic(v) for v in value]
    if isinstance(value,(np.integer,)): return int(value)
    if isinstance(value,(float,np.floating)): return round(float(value),7)
    return value

def validate(r):
    """阈值只给异常提示，误差量直接查各列。"""
    if set(r)!=set(PAIRS): raise ValueError('转场数量或名称不符')
    for code,rec in r.items():
        if not (rec['ncc']>.95 and rec['shift_med90max'][1]<.5 and len(rec['blocks'])>=16):
            raise ValueError(code+' 配准异常，请重新检查区域与来源')
        if np.max(np.abs(np.array(rec['raw_delta'])-rec['delta'][:3]))>.35:
            raise ValueError(code+' 原始与低通平均值差异偏大')
    for code in ['Fbc','Ffg']:
        if np.max(np.abs(r[code]['delta'][:4]))>1.0:
            print('提示', code, '无新增已记载调色操作，但至少一个通道平均差超过 1 级。此处可能含预览切换偏移。')
def reproduce(files):
    ims=read(files); out={}
    for code in PAIRS:
        a,b=pair(ims,code)
        t,check=registration(a,b)
        out[code]=dict(**check,**difference(a,b,t,code))
    return basic(out)
def display(r):
    print('组别      N   结构相关  局部位移P90  ΔR    ΔG    ΔB     ΔY′   ΔRGB极差  ΔC*')
    for code,rec in r.items():
        print(code, '%7d %7.4f %8.3f'% (rec['n'],rec['ncc'],rec['shift_med90max'][1]),
              ' '.join('%6.2f'%x for x in rec['delta'][:6]))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group()
    group.add_argument('--folder',type=Path,help='离线按公开文件原名读入 5 张图，校验 SHA 后重测')
    group.add_argument('--public',action='store_true',help='显式联网，从白名单读取公开 JPEG，仅在内存中处理')
    p.add_argument('--out',type=Path,help='自选新建 JSON 文件，不覆盖现有文件')
    args=p.parse_args()
    reference=json.loads((ROOT/'measurements.json').read_text())
    if args.folder or args.public:
        if args.public:
            import subprocess
            files={}
            for key,s in SRC.items():
                url=s['url']
                if not url.startswith('https://photofleem.com/wp-content/uploads/2024/06/Meitu-korea-fresh-tone-') or not url.endswith('.jpg'):
                    raise ValueError(key+' 非预定公开资源')
                files[key]=subprocess.check_output(['curl','--disable','-fsS','--proto','=https',
                    '--max-time','40','--max-filesize','1000000',url])
        else:
            files={k:(args.folder/Path(s['url']).name).read_bytes() for k,s in SRC.items()}
        result=reproduce(files)
        if args.out:
            with args.out.open('x') as fp: json.dump(result,fp,ensure_ascii=False)
        for k,row in result.items():
            ref=reference[k]
            for metric,tol in [('fit',.015),('ncc',.002),('delta',.05),('shift_med90max',.04)]:
                np.testing.assert_allclose(row[metric],ref[metric],rtol=0,atol=tol,err_msg=k+' '+metric)
        print('已校验原始 JPEG 摘要、尺寸及重测读数。')
    else:
        if args.out: p.error('--out 须搭配 --folder 或 --public')
        result=reference
        print('离线摘要复核，未获取或重测图像。')
    display(result); validate(result)
if __name__=='__main__': main()
