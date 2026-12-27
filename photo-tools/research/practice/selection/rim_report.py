"""Each attempted local trial counts once per row. Post hoc only."""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parent

def numbers(group):
    affected=[r for r in group if r['affected']]
    gap=[r['after']-r['before'] for r in affected]
    v=[len(group),len({q['id'] for q in group}),sum(q['core']>0 for q in group),
       sum(q['edges']>0 for q in group),len(affected),sum(x>0 for x in gap),sum(x<0 for x in gap),
       sum(x==0 for x in gap),sum(r['fixedCoreDarkerNeighbor']>0 for r in affected)]
    assert sum(v[5:8])==v[4] and v[0]>=v[2]>=v[3]>=v[4]>=v[8]
    return v

def code(n):
    return f'[{n}](reviews/{(int(n[1:])-1)//24+1:02d}.md#{n.lower()})'

def row(values):
    return '| '+' | '.join(map(str,values))+' |'

def summary(data):
    text=['# 亮面边缘为什么可能更抢眼',
        '[观察口径](secondary.md) · [逐图索引](index.md) · [计算](rims.cjs) · [数值](rims.jsonl)',
        '几位局部观察者提到压暗周围后，亮斑依然突出。这里回看全部实际试过的局部，包括已经撤回的尝试。按相同底稿，与它的局部试调结果两两比较。没有重新制稿，不改变选择。',
        '## 怎样判断变化',
        '在最初 8 位输入中，取属于任意一块 2×2 连续纯白小片的像素作为内点。外点在上下左右相邻位置，要求输入非纯白，且在动局部之前比内点暗。底稿和局部试稿分别算内点减外点，再比较同一条边。两点都没改变明度的边不进入增减统计。',
        '差值变大可能让光斑醒目，也可能让反光更有形状。测量无法分辨光源、图框、肤色、倒影、云或衣物。2×2 是对这些小样的观察口径，不能用来规定实拍高光阈值。没有三通道全白小片也可能失去亮部细节。',
        '## 按实际试过的稿件统计',
        '仅“不同原片”一列在行内去重。同一张原片可能分别试了不同稿件，分组原片数不能相加。其余每列都是份数。对同一稿受影响边的差值求和，比较前后。加大、减小、不变三列合计等于实际触及。末列至少有一条边内点明度不变而外点变暗，可与前三类重合。']
    counts=['| 决定 | 尝试 | 不同原片 | 有白片 | 有合格边 | 实际触及 | 加大 | 减小 | 不变 | 有内点不变而外点变暗 |','| --- |'+' ---: |'*9]
    for title,sets in [('保留','L'),('撤回','B'),('合计','LB')]:
        counts.append(row([title,*numbers([r for r in data if r['pick'] in sets])]))
    text.extend(['\n'.join(counts),'## 逐份查实际触及白片边缘的试调',
        '按题号列出，有多稿再按原片 O、全局 A、B 排序。差值为受影响边上内减外的平均编码明度，差值和按一万倍整数记录，表内显示三位小数。仅一两条边有变化时尤其不能以此代替看图。'])
    items=['| 编号 | 底稿 | 局部 | 受影响边 | 平均差之前 | 平均差之后 | 增大边 | 减小边 | 内点不变且外变暗 |','| --- | --- | --- |'+' ---: |'*6]
    for x in sorted(data,key=lambda q:(q['id'],'OAB'.index(q['base']))):
        n=x['affected']
        if n:
            items.append(row([code(x['id']),x['base'],'保留' if x['pick']=='L' else '撤回',n,
                        f"{x['before']/10000/n:.3f}",f"{x['after']/10000/n:.3f}",
                        x['larger'],x['smaller'],x['fixedCoreDarkerNeighbor']]))
    text.extend(['\n'.join(items),'## 复核',
        '用 `node rims.cjs` 复查计数范围，用 `python3 rim_report.py --check` 复查本表。有同一许可的 600 份原始 RGB 数组时，`node rims.cjs /path/to/licensed-rgb` 可重做每一次实际局部尝试并比对全部结果。不下载和保存像素。'])
    return '\n\n'.join(text)+'\n'

if __name__=='__main__':
    data=[json.loads(line) for line in (ROOT/'rims.jsonl').read_text(encoding='utf8').splitlines()]
    report=summary(data)
    dest=ROOT/'rims.md'
    if '--check' in sys.argv:
        assert dest.read_text(encoding='utf8')==report
    else:
        with dest.open('x',encoding='utf8') as f:
            f.write(report)
    for key in ('L','B','LB'):
        print(key,numbers([r for r in data if r['pick'] in key]))
