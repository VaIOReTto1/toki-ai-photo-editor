"""Descriptive stability on weak and strong approximations. Never resolves a split vote."""
from collections import Counter
from statistics import median
from results import compute,md,GROUPS,LABEL,write,ROOT
from post import read_arm,middle,pretty
from verify import save_or_check

def risk(m,pick):
    if pick=='O':
        return dict(lift=0,avg=0,lower=0,upper=0,hazard=0,opening=0,near=0,red=0,range=0)
    q=m[pick]
    profiles=[q[k]for k in ['mild','base','strong']]
    src=m['source'][2]
    levels=[round(k['areas'][2][0]-src[0],3)for k in profiles]
    sat=[round(k['areas'][2][3]-src[3],3)for k in profiles]
    bright=[k['all']['atTop']/k['all']['n']for k in profiles]
    return dict(lift=len(q['lights']),avg=q['base']['all']['shift'],lower=min(levels),upper=max(levels),
                hazard=round(max(levels)-min(levels),3),opening=levels[1],
                near=max(bright),red=round(q['base']['areas'][2][2]-src[2],3),range=round(max(sat)-min(sat),3))

def collect(data,arms):
    by={}
    for name,a in arms.items():
        stats={}
        for k,(_,meter,choice,_)in a.items():
            pick=choice['Q']
            stats[k]=dict(pick=pick,**risk(meter,pick))
        by[name]=stats
    assert set(by['Q'])==set(data)==set(by['B'])
    return by
def summary(measures,rows,source):
    tables=[]
    rel={};pair={k:{p['id']:p for p in rows if p['pair']==k}for k in ['QB','QO','BO']}
    for mode,name in [('Q','新'),('B','旧')]:
        zs=measures[mode]
        v=pair[mode+'O']
        for g in ['全部',*GROUPS,'胜原片','负原片']:
            active=[z for i,z in zs.items()if g=='全部'or source[i]['group']==g or
                    (g=='胜原片'and v[i]['result']=='W')or (g=='负原片'and v[i]['result']=='L')]
            flags=[sum(cond(t)for t in active)for cond in [
               lambda t:t['lift']>=3,lambda t:t['opening']>=8,lambda t:t['upper']>=8,
               lambda t:t['lower']<8<=t['upper'],lambda t:t['hazard']>=6,lambda t:t['near']>=.01,
               lambda t:t['range']>=4]]
            tables.append([name,LABEL.get(g,g),len(active),sum(t['pick']=='O'for t in active),
                           pretty(middle([t['avg']for t in active])),*flags])
    for mode in ('QB','QO','BO'):
        a=measures[mode[0]]
        b=measures.get(mode[1])
        stats=Counter()
        for k,p in pair[mode].items():
            if p['result']not in ('W','L'):continue
            x=(a[k]['avg']-(b[k]['avg'] if b else 0))*(1 if p['result']=='W'else -1)
            stats['higher'if x>=3 else 'lower'if x<=-3 else 'close']+=1
        rel[mode]=[stats[k]for k in ['higher','close','lower']]
    return tables,rel
def save(record=False):
    data,rows,source=compute()
    measures=collect(source,{'Q':read_arm(False),'B':read_arm(True)})
    table,rel=summary(measures,rows,source)
    save_or_check(ROOT/'strength.json',dict(items=measures,table=table,ordered=rel),record)
    body=['# 相同参数遇到不同强度','',
      '未改变试验主方法。制稿阶段已保存每一张在三种模拟下的读数。选稿与盲评只看基准版。本节描述照片在同样一段参数经过较弱、基准、较强响应时的差异。[模拟定义](../../../../phone/meitu-preview.cjs) · [逐张读数](strength.json)','',
      '## 如果实际 App 比预览反应更重','',
      '保护框在各自制稿前圈定，两组对应物体未必相同。所有统计都以同一框在原片中的亮度为起点。保留原片一律记零。下列门槛只为检查风险，切勿作为调色建议。','',
      '- 三项同提统计曝光、亮度、光感、暗部、智能补光、自然光、弱光、逆光中有至少三项是正值的照片。各项亮度作用不同，数量不代表必然过亮。',
      '- 保护框升 8 级指框内平均亮度较原片多至少 8 个编码级。跨过 8 级指最弱变化不足 8 级、最大变化至少 8 级，假设的响应不同会改变判断。三种模拟未必按强度顺序变亮。',
      '- 保护框跨度是三种模拟的最高值与最低值相差至少 6 级。通道跨度指框内平均通道差在三种响应间相差至少 4 级。近白指至少一种响应使全图 1% 以上的像素从三通道都低于 250 跨到任一通道不低于 250。','',
      *md(['流程','范围','张','保留原片','整幅变化中位数','三项同提','基准升 8','任一升 8','跨过 8','保护框跨度','近白','通道跨度'],table),
      '## 是否只是选了更亮的那一张','',
      '只在双轮分出同一个胜者的题上比较两图的平均亮度。差至少 3 级才归入更亮或更暗，统计的是胜者相对于另一稿的方向。','',
      *md(['比较','更亮','接近','更暗'],[[k]+v for k,v in rel.items()]),
      '可能同时改变颜色、反差或受光面。不能据此推断是某一项导致观者作出选择。三种响应是假设，既不能代替真实美图实测，也不能解释纹理质量。','']
    write('strength.md','\n'.join(body),record)
if __name__=='__main__':
    import sys
    assert sys.argv[1:]in ([],['--record'])
    save('--record'in sys.argv)
    print('Sensitivity diagnostics verified')
