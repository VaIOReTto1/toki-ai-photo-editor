"""Build the portable field guide. No network or reference photographs required."""
import argparse
import collections
from html import escape
import json
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
LINK = "https://github.com/VaIOReTto1/toki-ai-photo-editor/tree/main/photo-tools/research/practice/meitu/luoyang"


def read(name):
    return (HERE / name).read_text(encoding="utf-8").strip()


def data(name):
    return json.loads(read(name + ".json"))


frames = data("frames")
by_id = {r["id"]: r for r in frames}
scenes = data("scenes")
groups = data("groups")
measures = data("measurements")
boxes = data("boxes")
pairs = data("pairs")["recordings"]
count = collections.Counter(r["time"] for r in frames)
tally = collections.Counter(r["role"] for r in frames)
portraits_at = collections.Counter(r['time'] for r in frames if r['role'] in ['单人','双人','多人'])
port_n = tally["单人"] + tally["双人"] + tally["多人"]
page_count = len(scenes) + 9
times = ["白天", "入暮", "蓝调", "夜晚", "室内"]
studies = {"hat": 1, "duo": 2, "night": 3, "haze": 5, "flower": 4, "blossom": 4}
study_labels = {1: "逆光", 2: "暗部", 3: "补光", 4: "选色", 5: "远雾", 6: "五审"}


def link(text, target, label=None):
    hint = f' aria-label="{escape(label)}"' if label else ''
    return (f'<a href="{escape(target)}" target="_blank" rel="noopener noreferrer"{hint}>'
            f'{escape(text)}</a>')


def header(index, label, note):
    return (f'<div class="topline"><b>{index}　{escape(label)}</b>'
            f'<i>{escape(note)}</i></div>')


def footer(page):
    return ('<div class="foot"><a href="#contents">返回目录</a>'
            f'<span>时光暗房　·　洛阳</span><b>{page:02d} / {page_count}</b></div>')


def tag(row):
    t = escape(row["time"])
    return f'<span class="tag {t}"><i class="dot"></i>{t}</span>'


def color(info):
    return 'rgb(' + ','.join(str(round(v)) for v in info['rgb']) + ')'


def swatch(idx, name):
    sample = measures[idx][name]
    rgb = color(sample)
    return (f'<div class="patch" title="{rgb}"><i class="sw" style="--color:{rgb}"></i>'
            f'<span>{escape(name)}<b>{sample["y"]:.0f}</b></span></div>')


def more_links(which):
    row = by_id[which]
    return link(which, row['image'], f'{which} · {row["site"]} · {row["time"]} · {row["role"]}')


def example(item):
    idx = item['id']
    r = by_id[idx]
    pal = ''.join(swatch(idx, name) for name in item['patches'])
    description = " · ".join(s for s in [r['role'], r['wear'] if r['wear'] != "无" else "", r.get("event")] if s)
    return (f'<article class="example"><div class="keyline">{tag(r)}<h3>{escape(item["label"])}</h3></div>'
            f'<p>{escape(item["advice"])}</p><div class="palette">{pal}</div>'
            f'<div class="source-links">{link("看实拍 · " + idx,r["image"])}'
            f'{link("出处", r["url"],idx+" 原文")}<a class="screen" href="#case-{idx}">分区读数</a>'
            f'<span>{escape(description)}</span>'
            '</div></article>')


def scene_page(n, item):
    examples = ''.join(example(v) for v in item["examples"])
    study = studies[item["study"]]
    related = ''.join(more_links(k) for k in item["more"][:4])
    attrs = 'sheet scene' + (' warm' if n % 2 == 0 else '')
    return (f'<section class="{attrs}" id="scene-{n:02d}">'
            f'{header(f"{n:02d}",item["site"],"实拍对照")}<h2>{escape(item["title"])}</h2>'
            f'<p class="sub">{escape(item["intent"])}</p>{examples}'
            f'<div class="choices"><p><b>构图</b>{escape(item["framing"])}</p>'
            f'<p><b>回退</b>{escape(item["stop"])}</p></div>'
            f'<nav class="related">另看 {related}<a class="screen" data-spread="{n}" href="#together" hidden>两张同看</a><a href="#method-{study}">{study_labels[study]}</a></nav>'
            f'{footer(n+3)}</section>')


