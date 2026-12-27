"""Descriptive whole-group HSL rollback. This does not grade pictures."""
from collections import Counter
from math import isclose
from statistics import median
from post import union_rows,GROUPS,md,pretty,middle,LABEL,NAMES
from results import ROOT,write,save_or_check

def changes(u,v):
    return [round(u[i]-v[i],3)for i in [0,2,4,3]]
def error(cs,ref):
    return (abs(cs[2]-ref[2])+abs(cs[4]-ref[4]))/2
def degree(v):
    return max(abs(v[1]),abs(v[2]))
def effect(x,tag):
    a,m,c,t=x[tag]
    q=c['Q']
    if q=='O':return None
    h=[z for z in t[q]['logs']if z['group']=='hsl']
    if not h:return None
    assert len(h)==1
    off=h[0]['offAreas']
    full=m[q]['base']['areas']
    z=[changes(u,v)for u,v in zip(full,off)]
    note=dict(id=a['id'],group=x['q']['group'],key=q,
              count=len(h[0]['settings']),values=z,weak=max(abs(j)for q in z for j in q)<1)
    if x['ref']['status']=='pass':
        r=x['ref']['reference' if tag=='new'else 'control']['areas']
        note['cost']=[round(error(u,w)-error(v,w),4)for u,v,w in zip(full,off,r)]
    return note
def collect(data):
    out={}
    count=Counter()
    for name,key in [('Q','new'),('B','old')]:
        out[name]={}
        for item in data:
            result=effect(item,key)
            if result:out[name][result['id']]=result
            for option in item[key][-1].values():
                count['recipes']+=1
                has=False
                for z in option['logs']:
                    count['values']+=len(z['settings'])
                    count['steps']+=1
                    count[z['group']]+=1
                    if z['group']=='hsl':has=True
                count['HSLrecipes']+=int(has)
    assert [count[v]for v in ['recipes','values','steps','hsl','HSLrecipes']]==[1200,7237,3588,1087,1087]
    return {'uses':count,'notes':out}
def report(doc):
    body=[];co=[];amount=[]
    for key,n in [('Q','新'),('B','旧')]:
        items=list(doc['notes'][key].values())
        for g in ['全部']+GROUPS:
            z=[t for t in items if g=='全部'or t['group']==g]
            body.append([n,LABEL.get(g,g),len(z),sum(t['weak']for t in z),
                 *[pretty(middle([degree(t['values'][i])for t in z])) for i in range(3)],
                 *[pretty(middle([abs(t['values'][i][0])for t in z]))for i in range(3)]])
            if g=='全部':continue
            candidates=[t['cost']for t in z if 'cost'in t]
            for i,k in enumerate(NAMES):
                w=sum(v[i]<=-2 for v in candidates);l=sum(v[i]>=2 for v in candidates)
                co.append([n,LABEL[g],k,len(candidates),w,len(candidates)-w-l,l,
                           pretty(middle([v[i]for v in candidates]))])
            amount.append([n,LABEL[g],len(candidates),
                       sum(v[0]<=-2 and v[2]>=2 for v in candidates),
                       sum(v[0]>=2 and v[2]<=-2 for v in candidates)])
    t=doc['uses']
    modes=['light','assist','colour','hsl','split','finish']
    intro=[['基础明暗','辅助光','整体颜色','HSL','分离色调','收尾'][i]+' '+str(t[s])for i,s in enumerate(modes)]
    out=['# 单色调整有没有改变关心的地方','',
       '[探索口径](hsl-plan.md) · [逐张读数](hsl.json) · [验收计数](counts.md)','',
       f"总共 {t['recipes']:,} 稿，{t['values']:,} 个非零值，{t['steps']:,} 组操作。按稿计为"+'、'.join(intro)+'。每份稿都可能使用多个调节组。','',
       '下面只看选中且含有 HSL 的最终稿。完整稿和只撤掉单色调整的对照在制稿时都已计算。颜色变化取框内红蓝差与绿偏差这两个变化的绝对值中较大者。亮度变化另算。各位置列均为中位数。变化小指三个框的亮度、红蓝差、绿偏差和通道差共十二个读数的变化都小于 1 级。','',
       *md(['流程','范围','张','变化小','目标色','参照色','保护色','目标亮度','参照亮度','保护亮度'],body),
       '## 与可用参考对照','',
       '用同一处的红蓝差、绿偏差计算平均绝对误差。完整稿减撤回版，负值表示接近参考。绝对差小于 2 级的变化归入接近一栏。目标、参照与保护框可以有交叠，不相加作样本数。','',
       *md(['流程','来源','框','可比','更近','接近','更远','误差变化中位数'],co),
       *md(['流程','来源','可比','目标更近且保护更远','目标更远且保护更近'],amount),
       '区域平均读数没有包含纹理、局部细节和构图审美。摄影师与手机参考的目的不同。对照里的颜色接近程度不能用于决定某一稿该不该发给用户。','']
    return '\n'.join(out)
def save(record=False):
    d=collect(list(union_rows()))
    save_or_check(ROOT/'hsl.json',d,record)
    write('hsl.md',report(d),record)
    return d['uses']
if __name__=='__main__':
    import sys
    assert sys.argv[1:]in ([],['--record'])
    print('HSL group ablations verified',save('--record'in sys.argv))
