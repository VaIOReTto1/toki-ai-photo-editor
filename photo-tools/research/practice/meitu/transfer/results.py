"""Fixed single direct test, with an unadjusted descriptive check on the author pick."""
from collections import Counter
import sys
from frame import ROOT,verify
sys.path.insert(0,str(ROOT.parent))
from verify import recover,stat,save_or_check,lines,keyed
from diagnose import LABEL,GROUPS,md
def records(name):
    return lines('transfer/'+name)
def contest(q):
    assert q['wave']=='paired'
    return {'x-QP':'QP','x-SP':'SP'}
def compute():
    inputs=verify()
    rows=recover(inputs,1,25,'c','j',contest,records)
    assert len(rows)==600
    assert set(r['test'] for r in rows)=={'x-QP','x-SP'}
    source=keyed(inputs)
    observations={}
    for pair in ['QP','SP']:
        seq=[r for r in rows if r['pair']==pair]
        assert set(keyed(seq))==set(source)
        assert Counter(r['cell'] for r in seq)=={i:12 for i in range(1,26)}
        rec=stat.summarize(seq)
        if pair=='QP':
            stat.holm({'x-QP':rec})
            assert rec['p']==rec['pHolm']
        else:
            rec={k:v for k,v in rec.items()if not k.startswith('p') and k!='wilson'}
        observations['x-'+pair]=rec
    return {'primary':{'x-QP':observations['x-QP']},'descriptive':{'x-SP':observations['x-SP']}},rows,source
def nick(v):return {'better':'有改善','worse':'表现较差','inconclusive':'证据不足'}[v]
def pformat(v):return '<0.0001' if v<.0001 else f'{v:.5f}'
def render(doc,rows,source):
    p=doc['primary']['x-QP']
    n=len({r['ticket']for r in rows if r['ticket']})
    assert n*2==len(records('votes/j'))
    by=[]
    for pair,title in [('QP','复选对旧初选'),('SP','初选对旧初选')]:
        for g in ['全部']+GROUPS:
            part=[r for r in rows if r['pair']==pair and (g=='全部' or source[r['id']]['group']==g)]
            c=Counter(r['result']for r in part)
            assert len(part)==(300 if g=='全部'else 100)
            by.append([title,LABEL.get(g,g),len(part),*[c[k]for k in ['W','L','same','display','T','R','split']],
                       c['W']-c['L'],f"{(c['W']-c['L'])/len(part):+.1%}"])
    ci=' 至 '.join(f'{t:.1%}' for t in p['wilson']) if p['wilson'] else '无一致胜负'
    text=['# 最后一次同图补测的计数','',
      f"修订后的美图复选稿对上轮全局初选，{p['w']} 胜、{p['l']} 负、{300-p['w']-p['l']} 张未明确分胜负。按[补测约定](protocol.md)，本次判断为**{nick(p['decision'])}**。",'',
      f"各 300 行的两种比较合计有 {n} 对互异展示，换位后共 {n*2} 票。完全相同的画面对复用票，未变不展示。其余包括均平、均弃、分歧与未变化。净胜比例的分母为全部题目。",'',
      *md(['比较','组','张','胜','负','像素同','显示同','均平','均弃','分歧','净胜','占全部'],by),
      '只有全部复选对旧初选这一行是主检验。分来源与作者初选只描述。几种比较使用的是同一批图，各行不能相加当作独立样本。','',
      f"逐题双侧符号检验 p 为 {pformat(p['pSign'])}，按 25 个制稿组做净分翻号检验 p 为 {pformat(p['pCluster'])}。取较大值 {pformat(p['p'])} 判断。只在两票一致分出胜负的 {p['decisive']} 张中，胜率 Wilson 95% 区间为 {ci}。它与上表全体净胜比例的分母不同。",'',
      '同模型的不同会话不代表独立摄影师群体，对照的是上一轮留下的全局稿。预览模型、创作提示、制稿者和选稿次数均能影响结果。旧题的另一半已经用于首测，不能把两次的分数相减认作本次改动的效果。试验只用非商业小样，未经过美图手机端。','']
    return '\n'.join(text)
def write(name,text,record):
    path=ROOT/name
    if record and not path.exists():
        with path.open('x',encoding='utf8') as f:f.write(text)
    assert path.read_text(encoding='utf8')==text
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--record',action='store_true')
    record=p.parse_args().record
    doc,rows,source=compute()
    save_or_check(ROOT/'results.json',doc,record)
    body=render(doc,rows,source)
    write('counts.md',body,record)
    print('Reconstructed all complementary choices and comparisons',body.split('\n')[2])
