"""A standalone field guide with one local parser, case comparisons and reading drills."""
from pathlib import Path
from html import escape
import argparse
import json
import subprocess

HERE=Path(__file__).resolve().parent
PHONE=HERE.parents[3]/'phone'
TITLE='先看光，再定力度'
SUB='美图秀秀调色手记'


def data(name):
    return json.loads((HERE/(name+'.json')).read_text(encoding='utf-8'))


def series():
    groups=[]
    chroma=data('daylight/regions')
    for folder in ('photo','snow','../light-scenes/japan'):
        for case in data(folder+'/pairs'):
            raw=data(folder+'/measurements')[case['id']]
            view={name:case[name] for name in ['id','title','url','author','source','check','limit','order']}
            if folder=='photo':
                state=data('photo/steps')[case['id']]
                names=['图 '+'、'.join(str(i)for i in pt['figures'])+' · '+pt['note'] for pt in state['sequence'] if pt.get('frame')]
                transitions=data('photo/transition_measurements')
                links=state.get('adjacent',[])
            else:
                names=['左图','右图'] if case['id']=='SN03' else ['前图','后图']
                links=[]
            if len(links)<2:
                if len(names)!=2:names=['前图','后图']
                regs=raw['regions']
            else:
                regs={name:[values[0]]+[transitions[link]['regions'][name][1] for link in links]
                      for name,values in raw['regions'].items()}
            assert all(len(p)==len(names) for p in regs.values())
            view['labels']=names
            view['regions']={name:[[p['y'],round(p['p10_50_90'][2]-p['p10_50_90'][0],2),
                                     *p['yAtOnePixel'],*[round(v) for v in p['rgb']]] for p in seq]
                             for name,seq in regs.items()}
            lab={}
            for name,(a,b) in chroma.get(case['id'],{}).items():
                rate=min(a[1][0],b[1][0])
                change=[]
                if rate>=.7:
                    for index in (3,5,4,6):
                        change.append([round(b[0][index]-a[0][index],3),
                                       round(b[1][index]-a[2][index],3),round(b[2][index]-a[1][index],3)])
                lab[name]=[rate,*change]
            view['ab']=lab
            view['extra']=case.get('steps',[])
            view['orderKnown']=case['id']!='SN03'
            groups.append(view)
    return groups


def catalog():
    js="""
    const {catalogue,build,referenceNotes}=require('../response/catalog.cjs')
    const rows=catalogue().rows, index=build(rows)
    const byId=Object.fromEntries(rows.map(t=>[t.id,t]))
    for(const t of rows){
      t.refs=Object.fromEntries(Object.entries(index).filter(([,v])=>v.slice(1).includes(t.id))
        .map(([k])=>[k,referenceNotes(t,k)]))
    }
    const fields=Object.keys(index)
    const checks=require('../../../../phone/meitu-effects.cjs')
    const directions=fields.map(k=>{
      const entry=checks.inspectEffects({[k.slice(1)]:k[0]==='+'?1:-1}).items[0]
      return {key:k,tier:index[k][0],watch:entry.watch,guard:entry.guard,ids:index[k].slice(1)}
    })
    console.log(JSON.stringify({directions,byId}))
    """
    out=json.loads(subprocess.check_output(['node','-e',js],cwd=HERE))
    assert len(out['directions'])==76 and len(out['byId'])==189
    return out


