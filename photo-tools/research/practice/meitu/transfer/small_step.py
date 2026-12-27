"""Check single small decrements from the same frozen parameter block, never picks."""
import math
import re
import sys
from collections import Counter
from statistics import median
from case_review import checked_file, keyed, allrows, write, md, link, LEVELS, fmt
from lighting import BOOST

MODE = dict(mild='较弱',base='基准',strong='较强')

def selected(rows):
    plan={}
    for q in rows:
        k=q['Q']
        if k=='O':continue
        v=q['params'][k]
        fields=[n for n in BOOST if v.get(n,0)>0]
        assert fields==q['ev'][k]['lights']
        if len(fields)>1:
            plan[q['id']]=(q,fields,min([5]+[v[n] for n in fields]))
    return plan

def values(areas):
    return [*areas[0][:2],*areas[2][:2]]

def load(rows,data=None):
    if data is None:data=checked_file('small-step')
    plan=selected(rows)
    probes=keyed(checked_file('probe'))
    assert len(data)==len(plan)==161
    assert [r['id'] for r in data]==list(plan)
    results={}
    for r in data:
        i=r['id']
        q,fields,step=plan[i]
        k=q['Q']
        assert r['key']==k and set(r)=={'id','key','step','fields',*LEVELS}
        assert r['fields']==fields and type(r['step']) is int and step==r['step']>0
        readings=results[i]={}
        for name in fields:
            begin=q['params'][k][name]
            readings[name]={'before':begin,'after':begin-step}
        for p in LEVELS:
            full=q['ev'][k][p]
            base=values(full['areas'])
            assert len(r[p])==len(fields)
            for name,item in zip(fields,r[p]):
                assert len(item)==5 and re.fullmatch('[a-f0-9]{64}',item[0])
                assert all(a==b if b is None else (type(a) in (int,float) and math.isfinite(a) and
                           (-255 if j%2 else 0)<=a<=255)
                           for j,(a,b) in enumerate(zip(item[1:],base)))
                if item[0]==full['pixels']:assert item[1:]==base
                if name==probes[i]['field'] and readings[name]['after']==0:
                    prior=probes[i][p]
                    assert item==[prior['without'],*values(prior['areas'])]
                readings[name][p]=[round(a-b,3) if b is not None else None
                                   for a,b in zip(item[1:],base)]
    return results

def data_for_reader(rows):
    return {i:[[field,r['before'],r['after'],*map(fmt,r['base'])] for field,r in page.items()]
            for i,page in load(rows).items()}

def pairs(d):
    return {i:r for i,r in d.items() if '曝光' in r and '暗部' in r}

def contrary(r,p):
    a,b=r['曝光'][p][1],r['暗部'][p][1]
    return a is not None and b is not None and a*b<0

def sign(n):
    if n is None:return '缺'
    return '增' if n>0 else '减' if n<0 else '平'

def table(d):
    out=[]
    for p in LEVELS:
        for k in ['曝光','暗部']:
            arr=[r[k][p] for r in d.values()]
            a=Counter(sign(x[0]) for x in arr)
            b=Counter(sign(x[1]) for x in arr)
            mids=[fmt(median(x[j] for x in arr if x[j] is not None)) for j in range(4)]
            out.append([MODE[p],k,len(arr),*[a[k] for k in '减平增'],*[b[k] for k in '增平减缺'],*mids])
    return out

def rowset(d):
    for i,t in d.items():
        for name,trial in t.items():
            yield [i,name,f"+{trial['before']} → {trial['after']}",*[fmt(k) for k in trial['base']]]