def cover():
    panorama = read("gate.svg")
    return f"""<section id="start" class="sheet cover">
<div class="eyebrow"><div class="brand"><span class="seal">光</span>时光暗房</div><span>TOKI　 /　 LUOYANG</span></div>
<h1>洛阳<b>从日光到灯火</b></h1>
<p class="tease">旅行摄影与美图调色手册<br>从一张脸、一件衣料，看到它们身后的光。</p>
<figure class="city">{panorama}</figure>
<div class="pulse"><div><b>{len(scenes)}</b><small>组场景对照</small></div><div><b>{len(frames)}</b><small>个公开图件</small></div><div><b>{port_n}</b><small>张人像主图</small></div></div>
<p class="cover-note">点“看实拍”打开来源网站的配图。色块取自照片的局部平均颜色，Y′ 是该处亮度读数，范围约 0 至 255。读数只说明亮暗，不能当作滑杆建议值。</p>
<div class="foot"><a href="#contents">进入目录</a><span>白天　/　暮色　/　夜晚　/　室内</span><b>01 / {page_count}</b></div>
</section>"""


def contents():
    links = []
    for n, group in enumerate(scenes, 1):
        labels = [by_id[r['id']]['time'] for r in group['examples']]
        note = ' / '.join(dict.fromkeys(labels))
        links.append(f'<li><a href="#scene-{n:02d}"><span><em>{escape(group["site"])}</em>'
                     f'{escape(group["title"])}</span><small>{note}</small></a></li>')
    nav = ''.join(f'<a href="#method-{i}">{label}</a>' for i, label in study_labels.items())
    return (f'<section id="contents" class="sheet">{header("目次","按场景选片","点标题跳转")}'
            f'<ol class="toc-list">{"".join(links)}</ol><nav class="toc-nav"><a href="#quick">昼夜速查</a>{nav}</nav>'
            f'<div class="foot"><a href="#start">回到封面</a><a class="screen" href="#library">查全部实拍</a>'
            f'<b>02 / {page_count}</b></div></section>')


# Alternative pairs for fast lookup. Validate time in addition to checking ID.
atlas = [
    ("白马寺", ("BM01", "朱墙旗袍"), ("BM08", "跨年莲灯")),
    ("洛邑古城", ("C52", "柳下单人"), ("P03", "水边三人")),
    ("应天门", ("C01", "双人汉服"), ("P01", "桥上合照")),
    ("龙门石窟", ("LM09", "雨中双人"), ("LM11", "佛龛剪影")),
    ("九洲池", ("C18", "舞伞纪实"), ("C19", "双人提灯")),
    ("丽景门", ("C40", "门洞行人"), ("N11", "石桥背影")),
    ("十字街", ("C43", "雨伞行人"), ("C47", "双人汉服")),
    ("中国国花园", ("G24", "三人自拍"), ("G01", "夜赏牡丹")),
    ("上阳宫", ("G30", "婚典合影"), ("G29", "楼阁灯色")),
    ("洛河沿岸", ("G09", "晨光剪影"), ("G08", "桥灯倒影")),
    ("老君山", ("LJ11", "雪地三人"), ("N08", "亮灯金顶")),
]


def quick():
    rows = []
    for name, day, night in atlas:
        cells = []
        for slot, (idx, caption) in zip(("白天","夜晚"), (day,night), strict=True):
            r = by_id[idx]
            if r['time'] != slot:
                raise ValueError((idx,slot))
            cells.append("<td>" + link(caption,r["image"],name+" · "+caption+" · "+idx) + "</td>")
        rows.append(f'<tr><td>{name}</td>{"".join(cells)}<td class="screen dual-link" hidden>'
                    f'<a href="#together" data-atlas="{len(rows)}" aria-label="对照{name}昼夜">对照</a></td></tr>')
    return f"""<section id="quick" class="sheet lookup">
{header("索引","昼夜速查","点击示例打开实拍")}
<h2>同一个地方，换一束光</h2>
<p class="sub">白天 {count['白天']} 张，含人像 {portraits_at['白天']} 张。夜晚 {count['夜晚']} 张，含人像 {portraits_at['夜晚']} 张。参考人像时，优先找光线相似的照片。</p>
<table class="data-table brief"><thead><tr><th>地点</th><th>白天</th><th>夜晚</th><th class="screen dual-link" hidden>两张</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<p class="note">白马寺夜照是跨年纪实，老君山夜照是亮灯报道。人物、天气和取景各异，不能当成同机位的前后对照。</p>
<div class="choices"><p><b>暮色</b>天还蓝、灯已亮，先看<a href="#scene-07">雨后城墙</a>和<a href="#scene-17">蓝调婚服</a>。</p>
<p><b>室内</b>另看<a href="#scene-15">展柜前的亲子侧脸</a>和<a href="#scene-26">书店全身照</a>。</p></div>
{footer(3)}</section>"""


