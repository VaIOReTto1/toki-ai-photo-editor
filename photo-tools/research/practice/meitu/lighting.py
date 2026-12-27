"""Catalogue and within-frame checks for proposed text only. Never inspect ballots or opponents."""
import csv, sys
from collections import Counter
from statistics import median
from verify import ROOT,lines,keyed,catalog
from diagnose import settings,md
from cards import FIELDS,paragraph,save
from tradeoffs import risk,disjoint
PARTS=[('首测','',1,25,600),('留出原流程','control/',26,50,300),
       ('留出修订','',26,50,300),('同图补测','transfer/',1,25,300)]
BOOST='亮度 曝光 光感 暗部 智能补光 自然光 弱光 逆光'.split()

def read():
    with (ROOT/'transfer'/'inputs.tsv').open(encoding='utf-8') as f:
        rows=catalog()+list(csv.DictReader(f,delimiter='\t'))
    table=keyed(rows)
    assert len(rows)==1200
    assert all(len({q[k] for q in rows})==len(rows) for k in ('grid','pixels'))
    assert Counter(q['group'] for q in rows)==dict(portrait=400,scene=400,mobile=400)
    seen=Counter()
    for tag,root,start,stop,n in PARTS:
        opened=set()
        for cell in range(start,stop+1):
            load=lambda name:lines(f'{root}{name}/{cell:02d}')
            ev=keyed(load('measure'))
            people=keyed(load('authors'))
            log=load('steps')
            pairs={(l['id'],l['key']):l for l in log}
            assert len(pairs)==len(log)==2*len(ev) and set(people)==set(ev)
            for i,v in ev.items():
                assert i not in opened and int(table[i]['cell'])==cell
                opened.add(i)
                seen[i]+=1
                history={k:pairs[i,k] for k in 'MN'}
                assert all(e['source']==table[i]['pixels'] for e in history.values())
                args={k:settings(e) for k,e in history.items()}
                q=dict(id=i,a=people[i],ev=v,log=history,params=args,group=table[i]['group'],phase=tag)
                for k in 'MN':
                    assert [t for t in BOOST if args[k].get(t,0)>0]==v[k]['lights']
                yield q
        assert len(opened)==n
    assert seen==Counter({s:2 if r['wave']=='reserve' else 1 for s,r in table.items()})

def paired(q):
    # Exactly one positive slider vs two or more. Exclude a pair with no lightening.
    a,b=(risk(q,k) for k in 'MN')
    if a['stack']>b['stack']:a,b=b,a
    if a['stack']!=1 or b['stack']<2:return None
    return {k:round(b[k]-a[k],6) for k in ('focus','guard','move','full')}

def summarize(tag,parts,well_separated=False):
    valid=[paired(q)for q in parts if not well_separated or disjoint(q['a'])]
    valid=[d for d in valid if d is not None]
    def med(key):
        return f"{median(v[key]for v in valid):+.2f}" if valid else '—'
    return [tag,len(valid),sum(d['guard']>0 for d in valid),sum(d['guard']==0 for d in valid),
            sum(d['guard']<0 for d in valid),med('guard'),med('focus'),med('move')]

def build(rows):
    values={};texts=set();totals=Counter()
    for tag,*_ in PARTS:
        match=[q for q in rows if q['phase']==tag]
        used=Counter()
        for q in match:
            for k in 'MN':
                texts.add(paragraph(q,k))
                used.update(j for j,n in q['params'][k].items()if n)
                for t in q['log'][k]['logs']:totals[t['group']]+=1
        values[tag]=used
    assert len(rows)==1500 and len(texts)==3000
    assert len({q['id']for q in rows})==1200 and sum(totals.values())==10137
    assert set(totals)=={'light','assist','colour','hsl','split','finish'}
    assert len(FIELDS)==43 and set(FIELDS)-set().union(*values.values())=={'颗粒','色散'}
    doc=['# 同一张照片里，叠加提亮要留意什么','',
        '用预览程序的三个响应档位检查参数对假设强弱有多敏感。这是看过首测和留出结果后追加的分析。补测复选期间写下比较方法。只读两套制稿和同图分区测量，不看投票，不按结果换题。','',
        '从每次两稿里找出一份恰好有一个正向提亮项，另一份至少两个的题。零个与多个不比。这里按“'+'、'.join(BOOST)+'”八项中为正的数量算。正向项的数量不能代表实际提亮多少。比如降曝光但加暗部和光感，也属于多项。其他滑杆和数值也可不同，不能把变化归因于某一项。','',
        '每稿在同一组框里取三个力度下平均亮度的最大值减最小值。用多项稿减单项稿得到跨度差。保护↑表示保护框在多项稿里对力度更敏感，↓相反。保护亮度差单看基准响应下多项稿比单项稿亮多少。最后三列取每题差的中位数，单位是 8 位编码。','']
    for cut,name in [(False,'全部匹配的两稿'),(True,'只看目标框和保护框没有重叠')]:
        body=[summarize(tag,[r for r in rows if r['phase']==tag],cut) for tag,*_ in PARTS]
        assert all(r[1]==sum(r[2:5])for r in body)
        doc+=['## '+name,'',*md(['制稿组','同图对','保护↑','不变','保护↓','保护跨度差','目标跨度差','保护亮度差'],body)]
    doc+=['同样是要打开脸部阴影，也要核对发根、白衣和远处的暗路。若同向提亮后，保留区域比预期浅很多，优先单独撤一项再看过渡。画面确有缺光时保留足够的亮度。三档均为假设，无法推算手机上的容许范围、纹理、肤色或哪稿更好。','',
        '## 实际写过的参数','',
        '原始像素和 96 × 96 RGB 网格各核对到 1,200 个不同输入，人像、多场景和手机各 400 张。留出两组用的是同样的 300 张。1,500 次两稿制订共 3,000 段不同文本，逐段从操作记录重建并核对摘要。只计非零字段，0 和省略均不计。一次包含多个滑杆的同类调整只算一组。','',
        *md(['分组','明暗','辅助光','颜色','HSL','色调分离','收尾','合计'],[['操作次数',*(totals[g]for g in ['light','assist','colour','hsl','split','finish']),sum(totals.values())]]),
        '每列是各自制稿组写出的全部备选。列名括号为份数。使用频率只说明本研究覆盖范围。颗粒、色散在预览中禁用，写出值为 0。真实导入支持仍按[读取记录](../../../skills/film-room/美图秀秀.md)判断。','',
        *md(['字段',*(tag+f'（{n*2}）'for tag,_,_,_,n in PARTS),'合计'],
            [[key,*(x[key]for x in values.values()),sum(x[key]for x in values.values())]for key in FIELDS])]
    return doc

if __name__=='__main__':
    assert sys.argv[1:]in [[],['--record']]
    doc=build(list(read()))
    save(ROOT/'lighting.md',doc,'--record'in sys.argv)
    print('Verified 1,200 distinct inputs, 3,000 proposed blocks and 10,137 logged group operations')
