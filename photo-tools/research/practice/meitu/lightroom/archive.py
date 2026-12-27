"""Render explanatory notes from the locked, anonymized Lightroom archive counts."""
import json
from pathlib import Path
from frame import ROOT

def pct(part,qty):
    return f'{100*part/qty:.1f}%'

def document(d):
    lines=['# 为何多给了曝光，却不一定更亮','',
      '[研究约定](protocol.md) · [重新核对目录的程序](library.py) · [汇总读数](library.json) · [Adobe 色卡](chart.md)','',
      '**先看照片里光要落在哪，再看参数。** 当窗外的云和檐口下的人都要留，整体曝光、白点滚降与暗面要分别检查。以下同图证据把这种取舍量化。它不能把结果归因给任何单项。','',
      '## 1　同图同底片的不同成片','',
      '对同一原片的每两位专家，各比一次。门槛为曝光字段差至少 0.5，亮暗变化相对另一张的全幅平均亮度至少 5 级。剩下的算接近。只取相应专家组的成片均可用的原片。','',
      '| 参考来源 | 齐备原片 | 符合门槛的比较 | 高曝光端更亮 | 接近 | 高曝光端更暗 |',
      '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name,k in [('五人','within'),('仅同来源四人','official')]:
        u=d[k];n=u['allPairs'];w=u['positivePairs'];l=u['reversePairs']
        assert n>=w+l
        lines.append(f"| {name} | {u['all']:,} | {n:,} | {w:,}（{pct(w,n)}） | {n-w-l:,} | {l:,}（{pct(l,n)}） |")
    u=d['within'];v=d['official']
    lines+=['',
      f"按照片算，五人齐备且存在半档差异的 {u['half']:,} 张中，{u['reverse']:,} 张至少有一次相反。每张最多有十种搭配，不能把这个比例解释成随机一对会反向的概率。只取差距最大的那一对，高曝光端更暗的有 {u['farReverse']} 张，更亮的有 {u['farPositive']:,} 张。差距并列按原表先出现者取。",
      '',f"还有 {u['equal']:,} 张至少两位的曝光完全相同，{u['different']} 张出现了同值但相差至少 10 级的结果。去掉来自另一分发版本的 C，四人里这个数仍有 {v['different']} / {v['equal']}。各人同时使用别的调节，无法单独估算曝光本身的影响。",'',
      '<details><summary>每两人的记录，按该二人均可用的照片重算</summary>','',
      '| 专家 | 同图 | 差半档以上 | 更亮 | 更暗 | 同曝光 | 同曝光仍差至少 10 级 |',
      '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for pair,z in d['dyads'].items():
        assert z['allPairs']==z['half'] and z['equalPairs']==z['equal']
        lines.append('| '+' | '.join([pair]+[str(z[n])for n in 'all half positivePairs reversePairs equal different'.split()])+' |')
    lines+=['','</details>','',
       '## 2　整幅的亮度与不同受光区域','',
       '条件各自筛选，行之间可重叠。参数和变化按列取中位数，不对应任何一张具体照片，也不适合作预设。暗面与亮面分别用原片 25% 分位以下和 75% 分位以上的位置。','',
       '| 来源或条件 | 例数 | 曝光 | 亮度 | 对比度 | 旧 Shadows | 整图变化 | 暗面 | 亮面 | 色彩通道差变化 |',
       '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    names={'same0':'曝光为 0','same1':'曝光为 1','dark':'原均值 < 80','high':'原均值 ≥ 160','down':'曝光 < −0.01','up':'曝光 > 0.01'}
    for k,a in d['groups'].items():
        lines.append('| '+' | '.join([names.get(k,k)]+[str(q)for q in a[:8]]+[str(a[9])])+' |')
    lines+=['','选择三个容易误会的组合，再回到画面中验证。','']
    defs=[
      ('lowLight','全图提亮至少 10 级','暗面均值没有升','想让午后墙面发亮，给阴面留住分量。若表情真的陷在暗处，可以开暗部，但要复核黑发、衣褶和背景会不会同时蒙灰。'),
      ('recovery','曝光不低于 +0.25','亮面均值反而下降','看雪面、额头或背光白衣时，先比较两块接近白色的位置能否分开。压掉整片光泽时，先收回高光的压制，别急着同时补亮全图。'),
      ('saturation','饱和度至少 +5','平均通道差反而降低超过 1 级','亮度和白平衡也会影响通道差。先确认木头、嘴唇、衣料有没有被一起带偏。若本想只动一件衣服却改了肤色，收回单色调整。')]
    for k,c,r,s in defs:
        n,t=d['counts'][k]
        lines.append(f'- {c}的 {n:,} 版里，有 {t:,} 版{r}。{s}')
    b=d['latest'];m=d['local']
    lines+=['','## 3　字段能读到，不一定就能互换','',
       f"旧目录中，能从操作历史读出最后一笔有效数值的 Black Clipping 有 {b['numeric']:,} 条。其中 {b['matched']:,} 条与最终 Shadows 字段相同，仍有 {b['numeric']-b['matched']} 条不一致。因此不能把此处的 Shadows 当作现代阴影滑杆。这批有 {d['versions']['']:,} 个专家设置缺 ProcessVersion，另 {d['versions']['5.0']:,} 条为 5.0。缺失应标未知。", '',
       f"另外复核 [LocHDR 的 Lightroom 目录](https://github.com/abhishekgoswami92/G-SemTMO/tree/a86931b1eac10004b9a3c28e0c43ad1806a7a13e/Data/LocHDR%20and%20HC200)。排除题单后，{m['n']} 份设置里都能读到 Exposure 和 Exposure2012，{m['oppExposure']} 份甚至符号相反。{m['blocks']:,} 个启用的局部调整块分布在这些照片中，{m['directions']} 张同时存在增加和减少局部曝光的区域。局部正负不能简单求和、平均或整幅套用。没有读取这批的对应成片，不能从字段存在推断实际使用的处理版本。",'',
       '## 样本口径','',
       f"从 [MIT–Adobe FiveK](https://data.csail.mit.edu/graphics/fivek/) 原先已有的 5,000 张中先排除题单中的 {d['held']} 张。只读核对 {d['source']:,} 张输入与五人设置共 {d['checked']:,} 条，逐条核对图号、目录行号和 18 个字段。使用过去已有的同图缩样测量 {d['valid']:,} 对，{5*d['source']-d['valid']} 对未计入。此次只增加复核，图库新增为零。",'',
       '输入为拍摄白平衡的零调整版本。A、B、D、E 对应 MIT 分发缩图，C 对应 [RSFNet 分发的研究版本](https://huggingface.co/datasets/Vicky0522/MIT-Adobe5k-for-RSFNet)。尺寸、渲染与编码路径可能不同，故另列剔除 C 的结果。旧表用 96 × 96 RGB BOX，宽高比相对差 ≤ 4.5%，明度相关 ≥ 0.8，均绝对明度差 > 1，原图与成片的网格摘要联合判重。亮度为 0.2126 R + 0.7152 G + 0.0722 B 的编码级。色彩通道差是每个像素最大与最小通道之差，不能等同感知色差。','',
       '原始输入只有个人研究许可，不分发 Lightroom 目录或图像。多个版本来自同一张图，未把这些比较当作相互独立的样本。']
    return '\n'.join(lines)+'\n'

def check(record=False):
    d=json.loads((ROOT/'library.json').read_text())
    assert d['checked']==29400 and d['valid']==sum(d['groups'][k][0]for k in 'ABCDE')==24479
    assert sum(d['first'].values())==24500==sum(d['versions'].values())
    assert d['local']['n']==d['local']['bothExposure']==761
    assert len(d['dyads'])==10
    p=ROOT/'archive.md'
    if record:
        with p.open('x',encoding='utf8')as f:f.write(document(d))
    assert p.read_text(encoding='utf8')==document(d)
    return d

if __name__=='__main__':
    import sys
    assert sys.argv[1:] in ([],['--record'])
    print('Checked archived Lightroom measurements',check(len(sys.argv)>1)['valid'])
