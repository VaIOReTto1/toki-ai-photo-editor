"""Read-only checks for Sforum's drinks example. Use Python 3, NumPy, SciPy, Pillow."""
from pathlib import Path
import sys, hashlib, json
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.optimize import least_squares

FILES = {
    6: '0c2e5c9056dd6b57bf54fca7a21505e742ff80263fb09f18b787d0a40c07d969',
    7: '63e462372d55d0d7d1e57d2e3f84136a47e590c8ef99ad237bdc688efe4c7b8e',
    8: 'a0c775b54fa50b142a0688102e62b895f53001f2ed5f9b4f0747802e9b30aa8f',
}
BASE = 'https://cdn-media.sforum.vn/storage/app/media/nhuy/Nhu-Y/tinh-nang-den-flash-tren-meitu-'
BOXES = {
    '粉饮杯身': [505,419,527,437], '绿饮上层': [587,369,626,390],
    '绿饮乳白层': [597,438,622,447], '浅色纸巾': [543,500,596,529],
    '左桌面反光': [433,406,446,427], '右桌面': [704,462,746,518],
    '木托盘': [552,430,576,456], '上方叶间暗缝': [737,154,746,168],
    '后方花槽': [556,262,600,293], '后方暗叶': [637,143,674,174],
    '右下单叶': [723,368,746,393],
}
LABELS = {7: {'brightness':[426,689,468,706],'flash':[590,687,632,704]},
          8: {'brightness':[394,681,423,699],'exposure':[488,681,534,699],'flash':[544,681,591,699]}}
def read(folder, n):
    source = folder / ('sforum-%d.jpg' % n)
    if not source.exists():
        source = folder / ('tinh-nang-den-flash-tren-meitu-%d.jpg' % n)
    if hashlib.sha256(source.read_bytes()).hexdigest() != FILES[n]:
        raise ValueError(f'Unexpected file hash for {source}')
    with Image.open(source) as im:
        return np.asarray(im.convert('RGB'),float)
def grid(box):
    x,y,u,v = box
    yy,xx = np.mgrid[y:v,x:u]
    return np.array([xx.ravel(), yy.ravel()])
def warp(p, xy):
    x,y = (xy[0]-600)/200, (xy[1]-330)/200
    a,b,c,d,e,f,g,h = p
    z = 1+(g*x+h*y)/200
    return np.array([568+(a+b*x+c*y)/z,325+(d+e*x+f*y)/z])
def lookup(a, xy, shift=(0,0)):
    x,y=np.rint(xy).astype(int)
    return a[y+shift[1], x+shift[0]]
def corr(a,b):
    return float(np.corrcoef(a.ravel(),b.ravel())[0,1])
def align(a,b):
    grid0=grid([437,141,758,524])[:,::3]
    x,y=grid0
    safe=~((x>707)&(y>175)&(y<260))
    train=safe&((x//13+y//13)%2==0)
    test=safe&~train
    p=[0,192,-4,0,1,202,0,-8]
    for r in (4,2,1):
        def norm(a):
            v=gaussian_filter(a,r)-gaussian_filter(a,3*r)
            return v/np.sqrt(gaussian_filter(v*v,4*r)+12)
        u,v=norm(a),norm(b)
        xy=grid0[:,train][:,::2]
        ref=lookup(u,xy)
        def difference(p):
            return ref-map_coordinates(v,warp(p,xy)[::-1],order=1)
        p=least_squares(difference,p,loss='soft_l1',f_scale=.4,xtol=1e-6).x
    q=grid0[:,test]
    q1=warp(p,q)
    blocks=[]
    for i in range(4):
        for j in range(5):
            cut=((q[0]-437)//81==i)&((q[1]-141)//77==j)
            if cut.sum()<100: continue
            choices=[(corr(lookup(u,q[:,cut]),lookup(v,q1[:,cut],(dx,dy))),dx,dy)
                     for dx in range(-2,3) for dy in range(-2,3)]
            blocks.append([i,j,*max(choices)])
    return p, {'warp':p.tolist(), 'testN':int(q.shape[1]), 'heldOutCorr':corr(lookup(u,q),lookup(v,q1)),
               'localBestCorrAndShift':blocks}
def describe(x):
    return [float(np.median(x)),float(np.percentile(x,95))]
def measure(a,b,box,p):
    q=grid(box)
    q1=warp(p,q)
    shifts=[(x,y) for x in range(-2,3) for y in range(-2,3)]
    A=np.array([lookup(a,q,d) for d in shifts])
    B=np.array([lookup(b,q1,d) for d in shifts])
    d=np.median(B[:,None,:]-A[None,:,:],axis=2)
    return {'box':box,'Y7':describe(A[12]),'Y8':describe(B[12]),'dY':[float(d[12,12]),float(d.min()),float(d.max())]}
def main(folder):
    rgb={n:read(folder,n) for n in FILES}
    Y={n:v@[.2126,.7152,.0722] for n,v in rgb.items()}
    out={'article':'https://cellphones.com.vn/sforum/tinh-nang-den-flash-tren-meitu',
         'files':{n:{'sha256':h,'url':BASE+str(n)+'.jpg'} for n,h in FILES.items()},
         'labels':{},'readings':{}}
    for n,labels in LABELS.items():
        out['labels'][n]={}
        for k,box in labels.items():
            col=lookup(rgb[n],grid(box))
            out['labels'][n][k]={'box':box,'red25_40_60':[int(np.sum(col[:,0]-col[:,1:].max(axis=1)>t)) for t in (25,40,60)]}
    check=grid([435,140,761,526])
    out['entryOffsets']=[[dy,*describe(np.abs(lookup(Y[6],check,(0,dy))-lookup(Y[7],check)))] for dy in range(28,33)]
    p,out['alignment']=align(Y[7],Y[8])
    for name,box in BOXES.items():
        result=measure(Y[7],Y[8],box,p)
        q=grid(box)
        result['entryDelta']=float(np.median(lookup(Y[7],q)-lookup(Y[6],q,(0,30))))
        result['range7_8']=[float(np.median(np.ptp(lookup(rgb[n],s),axis=1))) for n,s in ((7,q),(8,warp(p,q)))]
        out['readings'][name]=result
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=='__main__':
    main(Path(sys.argv[1] if len(sys.argv)>1 else '.'))
