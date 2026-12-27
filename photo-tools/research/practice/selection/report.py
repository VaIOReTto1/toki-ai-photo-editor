"""Generate numeric tables for the 600-image selection study. Interpretation lives in README."""
import json
from pathlib import Path
import sys
import verify
import describe

HERE=Path(__file__).resolve().parent
METHODS={'H':'同一人回看','D':'双人复选'}
STAGES={'base':'底稿','final':'局部确认后'}
SOURCES={'portrait':'PPR10K 人像','scene':'FiveK 场景','mobile':'S24 手机'}
SWITCHES={'keep':'沿用初选','fromOriginal':'从原片改为试稿','toOriginal':'从试稿改回原片','changedEdit':'两份试稿之间换选'}
DIFFS={'samePair':'两幅都没变','oneChanged':'只变了一幅','bothChanged':'两幅都变了'}
SIGNS={'up':'增','down':'减','equal':'未变','unknown':'缺失'}
KINDS={'median':'全幅明度中位数','span':'全幅 RGB 跨度','warm':'全幅 R−B',
       'target':'目标区平均明度','near':'目标与参照间的平均明度距离','protect':'保护区原明暗间距'}
RANK={'O':'原片','P':'初选',**METHODS}
DECISION={'better':'有提升证据','worse':'有下降证据','inconclusive':'证据不足'}

def pct(x):
    return f'{100*x:.2f}%'

def pvalue(x):
    return '<0.0001'if x<.0001 else f'{x:.4f}'

def table(head,rows):
    def line(cols):
        assert len(cols)==len(head),cols
        return '| '+' | '.join(map(str,cols))+' |'
    return '\n'.join([line(head),line(['---']*len(head))]+[line(row)for row in rows])

def short(row):
    return [row['n'],row['win'],row['loss'],row['split'],row['tie']+row['reject'],row['unchanged'],f"{row['net']:+}"]

def scan_table(names,data):
    return table([*names,'张数','改选胜','初选胜','未一致','同票平或退','相同','净胜'],data)

def main_table(db):
    head='阶段 选法 相同 展示相同 出题 改选胜 初选胜 平手 全退 未一致 净胜 净变化 判定'.split()
    rows=[]
    tests=[]
    for s,stage in STAGES.items():
        for m,name in METHODS.items():
            q=db['primary'][m+'-'+s]
            rows.append([stage,name]+[q[k]for k in ['same','display','shown','w','l','tie','reject','split']]+
                        [f"{q['net']:+}",pct(q['rate']),DECISION[q['decision']]])
            ci=q['wilson']
            interval='—'if ci is None else '–'.join(map(pct,ci))
            tests.append([stage,name,q['decisive'],pct(q['w']/q['decisive'])if q['decisive']else'—',interval,
                          *[pvalue(q[k])for k in ('pSign','pCluster','pHolm')]])
    return table(head,rows),table('阶段 选法 明确胜负 改选胜率 Wilson区间 符号检验 区组翻转 Holm校正'.split(),tests)

def independent_switches(db):
    """Post-primary cross-tab. Never called when constructing the primary endpoints."""
    from collections import Counter
    counts={(m,g):Counter()for m in METHODS for g in SWITCHES if g!='keep'}
    for q in db['rows']:
        if q['stage']!='base' or q['ticket'] is None:continue
        group=describe.switch(q)
        item=counts[q['mode'],group]
        p,new=q['initial'],q['selected']
        third=next(k for k in 'OAB' if k not in (p,new))
        x,y=[describe.ranking(t)for t in db['rank'][q['id']]]
        a,b=[describe.compare(r[new],r[p])for r in (x,y)]
        verdict=a if a==b else 'split'
        item['n']+=1
        item[verdict]+=1
        if describe.best(x)==describe.best(y)==third:item['other']+=1
        if q['outcome'] in ('W','L') and verdict in ('W','L'):
            item['bothWin' if verdict==q['outcome']=='W' else
                 'bothLoss' if verdict==q['outcome']=='L' else 'reverse']+=1
    for v in counts.values():
        assert v['n']==v['W']+v['L']+v['T']+v['split']
        assert v['bothWin']<=v['W'] and v['bothLoss']<=v['L']
    return counts

