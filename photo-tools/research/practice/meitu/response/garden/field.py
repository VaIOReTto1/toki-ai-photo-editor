#!/usr/bin/env python3
"""Read-only registration of one public composite. No network or image outputs."""
from pathlib import Path
import argparse,hashlib,json
from io import BytesIO
import numpy as np
from scipy import ndimage as nd
from scipy.optimize import least_squares
from PIL import Image

HERE=Path(__file__).resolve().parent
SPEC=json.loads((HERE/'source.json').read_text(encoding='utf-8'))
Y=np.array([.2126,.7152,.0722])

def xy(x,y,t):
    return t[0]+t[2]*x,t[1]+t[3]*y

def interp(img,x,y):
    if img.ndim==2:
        return nd.map_coordinates(img,[y,x],order=1,prefilter=False,mode='nearest')
    return np.stack([interp(channel,x,y) for channel in np.moveaxis(img,-1,0)],axis=-1)

def register(img,x,y):
    l=img@Y
    z=nd.gaussian_filter(l,1.3)-nd.gaussian_filter(l,5.2)
    z/=np.sqrt(9+nd.gaussian_filter(z*z,5.2))
    tile=(x//39)+(y//41)*8
    a=(tile%2==0)&(x%2==0)&(y%2==0)
    def residual(t):
        return interp(z,*xy(x[a],y[a],t))-z[y[a],x[a]]
    t=least_squares(residual,[313,-8,.917,.917],loss='soft_l1',f_scale=.4,
        bounds=([300,-30,.86,.86],[323,10,.99,.99]),max_nfev=55).x
    u,v=xy(x,y,t)
    def ncc(a,b):
        return np.corrcoef(a,b)[0,1]
    hold=(tile%2==1)
    def match(a,dx=0,dy=0):
        return ncc(z[y[a],x[a]],interp(z,u[a]+dx,v[a]+dy))
    score=match(hold)
    displaced=[match(hold,dx,dy) for dx,dy in ((3,0),(-3,0),(0,3),(0,-3))]
    blocks=[]
    for w in sorted(set(tile[hold])):
        m=tile==w
        if m.sum()<250 or np.std(z[y[m],x[m]])<.18:continue
        p,q,ref=u[m],v[m],z[y[m],x[m]]
        fn=lambda d: interp(z,p+d[0],q+d[1])-ref
        delta=least_squares(fn,[0.,0.],bounds=(-3,3),max_nfev=13,loss='soft_l1').x
        blocks.append([int(w),int(m.sum()),match(m),*delta])
    offsets=np.linalg.norm(np.asarray(blocks)[:,3:],axis=1)
    return dict(transform=t,fit_ncc=match(a),other_ncc=score,shift_scores=displaced,tiles=blocks,
                shift_p50p90max=[*np.percentile(offsets,[50,90]),offsets.max()])

def feat(im):
    r,g,b=im.T
    return np.column_stack((im,im@Y,np.ptp(im,axis=1),r-b,g-.5*(r+b)))

def measure(file):
    raw=file.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SPEC['sha256']:raise ValueError('Unexpected illustration')
    im=Image.open(BytesIO(raw))
    if list(im.size)!=SPEC['size'] or im.mode!='RGB':raise ValueError('Wrong image shape')
    image=np.asarray(im,dtype=float)
    y,x=np.mgrid[120:471,13:286]
    keep=~(((y>=308)&(y<=420)&((x<103)|(x>=191)))|((x>253)&(y<162)))
    x,y=x[keep],y[keep]
    reg=register(image,x,y)
    u,v=xy(x,y,reg['transform'])
    assert u.min()>318 and u.max()<584 and v.min()>95 and v.max()<444
    a=nd.gaussian_filter(image,(1.15,1.15,0))
    b=nd.gaussian_filter(image,(1.15*reg['transform'][3],1.15*reg['transform'][2],0))
    p=feat(a[y,x])
    q=feat(interp(b,u,v))
    raw_changes=feat(interp(image,u,v))-feat(image[y,x])
    shifts=np.array([feat(interp(b,u+dx,v+dy))-q for dx,dy in
                     ((1,0),(-1,0),(0,1),(0,-1),(.5,.5),(.5,-.5),(-.5,.5),(-.5,-.5))])
    def region(m):
        d=q[m]-p[m]
        sub=shifts[:,m].mean(axis=1)
        return dict(n=int(m.sum()),start=p[m].mean(axis=0),delta=d.mean(axis=0),raw=raw_changes[m].mean(axis=0),
                    stress=np.max(np.abs(sub),axis=0),q10_50_90=np.percentile(d,[10,50,90],axis=0))
    zones={}
    for tag,(x1,y1,x2,y2) in SPEC['boxes'].items():
        m=(x>=x1)&(x<x2)&(y>=y1)&(y<y2)
        zones[tag]=region(m)
        zones[tag]['coverage']=int(m.sum())/((x2-x1)*(y2-y1))
    return dict(registration=reg,all=region(x>=0),zones=zones)

def clean(a):
    if isinstance(a,dict):return {k:clean(v) for k,v in a.items()}
    if isinstance(a,(list,np.ndarray)):return [clean(v) for v in a]
    if isinstance(a,(float,np.floating)):return round(float(a),5)
    return a

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('input',type=Path)
    ap.add_argument('--check',action='store_true')
    opt=ap.parse_args()
    out=clean(measure(opt.input))
    if opt.check:
        saved=json.loads((HERE/'report.json').read_text(encoding='utf-8'))
        for tag,s in saved['zones'].items():
            for k,values in s.items():
                np.testing.assert_allclose(out['zones'][tag][k],values,atol=.012,rtol=0)
        for section in ['registration','all']:
            for k,values in saved[section].items():
                np.testing.assert_allclose(out[section][k],values,atol=.012,rtol=0)
        print('Matched public HSL example and registration checks')
    else:print(json.dumps(out,ensure_ascii=False,separators=(',',':')))
if __name__=='__main__':main()
