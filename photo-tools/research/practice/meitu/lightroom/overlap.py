"""Post-hoc same-photograph view of the three existing decisions. No new votes or tests."""
from collections import Counter,defaultdict
from results import compute,records,md,write,LABEL,GROUPS
import sys

titles=dict(W="胜原片",L="输原片",same="留原片",T="均平",R="均弃",split="分歧",display="显示同")
direct=dict(W="新胜",L="旧胜",T="均平",R="均弃",same="像素同",display="显示同",split="分歧")
def card(i):
    return f"[{i}](cases/{(int(i[1:])+11)//12:02d}.md#{i.lower()})"
def report():
    doc,rows,src=compute()
    by=defaultdict(dict)
    decisions=[{q['id']:q for q in records('decisions/'+key)}for key in 'de']
    for q in rows:
        item=by[q['id']]
        assert q['pair'] not in item
        item[q['pair']]=q['result']
    assert len(by)==300 and all(len(item)==6 for item in by.values())
    for i,z in by.items():
        for arms,pair in zip(decisions,['QO','BO']):
            assert (arms[i]['Q']=='O')==(z[pair]=='same')
            assert z[pair] in titles
    groups=[k for k in titles if any(k in (v['QO'],v['BO'])for v in by.values())]
    n=Counter((v['QO'],v['BO'])for v in by.values())
    lines=[]
    for k in groups:
        counts=[n[k,j]for j in groups]
        lines.append([titles[k],*counts,sum(counts)])
    total=[sum(n[k,j]for k in groups) for j in groups]
    lines.append(['合计',*total,sum(total)])
    assert sum(total)==300
    for t,k in [('W','w'),('L','l')]:
        assert lines[groups.index(t)][-1]==doc['descriptive']['QO'][k]
        assert total[groups.index(t)]==doc['descriptive']['BO'][k]
    more=[]
    for g in ['全部',*GROUPS]:
        both=[v for i,v in by.items() if (g=='全部' or src[i]['group']==g) and v['BO']==v['QO']=='W']
        a=Counter(v['QB']for v in both)
        more.append([LABEL.get(g,g),len(both),a['W'],a['L'],len(both)-a['W']-a['L']])
    assert more[0][1]==n['W','W']
    assert all(more[0][j]==sum(l[j]for l in more[1:])for j in range(1,5))
    losses=[]
    for i,v in sorted(by.items()):
        if 'L' not in (v['QO'],v['BO']):continue
        losses.append([card(i),LABEL[src[i]['group']],titles[v['QO']],titles[v['BO']],direct[v['QB']],
                       '是' if decisions[0][i]['Q']!=decisions[0][i]['S'] else '否'])
    assert len(losses)==sum(n['L',k]+n[k,'L']for k in groups)-n['L','L']
    return '\n'.join(['# 两边的净胜数相同，赢的是哪些照片？','',
       '[主比较](counts.md) · [初选和终选](selection.md) · [复看条件](review-rules.md)','',
       '读完主比较后追加的交叉表。只重排相同图号的三份既有结果。不能把三份结果相加，也不能把一场的赢家传递给另一场。终稿选择原片就单列，双方都选原片时仍只算一张。','',
       '## 每行是新流程对原片，每列是旧流程对同一原片','',
       *md(['新稿与旧稿',*[titles[k]for k in groups],'合计'],lines),
       f"两版各自胜过原片的有 {n['W','W']} 张。新流程输给原片的题里，旧流程在同图上明确胜过原片的有 {n['L','W']} 张。另有 {n['same','L']} 张是旧稿输给原片而新流程保留原片。这些都不等同于两版直接对比。",'',
       '## 两版都胜过原片时，直接比较两版','',
       *md(['来源','照片','新胜','旧胜','其余'],more),
       '## 至少一版输给原片','',
       *md(['图号','来源','新对原','旧对原','新旧相遇','新组换稿'],losses),
       '换稿只表示最终选择和初选不同。判定哪个版本更合适时，还要检查它是否胜过原片。即使复选能从两个问题稿中选出较好的一张，原片仍然可能更合适。',''])
if __name__=='__main__':
    assert sys.argv[1:] in ([],['--record'])
    write('overlap.md',report(),len(sys.argv)>1)
    print('Checked original and paired comparisons for the same 300 inputs')