def as_script(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')


def parser():
    raw=(PHONE/'meitu.cjs').read_text().split('module.exports')[0]
    checks=(PHONE/'meitu-effects.cjs').read_text().split('module.exports')[0]
    key="const {normalize,keys}=require('./meitu.cjs')"
    assert checks.count(key)==1
    checks=checks.replace(key,'')
    body=raw+checks+'\nreturn {parse,inspectEffects,keys}'
    assert 'require(' not in body and '</script' not in body
    return 'const checks=(()=>{\n'+body+'\n})()'


def link(title,url):
    assert url.startswith('https://')
    return ('<a target="_blank" rel="noopener noreferrer" href="'+escape(url,quote=True)+
            '">'+escape(title)+' ↗</a>')


def table(cols,*rows):
    def row(values,th=False):
        assert len(values)==len(cols)
        return '<tr>'+''.join('<th scope="col">'+escape(t)+'</th>' if th else
                 '<td>'+escape(t)+'</td>' if i else '<th scope="row">'+escape(t)+'</th>'
                 for i,t in enumerate(values))+'</tr>'
    return '<table><thead>'+row(cols,True)+'</thead><tbody>'+''.join(row(r) for r in rows)+'</tbody></table>'


def textline(title,body):
    return '<p><b>'+title+'</b>　'+body+'</p>'


def tip(body,title='什么时候停'):
    return f'<aside><b>{title}</b><p>{body}</p></aside>'


def meta(line):
    return '<p class="small">'+line+'</p>'


def bars(rows,total=255):
    content=''
    for k,a,b in rows:
        assert 0<=a<=total and 0<=b<=total
        left,right=[100*z/total for z in [a,b]]
        content+=f'<div class="bar"><span>{k}</span><div aria-hidden="true" class="track" style="--a:{left:.2f}%;--b:{right:.2f}%"></div><span>{a:g} → {b:g}</span></div>'
    return '<figure class="bars">'+content+'</figure>'

def pages():
    cases={c['id']:c for c in series()}
    def artist(k):
        return link(cases[k]['author'].split('（')[0],cases[k]['url'])
    def clip(k,title):
        return link(title,data('../response/recordings/panels')[k]['url'])
    study='https://github.com/VaIOReTto1/toki-ai-photo-editor/tree/main/photo-tools/research/practice/meitu/turning-points/'
    docs=[]
    def page(tag,title,intro,material,action='',tint=''):
        number=len(docs)+1
        if docs and tag[:2].isdigit():
            assert int(tag[:2])==number-1
            tag=f'{number:02d}'+tag[2:]
        docs.append(dict(n=number,tag=tag,title=title,lead=intro,body=material,action=action,tint=tint))

    page('旅行摄影  /  现场光',TITLE,
         '拍的是一条刚被阳光照到的巷子。把路面照亮，背影看清了，那道光还在吗？',
         '''<div class="coverfig" role="img" aria-label="示意图。一道斜阳横穿两片深浅不同的阴影"><div class="light"></div><div class="eave"></div><span>日照</span><span>背阴</span></div>'''+
         '<p>先选值得留下的关系，再决定修到哪里。能让路仍在阴影里，又让衣摆和腰带分得开，就是这张照片的分寸。</p>'+
         tip('逆光与合影 03–04　·　雪地与夜景 06–07　·　颜色与纹理 08–11　·　洛阳 14　·　选稿练习 16–23　·　同一处连续观察 24　·　交付检查 30','从哪一页开始')+
         meta('全册以实物为参照。教程中的刻度用于定位画面，不能直接套到另一张照片。图形为说明，未使用私人照片。'),
         'quiz.0','cover')

    page('01  /  先看原片','选一个方向试试',
         '先想象四种结果。哪一种能解决眼前的干扰，又不损失最值得留的光？',
         table(['方向','何时考虑','最先回看'],['保留','照片能读懂，光色有特点','是否只需调整取景'],
            ['整体移动','脸、手、灰墙都偏暗或偏亮','最先变白或并黑的物件'],
            ['拉开','日光与阴影挤成一片','深色是否失去轮廓'],
            ['收拢','表情陷在暗处，浅衣又失去褶皱','两端是否一起发灰'])+
         textline('允许只动一端','雨夜的巷子本来就深，门下看得见脚步就够。逆光中的薄纱有纹理，比拯救窗外一小点纯白更值得。')+
         tip('先说出哪条亮纹会丢、哪处暗细节非看到不可。若只能说出其中一处，先只动对应的一项。','每次想同时提高暗部、降低高光时')+
         meta('成片目标可以有幅度。富士直出已带有颜色和反差，原片也要参加选择。'),
         'quiz.1')

    page('02  /  逆光人像','侧脸和白纱，分开看',
         '在海边，耳侧的脸颊很暗，迎光的纱却已经很白。酒井貴弘的处理中，有一步让两处向相反方向走。',
         table(['作者的阶段','暗颊','亮颊','迎光纱'],['起点','124','205','245'],
             ['曝光与白平衡','143','220','252'],['曲线调整后','151','227','252'],
             ['亮暗细节与橙色','172','225','249'],['局部收尾','189','233','254'])+
         textline('看中间两行','曲线以后再调细节，暗颊约升 20，薄纱约降 3。亮颊取样框稍微挪动就会改变结论，不能断言它一定被压暗。')+
         tip('若目标是看清眼神，就让鼻梁到颊面的过渡和白纱的两层明暗决定停止位置。最后一步的纱更白，未必更适合自己。')+
         meta(artist('K03')+'　NICO STOP 图 26、8、12、17、27。表中是同一小块的平均亮度。含局部控制点，无法由美图一项复现。'),
         'case.K03')

    page('03  /  合影','先看亮的那张脸',
         '同一张合影，左侧靠灯，另一人背光。暗处要有表情，受光的脸仍要看得出颧骨和下颌。',
         bars([('左颊',37,55),('右颊',26,41),('灯芯',254,255),('顶棚',67,87)])+
         meta('空心为原先，实心为后来。酒店双人照，亮度中位数取整，灯芯实际相差约 0.2。')+
         textline('别漏掉背景','逆光 42 的这一页，顶棚的升幅比两侧脸颊都大。这里还可能做过暗处校正，无法算出逆光单开的增量。')+
         tip('先用一项拉开眼窝和眉毛。额头发白、鼻梁没了转折，退刚加的补光。两张脸都自然，门洞先灰了，就减小暗部的上调。')+
         meta(link('酒店的照明面板',data('hotel/sources')['K12_24']['url'])+'　·　'+link('球衣店逆光与闪光灯',data('hue-more/shop')['article'])+'　两组都只作有条件参考。'),
         'dir.+逆光')

    page('04  /  日照与阴影','想变亮，影子可以更深',
         '同一位修图师处理 5,000 张 FiveK 照片，其中 3,993 张的中位亮度上升超过 5。看它们原来的暗处，出现了两种常被混淆的结果。',
         '<div class="bigpair"><div><strong>1,423</strong>暗处更深，亮处更亮</div><div><strong>1,109</strong>暗、中、亮都变亮</div></div>'+
         meta('两组互斥，还有 1,461 张属于其他走向。分区平均按变化超过 5 区分。')+
         textline('用到古城街道','远墙被日光点亮，前景的背影有轮廓，就先比较维持阴影和轻调中间调。只有人物与同光的墙都沉下去时，才考虑多给整张一点光。')+
         tip('路面原来的光带不再明显，先退暗部。若路面没变，人物的浅衣却发白，先退整体提亮。')+
         meta(link('MIT–Adobe FiveK','https://data.csail.mit.edu/graphics/fivek/')+'　单一作者 C 稿。照片显影起点和手机成片不同。'),
         'quiz.2')

    page('05  /  雪地','两片雪，两种白',
         '雪桥下的人像留一点蓝，衣服仍能从雪中分开。傍晚的雪坡却要提起来，细树枝才有空气感。',
         bars([('桥下暗面',72,87),('脚前浅雪',242,199),('面部小区',191,167),('树间背坡',134,223),('前方浅雪',159,238)])+
         meta('空心为原先，实心为后来。前三行是雪桥人像，后两行是另一组树木和雪坡。')+
         textline('先确认白的任务','前者把雪的亮度收住，脸也跟着暗了。后者通过增加整体亮度表现浅色。看雪和浅衣，或前后两道坡的界线。')+
         tip('面部若显灰，先查冷色和亮暗。只有脸受暖灯照，不必让雪也跟着变黄。前坡和背坡连成平面，先退提亮。')+
         meta(artist('SN01')+'　·　'+artist('SN02')+'　不同作者与显影流程，图表只比较各自前后。'),
         'case.SN01','blue')

    page('06  /  水面与月光','光源可以留白',
         '先把发光的芯、光晕、被照亮的物体和旁边没受光的地方分开。它们不必一起收暗。',
         table(['实物','前','后'],['城楼正面白墙','26','191'],['月面亮区','193','212'],
               ['月轮旁的天空','10','81'],['更远的天空','1','5'])+
         textline('为什么远处仍然深','作者多次调整城楼和月面。远空几乎没动，才让人看出光从哪里来。另一张沿河街道的路灯，平均变亮，三通道近白面积却从 20% 减到约 2%。')+
         tip('想压灯牌，先找字边或灯罩纹路。白芯变灰、字边没改善，退高光。若河边灯影先连成一条，回查整体提亮。')+
         meta(artist('K07')+'　城楼与月晕　·　'+artist('K02')+'　灯窗和倒影。近白面积只看同一小框。'),
         'case.K07','blue')

    page('07  /  木色与皮肤','脸还没变，桌子先灰了',
         '在木桌旁的人像里，面颊和手臂原先的明暗、彩度很接近。橙色饱和度 −38 的画面中，两处变化却差得多。',
         table(['原图的实物','彩度变化','移框范围'],['手臂中段','−6.44','−6.59 到 −6.30'],
            ['面颊小区','−1.57','−1.95 到 −1.28'],['木桌浅色','−5.50','−5.75 到 −5.25'],['蓝绿衣料','−0.16','−1.44 到 +1.18'])+
         textline('先分环境光和物件','木柱和脸都偏橙，若旁边白纸也偏色，先看照明。白纸自然，只有木头鲜亮，就别把整张降温。早茶里的竹笼和食物也会一起受影响。')+
         tip('想让肤色稍淡，手或木头先褪成灰白，就回退刚才的暖色去饱和。允许脸和手保留现场的色差。')+
         meta(link('美图社区 · 木桌旁的蓝绿衣',data('tones/sources')['article'])+'　彩度为平均 Lab C*。作者另写黄色和明暗调整，不能把读数全归给橙色。'),
         'dir.-HSL-饱和度-橙色','rust')

    page('08  /  朱红与粉色','红布变褐，先退哪一项',
         '暗纹糊成一团，和颜色洗得太淡，都可能被说成“发褐”。先看明暗，再看颜色。',
         '''<div class="duet"><p><b>红还鲜，暗花并黑</b><br>若先前降低了红色明度，把明度向零收一点。看暗纹和亮褶重新分开。</p>
         <p><b>花纹还在，红色褪灰</b><br>若降低了红色饱和度，先减弱这一步。肤色、唇色和红漆一起检查。</p></div>'''+
         textline('同一张红纸的两面','右上平纸与翻边起初的平均观感很接近。色相、饱和度、明度同改后，平面亮度升了 5.23，翻边只升 3.15。通道差的增幅却是 32 和 38。')+
         tip('先问哪处最怕丢。想扶起暗纹，就别让浅色翻边、灯笼的字或唇色先糊成一片。只退实际动过的那一项。','看完一面，再看另一面')+
         meta(link('红色包装纸教程',data('paper/sources')['article'])+'　红色三项 0 到 +3、+11、+34。逐点差的中位数。通道差是最大值减最小值。'),
         'dir.+HSL-色相-红色','rust')

    page('09  /  鲜花与手','暗下来，红色还会冒出来',
         '一只手托着粉花。调黄色时，掌心的平均亮度和红色高值面积出现了相反方向。',
         table(['录屏中的掌心','平均亮度','红通道 ≥245'],['调黄色相之前','192.5','7.9%'],
              ['黄色的色相 −100','173.6','17.4%'],['下一步饱和度 −100','196.7','11.0%'])+
         textline('为什么不用它判过曝','把判线从 245 提到 250，两步的面积变化分别只剩约 +2.75 和 −2.77 个百分点，都没有达到本次 5 个百分点的筛查条件。')+
         textline('留心手和指节','手变暗又变红，若花瓣仍合适，先退动过的黄色相。若手背原有的亮暗转折消失了，再查整体提亮。')+
         tip('数字接近上限，不足以证明纹理已经坏掉。回到同一个实物和同一个显示大小，看颜色有没有突变。','看过渡')+
         meta(clip('blossom','托花的手')+'　五段录屏复查 39 步、260 次区域比较。已调整过亮度和色温，不能当肤色通则。'),
         'dir.-HSL-色相-黄色','rust')

    page('10  /  纹理','颗粒和清晰度不抵消',
         '白裙和花束前，平滑的墙、脸颊有细点，花瓣的大片起伏却变弱了。这两种变化可以同时出现。',
         table(['相邻像素亮差','肤色页','颗粒 38','清晰度 −21'],['浅墙','0.31','3.12','3.31'],
              ['面颊','0.61','3.12','3.33'],['花瓣','6.49','7.56','7.02'])+
         textline('换一把尺子','前后都用较宽的 8 像素格，花瓣的相邻格亮差从 10.94 到 10.37，裙面从 3.22 到 2.95。表面多了细点，不等于花瓣更有层次。')+
         tip('墙和皮肤先脏，先退颗粒。衣褶比原来平了，减弱负清晰度。发丝边有第二条白线，先检查锐化。一次只退一个。')+
         meta(link('婚纱与花束的三页',data('wedding/sources')['article'])+'　前序与截图缩放不同，清晰度起点、颗粒保留状态未明。只能把顺序当提醒。'),
         'dir.-清晰度')

    page('11  /  力度','一两格，先别争',
         '主改动看得出来，不等于相邻两档也看得出来。先把原片和拟用档分开比较，再试稍弱的档。',
         table(['同一小块','零位','较强','回拉后'],['天空，亮度 45 至 44','160.7','190.6','189.9'],
             ['白墙，亮度 21 至 20','170.0','181.8','181.8'],['白墙，高光 11 至 10','181.7','185.9','185.9'])+
         textline('两档差异有没有超过波动','五次回拉的 36 处里，18 处从零到较强档有可分辨的平均亮度变化。其中 17 处没能区分较强档与回拉档。颜色和质地还要另查。')+
         tip('滑杆停下后，等脸、衣纹和背景都稳定。两档都够用，取代价更低的一档。若两档都影响了同一处，回头换调节项。')+
         meta(clip('hat','草帽人像')+'　·　'+clip('flower','花束与白墙')+'　录屏有压缩、换页和预览滞后。不能从教程推算当前设备的响应时间。'),
         'dir.+亮度')

    page('12  /  多项一起调','两个动作，各做一件事',
         '例子是逆光合影。想让暗侧眼睛清楚，也想保住浅色围巾上的两道褶。怎样判断亮度和高光是否都值得留？',
         table(['同一起点','第一眼','第二眼'],['两项都关','原来的眼窝','围巾本来的光向'],
            ['只开亮度','眼神是否已够','脸或围巾谁先白'],
            ['只调高光','围巾有没有受益','原本的白是否变灰'],['两项同开','目标仍然实现吗','两端有没有挤平'])+
         textline('只有原片时','上表是验收办法。没有四份同底稿画面，就不能说亲眼看到了两项抵消或相互增强。给参数时仍只交一段完整稿。')+
         tip('看清眼神后，围巾没有损失，就不为了完整再动高光。围巾有细节但发灰，先收回压高光。','能少一步，就写清省去的理由')+
         meta('反复导入可能覆盖或叠加。核对时从同一原图出发，保留其余设置，不让用户分批复制。'),
         'paste')

    page('13  /  旅行速查','洛阳，白天和入夜后',
         '先看哪里接光，再看想保留的人和景。以下是现场观察顺序。每张照片单独定值。',
         table(['场景','白天看哪里','夜色里看哪里'],['古刹与回廊','朱柱暗纹和阴面脸','暖灯、手背和木色'],
             ['城门与老街','地面斜阳和门洞','招牌字边和青石路'],
             ['石刻与河岸','石面凹凸与灰白天','亮墙、水纹与远岸'],
             ['牡丹园人像','花心、浅瓣和手','彩灯下的肤色与白衣'],
             ['多人汉服照','最亮的脸和深色腰带','眼神、灯笼与白袖'])+
         textline('容易忽略的反例','雨后石板上的反光可能是画面的引导线。若把亮点全部压掉，脚步通向哪儿也看不清。留住最能说明现场的那一条。')+
         tip('同一片浓红或暖黄有时同时属于灯、衣服和脸。只能用一段全局参数时，先保住人和光线的关系。')+
         meta(link('洛阳现场对照 · 11 处昼夜','https://github.com/VaIOReTto1/toki-ai-photo-editor/blob/main/photo-tools/research/practice/meitu/luoyang/chapters.md')+'　另列地点实拍，未计入手机控件证据。'),
         'city.0')

    page('14  /  风景','水面也能带路',
         '林间的光和水中倒影很暗。先把全图放在合适的位置，再看哪些地方必须靠局部处理。',
         table(['同一小块','原片','整体调整','局部之后'],
                *stage_rows('K01',['林间斜光','光束左侧暗林','水面斜光','右下暗水']))+
         textline('森林怎样还像森林','水面的斜光和树间的光一起升，旁边水面仍深。第二步若只用全局抬暗部，阴水和石壁也会跟上来。')+
         tip('用水纹和旁边暗水比较。水纹能带视线到瀑布，暗水没有变成灰雾，就可以收手。需要独立加强光束时，一段全局参数有边界。')+
         meta(artist('K01')+'　图 19、20、23。首步含多项调整，后续有蒙版。表中是发布画面亮度。'),
         'case.K01','blue')

    page('15  /  审美练习','两次判断都漏掉的光',
         '同样的 14 张日本摄影教程原片，各由两份独立会话预想。以下取自其中一组练习的共同误判。',
         table(['画面','先入为主的判断','原作者的取舍'],
            ['糖浆与咖啡','甜点该多亮一些','桌面 +54，糖浆 +35，咖啡只 +3'],
            ['白裙与天空','把衣服提起来','亮褶接近原位，暗褶 +10，天空 −22'],
            ['雨后的倒影','雨天应更暗','上衣倒影 +43，墙面倒影接近 +99'])+
         textline('从作者手里借什么','桌面承接了窗光。雨水把整面墙倒映到路上。它们也可能是拍这张照片的理由。')+
         tip('先假装要删掉背景那道光。动作、时间或空间感也跟着消失，就该把它算在主角里。','反过来试想')+
         meta(link('独立预想与实测','https://github.com/VaIOReTto1/toki-ai-photo-editor/blob/main/photo-tools/research/practice/meitu/turning-points/rehearsal/notes.md')+'　为旧教程复看，数值均为亮度变化。作者的选择只提供另一种看法。'),
         'quiz.4')

    page('16  /  选稿练习','先检查自己总在做什么',
         '两种评审方式，分别给 300 张原片写建议。甲直接判断，乙先想整体明暗，再比较两处实物。每一份都写了具体理由。',
         '<div class="bigpair"><div><strong>160</strong>甲同时提暗部、压高光</div><div><strong>154</strong>乙同时提暗部、压高光</div></div>'+
         textline('写得具体仍会重复','拿 FiveK 的 100 张来看，两组各有 47 和 44 份同时用这两个动作。其中，参考稿里亮段比暗段多提超过 12 的，分别有 40 张和 37 张。')+
         textline('怎样量差距','先在原图固定暗四分之一、中间一半、亮四分之一。把每段的预想变化和参考稿的变化相比，看哪两段该拉开、哪两段该收拢。')+
         tip('移除三张未过配准的手机题后，297 张的关系误差是 18.98 与 18.94。两种方法没有稳定拉开差距。','第一轮结果')+
         meta('这里评的是预想与参考之间的距离。没有把文字参数当成实际导出效果。'),
         'quiz.5')

    page('17  /  换图盲测','先问该往哪个方向走',
         '换 300 张原片。甲凭经验直接选。乙先比较保留、整体移动、拉开、收拢。丙在乙的基础上，另看原片亮度分布和接近上限的面积。',
         table(['预想误差 ↓','甲','乙','丙'],
            ['明暗关系','20.25','16.14','13.58'],
            ['整体亮度','14.88','13.42','12.75'],
            ['各段落点','18.42','16.01','14.71'])+
         textline('最常见的改变','同时提高暗部、压低高光的建议从 154 份降到 27 份和 26 份。两项并用有时正好合适，关键是能各自指出要保住的细节。')+
         tip('丙比甲更接近参考稿明暗关系的有 214 张，其中 66 张整体亮度却离得更远。层次改善后，仍要退回整张看，它会不会已经太亮或太暗。','还要看整体亮度')+
         meta(link('任务与记录',study+'trial')+'　新一轮 300 张原片、495 份存档参考稿。独立会话预想了光色变化，未在美图渲染。误差单位为 0 至 255 的画面亮度。'),
         'quiz.5','blue')

    page('18  /  适用范围','读数有帮助，也会带偏',
         '丙和甲逐张比较。三类照片各有一百张。这里用光线关系与参考稿的距离，检查原图读数在哪些情况下值得多看一眼。',
         table(['照片来源','丙更近','相同','甲更近'],
            ['人像','55','6','39'],['FiveK 混合题材','89','1','10'],['手机','70','4','26'])+
         textline('人像先辨受光','深发、黑衣和树荫会拉低一整张照片的读数。判断缺不缺光，先找一张脸的明暗交界，或者两人同一侧脸颊的区别。')+
         textline('相机显影先辨起点','起点很平的画面还有空间去展开。已经带有相机色彩和反差的直出，要把维持原样列为同等认真的选择。')+
         tip('面颊和手已清楚，深衣还能分开。此时如果想提亮，只凭整张统计偏暗这个理由还不够。')+
         meta('各来源有不同显影习惯。已知来源后，直接套用上一次的三段变化中位数，关系误差为 13.44，仍略低于丙的 13.58。不能据此替个别照片选稿。'),
         'dir.+暗部','blue')

    page('19  /  多走的一步','层次对了，路面却亮了',
         '回到 66 张明暗关系更近、整张亮度反而偏得更远的照片。里面有人像、手机照片，也有显影起点偏暗的风景。',
         table(['66 张平均变化','暗处','中间','亮处'],
             ['参考稿','−6.4','+10.4','+20.7'],
             ['甲的预想','+5.9','+10.6','+4.5'],
             ['丙的预想','+5.2','+16.4','+22.3'])+
         textline('被忽略的一列','丙想让受光处更亮，有时是对的。可原本就很深的路面也被带亮，中间一大片又多加了光。整体误差从 6.44 升到 12.43。')+
         tip('斜阳仍有形，路面却亮得像被灯照。如果动过暗部，先看退暗部能否保住亮墙。整张都太亮，先退曝光或亮度，保留原有光向。','带回街巷照片')+
         meta('上表为事后分组、各列的平均变化。该组不能代表全部照片。文中的街巷用来说明处理次序。'),
         'meter')

    page('20  /  暖色人像','脸更亮，也显得更黄了',
         '红叶下的仰脸，鼻侧原来很暗。提亮后黄色分量升高。若把起点和终点放到相同明度，再看颜色本身，会怎样？',
         table(['同一处','鼻侧暗颊','耳侧亮颊'],
             ['亮度变化','56 → 139','99 → 171'],
             ['黄色分量变化','+9.44','+0.75'],
             ['同明度再比较','−10.81','−8.25'])+
         textline('先把光和颜色分开','在同一个明度下，鼻侧的黄色分量反而降了。现场本来有夕阳。此时若再降色温，先观察脖子和下颌有没有发青。')+
         tip('如果鼻梁和面颊先失去转折，退提亮。如果同光的白衣与肤色都偏黄，再查色温。只有一处偏暖时，别急着拿全局校色来改。')+
         meta(artist('K08')+'　·　'+link('颜色计量',study+'daylight')+'　黄色分量指 Lab 的 b*。同明度列把有条件比较的点换算到 L* 60。它可以提示明暗影响，不代表作者调过哪项。'),
         'case.K08','rust')

    page('21  /  同场色差','一片蓝，可能有两种来源',
         '浅色衣服透出冷光，蓝裙原本就有蓝。把浅衣校回纯白，很容易让裙色和身边的雪一起偏移。',
         table(['对照物','黄蓝分量变化','同明度时'],
              ['桥下浅衣','−8.93','−6.35'],['右侧衣袖','−8.12','−6.10'],
              ['蓝裙','+3.26','+2.95'])+
         textline('另找一件不同颜色的东西','伞尾透出的冷光和砖墙的暖色也会走向两端。若伞面的凉意正好说明雨天，先别把整张都暖起来。')+
         tip('先看同一件浅衣的受光面和背光面，再看同光的另一件东西。想改蓝色时多看一块中性的阴影，天空、雪和衣服并非都需要动。')+
         meta(artist('SN01')+'　桥下的雪　·　'+artist('J12')+'　红砖与透明伞。黄蓝分量增加偏黄，减少偏蓝。30 组公开教程中，28 组至少有两处适合比较，其中 12 组有反向变化。'),
         'case.J12','blue')

    page('22  /  加减饱和度','先停在只调完亮度那一步',
         '对这次 300 张原片和现成参考稿，计算单纯明暗变化可以带来多少彩度差。把这一部分扣除，看看浓淡判断是否还一样。',
         table(['画面来源','原先更浓','扣除后更浓','三档改判'],
             ['人像','35%','22%','33%'],['FiveK','87%','77%','14%'],['手机','89%','80%','11%'])+
         textline('怎么带回美图','给逆光半身照加亮时，把饱和度暂时放在原位。若唇色和橙色衣领已经出来了，就不再顺手加浓。脸已经红、衣领仍然灰，再加全局饱和度很可能两边都顾不好。')+
         tip('嘴唇和红灯牌先糊在一起，先减弱刚加的饱和度。若只是红衣暗褶合并，先退压暗那一步。','回看一块亮色和一处暗纹')+
         meta(link('两轮复核',study+'trial')+'　两端均可比较的点约占 83%。以平均彩度变化超过 2 分为更浓、接近、更淡三档。一张内多版本平分。测量不能说明作者实际加了饱和度。'),
         'dir.+饱和度','rust')

    page('23  /  连续观察','压高光能救帽边吗',
         '帽沿旁和远处的两小块天空，调节前平均颜色一样。提暗部后，帽边附近亮了约 17，远处亮了约 11。这一对只是线索。',
         textline('从第一步开始','固定 104 对颜色相近、周围明暗不同的小块。每一步后，看两边累计变化相差多少。')+
         table(['草帽照','亮度','暗部','高光','对比度'],['依次调到','+44','+82','−100','−24'],['差距','0.1','5.0','9.8','11.0'])+
         textline('另外两张','双人照把暗部往回收，差距从 3.7 缩到 3.0。花束三步都在 0.5 以内。')+
         tip('发丝、帽边或屋檐外出现一圈浅带，先和原图比。原来没有，就回看哪一步开始出现。高光已经暗下来，边缘还可能更明显。')+
         meta(clip('hat','草帽录屏')+'　·　'+link('三段录屏核对',study+'surround')+'　差距为两侧亮度变化差的中位数取绝对值。'),
         'quiz.18','blue')

    page('24  /  原图也参加','值得把原图留下的时刻',
         '去掉标题和调色说明，把原图与已有版本混排。两份独立意见在 300 张里有 29 张都保留原图。逐张回看，有几种很具体的理由。',
         table(['原图已经有的关系','继续推动的代价'],
           ['水中金褐落叶映着暗蓝倒影','水面变得更蓝，叶子退到后面'],
           ['红花的花瓣之间有淡亮的折线','红色更浓，先看不清折线'],
           ['脸侧和车里仪表都有一道窄暖光','暖到暗处，光的方向变弱'])+
         textline('同样是落叶','另一张栅栏旁的树叶跟木桩脚挤进一片黑。提亮一些能找到两者的前后，云边仍然亮。物件相同，想解决的问题不同。')+
         tip('缩小看，第一眼是落叶还是一片蓝？放大看，最该看到的那条分界还在吗？','选稿前问两次')+
         meta(link('原图保留与反例',study+'trial')+'　这批有 179 张都选同一参考稿，92 张意见不同。会话来自同一系统，均看缩图。第 29 页另查顺序。'),
         'quiz.15','rust')

    page('25  /  原图读数','先选光，再借数字检查',
         '第 18 页那三种做法，换成与盲选中想留下的画面比。整体亮度和明暗关系，给出的答案有时不同。',
         table(['整体亮度误差 ↓','甲','乙','丙'],
             ['同选参考稿 179 张','13.52','12.13','11.32'],
             ['同选原图 29 张','2.91','3.87','8.66'],
             ['全部 300 张，两票各半','12.33','11.60','11.86'])+
         textline('怎样用这个结果','相机直出已经有好看的光，先给原图一个位置。再看读数，检查最亮的面和最暗的折线还有多少空间。')+
         textline('只看均值会怎样','两组选到不同结果，原图中间一半像素的平均亮度却都接近 99。这个数无法判断要不要提人像，更看不到发丝旁的光。')+
         tip('人物已醒目、环境有时间感。此时若想继续提亮，先指明哪件实物需要更清楚。')+
         meta('甲直接判断，乙先比较四种方向，丙再看原片统计。全部指预想与匿名选中画面之间的误差，非手机渲染。'),
         'meter','blue')

    page('26  /  遮住参数','眼熟的两项，未必合适',
         '同一张照片有三份建议，121 张里恰有一份同时提暗部和压高光。遮住不同部分，再选最值得一试的方向。',
         table(['看得见什么','这份建议的份额'],
           ['完整说明和参数','60.2%'],['只有参数','73.9%'],['只看目标与原片读数','42.9%'])+
         textline('回头看原作者怎么处理','在原作者拉近亮暗距离的 26 张里，组合稿的预想有 19 张更接近参考。原作者拉开亮暗的 75 张里，只有 1 张更近。')+
         tip('眼窝欠光，只解释了为什么要动暗部。亮处再找一个理由。譬如白衣的折面正在消失，才值得同时考虑回收亮端。','把两个理由分别说清')+
         meta(link('分组和反查',study+'trial/dual.md')+'　与同图另两稿的平均关系误差比。亮暗距离变化不超过 6 的 20 张未列。组合稿有 118 份来自甲，无法分清是哪个操作所致。'),
         'quiz.17','rust')

    page('27  /  审美与文字','先看画面，最后读说明',
         '把同一张照片交给不同的评审。一边只看原图和建议，另一边只看原图与已有成片，互相不知道对方选了哪份。',
         textline('提案为何会落选','有的建议能说清原片的问题，却把亮、暗两端都往中间推。效果写得越具体，越容易以为结果已经看过。')+
         table(['两边都各自选定的 133 张','入选建议','余两份均值'],
             ['与首选画面的明暗关系误差','17.80','13.30'],
             ['与首选画面的整体亮度误差','12.47','10.97'])+
         textline('例外也要留','其中 16 张看图者都选原片，入选建议反而平均更近。原片已有好的方向光，轻微调整完全可以胜出。')+
         tip('先在照片上指出可以看见的改善，再去读文案。没见回图就把预期留作待验收的两处，别把猜测写成已经发生。')+
         meta(link('对照说明',study+'trial/notes.md')+'　数字衡量预想与画面的距离。完整建议和真实画面分开判断，未把参数渲染。'),
         'quiz.23')

    page('28  /  换个顺序','两次都喜欢第一张',
         '一对图分两次独立看，第二次交换顺序。再给两次机会，每次都看完正反两种顺序才选。200 对里，126 对四次都选同一画面。',
         table(['两次选中','起初','正反都看后'],
           ['同一张原图','22','31'],['同一张参考稿','121','115'],['不同画面，都选第一张','54','54'],['不同画面，都选第二张','3','0'])+
         textline('换序还不够','有 39 对连续四次都选排第一的版本。另有 20 对始终选原图，这 80 次理由里，61 次说到颜色，17 次说到亮端。')+
         tip('这次看围巾和衣领的分界，下次仍看同一处。位置一换，答案就变，又指不出具体改善，先尊重原片。','换序时仍然看同一处')+
         meta(link('呈现顺序检查',study+'trial/notes.md')+'　只含 FiveK 和手机二选题各 100 对，人像另计。新会话、字母和呈现一起改变。'),
         'quiz.22')

    page('29  /  单张参数','发出前，做完五次检查',
         '举例，一张石阶上的和服背影。原片有窄窄一道夕阳，想让花纹看得清，又不把路面变成白天。',
         table(['检查','落实到照片上'],
             ['预期','先看见背影，再沿着路看到夕阳。保住两处之间的暗路。'],
             ['明暗','先看原图能否分开腰带和衣褶。只缺这一点，就不同时加全局亮度和补光。'],
             ['细节','查衣摆、发饰、车窗的蓝色。取景留全鞋跟和前进的空间。'],
             ['反例','若暗路的颜色本来正好，提暗部后夕阳还醒目吗？若失去这道光，试着少动。'],
             ['交付','核对完整的一段文字和对应构图。写清导入后用哪两处验收。'])+
         tip('衣服、窗面、路面都亮了很多，先看整体提亮。主要是暗路浮灰、分不出日光，先退暗部或叠加的补光。','回图说太亮时')+
         meta('示例用于讲判断。五项查的是参数建议。原图只作取景参照，不做脸形、皮肤或五官处理。'),
         'paste')

    page('30  /  用法与边界','带下一张照片来试',
         '互动版可在浏览器本地使用。先不用任何参数，挑照片里最值得守住的一处。再打开对照与练习。',
         table(['入口','怎么用'],
           ['影调','选同一张里的两处，比较变化方向。30 组有前后顺序，另 1 组只看左右。'],
           ['参数','按正负方向查。76 个方向里有 34 个能找到同项截图或停留。'],
           ['洛阳','看古建、水面、街市与人像的昼夜差别。'],
           ['练习','24 道题都给出改变判断的条件。可以重选。'],
           ['取样','可在本地比较同一张图调前调后，换页清空。'],
           ['核对','一次粘贴完整一段，查字段与叠加风险。不能替美图预览。'])+
         tip('只在浏览器中读取选中的图片。手记与练习无需联网。主动打开作者链接后会访问对应外站。','关于照片和来源')+
         meta(link('阅读说明与核验记录',study)+'　图表、短片、作者示例、匿名评审分开使用。教程有多项操作，不能据此推算单项精确效果。'),
         'quiz.23','blue')

    return docs

def stage_rows(k,which):
    q=next(case for case in series() if case['id']==k)
    return [[a,*[str(round(v[0],1)) for v in q['regions'][a]]] for a in which]


def comparison_city():
    keep=['id','time','site','role','wear','light','url','title','figure','image']
    frame={q['id']:{k:q[k]for k in keep} for q in data('../luoyang/frames')}
    notes=[]
    for case in data('../luoyang/scenes'):
        item={key:case[key]for key in ('site','title','intent','framing','stop')}
        item['examples']=[dict(**frame[x['id']],label=x['label'],advice=x['advice']) for x in case['examples']]
        notes.append(item)
    assert len(notes)==28
    return notes

def generate():
    chapters=pages()
    out=[]
    actions={'case':'查看同一画面分区','dir':'查这个参数的依据','quiz':'试一道判断题','city':'查洛阳场景','paste':'核对自己的文字','meter':'本地查看明暗'}
    for s in chapters:
        n=s['n']
        post=''
        if s['action']:
            action=actions[s['action'].split('.')[0]]
            post='<button type="button" class="hop" data-open="'+s['action']+'">'+action+'<span> ↗</span></button>'
        out.append(f"""<article id="p{n}" class="sheet {s['tint']}" aria-labelledby="heading{n}">
        <div class="cap"><span>{s['tag']}</span><span class="mark">時 光</span></div>
        <h2 id="heading{n}">{s['title']}</h2><p class="intro">{s['lead']}</p>
        {s['body']}{post}<footer class="foot"><span>{SUB}　/　{TITLE}</span><span>{n:02d}　/　{len(chapters):02d}</span></footer></article>""")
    nav=''.join(f'<button type="button" data-view="{k}" aria-pressed="{str(k=="book").lower()}">{v}</button>'
            for k,v in (("book","手记"),("case","影调"),("dir","参数"),("city","洛阳"),("quiz","练习"),("meter","取样"),("paste","核对")))
    contents=''.join(f'<option value="p{s["n"]}">{s["n"]:02d}　{s["title"]}</option>' for s in chapters)
    dataset=dict(**catalog(),cases=series(),city=comparison_city(),quiz=data('drills'))
    css=(HERE/'guide.css').read_text()
    js=(HERE/'guide.js').read_text()
    probe=(PHONE/'meitu-headroom.cjs').read_text().split('module.exports')[0]
    assert 'require(' not in probe and '</script' not in probe
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{TITLE} · {SUB}</title><style>{css}</style></head>
<body><header><h1>{TITLE}<span>　/　{SUB}</span></h1>
<nav aria-label="阅读与自查">{nav}</nav></header>
<main>
<section id="book" aria-label="手记"><div class="jump"><label for="jump">翻到</label><select id="jump">{contents}</select></div>{''.join(out)}</section>
<section id="tool" hidden tabindex="-1"><div id="head"></div><div id="filter"></div><p id="status" class="small" aria-live="polite"></p><div id="result"></div></section>
</main>
<button type="button" id="up" hidden>回到顶部 ↑</button>
<script>'use strict'
{parser()}
const probe=(()=>{{\n{probe}\nreturn {{sourceCard,pairedCard}}\n}})()
const db={as_script(dataset)}
{js}
</script></body></html>"""


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output',type=Path)
    path=cli.parse_args().output
    path.parent.mkdir(parents=True,exist_ok=True)
    payload=generate()
    path.write_text(payload,encoding='utf-8')
    print(len(pages()),'pages',len(payload.encode()),'bytes')
