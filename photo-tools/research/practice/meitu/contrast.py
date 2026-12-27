"""Post-hoc paired study. No external images or references and no new ranking rule."""
from diagnose import GROUPS,LABEL,ROOT,collect,md,percentile,count_verdicts

KEY='paired-QP'
COLS=['shift','abs','shadows','lights','focusY','focusSpread','guideSpread','guardSpread','focusColour','guardColour']
HEAD=['全图','全图绝对移动','原暗区','原亮区','目标均值','目标间距','参照间距','保护间距','目标色彩跨度','保护色彩跨度']

def gap(q, name='focusSpread'):
    p=q['delta']['P'][name]
    a=q['delta'][q['Q']][name]
    if a is None or p is None:return None
    return round(a-p,3)
def describe(q):
    if q['ev']['P']['pixels']==q['pixels']:return '旧稿保留原片'
    d=gap(q)
    if d is None:return '目标无可分明暗'
    return '旧稿宽至少 10' if d<=-10 else '新稿宽至少 10' if d>=10 else '差不到 10'
def render():
    x=[q for q in collect(False,False) if q['wave']=='paired']
    assert len(x)==300 and len({q['id'] for q in x})==300
    rows=[]
    for k,title in [('W','胜'),('L','负'),('other','其余')]:
        s=[q for q in x if (q['results'][KEY] not in ('W','L') if k=='other' else q['results'][KEY]==k)]
        for label in ('新','旧','新减旧'):
            if label=='新减旧':
                vals=[{c:gap(q,c) for c in COLS} for q in s]
            else:
                vals=[q['delta'][q['Q'] if label=='新' else 'P'] for q in s]
            rows.append([title,label,len(vals),*(percentile(vals,c) for c in COLS)])
    out=['# 同一批原片，明暗关系有什么差别','',
         '看过首测结果后提出的解释。仅用同题 300 张，按每张复选留用稿 Q 对旧全局初选 P 的两轮验收归类。各版都减去自己的原片。表中是逐张结果的中位数，新减旧先逐张相减再取中位数。不能据此推断因果。','',
         '数值为 8 位编码单位。目标、参照和保护三框由本轮作者在制稿时指定，同一框同时检查新旧两版。间距为固定原片偏亮和偏暗两组像素的均值差，色彩跨度为每像素三通道最高和最低的差的均值。全图绝对移动先取每像素亮度差的绝对值。原暗区低于 64，原亮区至少 192。无相应像素时该列跳过该张。','',
         *md(['新对旧','稿','张',*HEAD],rows),
         '## 反过来看两稿的目标间距','',
         '先把旧稿保留原片的照片单列，避免把一次未改动误认成某种调色方法。余下按两稿目标间距相差 10 个编码值分组。分界出于描述方便，未事先指定，不能当成手机参数、判胜线或改图目标。各组按编号列最早至多两张胜例与负例，分歧和未变化全部计入总数。','']
    rows=[]
    for g in [None,*GROUPS]:
        part=[q for q in x if g is None or q['group']==g]
        seen=0
        for cat in ['旧稿保留原片','旧稿宽至少 10','差不到 10','新稿宽至少 10','目标无可分明暗']:
            r=[q for q in part if describe(q)==cat]
            if not r:continue
            seen+=len(r)
            n,w,l,*rest=count_verdicts(r,KEY)
            examples=['、'.join([q['id'] for q in r if q['results'][KEY]==k][:2]) or '—' for k in ('W','L')]
            rows.append([LABEL[g] if g else '全部',cat,n,w,l,n-w-l,*examples])
        assert seen==len(part)
    out.extend(md(['来源','目标间距','张','胜','负','其余','胜例','负例'],rows))
    out+=['同一区域可以同时包含衣服和树影，间距增大也可能只是黑白轮廓拉开，和脸部质感改善是两回事。复看时要找出具体哪两块颜色、哪个表情或哪道亮边变化。旧方案可直接放置三处明暗控制点。两套工具、界面、题面和会话均有差别。']
    return '\n'.join(out)+'\n'
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--record',action='store_true')
    body=render()
    path=ROOT/'contrast.md'
    if p.parse_args().record and not path.exists():
        with path.open('x',encoding='utf-8') as f:f.write(body)
    assert body==path.read_text(encoding='utf-8')
    print('Checked 300 paired photo outcomes and contrast.md')
