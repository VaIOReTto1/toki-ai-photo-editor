"""Descriptive cross-tabulation. A reference is never an extra vote."""
from collections import Counter
from statistics import median
import sys
from results import GROUPS,PAIRS,LABEL,ROOT,compute,md,write
from post import union_rows
def milli(t):
    return round(t*1000)
def difference(row,errors):
    if row['result']not in ('W','L') or errors is None:return None
    x,y=row['pair']
    if row['result']=='L':x,y=y,x
    a,b=(errors[k]['mae']for k in [x,y])
    dy=milli(a[0])-milli(b[0])
    dc=milli(a[1])+milli(a[2])-milli(b[1])-milli(b[2])
    return dy,dc
def close(d,t):
    return '近' if d<=-t else '远' if d>=t else '中'
def pick(items,t):
    return [sum(close(x,t)==k for x in items)for k in '近中远']
def summary(rows,cache):
    ordered=[];signs=Counter()
    bad=0;undecided=0
    for q in rows:
        scores=cache[q['id']]
        p=difference(q,scores)
        if p is None:
            if q['result']in ('W','L'):bad+=1
            else:undecided+=1
            continue
        ordered.append(p)
        signs[close(p[0],2000)+close(p[1],4000)]+=1
    assert len(ordered)+bad+undecided==len(rows)
    y=[u for u,v in ordered]
    c=[v for u,v in ordered]
    main=[len(rows),undecided,bad,len(y),*pick(y,1),*pick(y,2000),*pick(c,4000)]
    sec=[len(y),signs['近近'],signs['远远'],signs['近远'],signs['远近'],sum(n for k,n in signs.items()if '中'in k),
         f'{median(y)/1000:+.3f}' if y else '—',f'{median(c)/2000:+.3f}' if c else '—']
    assert sum(sec[1:6])==len(y)
    return main,sec
def report():
    _,tests,source=compute()
    cache={r['q']['id']:r['ref'].get('errors')for r in union_rows()}
    assert set(cache)==set(source)
    primary=[];both=[]
    for kind in ('QB','QO','BO'):
        for g in GROUPS:
            rows=[q for q in tests if q['pair']==kind and source[q['id']]['group']==g]
            assert len(rows)==100
            a,b=summary(rows,cache)
            base=[PAIRS[kind],LABEL[g]]
            primary.append(base+a)
            both.append(base+b)
    return '\n'.join(['# 两次都喜欢的版本，也更接近来源参考吗','',
      '[补充口径](preference-plan.md) · [按流程比较误差](reference.md) · [原来的胜负](counts.md)','',
      '每次只看一对画面。先找两轮都获选的一边，再对照这一张的参考。胜者可以是原片、新流程或旧流程。只在同一原片内部计算。后面的场景采用 FiveK 专家 C，人像采用 PPR10K 专家 C。手机使用设备风格 0，另列。','',
      '## 哪里更近，哪里更远','',
      '未决包括分歧、平手、均弃和同画面。未对位只统计已分出胜负中对位未通过的。可比列是本行后面每一组三列的分母。前三列以亮度误差的三位小数为准，后两组改用相差至少两级的门槛。近代表胜者误差更小，中指小于两级，远代表更大。','',
      *md(['比较','来源','题','未决','未对位','可比','亮度近','相等','亮度远','亮度近 ≥2','中','远 ≥2','颜色近 ≥2','中','远 ≥2'],primary),
      '## 两个指标是否同时变好','',
      '亮度按像素使用通道加权后的绝对差。颜色按同位置红蓝差、绿偏差的平均绝对误差等权计算，无法代替感知色差。以下两项都取至少 2 级的差。最后两列为所有可比画面中胜者减另一张的距离中位数，负数表示胜者更接近本来源的参考。','',
      *md(['比较','来源','可比','同近','同远','亮度近颜色远','亮度远颜色近','至少一项差很小','亮度差','颜色差'],both),
      '若与参考的取舍冲突，回到具体材质、光源和原先的拍摄意图。屏幕、夕阳或雾气本来就可能要保留色偏。因为与某版参考更接近就直接选它，会把一种做法当成唯一答案。此表属于验收后解释，原始胜负不变。',''])
if __name__=='__main__':
    assert sys.argv[1:]in ([],['--record'])
    write('preference.md',report(),len(sys.argv)>1)
    print('Verified direction of preference vs reference in nine strata')
