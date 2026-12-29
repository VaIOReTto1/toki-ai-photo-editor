"""Build a local handbook from the public research notes. Python 3 + Node, no network."""
from pathlib import Path
from html import escape
from functools import lru_cache
import argparse
import json
import subprocess

HERE = Path(__file__).resolve().parent
REPO = "https://github.com/VaIOReTto1/toki-ai-photo-editor/tree/main/photo-tools/research/practice/meitu/"
TITLE = "把光留在合适的地方"


@lru_cache(None)
def data(path):
    return json.loads((HERE / (path + '.json')).read_text(encoding='utf8'))


def serial(v):
    return json.dumps(v, ensure_ascii=False, allow_nan=False, separators=(',', ':')).replace('<', r'\u003c')


def app_data():
    cmd = """
    const {catalogue,build,referenceNotes}=require('../response/catalog.cjs')
    // Rebuild this edition from its own rows, before later additions.
    const rows=catalogue().rows.filter(r=>!r.id.startsWith("TP-")), all=build(rows)
    for(const r of rows) {
      r.refs=Object.fromEntries(Object.entries(all).filter(([,v])=>v.slice(1).includes(r.id))
        .map(([tag])=>[tag,referenceNotes(r,tag)]))
    }
    process.stdout.write(JSON.stringify([rows,all]))
    """
    catalog, directions = json.loads(subprocess.check_output(['node', '-e', cmd], cwd=HERE))
    known = {r['id'] for r in catalog}
    assert len(catalog) == len(known) == 180 and len(directions) == 76
    assert all(set(ids[1:]) <= known for ids in directions.values())
    def subset(row, keys):
        return {key:row[key] for key in keys.split() if key in row}
    videos = {}
    for k, source in data("video/readings")["sources"].items():
        p = data("../response/recordings/panels")[k]
        videos[k] = dict(subset(p, "scene title regionNotes basis url"),
                         steps=[subset(e,"note prior control") for e in p["steps"]],
                         **subset(source,"regions windows"), keys=list(map(int, data("video/keyframes")[k])),
                         limits=data("video/summary")["limits"][k])
    pairs = [dict(subset(pair,"id author title source check limit url order"), **dict(
                 short=data("japan/short")[i], readings=subset(data("japan/measurements")[pair["id"]],"regions deltaY")))
             for i, pair in enumerate(data("japan/pairs"))]
    stages = []
    for group in data("japan/paths"):
        stages.append(dict(subset(group,"id title case"),series=[
            dict(subset(step,"id note label"), readings=data("japan/trace")[group["id"]][step["id"]]["regions"])
            for step in group["series"]]))
    frames = [subset(r,"id title url figure site series category weather role wear time light observation check framing limit author keywords size")
              for r in data("field/frames")]
    return dict(videos=videos, pairs=pairs, stages=stages, frames=frames, field=data("field/measurements"), boxes=data("field/boxes"),
                catalog=catalog, directions=directions)


def link(title, url):
    if not url.startswith("https://"):
        raise ValueError(url)
    return f'<a href="{escape(url,quote=True)}" target="_blank" rel="noopener noreferrer">{escape(title)} ↗</a>'


def table(head, *rows):
    def trow(row, header=False):
        return '<tr>'+''.join('<th scope="col">'+c+'</th>' if header else
                               '<th scope="row">'+c+'</th>' if i==0 else '<td>'+c+'</td>'
                               for i,c in enumerate(row.split('|')))+'</tr>'
    assert all(row.count('|') == head.count('|') for row in rows)
    return '<table><thead>'+trow(head, True)+'</thead><tbody>'+''.join(trow(r) for r in rows)+'</tbody></table>'


def card(title, body):
    return f'<section class="note"><h3>{title}</h3><p>{body}</p></section>'


def fine(text):
    return f'<p class="fine">{text}</p>'


def check(body):
    return f'<div class="take">{body}</div>'


