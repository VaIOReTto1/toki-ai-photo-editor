"""Account for every primary new-frame loss, including small or uncertain decisions."""
from collections import Counter
from diagnose import collect,ROOT,md
ADVICE={
'M059':('骨白道具和眼神','眼下和发根之间的转折变平，唇色也暗了。先撤收高光和减橙，复核道具亮面与脸。'),
'M080':('草编盆与地板','白柱底边清爽些，但篮边和地板都丢了暖意。先比较编织与木纹，再决定白色是否真要变冷。'),
'M104':('沙滩与木头上的人','海面颜色略清，手臂与木头靠到一起。先看手肘、木头与沙地三层能否分开，别为了海水改完整片肤色。'),
'M112':('湿路黄线','补光后远树更明，路面也浮灰。先保住暗路面，黄线是否引向拐点比黄色数值更重要。'),
'M184':('林下白帽与衣袖','树叶看得更多，手却不醒目了。先关暗部提亮查白袖与枝丫交界，再考虑树叶是否抢眼。'),
'M268':('白靠垫与叶影','地板更清楚，靠垫上的尖叶失了日照感。先分开靠垫斜面和投影，不能只看白色面积。'),
'M281':('树干与碎叶','树皮可见了，主枝和细叶却挤在一起。缩小看能否一眼从树干追到枝梢，再决定要不要提亮树皮。'),
'M319':('红门与金字','两版字都能读。看门面和两侧帘子的日照，阴影着色和补光要分别撤掉检查，金字亮不等于阳光还在。'),
'M379':('黑墙前的笑脸','脸与胳膊本有亮边，调后脸侧和肩臂少了起伏。查手臂外缘与暗墙、眼角与受光颊面，不凭肤色亮度判断。'),
'M432':('黄绿灌木','嫩叶与下层叶片靠拢。先查黄和绿是不是需要一起降，深绿有用时减少暗部提升。'),
'M563':('玫红椅背与红蓝椅子','近椅从扶手到垫面原有体积。先查弧面阴影，再看红蓝是否抢眼。粉色没有可用独立字段，不能把红紫当作等效替代。'),
'M572':('落叶、草坡和树冠','亮草和树荫都变薄了。先降低明暗压缩，再查草绿是否发黄灰。弱强两档同样优先原片。')
}
def render():
    rows=[q for q in collect() if q['wave']=='new']
    lost=[q for q in rows if q['results']['new-QO']=='L']
    assert {q['id'] for q in lost}==set(ADVICE)
    docs=['# 哪些新题该退回原片','',
      '这 12 张是首测新题里两轮都选原片的全部题目。制稿和验收已锁定，未看参考时逐一复看。先前锁定的修订组指引不会据此再改。下列退回建议是看图后提出的另一种尝试，没有重新交评，不能宣称改后一定获胜。','']
    groups=[]
    for group,k in [('胜','W'),('负','L'),('其余有改动','other')]:
        sub=[q for q in rows if q['Q']!='O' and (q['results']['new-QO']==k if k!='other' else q['results']['new-QO'] not in ('W','L'))]
        params=[q['params'][q['Q']] for q in sub]
        counts=Counter(v['vote']['conf'] for q in sub for v in q['review']['j'] if v['ticket']==q['tests']['new-QO']['ticket'])
        assert sum(counts.values())==2*len(sub)
        groups.append([group,len(sub),sum(p.get('暗部',0)>0 for p in params),
                      sum(p.get('暗部',0)>0 and p.get('高光',0)<0 for p in params),
                      sum((q['delta'][q['Q']]['focusSpread'] or 0)<0 for q in sub),*(counts[k] for k in ['高','中','低'])])
    docs+=md(['对原片','张','提暗部','提暗部且压高光','目标间距变小','高把握票','中把握票','低把握票'],groups)
    docs+=['另有 11 张保留原片，未列入有改动的分组。负例的 24 票有 15 票把握低，小差异也可能决定胜负。亮暗面间距减小、同时提暗和压高光都能出现在胜例中。M039 和 M427 的同一组合让表情和楼房更容易读。以下先找哪处关系被破坏，不能把某个字段列成禁用项。','']
    body=[]
    for q in lost:
        what,advice=ADVICE[q['id']]
        p=q['params'][q['Q']]
        body.append([q['id'],what,q['Q'],p.get('暗部',0),p.get('高光',0),advice])
    docs+=md(['题号','观察处','留用稿','暗部','高光','复看和回退'],body)
    docs+=['M 为第一稿，N 为另一稿。没有做未投票方案的胜负推断。控件只列暗部与高光方便核对，完整参数在逐张记录里。']
    return '\n'.join(docs)+'\n'
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--record',action='store_true')
    record=p.parse_args().record
    s=render()
    path=ROOT/'fallback.md'
    if record and not path.exists():
        with path.open('x',encoding='utf-8') as f:f.write(s)
    assert s==path.read_text(encoding='utf-8')
    print('Verified all primary new-set losses')
