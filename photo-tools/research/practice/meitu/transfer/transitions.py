"""Exploratory cross-check only. Both presentations are compared with the same historical pick."""
import sys
from collections import Counter
from results import write
from writeup import allrows
from diagnose import md
from contrast import describe
def outcome(pair):
    return {'W':1,'L':-1}.get(pair,0)
def changes(rows):
    switches=Counter()
    ref=[0,0]
    for q in rows:
        s=outcome(q['results']['x-SP'])
        r=outcome(q['results']['x-QP'])
        ref[0]+=s
        ref[1]+=r
        if q['Q']==q['S']:
            assert q['tests']['x-SP']['ticket']==q['tests']['x-QP']['ticket']
            assert q['results']['x-SP']==q['results']['x-QP']
        else:
            switches[s,r]+=1
    assert ref[1]-ref[0]==sum((r-s)*n for (s,r),n in switches.items())
    return switches,ref
def report():
    rows=allrows()
    switches,(before,after)=changes(rows)
    assert sum(switches.values())==sum(r['Q']!=r['S'] for r in rows)
    move=[]
    for s,title in [(1,'胜'),(0,'其余'),(-1,'负')]:
        n=[switches[s,r]for r in [1,0,-1]]
        move.append([title,*n,sum(n)])
    tags=['旧稿保留原片','旧稿宽至少 10','差不到 10','新稿宽至少 10','目标无可分明暗']
    table=[]
    for name in tags:
        part=[r for r in rows if describe(r)==name]
        count=Counter(outcome(r['results']['x-QP'])for r in part)
        table.append([name,len(part),count[1],count[-1],count[0]])
    assert sum(r[1]for r in table)==len(rows)==300
    return '\n'.join(['# 相同对手下，换稿后发生了什么','',
        '补测换位验收进行中、查看结果前增加的描述。没有追加评审或变更主检验。','',
        f'在全部 300 张中，复选换了 {sum(switches.values())} 张。以同一张照片的上轮全局初选为对照，作者初选净胜数为 {before:+d}，复选净胜数为 {after:+d}。每张先按两轮同胜记 +1、同负记 −1、其他记 0 再求和。同一选稿和同一旧稿的比较沿用原票。','',
        '下表只列换稿的照片，行是作者初选对旧稿，列是复选对旧稿。没有让初选和复选直接互比。不能把“由负到胜”解释为两稿直接比较的结果，也不能用此表衡量复选的独立因果作用。','',
        *md(['先前结果','换后胜','换后其余','换后负','共'],move),
        '留出题另外做了[复选对作者初选](../confirmation-counts.md)，其中 275 张像素相同，换稿的 25 张里有 10 胜 3 负 12 分歧。它与复选对预览前的第一份建议是不同对照。','',
        '## 用首测的同一明暗分法回看','',
        '沿用[首测同图说明](../contrast.md)的 10 级分段和[相同函数](../contrast.py)，先分出旧稿保留原片的题。焦点区明暗距离来自同一组固定像素。10 为描述用的编码阶数，不能当成美图滑杆的推荐值。没有排除接近或两轮分歧的题。','',
        *md(['两版关系','张','复选胜','复选负','其余'],table),
        '应当保持柔光还是增加层次，仍须看照片中的具体关系。这一列不能解释纹理是否真实、哪个部位适合提亮或是否应当减淡一处饱和色。',''])
if __name__=='__main__':
    assert sys.argv[1:]in [[],['--record']]
    write('selection.md',report(),'--record'in sys.argv)
    print('Reconciled author and panel choices against the same baseline')