# None of these pairs represents a before/after edit. Both sides of these
# particular pairs have a person or group as subject, including marked events.
portraits = [
    ('C53', 'C33', '洛邑古城 · 双人汉服', '先看两张脸各自受哪边的光。白天留意红扇和金线，夜里看白斗篷两侧的不同颜色。同一张照片里，两处脸颊的亮度即使接近，颜色仍可能很不同。'),
    ('C52', 'C32', '洛邑古城 · 柳影与灯笼', '白天从绿荫里找侧脸和白袖。夜里暖光落在发际和脸侧，先看白毛领与深蓝衣能否同时留住质感。'),
    ('C62', 'S07', '天堂塔前 · 石阶与灯带', '白天帽檐遮脸，手掌比脸亮，白石阶更亮。夜里背景更黑，脸和前臂却很亮。两张都要先看手臂再决定是否补光。'),
    ('LM09', 'LM14', '龙门石窟 · 雨天与夜游活动', '隔河看雨中两人的外套，再看 2007 年夜游合影中前排与佛龛的距离。留住湿润的空气和夜里的暗边，避免全景一起变硬。'),
    ('C61', 'P02', '便装 · 帽檐与侧脸', '同样穿深色衣服，白天看帽檐暗面和手背，夜里看下颌与发际。墨镜、耳机都在受光，不能拿来当中性灰。'),
    ('G19', 'C19', '双人 · 树荫与提灯', '树影和夜间补光都会让两个人受光不同。先分别比较脸与颈部，再看白衣和饰物，保留灯笼的暖色。'),
    ('C30', 'C50', '洛邑古城 · 蓝调与入夜', '蓝调婚典先看红衣与红毯是否分开。夜里先看镜片反光和两人的脸，别因为天空更黑再叠加一次补光。'),
    ('BM01', 'BM04', '白马寺 · 同一身蓝衣', '两张都在白天。红墙与金白建筑给蓝衣不同的衬托。人物变小时，先看衣褶和建筑留白，勿按远处的小脸判断肤色。'),
]


def together():
    choices = []
    def option(left, right, title, hint):
        if left == right or {left, right} - by_id.keys():
            raise ValueError((left,right))
        return (f'<option value="{left}/{right}" data-advice="{escape(hint)}">'
                f'{escape(title)}</option>')
    for left,right,title,hint in portraits:
        if any(by_id[idx]['role'] not in ('单人','双人','多人') for idx in (left,right)):
            raise ValueError((left,right))
        choices.append(option(left,right,title,hint))
    daynight = []
    for name,(d,label),(n,label2) in atlas:
        daynight.append(option(d,n,name+' · '+label+'与'+label2,'看'+label+'和'+label2+'各自保留了哪些当地的光。两次拍摄的机位、人物和天气可能不同。'))
    chapters = []
    for i,g in enumerate(scenes,1):
        a,b = g['examples']
        chapters.append(option(a['id'],b['id'],f"{i:02d} {g['site']} · {g['title']}",g['intent']+' '+g['stop']))
    def column(n):
        return f"""<article class="twin">
<label>第{n}张<select aria-label="选第{n}张实拍"></select></label>
<p class="twin-title"></p><div class="twin-picture" role="status"></div>
<div class="twin-source"></div><p class="twin-activity"></p>
<p class="twin-check"></p></article>"""
    return f"""<section class="screen archive" id="together" hidden>
{header("对照","看两张","自选或按主题看")}
<h2>两张照片，光落在哪里</h2>
<p class="sub">可以按主题看，也能自选两张。这些照片各有自己的光线和构图，色条取自各张的局部。</p>
<label class="topics">选择主题<select id="pair-theme">
<optgroup label="人像对照">{''.join(choices)}</optgroup>
<optgroup label="同一地点的昼夜">{''.join(daynight)}</optgroup>
<optgroup label="按手册章节">{''.join(chapters)}</optgroup>
<option value="">自选两张</option></select></label>
<p id="pair-tip" aria-live="polite"></p>
<div class="pair-actions"><button type="button" id="pair-open" aria-expanded="false">联网加载两张实拍</button><button type="button" id="pair-layout" aria-pressed="false">上下看</button></div>
<div class="twins">{column('一')}{column('二')}</div>
<p class="note">选图不联网。加载后可点照片看大图，点“分区”看取样位置。活动照片只作画面参考，拍摄条件以现场为准。</p>
<nav class="foot"><a href="#quick">昼夜速查</a><a href="#library">筛选实拍</a><a href="#contents">返回目录</a></nav></section>"""


