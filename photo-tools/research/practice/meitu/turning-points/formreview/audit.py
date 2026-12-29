"""脱敏汇总。Python 3.10+。只读指定练习文本，向标准输出写聚合计数。"""
import argparse
import collections
import json
import random
import re
from pathlib import Path

CODES = dict(zip('亮对曝高暗饱温调光氛清角补褪锐粒',
                 '亮度 对比度 曝光 高光 暗部 饱和度 色温 色调 光感 氛围 清晰度 暗角 智能补光 褪色 锐化 颗粒'.split()))
HUES = '红橙黄绿青蓝紫'
SHORT = {v: k for k, v in CODES.items()} | {k: k for k in CODES}
for hue in HUES:
    for letter, name in zip('相饱明', ['色相', '饱和度', '明度']):
        code = hue + letter
        CODES[code] = hue + '色' + name
        for x in ('', '色'):
            for y in (letter, name, name.removesuffix('度')):
                SHORT[hue + x + y] = code
PARAM = re.compile(r'([^+\-\d]+)([+-][0-9]+)')
BACK = re.compile(r'(退|减弱)([^，。\s]+)')
# 看过答卷后增加的措辞筛查，只作抽样细读的辅助。按动作前的短语看。
VAGUE = re.compile(r'(?:[发显变]脏|发闷|发浮|扎眼|刺眼|失去(?:阳光感|日光感|白净感|日照感|纵深|方向感|厚重感|幽深感|蓬松感|立体感)|没了立体感|变得沉闷|显旧)(?:时)?(?:就)?(?:先|再|回)?$')
DETAIL = re.compile(r'发灰|灰平|灰下去|绿得刺眼|还亮得扎眼|杂乱刺眼')
SIGN = lambda n: (n > 0) - (n < 0)
SYMBOL = lambda n: {-1: '-', 0: '0', 1: '+'}[SIGN(n)]
N = collections.Counter


def parse(s):
    columns = s.split('|')
    assert len(columns) == 8 and all(c.strip() for c in columns)
    assert not re.search(r'[:：;；]', s)
    idx, aim, light, warmth, chroma, formula, why, caution = map(str.strip, columns)
    assert re.fullmatch('[1-9][0-9]*', idx)
    assert re.fullmatch(r'[+-]?[0-9]+(,[+-]?[0-9]+){2}', light)
    light = tuple(map(int, light.split(',')))
    assert max(map(abs, light)) <= 255
    warmth, chroma = int(warmth), int(chroma)
    assert warmth in (-1, 0, 1) and chroma in (-1, 0, 1)
    p = {}
    if formula == '0':
        assert not any((*light, warmth, chroma))
    else:
        parts = formula.split(' ')
        assert 1 <= len(parts) <= 5
        for part in parts:
            match = PARAM.fullmatch(part)
            assert match
            code, n = match[1], int(match[2])
            assert code in CODES and code not in p and 0 < abs(n) <= 100
            assert n > 0 or code not in '补褪锐粒'
            p[code] = n
    terms, triggers, actions = [], [], []
    if p:
        prev = 0
        for m in BACK.finditer(caution):
            phrase = m[2]
            for suffix in ('压低的幅度', '的调整', '调整'):
                phrase = phrase.removesuffix(suffix)
            terms.append(phrase)
            triggers.append(caution[prev:m.start()].strip('，。 '))
            actions.append(SHORT.get(phrase, '?'))
            prev = m.end()
        assert sum(caution.count(x) for x in ('退', '减弱')) == len(actions)
        assert not caution[prev:].strip('，。 ')
    return int(idx), (aim, light, warmth, chroma, p, why, caution, terms, triggers, actions)


def load(folder):
    rng = random.Random(618)
    batches = []
    for b in range(1, 12):
        size, take = (30, 6) if b < 11 else (9, 2)
        sel = sorted(rng.sample(range(size), take))
        groups = []
        for letter in 'ab':
            rows = [parse(s) for s in (folder / f'{letter}{b:02}.txt').read_text(
                encoding='utf-8').splitlines()]
            assert len(rows) == size
            groups.append(rows)
        assert [r[0] for r in groups[0]] == [r[0] for r in groups[1]]
        batches.append((sel, groups))
    for side in range(2):
        ids = [idx for _, groups in batches for idx, _ in groups[side]]
        assert ids == list(range(1,310))
    return [(sel, [[r for _, r in group] for group in groups]) for sel, groups in batches]


