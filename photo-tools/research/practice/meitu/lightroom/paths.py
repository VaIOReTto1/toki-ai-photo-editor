"""Recompute the editing-sequence digest. Does not access photos or catalog without explicit command."""
import json, hashlib, sys
from histories import TAGS, ROOT
def line(v):return '| '+' | '.join(map(str,v))+' |'
def generate(a):
    assert a['source']==24500==sum(a['status'].values())
    x=a['paths']['all']
    assert a['status']['ok']==x['total']
    assert x['suffix']==0 and x['tie']==0
    assert set(a['by'])==set(TAGS)
    for k in x:
        if k!='median':assert x[k]==sum(a['paths'][e][k]for e in 'ABCDE')
    assert len(set(z['total']for z in a['shared'].values()))==1
    for z in list(a['paths'].values())+list(a['shared'].values()):
        assert z['empty']+z['firstLight']+z['firstColour']==z['total']
        assert z['back']<=z['both']<=z['total']
        assert z['backSimple']<=z['bothSimple']<=z['both']
        assert z['backSimple']<=z['back']
        assert z['backUntied']==z['back']and z['bothUntied']==z['both']
    out=['# 改了色之后，还会回头看光吗？','',
      '[历史成片](archive.md) · [只读核对代码](histories.py) · [汇总](paths.json) · [复核方法](reproduce.md)','',
      '以下是制稿封存后增加的历史检查。只读先前的 MIT–Adobe FiveK 目录，排除本次 100 张，未打开新题的参考。记录可说明编辑者回头动了哪些参数，无法知道其动机、每一步的实际画面和哪一步看起来更好。','',
      f"在明暗和颜色都有操作的 {x['both']:,} 份设置中，{x['back']:,} 份（{x['back']/x['both']:.1%}）出现过明暗、颜色、明暗，或相反的顺序。去掉白平衡、色温与色调，颜色只看自然饱和度和总饱和度，两类都有的还剩 {x['bothSimple']:,} 份，其中 {x['backSimple']:,} 份（{x['backSimple']/x['bothSimple']:.1%}）有过往返。分母同时改变，不能用比例之差给白平衡分配贡献。",'',
      '## 在同一批照片上，五种做法差多少','',
      f"表内只留五人都有可核对历史位置的 {a['shared']['A']['total']:,} 张。前四列从重置或同步后的第一项有效操作看起。有些设置之后没有这些操作。连续同类操作合并成一次，因而同一个滑杆拖三次不会当成三次往返。",'',
      '| 版本 | 明暗先 | 颜色先 | 两类都有 | 出现往返 | 不含白平衡时两类都有 | 其中出现往返 |',
      '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for k,z in a['shared'].items():out.append(line([k]+[z[t]for t in ['firstLight','firstColour','both','back','bothSimple','backSimple']]))
    out+=['','例如同样去掉白平衡，B 与 C 的往返比例差别很大。D 的可比记录非常少。有人习惯把颜色放到后面，有人反复比较明暗和颜色，表中没有比较谁的照片更好。','',
        '## 具体回到哪个滑杆','',
        '本表使用全部能定位的历史。可核对要求这一段每一次该项的显示值均为数字，末值与目录最终字段之差不超过 0.00501。另动他项后返回要求第一次与最后一次之间还有别的纳入项。后三列按每张每个版本首次和末次的数值比较。上升可能是从负数回到零，不能一律理解成加亮。','',
        '| 旧控件 | 有记录 | 可核对 | 至少两次 | 另动他项后返回 | 末值升 | 末值降 | 相同 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for k,z in a['by'].items():
        assert z['touched']>=z['verified']>=z['again']>=z['afterAnother']==z['more']+z['less']+z['equal']
        out.append(line([k]+[z[t]for t in ['touched','verified','again','afterAnother','more','less','equal']]))
    m=a['by']['Exposure']
    out+=['',
        f"曝光在动过其他项后又回来的 {m['afterAnother']:,} 份里，有 {m['cross']} 份从正到负或从负到正。只见最后的曝光值，就不知道它曾经是从哪个方向试回来的。",'',
        '## 如何用于一张照片','',
        '- 看亮屏前的合影时，先让屏幕底色与亮字分开。回去看受反射的脸和围巾，再决定是偏色还是亮度出了问题。尝试降低红色后，再看嘴唇是否失去颜色、围巾是否仍有层次。脸上只剩一小片偏色时，不必为这片再改整张。','',
        '- 看和服背影时，先认清墙面的夕阳、阴影里的袖口和巷底各是什么深浅。若压蓝后衣料清楚了，回头看路面是否已被前一步提得像日照。保留暗巷和日光之间的差别，再考虑还需要多少提亮。','',
        '这两条是看片建议，不代表试验观察到了这些具体画面。实际给美图的文字始终一张一段。可以在定稿前检查多次，不需要用户分次导入。','',
        '## 有效历史的界线','',
        f"从 {a['source']:,} 行专家设置查到 {a['steps']:,} 行历史，含导入导出等非调色事件。按目录选中的 historySettingsID 找到 {x['total']:,} 个对应位置，另有 {a['status']['noSelected']:,} 行没有指针，全部在 A，故另列同图表。选中位置之后没有其它事件。按时间与行号排序，纳入项之间未遇同时记录。{x['restart']:,} 段有重置、同步或类似整体操作，仅取末次整体操作之后的历史。{x['empty']} 段没有本表关注的光色操作。每段的有效操作数中位数为 {int(x['median'])}。",'',
        '明暗包括前十个旧控件。颜色包括表内末两项、白平衡、色温和色调。未经识别的项跳过。多项同步、前一步的曲线、未记入历史的图像判断都无法还原。历史分析不需要同图输出，样本数与已通过像素核验的成片分开，不能加到图库或盲测样本数中。','']
    return '\n'.join(out)
def check(first=False):
    b=(ROOT/'paths.json').read_bytes()
    assert hashlib.sha256(b).hexdigest()=='109541760f4c4381e355eec26186207e145bc0cef458051abd0c5e40bf859982'
    data=json.loads(b)
    doc=generate(data)
    f=ROOT/'paths.md'
    if first and not f.exists():
        with f.open('x',encoding='utf-8')as w:w.write(doc)
    assert doc==f.read_text(encoding='utf-8')
    print('Catalog path summary validated',data['status']['ok'])
if __name__=='__main__':
    assert sys.argv[1:] in ([],['--record'])
    check(len(sys.argv)>1)