def readings(clip, step, area, metric="Y"):
    row, = [r for r in pairs if r["id"] == f"V-{clip}-{step}" and r["first"] == area and r["field"] == metric]
    return row['readings']


def table_row(name, x, y):
    return f'<tr><td>{name}</td><td>{x:.2f}</td><td>{y:.2f}</td></tr>'.replace('-', '−')


def review():
    html = read('review.html')
    for i in range(1,7):
        html = html.replace('{{header'+str(i)+'}}',header("附录", f"0{i}", "美图操作与复核"))
        html = html.replace('{{footer'+str(i)+'}}', footer(i+3+len(scenes)))
    hat = []
    for step,label in enumerate(['亮度', '暗部','高光','对比度'],1):
        a = readings("hat",step,"shirt")
        b = readings("hat",step,"sky")
        if step == 1:
            hat.append(table_row('起点',a[0][4],b[0][4]))
        hat.append(table_row(f'{label} {a[-1][0]:+}',a[-1][4],b[-1][4]))
    duo = []
    for a,b in zip(readings("duo",4,'fabric'),readings("duo",4,'hand'),strict=True):
        assert a[0] == b[0]
        duo.append(table_row(str(a[0]) if a[0] == 0 else f'{a[0]:+}',a[4],b[4]))
    hsl = []
    for step,label in enumerate(['色相','饱和度','明度'],4):
        y = readings("blossom",step,"leaf")
        c = readings("blossom",step,"palm","C")
        assert [v[0] for v in y] == [v[0] for v in c]
        if step == 4:
            hsl.append(table_row("起点",y[0][4],c[0][4]))
        hsl.append(table_row(f'{label} {y[-1][0]:+}',y[-1][4],c[-1][4]))
    mist = []
    for value,_,_,_,gap,lo,hi in readings("sunset",4,"haze"):
        text = f"{value:+}" if value else "起点"
        mist.append(f'<tr><td>{text}</td><td>{gap:.2f}</td><td>{lo:.2f}–{hi:.2f}</td></tr>')
    pages = data("more/checks/assets")['pages']
    return (html.replace('{{hatRows}}',''.join(hat)).replace('{{duoRows}}',''.join(duo))
            .replace('{{hslRows}}',''.join(hsl)).replace('{{mistRows}}',''.join(mist))
            .replace('{{japan}}',quote(pages["J"],safe=":/")).replace('{{thai}}',pages['T'])
            .replace('{{repo}}',LINK))


