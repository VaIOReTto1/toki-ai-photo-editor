"""Keep informed learning notes separate from votes and from the designated loss review."""
from collections import Counter
from results import ROOT,records,write,md,GROUPS,LABEL
def load():
    entries=records('insights')
    assert len(entries)==300
    assert [x['id']for x in entries]==[f'L{i:03d}'for i in range(1,301)]
    return {e['id']:e for e in entries}
def inspect(e,item):
    r,m,d,t=item['new']
    key=d['Q']if d['Q']!='O'else'M'
    assert e['id']==r['id']and e['pick']==d['Q']and e['key']==key
    assert e['aligned']==(item['ref']['status']=='pass')
    log=t[key]['logs'][e['n']-1]
    assert log['without']==e['without']and log['group']==e['group']and t[key]['pixels']==e['full']
    stats=log['marginal']
    assert e['changed']==stats['change']and e['total']==stats['n']and e['delta']==-stats['shift']
    assert e['clarity']in ('清楚','有限','难辨')
    verdict='新流程保留原片。这里只检查未获选的第一稿。'if d['Q']=='O'else'检查新流程最终选择的'+('第一稿'if key=='M'else'第二稿')+'。'
    delta=e['delta']
    sizes=f"{e['changed']:,} / {e['total']:,}"
    note=f"模拟中有 {sizes} 个像素的至少一个通道发生变化。撤回后相对完整稿的整幅平均亮度差为 {delta:+.3f} 级。"
    return dict(id=e['id'],group=e['group'],clarity=e['clarity'],title=e['operation'],
        body=[verdict+'　对照来源为'+e['source']+'。','对照时看见　'+e['seen'],'撤回前预计　'+e['expect'],
          '撤回后所见　'+e['observed'],'下次检查　'+e['check'],note])
def build(entries,source):
    labels={'light':'基础明暗','assist':'辅助光','colour':'全局颜色','hsl':'单色 HSL',
            'split':'分离色调','finish':'细节和边缘'}
    assert set(e['group']for e in entries.values())<=labels.keys()
    def summarize(z):
        x=Counter(t['clarity']for t in z)
        return [len(z),sum(t['aligned']for t in z),sum(t['pick']=='O'for t in z),
            x['清楚'],x['有限'],x['难辨'],sum(t['changed']==0 for t in z)]
    groups=[[LABEL[k],*summarize([v for i,v in entries.items()if source[i]['group']==k])]for k in GROUPS]
    operations=[[name,*summarize([v for v in entries.values()if v['group']==k])]for k,name in labels.items()]
    total=summarize(list(entries.values()))
    assert total[0]==300==sum(total[3:6])
    assert [sum(row[i] for row in groups) for i in range(1,8)]==total
    assert [sum(row[i] for row in operations) for i in range(1,8)]==total
    cols=['题材','照片','有对位参考','留原片，查初稿','清楚','有限','难辨','像素完全相同']
    return '\n'.join(['# 每张追问一组调整','',
      '[事前写下的核对方法](close-plan.md) · [逐张记录](index.md) · [离线读本](study.html) · [原定的重点复看](review.md)','',
      '另开 25 个会话。每个会话只看同组 12 张，先看原图、受检查的稿子和可用参考，选择最想复查的一组操作，写下预期。随后看完整稿、只撤这一组的结果和同一参考，记下实际差别及下次应核对的条件。两步各 75 页。每一页都按制稿前后已有的摘要核对图像，未产生新配方或偏好票。','',
      '每张的可见程度来自该会话在缩图上的主观判断。清楚的变化未必有益。难辨时也可能有少数像素变化。未通过对齐时明确将原片作为占位，不能解读为专家或设备参考。新流程选择原片时，单独检查其未获选的第一稿，保留原判。','',
      *md(cols,[*groups,['全部',*total]]),
      '## 再按所检查的操作看','',
      *md(['本次复核组',*cols[1:]],operations),
      '每张只能选择一组值得质疑的操作。表中计数受当时的主动选择影响，不代表某一项的总体使用率或应当撤掉它的概率。读本中的“有意撤回”按这次实际所查分组，“新稿使用”只按定稿中实际非零的参数检索。','',
      '撤掉一组时，组内所有启用的值一起归零，其它操作、目标和保护位置不变。一个区域的平均值可能掩盖内部分歧。一整组的效果不能归因到其中一个控件。后续给使用者的参数仍只按具体照片输出一段，不拆开导入。',''])
if __name__=='__main__':
    from post import union_rows
    import sys
    assert sys.argv[1:] in ([],['--record'])
    e=load()
    items=list(union_rows())
    notes=[inspect(e[t['q']['id']],t)for t in items]
    assert len(notes)==300
    write('close.md',build(e,{t['q']['id']:t['q'] for t in items}),len(sys.argv)>1)
    print('Verified post-lock visual case notes',len(notes))
