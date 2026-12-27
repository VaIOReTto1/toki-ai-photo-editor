"""Independently reconstruct both selections and the six specified comparisons from shown cells."""
from collections import Counter
import sys,json
from frame import ROOT,verify
sys.path.insert(0,str(ROOT.parent))
from verify import recover,stat,save_or_check,lines,keyed
from diagnose import LABEL,GROUPS,md,CODES

PAIRS={'QB':'新稿对旧稿','QO':'新稿对原片','QM':'新稿对自己的第一稿',
       'QS':'新稿对自己的初选','SU':'新初选对旧初选','BO':'旧稿对原片'}
def records(key):return lines('lightroom/'+key)
def contest(q):
    assert q['wave']=='fresh'
    return {'fresh-'+p:p for p in PAIRS}
def evaluate(inputs,rows):
    source=keyed(inputs)
    assert len(inputs)==300 and len(rows)==1800
    tests={}
    for k in PAIRS:
        section=[r for r in rows if r['pair']==k]
        assert len(section)==300 and set(keyed(section))==set(source)
        for r in section:
            assert r['test']=='fresh-'+k and int(source[r['id']]['cell'])==r['cell']
            assert stat.result(r)==r['result']
        z=stat.summarize(section)
        assert sum(z['cells'])==z['net'] and len(z['cells'])==25
        tests[k]=z
    p=tests.pop('QB')
    p['decision']='inconclusive' if p['p']>=.05 else ('better' if p['net']>0 else 'worse')
    return dict(primary={'QB':p},descriptive=tests)
def compute():
    inputs=verify()
    trials=recover(inputs,1,25,'d','k',contest,records)
    return evaluate(inputs,trials),trials,keyed(inputs)

def split(r):
    assert r['result']=='split'
    return ''.join(sorted(r['votes'],key='WLTR'.index))
def designated(rows,source):
    # Order-independent categories. If multiple split types tie, include the first in each.
    out=[]
    for g in GROUPS:
        s=sorted([q for q in rows if q['pair']=='QB' and source[q['id']]['group']==g],key=lambda x:x['id'])
        assert len(s)==100
        for k in 'WL':
            out.append([g,k,next((q['id'] for q in s if q['result']==k),None)])
        c=Counter(split(q)for q in s if q['result']=='split')
        if not c:out.append([g,'split',None])
        for k in sorted(c):
            if c[k]==max(c.values()):out.append([g,k,next(q['id']for q in s if q['result']=='split' and split(q)==k)])
    losses=sorted(r['id'] for r in rows if r['pair']=='QO' and r['result']=='L')
    return {'main':out,'losses':losses,'unique':sorted({i for _,k,i in out if i}|set(losses))}
def write(path,text,record):
    p=ROOT/path
    if record and not p.exists():
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('x',encoding='utf-8') as f:f.write(text)
    assert p.read_text(encoding='utf-8')==text,path
def nick(k):
    return {'inconclusive':'没有足够证据判断新提示带来提升或退步','better':'新提示在这批有提升','worse':'新提示在这批表现更差'}[k]
def pv(p):return f'{p:.4g}'
def render(doc,rows,source):
    p=doc['primary']['QB'];body=[]
    n=len({r['ticket']for r in rows if r['ticket']})
    assert n*2==len(records('votes/k'))
    for pair in ('QB','QO','BO','SU','QM','QS'):
        for g in ['全部']+GROUPS:
            s=[r for r in rows if r['pair']==pair and (g=='全部' or source[r['id']]['group']==g)]
            c=Counter(r['result'] for r in s)
            assert len(s)==(300 if g=='全部'else 100)
            assert set(c)<=set(CODES)
            body.append([PAIRS[pair],LABEL.get(g,g),len(s),*[c[k]for k in CODES],c['W']-c['L'],f"{(c['W']-c['L'])/len(s):+.1%}"])
    ci=' 至 '.join(f'{k:.1%}' for k in p['wilson'])if p['wilson'] else '无一致胜负'
    c=Counter(split(q)for q in rows if q['result']=='split' and q['pair']=='QB')
    x=[['两边各胜一次','WL'],['一胜一平','WT'],['一负一平','LT'],['一胜一弃','WR'],['一负一弃','LR'],['一平一弃','TR']]
    assert sum(c.values())==p['split']==sum(c[y] for _,y in x)
    k=count_preferences(rows,source)
    text=['# 300 张新题的双向盲评','',
      f"新稿对旧稿为 {p['w']} 胜、{p['l']} 负、{300-p['decisive']} 张未分出一致胜负。全体净胜率 {p['rate']:+.1%}。按[事前约定](protocol.md)，**{nick(p['decision'])}**。",'',
      '旧稿也用上一轮通过的看片方法，每张重新独立做两份参数、初选再复选。新稿只多了一份[显影提示](lesson.md)。两边都使用美图近似模拟。旧稿和新稿都可以保留原片。','',
      f"每种比较各 300 行，共计 1,800 行。同图重复的图对共用两票。展示了 {n} 组不同画面，反转位置后共 {2*n} 票。另有 1,200 票三格复选和 600 次作者初选。只有表中第一行是主比较。一次合并多行会重复计数。",'',
      *md(['比较','来源','张','胜','负','像素同','显示同','均平','均弃','分歧','净胜','占全部'],body),
      '## 如何理解差异','',
      f"在主比较中，逐张符号检验双侧 p = {pv(p['pSign'])}，25 个制稿组整组翻号的双侧 p = {pv(p['pCluster'])}。按较大值 {pv(p['p'])} 作判断。只在两票一致分出胜负的 {p['decisive']} 张中，胜率 Wilson 95% 区间为 {ci}。这与上表按全体 300 张计算的净胜比例分母不同。",'',
      f"主比较扣除画面相同者后，第一轮和第二轮各对同一批 {p['shown']} 题独立挑选。以下按选票统计左右与结果，位置每题调换一次。仅用于排查顺序效应，不另作检验。",'',
      *md(['轮次','选左','选右','均可','都不留','新稿票','旧稿票'],k),
      *md(['两轮分歧','张数'],[[a,c[b]]for a,b in x]),
      '每位评审只见同一原片的一道题，在隔离上下文下看图。模型、缩图渲染和评价偏好可能共享，不能把会话数当成独立人类评审数。照片按 25 组制稿，非针对所有题材或夜景的随机调查。没有以专家参数、参考误差、置信度或审美模型事后翻票。','']
    return '\n'.join(text)

def count_preferences(rows,source):
    by_ticket={r['ticket']:r for r in rows if r['pair']=='QB' and r['ticket']}
    out=[]
    for j in [1,2]:
        c=Counter();v=Counter()
        for z in records('votes/k'):
            if z['pass']!=j or z['ticket'] not in by_ticket:continue
            c[z['vote']['at']]+=1
            r=by_ticket[z['ticket']]
            assert r['id']==z['id'] and r['id'] in source
            v[r['votes'][j-1]]+=1
        assert sum(c.values())==len(by_ticket)==sum(v.values())
        assert all(c[t]==v[t]for t in 'TR')
        out.append([j,*[c[l]for l in 'ABTR'],v['W'],v['L']])
    return out
def save(record=False):
    doc,rows,source=compute()
    save_or_check(ROOT/'results.json',doc,record)
    save_or_check(ROOT/'review-plan.json',designated(rows,source),record)
    body=render(doc,rows,source)
    write('counts.md',body,record)
    return body
if __name__=='__main__':
    assert sys.argv[1:] in ([],['--record'])
    print('Recovered all 1,800 comparisons',save(len(sys.argv)>1).split('\n')[2])
