"""After the primary report, check signed errors and declare empty image regions missing."""
from statistics import median
from results import write,md,LABEL,GROUPS
from post import union_rows,METHODS,pretty
import sys

keys=['shift','shadows','lights']
def sign(ref,k,field):
    # All measurements are on exactly the same input mask. Never coerce a missing value to zero.
    tgt=ref['truth']['delta'][field]
    v=ref['errors'][k]['delta'][field]
    assert (v is None)==(tgt is None)
    if v is None:return None
    return round(v-tgt,3)+0

def values(sets,group):
    rows=[]
    for name in METHODS:
        if group!='scene' and name.startswith('D'):continue
        stats=[]
        for f in keys:
            v=[sign(r,name,f)for r in sets]
            ok=[x for x in v if x is not None]
            assert f!='shift' or len(ok)==len(sets)
            assert all(-255<=n<=255 for n in ok)
            stats.extend([len(ok),sum(x>0 for x in ok),pretty(median(ok)) if ok else '—'])
        rows.append([LABEL[group],METHODS[name],*stats])
    return rows

def compare(scene):
    changes=[]
    for first,second in [('D1','D0'),('D2','D0'),('Q','D0'),('B','D0'),('Q','B')]:
        data=[]
        for r in scene:
            a,b=r['errors'][first],r['errors'][second]
            dark,light=[round(x-y,3)for x,y in zip(a['tails'],b['tails'])]
            total=round(a['mae'][0]-b['mae'][0],3)
            data.append((dark,light,total))
        counters=[sum((x>0)-(x<0)==dx and (y>0)-(y<0)==dy for x,y,z in data)
                 for dx,dy in [(-1,-1),(1,-1),(-1,1),(1,1)]]
        ties=sum((x==0 or y==0)for x,y,z in data)
        assert sum(counters)+ties==len(scene)
        changes.append([first+' 对 '+second,len(scene),*counters,ties,
                        sum(x>0 and y<0 and z>0 for x,y,z in data)])
    return changes

def report():
    data=list(union_rows())
    out=[];cross=[]
    for g in GROUPS:
        sets=[q['ref'] for q in data if q['q']['group']==g and q['ref']['status']=='pass']
        out+=values(sets,g)
        if g=='scene':cross=compare(sets)
    return '\n'.join(['# 亮度偏向哪一边？','',
      '[原定误差分析](reference.md) · [原位置的亮暗端定义](transfer.cjs) · [均值计算](../evidence.cjs)','',
      '看完主比较和参考误差后追加。这次先检查同一张照片的亮暗两端有没有相反取舍，再检查绝对误差没有显示的高低方向。均使用已经封存的读数，不加入新配方。','',
      '## 浅色更接近时，暗色有没有一起变好','',
      '以下只看通过对位的 FiveK。O 是原输入，Q 和 B 是两种方法在不知道参考时选择的新旧稿。D0 是旧目录同名值取整，D1 只把曝光按单点比例换算，D2 另换对比度与饱和度。前一个方法的误差减后一个方法的误差，负数代表更接近。暗端和亮端按输入亮度最低、最高的四分之一固定，误差为同一位置逐像素亮度绝对差的均值。只使用千分位记录。','',
      *md(['比较','张','两端更近','暗远亮近','暗近亮远','两端更远','至少一端相同','暗远亮近且整幅更远'],cross),
      '最后一列属于“暗远亮近”的子集。亮部接近不代表整张更接近，参考本身也只是一种做法。','',
      '## 从绝对差回到明暗方向','',
      '这里换成与原[调节日志](../records.md)一致的固定门槛。只取输入亮度低于 64 或不低于 192 的像素。没有落在相应范围内的像素，或没通过对齐时，不纳入该列。与上表的四分位范围不同。按图计算同一片区域的平均亮度，减去相应参考的位置均值。正值表示所列方案比参考亮。仅统计方向与差值中位数，保留很小的差。','',
      *md(['来源','方法','全图张数','偏亮','差中位数','暗处张数','偏亮','差中位数','亮处张数','偏亮','差中位数'],out),
      '同一区域中，一些像素亮一些、另一些暗一些时，均值可以抵消。不能代替逐像素误差，更不用于评定主观好坏。设备风格与专家取向分开。',''])
if __name__=='__main__':
    assert sys.argv[1:] in ([],['--record'])
    write('direction.md',report(),len(sys.argv)>1)
    print('Checked directional bias with empty measurement regions excluded')