def streak(rows, side, sample=False):
    return [groups[side][i] for picks, groups in rows
            for i in (picks if sample else range(len(groups[side])))]


def signature(r, kind):
    p = r[4]
    if kind == '数值序列':
        return tuple(p.items())
    if kind == '带方向顺序':
        return tuple(c + SYMBOL(v) for c, v in p.items())
    return tuple(sorted(c + SYMBOL(v) for c, v in p.items()))


def freq(pop):
    c = N(pop)
    return [len(c), sum(v > 1 for v in c.values()), sum(v for v in c.values() if v > 1), max(c.values(), default=0)]


def weak(t):
    return bool(VAGUE.search(t) and not DETAIL.search(t))


def count(rows):
    changes = [r for r in rows if r[4]]
    packs = [r[4] for r in changes]
    # 直接提升亮度类及暗部类取并集，单纯增强对比或 HSL 不推定为补光。
    bright = [r for r in changes if any(r[4].get(c, 0) > 0 for c in '亮曝暗补')]
    smart = [r for r in changes if '补' in r[4]]
    temp = [r for r in changes if '温' in r[4]]
    global_sat = [r for r in changes if '饱' in r[4]]
    two = [r for r in temp if '饱' in r[4]]
    local = lambda p: [v for c,v in p.items() if len(c) > 1 and c.endswith('饱')]
    ls = [r for r in changes if local(r[4])]
    tls = [r for r in ls if '温' in r[4]]
    stack = [r for r in bright if sum(r[4].get(c, 0) > 0 for c in '亮曝暗补')>=2]
    pair = lambda p: SYMBOL(p['温']) + SYMBOL(p['饱'])
    pairs_local = lambda p: SYMBOL(p['温']) + ''.join(sorted({SYMBOL(v) for v in local(p)}))
    alignment = lambda seq, c, j: N('同向' if SIGN(r[4][c]) == r[j] else ('目标零' if not r[j] else '反向') for r in seq)
    return {
        '行':len(rows), '保留':len(rows)-len(changes), '试调':len(changes),
        '项数':N(len(p) for p in packs), '主项':N(next(iter(p)) + SYMBOL(next(iter(p.values()))) for p in packs),
        '回退':{
            '每条动作数':N(len(r[9]) for r in changes),
            '动作总数':sum(len(r[9]) for r in changes),
            '清单外动作数含未解析':sum(c not in r[4] for r in changes for c in r[9]),
            '首项缺失或未命中行':sum(not r[9] or r[9][0] not in r[4] for r in changes),
            '同一行重复退同项':sum(len(set(r[9])) < len(r[9]) for r in changes),
            '首退主项':sum(bool(r[9]) and r[9][0]==next(iter(r[4])) for r in changes),
            '任一退主项':sum(next(iter(r[4])) in r[9] for r in changes),
            '不足4字的触发片段数':sum(len(t.strip('先再就若时回'))<4 for r in changes for t in r[8]),
            '事后弱提示词筛查命中动作':sum(weak(t) for r in changes for t in r[8]),
            '其中命中首条动作':sum(bool(r[8]) and weak(r[8][0]) for r in changes),
            '退法含阿拉伯数字行':sum(bool(re.search('[0-9]',r[6])) for r in changes),
            '再退行':sum('再退' in r[6] for r in changes),
            '含单字简码行':sum(any(len(t)==1 for t in r[7]) for r in changes),
            '含非全称行':sum(any(CODES.get(c)!=t for t,c in zip(r[7],r[9])) for r in changes),
            '动作最多一项且参数至少四项':sum(len(r[9])<=1 and len(r[4])>=4 for r in changes),
            '四项及以上':sum(len(p)>=4 for p in packs)
        },
        '明暗':{
            '提升亮曝暗补之一':len(bright),
            '上提至少两项亮曝暗补':len(stack),
            '叠提且至少有一个提亮退项':sum(any(c in '亮曝暗补' and r[4].get(c,0)>0 for c in r[9]) for r in stack),
            '暗+':sum(p.get('暗',0)>0 for p in packs),
            '高-':sum(p.get('高',0)<0 for p in packs),
            '高-且暗+':sum(p.get('暗',0)>0 and p.get('高',0)<0 for p in packs),
            '亮+且曝+':sum(p.get('亮',0)>0 and p.get('曝',0)>0 for p in packs),
            '亮+或曝+且高-':sum((p.get('亮',0)>0 or p.get('曝',0)>0) and p.get('高',0)<0 for p in packs),
            '三段目标均减或零且含亮曝暗补之一上调':sum(max(r[1])<=0 for r in bright),
            '智能补光':len(smart), '智能补光并提亮曝暗':sum(any(r[4].get(c,0)>0 for c in '亮曝暗') for r in smart),
            '有补光退法':sum('补' in r[9] for r in smart)
        },
        '颜色':{
            '色温目标核对':alignment(temp,'温',2),
            '全局饱和目标核对':alignment(global_sat,'饱',3),
            '有冷暖目标无温':sum(r[2]!=0 and '温' not in r[4] for r in changes),
            '有浓淡目标无全局饱和':sum(r[3]!=0 and '饱' not in r[4] for r in changes),
            '有浓淡目标连分色饱和也没有':sum(r[3]!=0 and '饱' not in r[4] and not local(r[4]) for r in changes),
            '温与全局饱和':N(pair(r[4]) for r in two),
            '两者有其中一项回退':sum(bool({'温','饱'}.intersection(r[9])) for r in two),
            '两者全有回退':sum({'温','饱'}.issubset(r[9]) for r in two),
            '两者含全局饱和回退':sum('饱' in r[9] for r in two),
            '分色饱和行':len(ls),
            '温与分色饱和':N(pairs_local(r[4]) for r in tls),
            '温与分色饱和两者均有退法':sum('温' in r[9] and any(c.endswith('饱') for c in r[9]) for r in tls),
            '分色饱和同时增减':sum(min(local(r[4]))<0<max(local(r[4])) for r in ls),
            '全局饱和与分色饱和并用':sum('饱' in r[4] for r in ls),
            '全局饱和有对应回退':sum('饱' in r[9] for r in global_sat),
            '色温有对应回退':sum('温' in r[9] for r in temp)
        },
        '复用_种类_重用种类_重用涉及行_最多出现':{
            k:freq(signature(r,k) for r in changes) for k in ('数值序列','带方向顺序','带方向无序')
        } | {'完整回退句':freq(r[6].rstrip('。') for r in changes)}
    }