def markdown(db,extra):
    text=['# 同一组全局试稿的验收明细',
          '[回到结论](README.md) · [事前方案](protocol.md) · [逐张查理由](index.md) · [主检验](results.json) · [辅助读数](secondary.json)',
          '每项固定 600 个原片。改选胜指相对初选，两轮都选改选后的画面。若同一方法没有改选、结果或展示完全相同，不重复出题。未一致、平手和全退都保留，净变化为净胜除以 600。两种方法有时挑中同一画面，不能把两个胜数直接相加。',
          '## 四项主检验']
    results,inference=main_table(db)
    text.extend([results,'下表的胜率与 95% 区间只看两位独立验收者明确同意的胜负。每项取符号检验与 25 个制稿区组翻转检验中较大的双侧 p 值，再对四项一起做 Holm 校正。没有达到事前门槛，只能说明证据不足。',inference])
    unique=extra['local']
    text.append(f"共有 {extra['sameAll']} 张三法都选同一份底稿，{extra['sameRevisitDifferentInitial']} 张两种改选都挑了同一份其他稿。实际不同底稿共 {sum(unique.values())} 份。其中 {unique.get('none',0)} 份没有局部试调，{unique.get('kept',0)} 份试后保留，{unique.get('reverted',0)} 份试后撤销。")
    text.extend(['## 改选的是哪一份','以下均按预先写明的[辅助问题](secondary.md)拆分。数字只用于提出下一次需回看的关系，不能替代主检验。相同包括实际相同和展示相同。'])
    for split,title,labels in [('kind','初选与改选',SWITCHES),('source','抽样来源',SOURCES),('first','初选把握',dict(zip('高中低','高中低')))]:
        groups=[]
        for s,stage in STAGES.items():
            for m,name in METHODS.items():
                data=extra[m][s][split]
                for tag,label in labels.items():
                    if tag in data:groups.append([stage,name,label,*short(data[tag])])
        text.append(scan_table(['阶段','选法',title],groups))
    text.append('## 独立三格排序')
    top=extra['ratings']['top']
    text.append(f"新会话另看 600 组三幅全局图。有 {top.get('sameTop',0)} 张两轮有同一唯一首选，{top.get('disagree',0)} 张分别有唯一首选却不同，{top.get('tieInAtLeastOne',0)} 张至少一轮首位并列。排序分为每一轮与另外两份逐一比较所得，胜 1 分、和半分、负 0 分，四次平均。两轮均列首位一栏包括并列。")
    groups=[]
    for k,label in RANK.items():
        z=extra['ratings']['methods'][k]
        groups.append([label,600 if k=='O'else extra['originalCount'][k],z['bothTop'],z['bothInclude'],z['bothOther'],z['bothLast'],f"{z['mean']:.4f}"])
    text.append(table('选法 使用原片 两轮均唯一第一 两轮均列首位 两轮共推另一份 两轮均独居末位 平均排序分'.split(),groups))
    text.append('### 所选全局稿比原片好吗')
    z=extra['anchor']['all']
    text.append(f"三格里有 {z['opportunity']} 张至少一份调整稿在两次独立排序中都严格排在原片之前，{z['bothBelow']} 张两份调整稿都两次落后于原片。下表比较所选底稿与同屏原片。保留原片单列，领先、落后、并列均需两轮一致，其余为未一致。这是三格中的相对排名，没有直接检验成片是否胜过原片。")
    text.append('错过指有两轮均领先原片的稿却没选到，可能包括保留原片、并列及未一致。“选差且另有更好”要求已选稿两次落后原片，同时另一稿两次领先原片。“选差且两稿都落后”提示应重新审视制稿和停手。后三列与前面有重叠。')
    original=[]
    for g,label in {'all':'全部',**SOURCES}.items():
        group=extra['anchor'][g]
        for m,name in {'P':'初选',**METHODS}.items():
            row=group[m]
            original.append([label,name,group['n'],*[row[k]for k in ['kept','W','L','T','split','miss','avoidable','twoPoor']]])
    text.append(table('来源 选法 张数 留原片 领先 落后 并列 未一致 错过 选差且另有更好 选差且两稿都落后'.split(),original))
    text.append('### 两个复选者的一致意见能否复现')
    text.append('先按双人复选的原始判断分组，再对照另两位排序者。下表考察 D 实际采用的版本，出现重图、并列或分歧时 D 沿用初选。前五行互斥，最后一行合并两种明确一致，不重复加入总数。列首位包含并列。')
    checks=[]
    for tag,label in [('duplicate','画面重复'),('hasTie','至少一位难分'),('different','两位各选不同'),
                      ('sameInitial','都选初选'),('changedAgree','都选同一份其他稿'),('unanimous','明确一致合计')]:
        t=extra['selectorSupport'][tag]
        checks.append([label,t['n'],t['bothTop'],t['bothInclude'],t['bothOther']])
    text.append(table('复选状态 张数 两轮均唯一第一 两轮均列首位 两轮共推另一份'.split(),checks))
    t=[]
    for m,method in METHODS.items():
        z=extra[m]['third']
        v,o=z['consistency'],z['outside']
        t.append([method,o.get('decided',0),v.get('confirm',0),v.get('reverse',0),v.get('unresolved',0),o.get('bothPreferThird',0)])
    text.extend(['看底稿两格验收已经分出胜负的图，另看三格时，哪一种偏好还能复现？两位排序者都将缺席的第三稿作为唯一首选时，即使他们仍支持原来的两格胜者，也列在末栏。此栏和前三类有交集。',
        table('选法 两格明确胜负 三格同向 三格反向 三格未确定 均首选第三稿'.split(),t)])
    detail=independent_switches(db)
    columns=['n','W','L','T','split','other','bothWin','bothLoss','reverse']
    detail_rows=[[METHODS[m],SWITCHES[g],*[q[k]for k in columns]] for (m,g),q in detail.items()]
    text.extend(['## 换到另一稿和换回原片有何差别',
        '以下在主结果封存后、辅助排序揭晓前追加。只统计确实出过两格底稿题的改选。三格内先比较改选与初选，两轮均列在前才算支持。三格两轮都把缺席的第三稿排在唯一首位时另记，可与前几列重合。最后三列要求两格、三格各自内部都有一致方向，再判断两种摆法是否都支持改选、都支持初选，或方向相反。两种摆法也换了评者，不能将改判单独归因于摆法。',
        table('选法 改选去向 张数 三格支持改选 支持初选 同档 未一致 一致首选第三稿 均支持改选 均支持初选 方向相反'.split(),detail_rows)])
    text.append('## 明暗、色彩与空间')
    text.append('只看确实展示了两个不同版本的底稿对。增减是改选相对初选。色度跨度按每像素三个通道最大减最小后取平均。参照距离取两区平均明度差的绝对值。保护区间距追踪原片亮、暗两端的同一批像素。各项可能同时变化，故不能从改选胜数推断某一项是原因。')
    for m,name in METHODS.items():
        slices=extra[m]['direction']
        groups=[[title,desc,*short(slices[key][part])]for key,title in KINDS.items() for part,desc in SIGNS.items()if part in slices[key]]
        text.extend(['### '+name,scan_table(['两稿相比较','方向'],groups)])
    text.append('## 局部之后还剩下多少相同判断')
    text.append('只计底稿被实际出题的对。最后两列分别统计两阶段都有共识胜者和其中胜者对调的题数。即使两张都没有更换像素，也会交给不同验收者重新看。“同类判定”包括两次均分歧，不能解释为认可同一画面。')
    groups=[]
    for mode,title in METHODS.items():
        for key,label in DIFFS.items():
            q=extra[mode]['stages']['byPair'].get(key)
            if q:groups.append([title,label,q['n'],q['baseNet'],q['finalNet'],q['sameVerdict'],q.get('bothClear',0),q.get('opposite',0)])
    text.append(table('选法 验收像素 张数 底稿净胜 成片净胜 同类判定 两次明确 反向'.split(),groups))
    text.extend(['## 摆放位置与不确定性','按出题数统计，不将共用同一对照片的两种方案重复相加。第一轮和第二轮左右严格交换。选中同一侧意味着两位验收者选的是不同照片。'])
    groups=[]
    for p,stage in [('u','底稿'),('f','成片')]:
        q=extra['readers']['agreement'][p]
        results=extra['readers']['byPosition'][p]
        groups.append([stage,sum(q.values()),*[row.get(k,0)for row in results for k in 'ABTR'],
            q.get('bothLeft',0),q.get('bothRight',0),q.get('sameImage',0)])
    text.append(table('阶段 不同对 一轮左 一轮右 一轮平 一轮全退 二轮左 二轮右 二轮平 二轮全退 都左 都右 同画面'.split(),groups))
    layout=extra['readers']['layouts']
    text.append('三格板上显示的 01 至 06 是页内题号，换了顺序后仍可能出现同一号码。表中间格统计的是同一版本仍在中间。三格排序反转整行，不能消除中间位置偏好。')
    text.append(table('阶段 原片数 页内号相同 页及页内号都相同 中间格未换'.split(),[
        [label,layout[t]['n'],layout[t]['sameLine'],layout[t]['sameSlot'],layout[t]['sameCenter']]
        for t,label in [('author','作者初选与回看'),('choose','双人复选'),('rank','两轮排序')]]))
    positions=[]
    for name,title in [('author','作者'),('choose','独立复选'),('rank','辅助排序')]:
        for n,v in enumerate(extra['readers']['byPosition'][name]):
            labels='OABT' if name=='author'and not n else 'XYZT'
            positions.append([title,n+1,*[v.get(t,0) for t in labels]])
    text.extend(['首选位置以画面上的左、中、右计。初选原片固定居左，作者复看时原片只在中或右。独立复选和辅助排序在每一轮让原片和两份试稿出现在各位置的次数相同。后者只看唯一第一。',table('阶段 轮次 左 中 右 难分'.split(),positions)])
    text.append('独立复选时追踪同一份稿换位前后有没有入选。每张照片的三个版本各走过一种位置组合，故三行各有 600 题，不能当成 1,800 张照片。若任一轮未定首选，三份稿都记在末列。“仅靠左”和“仅靠右”比较该行的两个位置，和投票先后无关。')
    switches=[]
    for code,label in [('01','左与中'),('02','左与右'),('12','中与右')]:
        v=extra['positionSwitch'][code]
        switches.append([label,*[v[tag]for tag in ['n','both','firstOnly','lastOnly','neither','tie']]])
    text.extend([table('同一稿的两个位置 张数 都选 仅靠左 仅靠右 都不选 有难分'.split(),switches),
                 '这里换了评者，也换了旁边另两稿的位置。摆放与判断有关联时，仍不能把全部改判归到摆放，更不能据此给某一边加分。'])
    q=extra['readers']['agreement']['choose']
    text.append(f"双人复选中，两位都明确选同一张有 {q.get('sameChoice',0)} 题，两位各有首选但指向不同版本有 {q.get('different',0)} 题，一位无法定首选有 {q.get('oneTie',0)} 题，两位都无唯一首选有 {q.get('bothTie',0)} 题。")
    text.append('选择和验收使用不同会话，但共享模型、说明与呈现大小。匿名不代表能让制稿者忘记自己的初选。没有使用客户照片或 Apple 实机结果，也没有估计用户喜欢某个方法的概率。')
    return '\n\n'.join(text)+'\n'

def run(verify_file=False):
    db=verify.load()
    obs=describe.check_observations(db)
    extra=describe.overview(db,obs)
    assert extra==json.loads((HERE/'secondary.json').read_text())
    out=markdown(db,extra)
    path=HERE/'tables.md'
    if verify_file:assert path.read_text()==out
    else:path.write_text(out)
    print('Checked all numeric summary tables')

if __name__=='__main__':run('--check'in sys.argv)