def measure_panel(idx):
    if idx not in measures:
        return ""
    rows=[]
    defaults = {'P03':(0,2), 'C22':(1,2), 'C52':(2,0), 'G18':(0,3), 'C61':(0,2),
                'C50':(1,2), 'C33':(2,3), 'LJ11':(0,2), 'C30':(2,3), 'C31':(2,3),
                'S01':(1,3), 'S07':(0,2), 'S08':(0,2), 'S14':(1,2), 'S15':(2,4), 'S19':(0,1)}
    i,j = defaults.get(idx,(0,1))
    if idx in groups and groups[idx]["pair"]:
        i,j = [list(measures[idx]).index(k) for k in groups[idx]["pair"]]
    for name,s in measures[idx].items():
        x,y,r,b = boxes[idx][name]
        lo,hi = s['yAtOnePixel']
        channels = ' / '.join(str(round(v)) for v in s['rgb'])
        p10,_,p90 = s['p10_50_90']
        rows.append(f'<tr data-box="{x},{y},{r},{b}" data-y="{s["y"]}" data-bounds="{lo},{hi}"><td><span class="sample-dot" style="--color:{color(s)}"></span>{escape(name)}</td>'
                    f'<td>{channels}</td><td>{s["y"]:.1f}</td><td>{p10:.0f}–{p90:.0f}</td>'
                    f'<td>{lo:.1f}–{hi:.1f}</td><td>{s["nearWhitePct"]:.1f}%</td>'
                    f'<td>{s["brightChannelPct"]:.1f}%</td><td>{x},{y} / {r},{b}</td></tr>')
    w,h=by_id[idx]["size"]
    return (f'<details><summary>查看 {len(rows)} 处分区读数　·　{w} × {h}</summary>'
            f'<div class="compare" data-initial="{i},{j}" hidden><b>换两处看看，哪边更亮</b>'
            f'<select aria-label="{idx} 第一处"></select><select aria-label="{idx} 第二处"></select>'
            '<output aria-live="polite"></output>'
            f'<div class="inspect" data-image-size="{w},{h}"><button type="button" class="reveal" aria-expanded="false">加载实拍并标出两处</button>'
            '<button type="button" class="toggle" hidden aria-pressed="true">隐藏取样框</button>'
            '<span class="notice" role="status"></span><div class="board" hidden>'
            '<div class="position"><i></i><i></i></div></div></div></div>'
            '<div class="scroll"><table class="data-table"><thead><tr><th>观察位置</th><th>平均 RGB</th>'
            '<th>平均 Y′</th><th>中间八成</th><th>移框范围</th><th>近白</th><th>任一通道偏高</th><th>左上 / 右下</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            '<p class="note">中间八成为 Y′ 第 10 至 90 百分位。取样框向各方向平移一像素，列出均值范围。近白表示三个通道都达到 250，任一通道偏高表示至少一个达到 250，两列均为框内像素占比。红灯可能明度不高，但红色已很接近上限。这两列不能用于判断原片已经过曝。坐标从左上角起算，不含右下边界。表格可横向滚动。</p></details>')


def entry(r):
    idx = r['id']
    keys = ['id','category','site','time','role','wear','light','subject','observation','event']
    meta = ' '.join(f'data-{k}="{escape(r.get(k,""))}"' for k in keys)
    observations = [s for s in [r.get("subject"), r["light"]] if s]
    style_note = ' · ' + r["wear"] if r["wear"] != "无" else ""
    details = ""
    if r.get("event"):
        details += '<p class="meta activity">活动记录　'+ escape(r["event"]) + '</p>'
    if idx in groups:
        why = "可切换两处面部框。" if groups[idx]["pair"] else "未选两处可比的面部框。"
        details += '<p class="group-note"><b>合照复核</b>　' + escape(groups[idx]["note"]) + why + '</p>'
    if r.get("framing"):
        details += '<p class="meta">构图建议　'+ escape(r["framing"]) + '</p>'
    if r.get("limit"):
        details += '<p class="meta">适用范围　'+ escape(r["limit"]) + '</p>'
    return (f'<article class="entry" id="case-{idx}" {meta}><h3><span class="ident">{idx}</span>'
            f'{escape(r["site"])} {tag(r)}<span class="role">{r["role"]}{style_note}</span></h3>'
            f'<p class="meta">{escape(r["category"])}　·　{escape("　".join(observations))}</p>'
            f'<div class="entry-body"><p><span class="what">画面</span>{escape(r["observation"])}</p>'
            f'<p><span class="what">复核</span>{escape(r["check"])}</p></div>{details}'
            f'<div class="source-links">{link("看实拍 · " + idx,r["image"])} {link("查看出处",r["url"],idx+" 原文")}'
            f'<span>{escape(r["figure"])}</span></div>'
            f'<small>{escape(r["title"])}</small>{measure_panel(idx)}</article>')


def select(label,name,options):
    items = ''.join(f'<option value="{escape(v)}">{escape(v)}</option>' for v in options)
    return f'<label>{label}<select name="{name}"><option value="">全部</option>{items}</select></label>'


def pagination(label):
    return (f'<nav class="page-switch" aria-label="翻页{label}" hidden>'
            '<button class="prev" type="button">上一页</button>'
            f'<select aria-label="跳到指定页{label}"></select>'
            '<button class="next" type="button">下一页</button>'
            '<button class="expand" type="button" aria-pressed="false">展开全部</button></nav>')


def library():
    samples = sum(map(len,measures.values()))
    choices = [
        select("类型","category",list(dict.fromkeys(r['category'] for r in frames))),
        select("时段与室内","time",times),
        select("画面","role",["人像","单人","双人","多人","纪实","背影","剪影","环境","景物"]),
        select("服饰","wear",["古装与婚服","汉服","便装","旗袍","婚服","古装","活动服饰","混合","长衣","游客","无"])
    ]
    filters = ''.join(choices)
    recipes = ['白天 人像','夜晚 人像','白天 景物','夜晚 景物','白天 合照','夜晚 合照','夜晚 便装 人像','白天 便装 人像','室内 人像','蓝调 人像','夜晚 背影','夜晚 纪实','古刹 白天','古刹 夜晚','洛邑古城 夜晚','古城 蓝调','老君山 雪天','雨天 双人','夜晚 双人','活动','夜晚 人像 排除活动']
    buttons = ''.join(f'<button class="shortcut" data-preset="{x}">{x}</button>' for x in recipes)
    hours = '、'.join(f'{t} {count[t]}' for t in times)
    entries = '\n'.join(entry(r) for r in frames)
    return f"""<section class="archive" id="library">
{header("索引","实拍资料库","仅点击图源时联网")}
<h2>按照片要解决的问题查找</h2>
<p class="sub">{len(frames)} 个图件，{hours}。逐图共取样 {samples} 个区域。色块只描述对应的网页预览。</p>
<p class="note">“人像”只含以单人、双人或多人为主的图件，包括部分活动表演。街头互动看“纪实”，背影和剪影另列。现场有多种服饰可查“混合”。蓝调按画面观感归类，活动不代表平时的开放条件。</p>
<p class="sub">可搜“洛邑古城夜晚人像”或“雨天 双人”。默认每页十张。输入编号可定位单张。展开分区读数，选两处比较。点“加载实拍”才从来源网站取图，可在图上查看位置。如果链接失效，按出处与图序核对。快捷词会重置其他条件。</p>
<form id="filters" class="filterbox">
<label class="wide">地点、服饰、光线或编号<input id="q" name="q" type="search" autocomplete="off" placeholder="例如 白马寺、九洲池、C54"></label>
<button id="clear" type="button">清空筛选</button>{filters}
<label class="no-event"><input name="event" type="checkbox" value="排除活动">排除标明的节庆、演出和活动布景</label></form>
<div class="shortcuts">{buttons}</div>
<noscript>浏览器没有启用脚本，仍可用页面查找文字或查看下方完整记录。</noscript>
<p id="total" role="status" aria-live="polite"></p>
<p id="empty" hidden>没有同时符合的图件。可以移除一项限制，或换成夜晚、纪实、背影等更宽的条件。</p>
{pagination("上方")}<div class="entries">{entries}</div>{pagination("下方")}
<footer class="foot"><a href="#library">回到筛选</a><a href="#contents">回到目录</a>{link("方法与数据", LINK)}</footer></section>"""


def generate():
    pages = ''.join(scene_page(i,g) for i,g in enumerate(scenes,1))
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer"><meta name="color-scheme" content="light">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src https://i2.chinanews.com.cn https://dimg04.c-ctrip.com https://image1.chinanews.com.cn https://i2.chinanews.com https://www.chinanews.com.cn; style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
<title>洛阳 · 从日光到灯火 | 时光暗房</title>
<style>{read("handbook.css")}</style></head>
<body>
<nav class="jumpbar"><a href="#contents">目录</a><a href="#quick">昼夜速查</a><a hidden id="pair-nav" href="#together">看两张</a><a href="#method-1">参数研究</a><a href="#library">筛选实拍</a></nav>
<main><div class="opening">{cover()}{contents()}</div>{together()}
<div class="spreads">{quick()}{pages}</div><div class="reviews">{review()}</div>
{library()}</main><script>{read("search.cjs")}\n</script><script>{read("filter.js")}\n</script><script>{read("compare.js")}</script></body></html>
"""


def markdown():
    records = ["# 洛阳实拍与人像对照", "", "[检索用法与范围](README.md) · [全部实拍](index.md) · [合照受光](groups.md) · [美图力度与组合](pair-notes.md) · [补光与色温核查](more/README.md)", "",
               f"{len(scenes)} 组实拍，点编号查看来源照片。时间按图文与可见光线归类，不用于推断现行开放安排。以下建议没有在这些照片上试调美图。", ""]
    records.extend(["## 从白天到夜晚","","| 地点 | 白天 | 夜晚 |","|---|---|---|"])
    for name, (d,day), (n,night) in atlas:
        records.append(f"| {name} | [{day} · {d}]({by_id[d]['image']}) | [{night} · {n}]({by_id[n]['image']}) |")
    records.extend(["","白马寺夜间是跨年纪实，老君山夜间是亮灯报道。双栏样片的拍摄条件不同。",""])
    records.extend(["## 人像对照","","两张都是以人为主的照片。点编号看图。对照时看现场光线怎样影响衣料与肤色。","",
                    "| 地点与主题 | 第一张 | 第二张 | 看哪里 |","|---|---|---|---|"])
    for a,b,title,why in portraits:
        links=[]
        for idx in [a,b]:
            r=by_id[idx]
            text=" · ".join(t for t in [idx,r['time'],r['role'],r.get('event')] if t)
            links.append(f"[{text}]({r['image']})")
        records.append(f"| {title} | {links[0]} | {links[1]} | {why} |")
    records.append("")
    for n,g in enumerate(scenes,1):
        records.extend([f"## {n:02d}　{g['site']} · {g['title']}", "", g["intent"], ""])
        for example_item in g["examples"]:
            idx = example_item["id"]
            row = by_id[idx]
            values = "、".join(f"{k} {measures[idx][k]['y']:.0f}" for k in example_item["patches"])
            occasion = (" · " + row["event"]) if row.get("event") else ""
            records.append(f"- [{idx} · {row['time']} · {example_item['label']}{occasion}]({row['image']})　{example_item['advice']} 小框平均 Y′ 为{values}。[出处]({row['url']})")
        records.extend(["",f"**构图**　{g['framing']}　**回退**　{g['stop']}","",
                        "其他角度　"+" · ".join(f"[{k}]({by_id[k]['image']})" for k in g["more"]),""])
    return "\n".join(records)


def index_markdown():
    """A mobile-friendly plain-text index for readers without scripting."""
    categories = list(dict.fromkeys(r["category"] for r in frames))
    tags = "　·　".join(f"[{c}](#{c})" for c in categories)
    lines = ["# 洛阳实拍索引", "", "[昼夜速查](chapters.md)　·　[合照受光](groups.md)　·　[使用范围与测量](README.md)", "",
             f"下列 {len(frames)} 个公开图件按场景、时段、人物类型排列。点编号看图，点出处核对上下文。"
             "景点图评与历史检索可能换序。单幅、拼版各记为一个图件，光线和人物按画面归类。", "", tags, ""]
    roles = ["单人","双人","多人","纪实","背影","剪影","环境","景物"]
    for cat in categories:
        lines.extend([f"## {cat}", ""])
        for time in times:
            items = [r for r in frames if r['time']==time and r['category']==cat]
            if not items:
                continue
            lines.extend(["### " + time, ""])
            for r in sorted(items, key=lambda r: roles.index(r["role"])):
                key=r["id"]
                text = " · ".join(v for v in (r["site"],r["role"],r["wear"] if r["wear"]!="无" else "", r.get("event")) if v)
                title = f'**[{key}]({r["image"]})　{text}**'
                details = "　".join(k for k in [r["light"],r["observation"]] if k)
                origin = f'[出处]({r["url"]})　{r["figure"]}'
                if key in measures:
                    origin += f"　·　{len(measures[key])} 处取样"
                lines.extend([title,"",details,"",r["check"],""])
                if "limit" in r:
                    lines.extend(["适用范围　"+r["limit"],""])
                lines.extend([origin,""])
        lines.extend(["[回到索引](#洛阳实拍索引)",""])
    return "\n".join(lines)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--html", type=Path)
    ap.add_argument("--chapters", action="store_true")
    ap.add_argument("--check", action="store_true")
    opts=ap.parse_args()
    if opts.html:
        opts.html.write_text(generate(),encoding="utf-8")
    if opts.chapters:
        (HERE/"chapters.md").write_text(markdown(),encoding="utf-8")
        (HERE/"index.md").write_text(index_markdown(),encoding="utf-8")
    if opts.check:
        if (HERE/"chapters.md").read_text(encoding="utf-8")!=markdown():
            raise ValueError("chapters.md is stale")
        if (HERE/"index.md").read_text(encoding="utf-8")!=index_markdown():
            raise ValueError("index.md is stale")
        content=generate()
        if '{{' in content or content.count('<article class="entry"') != len(frames):
            raise ValueError("incomplete guide")
        print(f"{len(scenes)} 组，{len(frames)} 个图件，{len(measures)} 个有实测区域。")
    if not (opts.html or opts.chapters or opts.check):
        ap.error('choose --html FILE, --chapters or --check')


if __name__ == "__main__":
    main()
