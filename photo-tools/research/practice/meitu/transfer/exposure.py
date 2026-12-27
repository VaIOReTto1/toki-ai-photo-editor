"""Interpretation only. Do not alter selection, primary inference, or example choices."""
import sys
from collections import Counter
from results import write
from writeup import allrows
from diagnose import percentile,md
from contrast import gap,COLS,HEAD
def render():
    rows=allrows()
    metric='x-QP'
    body=[]
    for label,part in [('全部',rows),('胜',[r for r in rows if r['results'][metric]=='W']),
                       ('负',[r for r in rows if r['results'][metric]=='L']),
                       ('其余',[r for r in rows if r['results'][metric]not in ('W','L')])]:
        values=[{k:gap(r,k) for k in COLS} for r in part]
        body.append([label,len(part),*(percentile(values,k)for k in COLS)])
    assert sum(r[1]for r in body[1:])==body[0][1]==300
    data=['# 补测两稿在同一处的差距','',
      '制稿开始后、验收前补充的描述。各行在同一张照片和同一套框上先做修订稿减旧稿，再对各张取中位数。明暗间距按原片固定的偏亮与偏暗像素分组计算，色彩跨度取像素三通道最大减最小的区域平均。全图绝对移动为与原片逐像素比较后取绝对值的均值。单位均为 8 位编码，原暗区低于 64，原亮区至少 192。没有对应区域的照片不参加相应一列的计算。','',
      '只看 X 补测中修订复选与旧初选那一对。不用数值决定输赢。焦点框的边缘可能包括邻近物体，亮度和明暗距离不能直接解释人物肤色。不要把本表与首测另一批的中位数相减。','',
      *md(['结果','张',*HEAD],body),
      '## 选稿过程','']
    body=[]
    for field,title in [('S','作者初选'),('Q','最终复选')]:
        counts=Counter(q[field]for q in rows)
        assert sum(counts.values())==sum(counts[k]for k in 'MNO')==300
        body.append([title,counts['M'],counts['N'],counts['O']])
    data+=md(['阶段','第一稿','另一稿','原片'],body)
    step=sum(len(r['log'][z]['logs']) for r in rows for z in 'MN')
    texts=[r['ev'][z]['text']for r in rows for z in 'MN']
    assert len(texts)==600
    changed=sum(q['S']!=q['Q']for q in rows)
    p=sum(q['choice']['old']=='O'for q in rows)
    data+=[f'修订方法制作 {len(texts)} 份完整段落。参数文本摘要有 {len(set(texts))} 个不同值。共 {step:,} 步非零分组操作。独立复选替换了初选 {changed} 次。上轮初选选择原片 {p} 次。这些数字只说明实际动作，没有替代换位验收。','']
    return '\n'.join(data)
if __name__=='__main__':
    assert sys.argv[1:] in [[],['--record']]
    write('exposure.md',render(),'--record'in sys.argv)
    print('Compared matched regions without altering preferences')
