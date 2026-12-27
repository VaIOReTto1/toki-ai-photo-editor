"""Confidence check fixed before the mirrored phase. Uses no pixels, references or prompt weights."""
from collections import Counter
import sys
from results import compute,records,write,md
NAMES={'高':'首轮选一张，所标把握高','中':'首轮选一张，所标把握中','低':'首轮选一张，所标把握低',
       'T':'首轮判平','R':'首轮均不留'}
def again(first,second,conf):
    assert all(k in ('W','L','T','R')for k in (first,second))
    assert conf in ('高','中','低')
    if first in ('T','R'):
        return first,('choose' if second in ('W','L') else second)
    return conf,('same'if first==second else 'other'if second in ('W','L')else second)
def category(item):
    a,b=item['independent']
    return '重复'if item['repeat']else '同选一张' if a==b!='T'else'无唯一共识'
def preference(cases):
    ballots={(r['ticket'],r['pass']):r for r in records('votes/k')}
    rates={k:Counter()for k in NAMES}
    missing=0
    for r in cases:
        key=r['ticket']
        if not key:
            assert r['result']in ('same','display')
            missing+=1
            continue
        a,b=[ballots[key,k]for k in (1,2)]
        assert a['id']==b['id']==r['id'] and a['order']==b['order'][::-1]
        k,what=again(*r['votes'],a['vote']['conf'])
        rates[k][what]+=1
    rows=[]
    for k,v in rates.items():
        total=sum(v.values())
        rows.append([NAMES[k],total,*[v[tag] for tag in ['same','other','choose','T','R']],
          f"{v['same']/total:.1%}" if total and k not in ('T','R') else '—'])
    assert sum(r[1]for r in rows)+missing==300
    assert sum(r[2]for r in rows)==sum(r['result']in ('W','L')for r in cases)
    return rows,missing
def choose(tests):
    result=[]
    for mode,letter,name in [('QO','d','新'),('BO','e','旧')]:
        answers={q['id']:q for q in records('decisions/'+letter)}
        pairs=[c for c in tests if c['pair']==mode]
        assert len(answers)==len(pairs)==300
        c=Counter()
        for v in pairs:
            item=answers[v['id']]
            choice=item['Q']
            tag=category(item)
            if choice=='O':
                assert v['result']=='same'
                k='retained'
            else:
                k=v['result']if v['result']in ('W','L')else'zero'
            c[tag,k]+=1
        for key in ('同选一张','无唯一共识','重复'):
            o,w,l,n=(c[key,k]for k in ('retained','W','L','zero'))
            result.append([name,key,o+w+l+n,o,w+l+n,w,l,n])
        assert sum(r[2]for r in result if r[0]==name)==300
    return result
def report(save):
    _,tests,_=compute()
    rows,missing=preference([c for c in tests if c['pair']=='QB'])
    counts=choose(tests)
    doc=['# 另一位评审换位后，还会认同吗','',
    '[补充检查约定](consistency-plan.md) · [主比较](counts.md) · [复选换稿](selection.md)','',
    f"新旧稿的 300 张对照中，{missing} 张因像素或展示相同没有实际出题。其余每张有两次判断，下面只按第一轮的选择和第一轮的把握分组。后一次换人和换位同时发生，无法把二者的影响分开。",'',
    *md(['首轮','张数','仍选该图','改选另一张','从未选到选一张','次轮平手','次轮均弃','仍选占本行'],rows),
    '分母含第二轮未分高下的情况。首轮直接判平或两张都放弃时，第二轮只要明确选出一张就算从未选到选一张。未用第二次意见倒推第一次是否真的有把握。','',
    '## 三格复选与两格验收','',
    '三格复选都能看见原片和同组两份备选。每行先数最后保留原片多少张，再看所选的改动版面对原片，两轮都赢、都输、其余各有多少。此处原片单列，完整比较仍以每组 300 张为分母。','',
    *md(['流程','复选','本行合计','保留原片','采用改稿','改稿胜','改稿负','其余'],counts),
    '同选一张含两人都选原片，无唯一共识含至少一人觉得难分或两人各执一词。重复指复选时三格出现同画面，在这一组不换。各行照片不同，图的难度可能影响共识和之后的结果。不能凭此区分增加审核次数的因果效果。','',
    '这些都属于同一模型的不同会话。自信只代表当时的判断。需要复查时把分歧对应到具体亮面、色块或层次。看不清的发丝或纹理，保留不确定。','']
    write('consistency.md','\n'.join(doc),save)
    print('Selection consistency checked',300-missing,'mirrored comparisons')
if __name__=='__main__':
    assert sys.argv[1:] in ([],['--record'])
    report(len(sys.argv)>1)