def swatch(rgb):
    return '<i aria-hidden="true" class="sw" style="background:rgb('+','.join(str(round(c)) for c in rgb)+')"></i>'


def pages():
    pairs = {row['id']:row['url'] for row in data("japan/pairs")}
    field = {row['id']:row['url'] for row in data("field/frames")}
    videos = {k:p['url'] for k,p in data('../response/recordings/panels').items()}
    desk = data("detail/sources")["frames"]
    tint = data("tint/sources")["frames"]
    rose = data("rose/sources")["article"]
    brightness = data("brightness/sources")["frames"]["D4"]["source"]
    blue = data("controls/sources")["sky"]["page"]
    mr = data("field/measurements")
    def mark(key, name):
        return swatch(mr[key][name]['rgb'])+name
    ids = {**pairs,**field,**videos}
    sections = []

    def page(section, title, intro, body, refs, action='', kind=''):
        n = len(sections)+1
        foot = '　'.join(link(name,ids.get(key,key)) for name,key in refs)
        sections.append(dict(n=n, section=section,title=title,kind=kind,intro=intro,body=body,foot=foot,action=action))

    page("美图秀秀  /  观察手册", TITLE, "脸亮了，衣褶却浅了。红花更艳了，花瓣却挤成一片。调下一项之前，先看什么最容易失去层次。", """
    <div class="spectrum" aria-label="红花、暖光、青草、冷水的装饰色带"><i></i><i></i><i></i><i></i></div>
    <div class="index">
    <a href="#p02"><b>02 — 05</b><span>花色、逆光与雨夜人像</span></a>
    <a href="#p06"><b>06 — 09</b><span>玻璃、天空、食物与白桌</span></a>
    <a href="#p10"><b>10 — 11</b><span>纹理、锐化与微小档位</span></a>
    <a href="#p12"><b>12 — 15</b><span>两处对照、夕阳与五次复看</span></a>
    </div>"""+fine("教程中的刻度只用于定位操作。实拍读数来自小块预览，不能当成皮肤目标值。每页下方可打开公开来源。"),
    [('研究目录',REPO+'light-scenes'),('美图证据表',REPO+'response/directions.md')],kind="cover")
    bands = data('rose/bands')['rows'][0]['bands']
    rose_rows = []
    for name, band in zip(['暗红','中间','浅瓣'], bands):
        values = [swatch(band['meanRGB'])+name]
        for col in ['minus', 'plus']:
            values.append(swatch(band[col]['meanRGB'])+format(band[col]['deltaY'][0],'+.1f').replace('-','−'))
        rose_rows.append('|'.join(values))
    page("花与彩灯  /  红色明度", "红花没有变白，也会丢层次", "同一朵花有三档红色明度截图。把 −91、+100 分别和 0 比，浅瓣与深瓣的变化并不一致。",
        table("起点色块|降低后的亮度差|升高后的亮度差", *rose_rows)+
        fine("色块取自各组平均 RGB。亮度差均相对 0 档，单位为预览 Y′。")+
        '<div class="bars"><span>浅瓣里红通道达到 250 的面积</span><div><i style="width:24.3%"></i></div><b>0 档　24.3%</b><div><i style="width:93.68%"></i></div><b>+100　93.7%</b></div>'+
        card("容易漏看的一处","上调后，浅瓣里三通道同时接近上限的占比仍为零。放大亮边和折痕，若相邻花瓣粘住，先退红色明度。")+
        fine("旧版安卓演示。返回编辑页时九框与起图一致，最终效果未知。"),
        [('玫瑰图 5–8',rose),('分组复测',REPO+'light-scenes/rose')], 'c:+HSL-明度-红色')
    page("逆光  /  暗部接高光", "别等白衣发白才收手", "草帽人像先调亮度 +44，再把暗部从 0 提到 +82。两处都亮起来，衣褶与脸颊的明暗变化却走向相反。",
        table("取样处|平均亮度|明暗跨度","白衬衣|124 → 175|28.7 → 21.5","颊面小块|48 → 109|13.5 → 21.5")+
        fine("跨度取同一小块里较亮和较暗位置的差值，用第 90 与第 10 百分位计算。两框都没有近白。")+
        card("接着把高光降到底会怎样","白衣回到约 157，跨度约 23。和上一步的取样范围还有交叠，不能确认衣料层次已回来。")+
        check("先看眼神是否可读，再沿肩线找到衣领和褶皱。若衣料先变平，退一些暗部，回到整张看光线还自然不自然。")+
        fine("颊面框仅 16 × 9 像素，读数无法评价皮肤质感。"),
        [('美图草帽教程','hat'),('逐步记录',REPO+'light-scenes/video')], 'v:hat:2')
    page("夜街  /  单人和合影", "灯牌亮度相近，脸却一明一暗", "丸之内两张公开成片里，灯牌亮边都很亮，浅衣和白围巾也容易抢眼。先遮住灯牌，只看两颊和鼻梁。",
        table("画面|画右颊|鼻梁|灯牌亮边","N03|113|178|251","N04|230|235|254")+
        card("第一张先看暗面","脸颊比鼻梁暗得多。只有眼窝看不清时才试抬暗部，同时观察亮发和浅色针织。")+
        card("第二张先看亮面","鼻梁与两颊均值已很近，先保留原亮度，分辨围巾白格和皮肤高光。若肤色发灰，撤回压亮部的动作。")+
        check("换成合影，先挑最亮的脸和最暗的脸各看一次。有一张脸先失去鼻梁或眼下层次就停。")+
        fine("两张不同成片。Y′ 约两倍不代表真实光照强度相差一挡。"),
        [('N03 与 N04 灯街','N03'),('现场记录',REPO+'light-scenes/field')], 'f:夜晚便装双人')
    page("雨夜  /  伞下和玻璃后", "一张先看脸，另一张先看手", "名古屋港小雨有额外用灯。中华街电话亭有顶光和前景水滴。两个取样框均值只差约一级，近白占比却不同。",
        table("取样处|平均亮度|近白面积","港边眼下亮颊|250|61.7%","电话上的手背|249|7.6%","电话亭左颊|161|0%","下巴旁手指|165|0%")+
        card("看光落在哪里","港边同时看脸颊亮面和发际暗面。亭内比较两颊和下巴旁手指，用另一只手的指节判断提亮是否过头。")+
        card("伞下还有另一种情况","U01 的眼下受光面约 187，耳前 118，握伞手背 173。先让耳前留一点暗，保住侧光方向。")+
        fine("近白指三个通道都 ≥250。比例只描述框内。三张均为摆拍，U01 未确认正在下雨。"),
        [('U01 伞下','U01'),('U02 港边','U02'),('U03 电话亭','U03')], 'f:雨夜便装人像')
    page("窗边  /  混合光", "玻璃里的脸可以保留一点绿", "隔窗人像有真人、倒影和窗外三层颜色。若用倒影校准肤色，真人容易偏粉。先看靠窗脸颊，再看前臂和耳前。",
        table("区域均色|红|绿|蓝",mark("F08","颊面近窗")+"|230|215|211",mark("F08","玻璃中脸颊")+"|178|184|151")+
        card("先明确哪一层是主角","真人和前臂都偏绿时才小试色调。若只有倒影绿，保留玻璃的颜色。倒影边缘若比眼睛更醒目，检查最近的对比度和清晰度。")+
        card("再看夜幕里的白字","I10 招牌和晚霞亮度约 219 和 217。至少一通道接近上限的面积分别约 40% 和 94%，三通道近白却约 11% 和 0%。")+
        check("看肤色时留住环境色。检查晚霞时兼看云层分界和字边，别把整片暖云当偏色校掉。"),
        [('F08 橱窗','F08'),('I10 暮色','I10')], 'f:窗')
    page("天空和水  /  蓝色明度", "水和天都蓝，反应会一样吗", "旧版美图教程的相邻两张图，先看到蓝色饱和度 +100，再看到蓝色明度 −100。画面里四处变化可以分别检查。",
        table("区域|平均亮度差|轻移取样框后的范围","天顶|−12.85|−13.17 至 −12.52","低空|−6.74|−6.79 至 −6.70","云层|−5.43|−7.04 至 −3.79","蓝水面|−0.79|−2.20 至 +0.62")+
        fine("水面范围跨零，不能确定变暗。蓝色明度起点未显示，先前饱和度是否仍为 +100 也未知。这里只作有条件的比较。")+
        card("如果天顶已够深","不要为了压水面继续拉低蓝色。沿云边、低空、反光、蓝衣依次复看。水面没改善、天空先断层就撤。")+
        check("在水族馆，若玻璃外的人只是交代尺度，可保留深色轮廓。真正的合照则先确认脸部可读。"),
        [('天空图 6–7',blue),('J02 水族馆','J02')], 'c:-HSL-明度-蓝色')
    page("餐桌与宠物  /  亮部", "窗外很亮，先留住碗里的光", "亮面有时在说明材质。比起一片窗外天空，米粒的细缝、蒸汽的轮廓和猫的胡须更值得留下。",
        table("实拍|亮处 Y′|参照处 Y′","定食|米饭 217|米粒阴影 146","手冲|蒸汽 106|背后暗衣 67","人和猫|白毛 232|眼周 47")+
        card("定食和手冲","窗外小框近白率约 100%，米饭仍有颗粒阴影。若降高光只让酱汁失去光泽就退。蒸汽要靠暗衣衬托，抬暗部后若两者混在一起，也要退。")+
        card("窗边的猫","脸颊受光处已经约 223。放大看眼框、胡须与白毛，若抬亮眼周先把脸推白，保留原来的阴影。")+
        fine("三张各自判断。数字只标示相对明暗，不能当肤色或食物标准。"),
        [('F13 定食','F13'),('F12 手冲','F12'),('F11 窗边','F11')], 'f:餐食')
    page("白桌  /  亮度与色调", "一件白东西不够判断偏色", "桌面和键盘同框。亮度页显示 −38，拿另一篇教程的同景亮度 0 作参照。两处一起变暗，明暗跨度却一增一减。",
        table("对象|平均亮度|明暗跨度","右上白桌|231 → 205|4.9 → 6.0","黑白键盘|69 → 57|196 → 170")+
        fine("换成同篇入口作参照，方向仍在。桌面差别小，纹理恢复与否未知。")+
        card("用白桌和鼠标再看色偏","另两篇的色温 −31 页和色调 +47 页，白桌的通道差分别为 5.39 和 12.36，浅色鼠标则为 15.92 和 14.45。两页前序不明，不能归给色调一项。")+
        check("挑两处不同材质的浅色物件。若第一处刚中性，第二处和皮肤已发粉，退回最近一次色调调整。")+
        fine("通道差取逐点最高与最低 RGB 之差的平均值。"),
        [('亮度',brightness),('色温',tint['W']['source']),('色调',tint['T5']['source'])], 'c:+色调')
    page("细节  /  颗粒与锐化", "黑咖啡看不出的细点", "同张桌面照片出现在三篇美图教程。并排看清晰度页和颗粒页，最能暴露问题的是那块平滑白桌。",
        table("区域|清晰度页|颗粒页","白桌|0.66|6.73","黑咖啡|0.40|0.50")+
        fine("表中是相邻像素的平均亮差。边缘、文字、压缩与颗粒都能影响它。两页还有其他控件的调整标记。")+
        card("看四处再决定要不要加","放大看平滑的脸颊或墙面，接着看睫毛、发丝和衣缝。浅处起沙，先撤颗粒。边缘多一圈亮线，先撤锐化。布纹发硬，再查清晰度。")+
        check("缩回手机整屏。若只在放大时显得锐利，正常观看却更粗糙，保留较轻的一版。")+
        fine("三篇教程未提供连续的单项增量，无法推算通用强度。"),
        [('锐化',desk['A5']['source']),('清晰度',desk['B5']['source']),('颗粒',desk['C5']['source'])], 'c:+锐化')
    page("录屏  /  小幅度", "教程里差两格，能学到什么", "五段公开演示里有 15 对相邻停留位置相差 1 至 3 格。比较 101 个区域，只有两次平均亮度的差异超过这组检查的波动。",
        table("平均亮度可分的两处|较早|稍后","草帽天空 · 亮度|+45|+44","草帽天空 · 对比度|−27|−24")+
        fine("都来自同一张照片的天空。其余区域的平均亮度没有分开，仍可能有微小变化。可测的变化不等于人眼能辨或更好看。")+
        card("滑杆不动，画面也会动","日落演示中色温停在 +36 时，远雾相邻像素的亮差波动约 0.108。清晰度 +26 和起点之间的最小间隔约 0.085，没超过这次波动。")+
        check("保留远雾变暗的观察。判断细节是否增加，需要回到同尺寸静帧或同图导出，查看远楼边线、天空和屋檐。")+
        fine("复查覆盖 42 步、68 段非零读数。相同步骤、框和帧有重复使用。"),
        [('日落原演示','sunset'),('草帽原演示','hat'),('复核说明',REPO+'light-scenes/video')], 'v:sunset:last')
    page("联合调整  /  并排复看", "亮暗同向，层次也会同向吗", "看两个不同题材。上两行是粉花人像开了智能补光第二档，再调亮度。下两行是双人照调过亮度和对比度，再降高光。",
        table("操作与部位|平均亮度|明暗跨度","提亮 · 花瓣|91 → 119|55 → 67","提亮 · 掌心|155 → 186|60 → 50","压高光 · 白裙|157 → 129|57 → 62","压高光 · 草地|96 → 81|29 → 26")+
        card("把第二个位置也选好","提亮后，左边花瓣的明暗差扩大，掌心却缩小。若改看上方花心，它和掌心的跨度都缩小。同一步也能有两种答案。")+
        check("先写下想改善的部位，再指定一处容易被带动的部位。若第二处先失去质感，回看刚才那一步。")+
        fine("两步都避开了录屏的关键帧。仅说明这两块区域如何变化，无法判断把两项倒过来做的效果。"),
        [('粉花','blossom'),('白裙','duo'),('配对记录',REPO+'light-scenes/video/paired.md')], 'v:blossom:2')
    page("日本摄影  /  环境人像", "白裙均值相近，衣褶却柔和了", "草地背影的同图前后，远草从约 226 降到 207，后颈从约 135 升到 147。白裙亮褶的均值几乎停在原位。",
        table("白裙亮褶|起图|成片","均值|185.2|185.1","较暗位置|128.8|141.7","较亮位置|235.6|219.7","明暗跨度|106.8|78.0")+
        fine("轻移取样框后，均值变化为 −2.12 至 +1.75，升降未定。原位的亮暗两端向中间靠近。")+
        card("先看衣服和草地的关系","如果白裙已清楚，可以把目标定为减弱背景干扰。看腰带、领口、衣摆和后颈是否分得开，保留原来的光向。")+
        check("同样是伞下人物，有人保留暗西装，也有人提亮倒影。轮廓为主的画面不必强求看清脸。")+
        fine("多步成片可以借鉴取舍，无法换算成美图的单项力度。"),
        [('J08 草地','J08'),('J11 与 J12 雨街','J12')], 'j:J08')
    page("日本摄影  /  夕阳与甲板", "看清前景以后，再让它退回去", "一张乡间晚霞，作者先把路从约 6 提到 42，随后换了构图。只在裁后这段里继续比较路面和暖云。",
        table("裁后阶段|路面亮度|暖云红减蓝","起点|42.2|65.7","分色|35.4|114.9","收尾|26.0|102.0")+
        card("让路带着眼睛走向夕阳","缩小看第一眼落在哪里。若路比云抢眼，就退暗部。若云和水田都成了一片橙，先减最近的暖色调整。")+
        card("另一张甲板上的背影","从基础色到曝光再到降低反差，蓝衣的明暗跨度是 68、104、83。浅水是 12、6、6。衣服收回了部分反差，水纹仍然偏平。")+
        check("把第一步也列为可撤销的选择。后面压反差，未必能找回前面压窄的水纹。")+
        fine("两段均为作者公开过程。红减蓝指区域内红、蓝通道均值之差。"),
        [('J09 夕阳','J09'),('J14 甲板','J14')], 'j:J09')
    page("给照片做决定  /  五次复看", "从一句预期开始", "例如「保住路灯下的侧光，让两人的眼神都能读到，浅色围巾仍看得到格子」。先写明要改变和要保留的地方。",
        '<ol class="recipe">'+''.join('<li><b>'+a+'</b>'+b+'</li>' for a,b in [
            ("整图","先判断第一眼看哪里。若只需要裁掉边缘杂物，先试构图。"),
            ("明暗","一起看最亮、最暗和过渡处。人物不能凭空多一束光。"),
            ("颜色","对照脸、手、浅衣和环境。HSL 会同时影响同色物件。"),
            ("纹理","放大看亮边、发丝、织物和天空。发现涂抹或光晕就往回退。"),
            ("回到预期","同尺寸来回看原片与当前版。若气氛没变好，删去最没把握的一项。")])+'</ol>'+
        check("给参数时只保留一整段美图可识别文字。裁剪另给原图构图参考。没见实机成片时，明确哪些仍需看结果。")+
        fine("180 组美图记录含 175 组操作和 5 组核验。14 组日本前后对照与 93 张现场成片另计。"),
        [('参数方向',REPO+'response/directions.md'),('证据与边界',REPO+'light-scenes')], 'c:+暗部')
    return sections