def paired(left,right):
    pairs = [(a,b) for a,b in zip(left,right,strict=True) if a[4] and b[4]]
    singles = [b if '补' in a[4] else a for a,b in pairs if ('补' in a[4]) != ('补' in b[4])]
    return {'两组均试调':len(pairs),'均保留':sum(not a[4] and not b[4] for a,b in zip(left,right)),
            **{k:sum(signature(a,k)==signature(b,k) for a,b in pairs)
               for k in ('数值序列','带方向顺序','带方向无序')},
            '首退相同':sum(a[9][:1]==b[9][:1] for a,b in pairs),
            '忽略顺序的方向组合相同且首退不同':sum(signature(a,'带方向无序')==signature(b,'带方向无序') and a[9][:1]!=b[9][:1] for a,b in pairs),
            '均智能补光':sum('补' in a[4] and '补' in b[4] for a,b in pairs),
            '均试调一方用补':len(singles),
            '另一方用暗加亮或曝':sum(r[4].get('暗',0)>0 and max(r[4].get('亮',0),r[4].get('曝',0))>0 for r in singles)}


def distribution(batches, side):
    return {
        key: N(sum(test(r) for r in streak([batch], side)) for batch in batches)
        for key, test in [('每批多动作行数的频数',lambda r:len(r[9])>1),
                          ('每批单字退项行数的频数',lambda r:any(len(c)==1 for c in r[7])),
                          ('每批高降暗升行数的频数',lambda r:r[4].get('高',0)<0<r[4].get('暗',0))]
    }


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('work', type=Path)
    args.add_argument('--check', action='store_true')
    opts = args.parse_args()
    batches = load(opts.work)
    obj = {}
    for tag, group, subset in [('主表',batches[:-1],False),('补充',batches[-1:],False),
                               ('主抽样',batches[:-1],True),('补充抽样',batches[-1:],True)]:
        rows = [streak(group,side,subset) for side in range(2)]
        obj[tag] = {k:count(v) for k,v in zip('甲乙', rows)}
        obj[tag]['双组同位置'] = paired(*rows)
        if tag=='主表':
            for side, name in enumerate('甲乙'):
                obj[tag][name]['按批汇总'] = distribution(group,side)
    payload = json.dumps(obj,ensure_ascii=False,indent=1)
    if opts.check:
        assert json.loads(payload) == json.loads(Path(__file__).with_name('summary.json').read_text())
        print('Checked both arms, including the nine supplementary inputs.')
    else:
        print(payload)
