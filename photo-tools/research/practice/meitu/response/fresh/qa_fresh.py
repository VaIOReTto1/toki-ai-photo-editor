"""仅在内存中重测两处关键 HSL 对照区。默认仅校验数值文件。"""
import measure_fresh as m
from pathlib import Path
import argparse,json
import numpy as np
ROOT=Path(__file__).resolve().parent
def additional(ims,results):
    qa={}
    for code in ['Ffg','Fgh','Fhi','Ffi','Ffh']:
        a,b=m.pair(ims,code)
        t=results[code]['fit']
        x,y,masks=m.getpoints(a,code)
        aa=m.nd.gaussian_filter(a,(1.35,1.35,0));bb=m.nd.gaussian_filter(b,(1.35*t[3],1.35*t[2],0))
        qa[code]={}
        for name in ['sky','grass','lower_water','arm']:
            mask=masks[name]
            px,py=x[mask],y[mask]
            u,v=m.mapxy(px,py,t)
            start=m.hsl(aa[py,px])[1]
            def s2(dx,dy):return m.hsl(m.sample(bb,u+dx,v+dy))[1]
            base=s2(0,0)
            stress=max(abs((s2(dx,dy)-base).mean()) for dx,dy in [(.5,0),(-.5,0),(0,.5),(0,-.5)])
            # 四等分同一手选矩形，检查改变量是否由某一块边缘独占。
            ds=base-start
            quadrants=[ds[np.where((px>=px.mean())==hx,True,False)&((py>=py.mean())==hy)].mean()
                       for hx in [False,True] for hy in [False,True]]
            raw=(m.hsl(m.sample(b,u,v))[1]-m.hsl(a[py,px])[1]).mean()
            qa[code][name]=dict(n=len(px),S_before=start.mean(),dS_mean=ds.mean(),dS_median=np.median(ds),
                                stress_halfpx=stress,quadrants=quadrants,dS_unfiltered=raw)
    return m.basic(qa)
def check(qa,results):
    for code,record in qa.items():
        for roi,v in record.items():
            if abs(v['dS_mean']-results[code]['hsl_derived']['roi'][roi]['dS'])>.00001:
                raise ValueError(code+' '+roi+' 测量间不符')
        print(code, 'ΔS 平均值和半像素敏感度（百分点）', ' '.join(f"{roi} {r['dS_mean']:+.2f} ±{r['stress_halfpx']:.2f}" for roi,r in record.items()))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,help='离线以原文件名读入 5 个 SHA 匹配的公开 JPEG')
    args=p.parse_args()
    results=json.loads((ROOT/'measurements.json').read_text())
    ref=json.loads((ROOT/'hsl-qa.json').read_text())
    if args.folder:
        files={k:(args.folder/Path(src['url']).name).read_bytes() for k,src in m.SRC.items()}
        qa=additional(m.read(files),results)
        for code,item in ref.items():
            for roi,z in item.items():
                for key in z:
                    np.testing.assert_allclose(z[key],qa[code][roi][key],atol=.05,rtol=0)
        print('已读取和校验原图，复算附加统计。')
    else:
        qa=ref
        print('仅读取本地数值，未读取原图。')
    check(qa,results)