def report(rows,d):
    both=pairs(d)
    assert len(both)==116 and sum(map(len,d.values()))==339
    def strong(r,p):
        return contrary(r,p) and all(abs(r[k][p][1])>=1 for k in ('曝光','暗部'))
    header=['响应','单退','张','目标变暗','不变','变亮','间距增','不变','减','缺','目标亮度','目标间距','保护亮度','保护间距']
    context=[]
    for p in LEVELS:
        count=Counter(''.join(sign(r[k][p][1]) for k in ('曝光','暗部')) for r in both.values())
        assert all(key in ('减增','增减','减减','增增') for key in count)
        context.append([MODE[p],*(count[k] for k in ('减增','增减','减减','增增')),sum(strong(r,p) for r in both.values())])
    stable=sum(all(contrary(r,p) for p in LEVELS) for r in both.values())
    stable1=sum(all(strong(r,p) for p in LEVELS) for r in both.values())
    sizes=Counter(next(iter(t.values()))['before']-next(iter(t.values()))['after'] for t in d.values())
    assert sizes=={3:4,4:8,5:149}
    assert context[1]==['基准',78,0,24,14,41] and (stable,stable1)==(67,32)
    b=['# 画面偏亮时，少加曝光和少提暗部会怎样','',
       '[检查范围和方法](small-step-plan.md) · [逐张复看](review.md) · [原先的胜负](README.md) · [全部数值](small-step.jsonl)','',
       '**同一张照片、同一份参数，少提一点暗部和少加一点曝光，都能让目标处变暗，但可能使层次朝相反方向变化。** 同时加过两项的 116 张中，基准模拟里有 78 张降低曝光后明暗距缩小，降低暗部后明暗距扩大。剩下 24 张两种方式都缩小，14 张两种方式都扩大。不能据此规定看见发白就一定先降暗部。','',
       '这是已知结果后的模拟检查。只用补测的原始小样和原框。共 161 张至少叠了两项正向提亮，每张都把用过的正向提亮项逐个小幅调低。每次都保留该稿的其他值，从原片计算。149 张每次减 5，8 张减 4，4 张减 3。同一张减相同的步数，实际退掉的亮度可能不同。每档 339 次，三档用同一批图，没有新的候选稿或投票。','',
       '## 几张看起来都偏亮的照片','',
       '- [X015](cases/02.md#x015) 的白裙靠深林衬托。亮度和暗部都加过，没加曝光。暗部从 +13 退到 +8，目标平均亮度降约 1.9，明暗距增加约 3.5。只退同样步数的亮度，目标反而暗得更多，间距只增加约 0.2。先看林子能否恢复深浅，再检查脸和马额。','',
       '- [X148](cases/13.md#x148) 的墨镜和脸颊。初看想先撤亮度。只减 5 格亮度，目标间距缩小约 1.1。改为只减 5 格暗部，目标平均亮度也降低，间距却扩大约 0.8。若要保住镜框下的转折，优先对看暗部。差异很小，要以实机为准。','',
       '- [X176](cases/15.md#x176) 的笑脸。少加曝光和少加暗部都让目标间距缩小。即使希望让深墙重新暗下来，也不能把脸上已有的侧光一并丢掉。若眼神更难辨，就回到原来的光线重新选稿。','',
       '- [X185](cases/16.md#x185) 的帽檐和白包。小退暗部后，基准模拟的目标间距只增加约 0.1，较弱档却略减。别据这一点变化下结论。先看帽檐下的表情和白包细带有没有保住，再看是否值得多动一步。','',
       '## 116 张同时加过曝光与暗部的题','',
       '按原片固定目标区域中最暗与最亮两组像素，用两组平均亮度之差描述明暗距。方向计数用保留三位小数的读数。最后四列为逐张做差后取中位数，单位为 8 位编码级。每次仅退表中那一项。','',
       *md(header,table(both)),
       '下表按照曝光、暗部的顺序记录两次单独回调时目标明暗距的方向。最后一列是看过结果后追加的敏感性检查，要求两次变化方向相反且幅度均至少一级。一级仅用于展示微小差值的影响，不能当成人眼可见阈值。','',
       *md(['模拟','缩小、扩大','扩大、缩小','都缩小','都扩大','反向且均至少一级'],context),
       f'三档方向均相反的有 {stable} 张。若三档都要求两项各自变化至少一级，只剩 {stable1} 张。每档的读数都受[同一个近似公式](../../../../phone/meitu-preview.cjs)约束，这个公式让暗部更多作用在阴影。它只能帮助决定先看哪里，不能代替手机或审美判断。','',
       '## 逐张列出基准响应','',
       '读作这一次减量后的数值减原复选稿的数值。目标与保护框有时包含同一部分像素。遇到重叠时不能把两项反馈当作独立证据。原始读数按目标亮度、目标明暗距、保护亮度、保护明暗距排列，见[三档记录](small-step.jsonl)。未写入的照片只有一个正向项、没有正向项，或复选留了原片。','']
    lookup=keyed(rows)
    items=list(rowset(d))
    for begin in [1,101,201]:
        part=[[link(lookup[i]),*cols]for i,*cols in items if begin<=int(i[1:])<begin+100]
        b+=['### X%03d 至 X%03d'%(begin,begin+99),'',*md(['题号','单项','从复选值退到','目标亮度','目标间距','保护亮度','保护间距'],part)]
    return '\n'.join(b)
if __name__=='__main__':
    assert sys.argv[1:] in [[],['--record']]
    rows=allrows()
    d=load(rows)
    write('small-step.md',report(rows,d),'--record' in sys.argv)
    print('Checked',len(d),'cases,',sum(map(len,d.values())),'one-control decrements per profile')
