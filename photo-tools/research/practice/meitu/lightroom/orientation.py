"""Sensitivity by visual orientation flags, fixed before opening outcomes. Same original comparisons."""
from collections import Counter
import json,sys
from results import ROOT,compute,write,md,PAIRS,LABEL

def flags():
    o=json.loads((ROOT/'orientation.json').read_text())
    assert len(o)==41
    assert Counter(v[0]for v in o.values())=={'右':40,'倒':1}
    assert len(set(s for _,s in o.values()))==len(o)
    return o
def check():
    outcomes,tests,inputs=compute()
    group=flags()
    assert set(group)<=inputs.keys()
    counts=Counter(inputs[i]['group'] for i in group)
    assert counts==dict(mobile=40,portrait=1)
    rows=[]
    for q in ['QB','QO','BO']:
        for label,g in [('全部',None),('手机','mobile')]:
            prior=[r for r in tests if r['pair']==q and (not g or inputs[r['id']]['group']==g)]
            assert len(prior)==(300 if g is None else 100)
            for name,z in [('全组',prior),('暂移有标记者',[r for r in prior if r['id'] not in group]),('仅有标记者',[r for r in prior if r['id']in group])]:
                c=Counter(t['result']for t in z)
                delta=c['W']-c['L']
                rows.append([PAIRS[q],label,name,len(z),c['W'],c['L'],len(z)-c['W']-c['L'],delta,f'{delta/len(z):+.1%}'])
            x,y,u=rows[-3:]
            assert all(x[j]==y[j]+u[j]for j in range(3,8))
            if q=='QB'and not g:assert x[7]==outcomes['primary']['QB']['net']
    detail=[[q,LABEL[inputs[q]['group']],('顺时针 90°' if d=='右' else '180°'),r] for q,(d,r)in group.items()]
    return '\n'.join(['# 画面方向会不会影响解读','',
       '[发现问题时的登记](orientation-plan.md) · [完整主比较](counts.md)','',
       '在 300 张研究输入中，手机组 40 张、人像 1 张有画面横放或倒置的线索。每一道题的原片和候选朝向相同。没有擅自旋转或重做判断。下面暂时移开这些题，只用于发现结论对样本选择有多敏感。','',
       *md(['比较','范围','查看哪些','图数','胜','负','其余','净胜','占本行'],rows),
       '这两批照片内容不同，得分有别也不能归因于方向。实用做法是在构思前先用地面、窗框、镜像或文字确认观看方向，尤其是缺少方向信息的手机资料。尊重有意的俯拍和斜构图。', '',
       *md(['图号','范围','建议核对方向','可见线索'],detail)])
if __name__=='__main__':
    assert sys.argv[1:]in ([],['--record'])
    write('orientation.md',check(),len(sys.argv)>1)
    print('Verified presentation breakdown for 300 source images')
