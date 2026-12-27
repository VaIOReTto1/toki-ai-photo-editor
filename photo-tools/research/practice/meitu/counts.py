"""Print the complete denominators. All score changes refer to this thumbnail test only."""
from diagnose import ROOT,md,lines
from collections import Counter
import json
def pvalue(x):
    return '<0.0001' if x<.0001 else f'{x:.4f}'
def share(p):
    return f'{p:.1%}'
def fmt(x):
    return f'{x:+.1%}'
def results(hold=False):
    src='confirmation' if hold else 'results'
    label='留出' if hold else '首测'
    scores=json.loads((ROOT/(src+'.json')).read_text(encoding='utf8'))
    docs=['# '+label+'完整计数','',
       '按全体题数统计净胜比例，分子为两票一致胜的张数减去两票一致负的张数。原生像素或展示相同、均平、均弃、分歧均记零。分歧包含一票有选择而另一票平或均弃的情形。','']
    tags={'new-QO':'复选对新题原片','paired-SP':'初选对上轮初选','paired-QP':'复选对上轮初选','main-QM':'复选对第一稿','main-QS':'复选对初选',
          'reserve-QB':'修订复选对原流程复选','reserve-QO':'修订复选对原片','reserve-QM':'修订复选对第一稿','reserve-QS':'修订复选对初选','reserve-SU':'修订初选对原流程初选','reserve-BO':'原流程复选对原片'}
    trials=lines('comparisons/'+('k' if hold else 'j'))
    tickets=Counter(r['ticket'] for r in trials if r['ticket'])
    n=len(lines('votes/'+('k' if hold else 'j')))
    assert n==len(tickets)*2
    docs+=[f"共 {len(trials):,} 行对照。需要展示的 {sum(tickets.values()):,} 行中有 {sum(tickets.values())-len(tickets):,} 行复用相同画面对的票。共 {len(tickets):,} 对不同画面，每对换位两轮，合计 {n:,} 票。复用不增加照片或评审次数。",'']
    labels={'inconclusive':'证据不足','better':'改善','worse':'退步'}
    for key,name in [('primary','主对照'),('descriptive','附加观察')]:
        counts=[];tests=[]
        for case,t in scores[key].items():
            fields='w l same display tie reject split'.split()
            assert sum(t[k] for k in fields)==t['n']
            counts.append([case,tags[case],t['n'],*(t[k] for k in fields),t['net'],fmt(t['rate'])])
            if key!='primary':continue
            w=t['wilson']
            both=share(t['w']/t['decisive']) if w else '—'
            rng=' 至 '.join(map(share,w)) if w else '—'
            tests.append([case,t['decisive'],both,rng,*[pvalue(t[k]) for k in ('pSign','pCluster','pHolm')],labels[t['decision']]])
        docs+=['## '+name,'',*md(['标识','解释','总数','胜','负','像素同','显示同','均平','均弃','分歧','净胜','净胜比例'],counts)]
        if tests:
            docs+=['区间只描述两轮一致而且明确分出胜负的那一部分。分母比全体小，不能当作全部照片的胜率。两种双侧检验取较大 p，再对同一次研究的主对照一起作 Holm 校正。判定使用未舍入的校正结果。','',
              *md(['标识','一致胜负','其中胜率','Wilson 95%','符号 p','分组 p','校正 p','结论'],tests)]
    docs+=['附加观察不作显著性结论。评者是同模型的不同会话，响应算法为离线假设。不能据此推断美图秀秀实机表现或照片主人的个人偏好。']
    return '\n'.join(docs)+'\n'

def build(hold=False,record=False):
    s=results(hold)
    path=ROOT/('confirmation-counts.md' if hold else 'counts.md')
    if record and not path.exists():
        with path.open('x',encoding='utf-8') as f:f.write(s)
    assert s==path.read_text(encoding='utf-8')
    print('Rechecked',path.name)
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--record',action='store_true')
    parser.add_argument('--reserve',action='store_true')
    p=parser.parse_args()
    build(p.reserve,p.record)
