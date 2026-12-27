"""Secondary diagnostics on recorded variants. Never select a photo from a diagnostic."""
from math import floor,ceil,hypot
from statistics import median
from diagnose import collect,ROOT,md
def disjoint(a,x=0,y=2):
    def pixels(box):
        l,t,r,b=box
        return floor(l/100*a['width']),floor(t/100*a['height']),ceil(r/100*a['width']),ceil(b/100*a['height'])
    u,v=pixels(a['boxes'][x]),pixels(a['boxes'][y])
    return min(u[2],v[2])<=max(u[0],v[0]) or min(u[3],v[3])<=max(u[1],v[1])
def motion(after,without):
    # Chroma displacement of a region mean. Opposing pixel moves can cancel.
    return hypot(after[2]-without[2],after[4]-without[4])
def hsl_motion(q,k):
    if k=='O':return None
    t=next((m for m in q['log'][k]['logs'] if m['group']=='hsl'),None)
    if t is None:return None
    return [motion(a,b) for a,b in zip(q['ev'][k]['base']['areas'],t['offAreas'])]
def risk(q,k):
    assert k in ('M','N')
    m=q['ev'][k]
    b=m['base']
    lv=[m[p]['areas'] for p in ('mild','base','strong')]
    def span(i):
        seq=[a[i][0] for a in lv]
        return max(seq)-min(seq)
    return dict(focus=span(0),guard=span(2),stack=len(m['lights']),
        move=b['areas'][2][0]-q['ev']['source'][2][0],
        full=100*b['all']['newFull']/b['all']['n'],
        guardMinusFocus=span(2)-span(0))
def qtile(vs,percent):
    if not vs:return '—'
    return f'{sorted(vs)[ceil(percent*len(vs)/100)-1]:.2f}'
def med(vs):
    return f'{median(vs):.2f}' if vs else '—'
def reach(rows,tag,keys=('M','N','Q')):
    output=[]
    for v in keys:
        hits=[];total=0
        for r in rows:
            k=r['Q'] if v=='Q' else v
            shift=hsl_motion(r,k)
            if shift is None:continue
            total+=1
            if not disjoint(r['a']):continue
            hits.append((shift,r['id']))
        n=len(hits)
        effort=[vec[0] for vec,_ in hits]
        cost=[vec[2] for vec,_ in hits]
        high=[(vec[2]-vec[0],i) for vec,i in hits if vec[2]>vec[0]]
        ids='、'.join(t[1] for t in sorted(high,key=lambda t:(-t[0],t[1]))[:4])
        output.append([tag+' '+v,total,total-n,n,med(effort),med(cost),
            qtile(cost,90),len(high),sum(x[0]>1 for x in high),ids or '—'])
    return output
def sensitivity(rows,tag):
    active=[(r,risk(r,r['Q'])) for r in rows if r['Q']!='O']
    body=[]
    for key in [0,1,2]:
        s=[(r,u) for r,u in active if min(u['stack'],2)==key]
        cut=[v['guard'] for _,v in s]
        worst=sorted(s,key=lambda z:(-z[1]['guard'],z[0]['id']))[:4]
        body.append([tag,'≥2' if key==2 else key,len(s),med([v['focus'] for _,v in s]),
            med(cut),qtile(cut,90),med([v['move'] for _,v in s]),sum(v['full']>=1 for _,v in s),
            '、'.join(r['id'] for r,v in worst) or '—'])
    return body
def report(a,b):
    old=[dict(id=q['id'],**q['control']) for q in b]
    buckets=[('首测',a),('留出原流程',old),('留出修订',b)]
    doc=['# 不同区域的分色与亮度变化','',
        '此项在看过初选、部分复选与首测 M 的分色变化后细化，属于描述性诊断。不会根据测量排除题目或改变选票。一个保护框仅表示要留意的地方，不要求一像素不动。','',
        '## 撤掉 HSL 时，另一处颜色也变了吗','',
        '在其他参数保留时整组撤掉 HSL，比较原来圈定的目标与保护两个框。只看两个框落实到缓存像素后互不重叠的题。以各框红减蓝、绿减红蓝平均值两个均值的变化向量长度表示色偏移动。按张求中位数。框内不同方向的变色可能彼此抵消，不能用作肤色或主观感知色差。','',
        '分色既可能针对主体，也可能针对环境。保护移动较大不能直接推断失败。超过 1 列按保护移动比目标移动多 1 以上计，仅作为量级示意。P90 取递增排序后的向上取整位次，例子按差距降序最多四张。','',
        *md(['题组稿别','用了 HSL','重叠','可比','目标','保护','保护 P90','保护较大','超过 1','差距较大的题'],
            [line for tag,s in buckets for line in reach(s,tag)]),
        '## 调节力度有偏差时，光线关系能否留住','',
        '只看各流程最终保留了实际调整的题。对每张分别取较弱、基准、较强响应下该框平均编码亮度的最大值与最小值之差。表中目标跨度、保护跨度、基准保护变化取中位数。跨度大表示结果对本地假设敏感，不能直接推算手机偏差。新增满值统计基准响应新增任一通道达到满值的像素占全图至少 1% 的张数。例子按保护跨度降序。','',
        *md(['题组','正向提亮项','张','目标跨度','保护跨度','保护 P90','基准保护变化','新增满值','保护跨度大的题'],
            [line for tag,s in buckets for line in sensitivity(s,tag)]),
        '两轮的作者和框选对象可能不同。不能跨组把框的数值直接相减。同一张图的两种处理优劣仍按预先锁定的换位验收报告。']
    return '\n'.join(doc)+'\n'

def build(record=False):
    a,b=collect(),collect(True)
    assert reach(a,'首测')[0][1:4]==[sum(hsl_motion(q,'M') is not None for q in a),sum(
        hsl_motion(q,'M') is not None and not disjoint(q['a']) for q in a),227]
    text=report(a,b);p=ROOT/'tradeoffs.md'
    if record and not p.exists():
        with p.open('x',encoding='utf-8') as f:f.write(text)
    assert p.read_text(encoding='utf-8')==text
    print('Rechecked disjoint-window colour movement and profile sensitivity')
if __name__=='__main__':
    import sys
    assert sys.argv[1:] in [[],['--record']]
    build('--record' in sys.argv)