def generate():
    sections=pages()
    nav = "".join(f'<button type="button" data-view="{k}" aria-pressed="{str(k=="home").lower()}">{v}</button>'
                  for k,v in (("home","手册"),("ctrl","查参数"),("video","看步骤"),("pair","前后对照"),("field","找场景")))
    article = []
    for s in sections:
        n = s['n']
        action = s["action"]
        label = {"c":"看教程依据","j":"打开前后对照","f":"找类似光线","v":"看步骤读数"}.get(action[:1],"")
        button = f'<button type="button" class="hop" data-jump="{action}">{label} →</button>' if action else ''
        article.append(f'''<article class="sheet {s['kind']}" id="p{n:02d}">
          <header><b>{s['section']}</b><span>{n:02d} / {len(sections):02d}</span></header>
          <h2>{s['title']}</h2>
          <p class="intro">{s['intro']}</p>{s['body']}{button}
          <footer class="foot">{s['foot']}</footer></article>''')
    css, js = [(HERE/name).read_text(encoding='utf8') for name in ('guide.css','guide.js')]
    predicates = (HERE/'search.cjs').read_text(encoding='utf8').split('if (typeof module')[0]
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{TITLE} · 美图秀秀观察手册</title><style>{css}</style></head>
<body><h1 class="sr">{TITLE} · 美图秀秀观察手册</h1><nav aria-label="阅读模式">{nav}</nav>
<main><div id="home">{''.join(article)}</div><section id="tools" hidden>
<div class="pane"><div id="top"></div><div id="controls"></div><div id="meta" aria-live="polite"></div><div id="results"></div></div></section></main>
<button type="button" id="up" hidden>回到顶部 ↑</button>
<script>{predicates}
const db = {serial(app_data())}
{js}</script></body></html>'''


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('file', type=Path)
    args=cli.parse_args()
    doc = generate()
    args.file.parent.mkdir(parents=True,exist_ok=True)
    args.file.write_text(doc,encoding='utf8')
    print(f"{len(doc.encode('utf8')):,} bytes, {len(pages())} chapters")
