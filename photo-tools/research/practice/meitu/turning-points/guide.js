const by=id=>document.getElementById(id)
const head=by('head'),book=by('book'),tool=by('tool'),filter=by('filter'),statusline=by('status'),result=by('result')
const fmt=v=>Number(v).toLocaleString('zh-CN',{maximumFractionDigits:1})
const delta=v=>(v>.049?'+':'')+fmt(v)
const labels={direct:'同项截图',held:'录屏停留',context:'相邻有条件',cut:'切换前',short:'停留短',mixed:'混合',null:'核验'}
const nodes=(tag,cls='',...contents)=>{
 const n=document.createElement(tag)
 if(cls)n.className=cls
 n.append(...contents)
 return n
}
const p=(...t)=>nodes('p','',...t)
const line=(...t)=>nodes('p','small',...t)
const hl=t=>nodes('b','',t)
const block=(...t)=>nodes('div','block',...t)
const stack=(...t)=>nodes('div','stack',...t)
const guide=(a,b)=>nodes('aside','',hl(a),p(b))
const link=(linktext,url)=>{
 const a=nodes('a','',linktext+' ↗')
 const u=new URL(url)
 if(u.protocol!=='https:')throw new Error('链接须为 HTTPS')
 a.href=u.href
 a.target='_blank'
 a.rel='noopener noreferrer'
 return a
}
const field=(label,element)=>nodes('label','',label,element)
function button(label,handler,style=''){
 const b=nodes('button',style,label)
 b.type='button'
 b.addEventListener('click',handler)
 return b
}
function select(id,values,init,handler){
 const s=nodes('select')
 s.id=id
 values.forEach(([value,title])=>s.append(new Option(title,String(value))))
 if(init!==undefined)s.value=String(init)
 if(s.selectedIndex===-1)s.selectedIndex=0
 if(handler)s.addEventListener('change',handler)
 return s
}
function heading(prefix,title,note){
 head.replaceChildren(nodes('p','eyebrow',prefix),nodes('h2','',title),p(note))
}
function rows(headers,entries){
 const mk=(tag,items)=>nodes('tr','',...items.map((t,i)=>{
   const n=nodes(i&&tag!=='th'?'td':'th','',String(t))
   if(n.tagName==='TH')n.scope=tag==='th'?'col':'row'
   return n
 }))
 return nodes('table','',nodes('thead','',mk('th',headers)),nodes('tbody','',...entries.map(l=>mk('td',l))))
}
function go(view,value){
 releaseImage()
 releaseImage=()=>{}
 const home=view==='book'
 tool.hidden=home
 book.hidden=!home
 document.querySelectorAll('nav button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===view)))
 filter.replaceChildren()
 result.replaceChildren()
 statusline.textContent=''
 if(home){
    const next=by('p'+Number(value))
    if(next){by('jump').value=next.id;next.scrollIntoView({block:'start'})}
    else{by('jump').value='p1';window.scrollTo(0,0)}
    return
 }
 const paint=({case:cases,dir:directions,quiz:quiz,paste:paste,city:city,meter:metering})[view]
 paint(value)
 window.scrollTo(0,0)
 tool.focus({preventScroll:true})
}
function goPath(key){const [k,a]=key.split('.');go(k,a)}
function cases(key){
 heading('实物对照　/　日本摄影','同一张照片，看两个位置','选一幅作品，比较实物在不同阶段的位置和颜色。30 组有前后顺序，另有一组灯景仅能比较左右。原作者的处理可能含局部调整。')
 const box=select('pair',db.cases.map(t=>[t.id,t.id+'　'+t.title]),key||'K03',change)
 const main=nodes('div','stack')
 filter.append(field('选作品',box),main)
 function change(){
    const v=db.cases.find(t=>t.id===box.value)
    const groups=Object.entries(v.regions),n=v.labels.length
    const opts=groups.map(([name])=>[name,name])
    const defaults={J04:['桌面','咖啡液面'],J01:['画面左颊','衬衫背光褶'],K08:['近鼻暗颊','靠耳亮颊'],K09:['近发面颊','胸前白衣'],K03:['耳前暗颊','迎光薄纱'],K01:['水面斜光','右下暗水'],K04:['刘海下的颊面','黑衣暗面'],K07:['城楼正面白墙','右上远空'],SN01:['面部小区含五官','脚前浅雪']}
    const [a,b]=defaults[v.id]||[opts[0][0],opts[1][0]]
    const start=select('area1',opts,a,()=>redraw(start,end))
    const end=select('area2',opts,b,()=>redraw(end,start))
    main.replaceChildren(nodes('div','duo',field('想改变的地方',start),field('再看一处',end)))
    function redraw(select1,select2){
       if(select1.value===select2.value)select2.value=opts.find(([u])=>u!==select1.value)[0]
       const chosen=[start.value,end.value]
       const series=chosen.map(k=>v.regions[k])
       const parts=v.labels.map((label,i)=>[v.orderKnown?'阶段 '+(i+1):label,...series.map(a=>fmt(a[i][0])),fmt(series[0][i][0]-series[1][i][0])])
       statusline.textContent=v.author+'　·　'+n+(v.orderKnown?' 个可测阶段':' 份画面，仅比较左右')
       const tones=series.map((ps,j)=>{
           const list=nodes('div')
           ps.forEach(pt=>{
             const bar=nodes('i')
             bar.style.background='rgb('+pt.slice(4).join(',')+')'
             list.append(bar)
           })
           const z=ps[0],last=ps[n-1],d=last[0]-z[0]
           const lo=last[2]-z[3],hi=last[3]-z[2]
           const r=lo>0||hi<0?'':'，范围含零'
           return nodes('div','sample',list,nodes('span','',hl(chosen[j]),'　亮度变化 '+delta(d)+'，移框范围 '+delta(lo)+' 到 '+delta(hi)+r+'。亮度跨度 '+fmt(z[1])+' → '+fmt(last[1])+'。'))
       })
       const stages=nodes('details','',nodes('summary','','原文步骤与核查说明'),
           stack(p(v.order),...v.labels.map((z,i)=>p(hl(String(i+1)+'　'),z)),...v.extra.map(z=>p(String(z))),line(v.limit)))
       const ab=[]
       if(v.orderKnown){
         function grade(d){return delta(d[0])+(d[1]>2||d[2]<-2?'':' ＊')}
         const tests=chosen.map(n=>v.ab[n])
         const info=tests.map((t,i)=>line(hl(chosen[i]),'　最少可比点 '+fmt(100*t[0])+'%'+(t.length>1?
           '。同明度时，黄蓝变化范围 '+delta(t[4][1])+' 到 '+delta(t[4][2])+'，红绿变化范围 '+delta(t[2][1])+' 到 '+delta(t[2][2])+'。':'。低于七成，跳过颜色方向比较。')))
         const cs=tests.map((s,i)=>[chosen[i],...(s.length>1?[grade(s[3]),grade(s[4]),grade(s[1]),grade(s[2])]:['—','—','—','—'])])
         ab.push(nodes('details','',nodes('summary','','如果明度相同，颜色仍然这样变吗？'),
            stack(p('仅比较起点和终点。看黄色或红色的变化是否可能仅随受光强弱出现。'),
            nodes('div','abrow',rows(['局部','黄蓝','同明度黄蓝','红绿','同明度红绿'],cs)),...info,
            line('黄蓝的正值偏黄，负值偏蓝。红绿的正值偏红，负值偏绿。＊ 表示移动取样框后，不能确认所有变化都超过 2，或方向有变。'),
            line('表中是 Lab 分量的平均变化。每组右列把符合条件的点换算到 L* 60 后再比较，是计算对照。避开接近通道上限、暗到不适合比较的点。数据不能换成软件色温或饱和度。'))))
       }
       result.replaceChildren(block(nodes('h3','',v.title),p(v.source),rows(['画面',...chosen,'前列减后列'],parts),
             ...tones,line('色条为公开画面中同一小块的平均色，从左到右。亮度范围为两端取样框略作移动后得到的差值范围。跨度为第 90 减第 10 百分位，不能当作锐度。'),
             guide('放回眼前的照片',v.check),...ab,stages,link('查看原文与配图',v.url)))
    }
    redraw(start,end)
 }
 change()
}
function evidence(id,direction){
 const q=db.byId[id]
 const label=q.refs[direction]||labels[q.kind]
 const items=[nodes('p','eyebrow',label+'　/　'+id),p(hl(q.scene)),p(q.setting)]
 if(q.note)items.push(line(q.note))
 items.push(nodes('div','row',...q.urls.map((u,i)=>link(q.urls.length>1?'来源 '+(i+1):'原文或录屏',u))))
 return block(...items)
}
function directions(key){
 heading('现场核对　/　43 项','查一个调节方向','同名的正向、负向和不同版本分开看。这里有 189 组公开对照，含 5 组核验。每张原片的选项和力度仍需单独判断。')
 const map=new Map(db.directions.map(d=>[d.key,d]))
 const active=map.get(key)||map.get('+亮度')
 const name=select('param',checks.keys.map(n=>[n,n]),active.key.slice(1),()=>show('+'))
 const opts=nodes('div','row')
 filter.append(stack(field('调节项目',name),opts))
 function show(sign){
    const get=s=>map.get(s+name.value)
    const entry=get(sign)||get('+')
    const oneWay=!get('-')
    opts.replaceChildren(...(oneWay?['+']:['+','-']).map(s=>{
       const b=button(s==='+'?oneWay?'增加强度':'往正向调':'往负向调',()=>show(s))
       b.setAttribute('aria-pressed',String(entry.key===s+name.value))
       return b
    }))
    const ids=entry.ids
    statusline.textContent='当前最好依据　'+entry.tier+'　·　'+ids.length+' 条关联记录'
    result.replaceChildren(guide('先看哪里',entry.watch+'。'+entry.guard+'。'),
          line('同一项有两档截图或录屏停留，只代表看见过这个方向。仅混合、仅拖动或起点不足时，不能独立归因。当前设备未逐项标定。'))
    if(!ids.length)result.append(nodes('p','note','还没找到可归到这个方向的单项画面。上方列的是风险检查。没有独立用途就先保留原值。'))
    for(const id of ids)result.append(evidence(id,entry.key))
 }
 show(active.key[0])
}
let held=''
function paste(){
 heading('单张参数　/　本地检查','先看有哪些重复动作','粘贴我给的美图参数正文。这里检查项目、方向和组合风险，不导入照片、不改数值，也不能预览美图的实际效果。')
 const text=nodes('textarea')
 text.rows=6
 text.id='params'
 text.autocomplete='off'
 text.spellcheck=false
 text.placeholder='一行一项，例如\n暗部 +8\n高光 -12'
 text.value=held
 text.maxLength=4600
 const check=button('查看要复核的地方',draw,'primary')
 const clear=button('清空',()=>{text.value='';held='';result.replaceChildren();statusline.textContent='已清空。';text.focus()})
 text.addEventListener('input',()=>{held=text.value;result.replaceChildren();statusline.textContent='内容已改动，请重新检查。'})
 filter.append(stack(field('只填参数，不含代码框和裁法',text),nodes('div','row',check,clear),
    line('每行用一个半角空格分隔名称和数值，正数带加号。可以只查几行。文本保留在本页内存，关闭即清除。')))
 function draw(){
   result.replaceChildren()
   held=text.value
   let q
   try{q=checks.parse(held.trim().replaceAll('−','-'))}
   catch(e){statusline.textContent=e.message+'。请核对美图项目名、符号和空格。';return}
   const a=checks.inspectEffects(q)
   statusline.textContent=a.items.length+' 个非零项　·　'+a.interactions.length+' 处合用提醒'
   if(!a.items.length){result.append(p('所列项目都为零。可以考虑保留光色，只看取景。'));return}
   if(a.interactions.length){
      const warns=stack(...a.interactions.map(obj=>p(hl(obj.names.join('、')),'　'+obj.reason)))
      result.append(block(nodes('h3','','组合里先查哪里'),warns))
   }
   for(const t of a.items){
      const key=(q[t.name]>0?'+':'-')+t.name
      const entry=db.directions.find(v=>v.key===key)
      result.append(block(p(hl(t.name+'　'+(q[t.name]>0?'+':'')+q[t.name]),'　'+entry.tier),
        p(t.watch+'。'+t.guard+'。'),nodes('div','row',button('查同方向记录',()=>go('dir',key)))))
   }
 }
 if(held.trim())draw()
}
function city(key){
 heading('旧实拍复盘　/　洛阳','同一地方换一种光','28 组现场观察，含白天、傍晚、夜景和多人合影。例子来自公开实拍，没用美图重修。外链打开原网页或配图。')
 const list=select('city',db.city.map((v,i)=>[i,v.site+' · '+v.title]),key||0,show)
 filter.append(field('选地点或问题',list))
 function show(){
    const item=db.city[Number(list.value)]
    statusline.textContent='第 '+(Number(list.value)+1)+' 组　·　'+item.examples.map(x=>x.time).join(' / ')
    result.replaceChildren(nodes('h3','',item.intent))
    for(const v of item.examples){
      result.append(block(nodes('p','eyebrow',v.time+'　/　'+v.role+'　/　'+v.id),p(hl(v.label)),
            p(v.light),p(v.advice),line(v.title+'　'+v.figure),
            nodes('div','row',link('看配图',v.image),link('查看出处',v.url))))
    }
    result.append(guide('取景',item.framing),p(hl('回退'),'　',item.stop))
 }
 show()
}
let quizFocus=0
const attempts=new Map()
function quiz(key){
 heading('逐张判断　/　'+db.quiz.length+' 题','先选最值得做的一步','每题只选一次也行。比较两种条件如何改变判断。选项是练习中的优先顺序，照片仍可能有其他合理处理。')
 if(key!==undefined)quizFocus=Number(key)
 const choice=select('question',db.quiz.map((q,i)=>[i,String(i+1).padStart(2,'0')+'　'+q[0]]),quizFocus,()=>{quizFocus=Number(choice.value);paint()})
 filter.append(field('换一道题',choice))
 function paint(){
    const [tag,question,a,b,c,note,correct,path,flip]=db.quiz[quizFocus]
    const picked=attempts.get(quizFocus)
    const tests=[a,b,c].map((label,i)=>{
      const item=button(String.fromCharCode(65+i)+'　'+label,()=>{attempts.set(quizFocus,i);paint();by('verdict').focus({preventScroll:true})},'chooser')
      if(picked!==undefined){
        item.disabled=true
        if(i===picked){item.classList.add('picked');item.append('　· 你的选择')}
        if(i===correct){item.classList.add('right');item.append('　· 建议优先')}
      }
      return item
    })
    statusline.textContent='已尝试 '+attempts.size+' / '+db.quiz.length
    const inner=stack(nodes('p','eyebrow',tag),nodes('h3','',question),...tests)
    result.replaceChildren(inner)
    if(picked!==undefined){
       const verdict=stack(guide(picked===correct?'值得先试':'先看另一个条件',note),p(hl('如果情况变了'),'　',flip))
       verdict.id='verdict'
       verdict.tabIndex=-1
       verdict.setAttribute('aria-live','polite')
       inner.append(verdict)
       const follow=button('看相关内容',()=>goPath(path))
       const retry=button('重试',()=>{attempts.delete(quizFocus);paint();result.querySelector('.chooser').focus()})
       const next=button(quizFocus+1<db.quiz.length?'下一题':'回到第一题',()=>go('quiz',String((quizFocus+1)%db.quiz.length)),'primary')
       inner.append(nodes('div','row',next,retry,follow))
    }
 }
 paint()
}
document.querySelectorAll('[data-view]').forEach(b=>b.addEventListener('click',()=>go(b.dataset.view)))
document.querySelectorAll('[data-open]').forEach(b=>b.addEventListener('click',()=>goPath(b.dataset.open)))
by('jump').addEventListener('change',e=>go('book',e.target.value.slice(1)))
by('up').addEventListener('click',()=>window.scrollTo(0,0))
window.addEventListener('scroll',()=>{
 by('up').hidden=window.scrollY<650
 if(!book.hidden){
    const selected=Array.from(book.querySelectorAll('.sheet')).filter(e=>e.getBoundingClientRect().top<innerHeight/2).pop()
    if(selected)by('jump').value=selected.id
 }
},{passive:true})
document.body.classList.add('ready')
let releaseImage=()=>{}
function metering(){
 heading('只读　/　同图比较','整张的光，落在哪一处','先选原片，再点画面上的实物。也可用尺寸和构图都一致的回图比较同一位置。不上传、不保存、不修改，离开本页签即清空。')
 const pick=nodes('input')
 pick.type='file'
 pick.id='localphoto'
 pick.accept='image/jpeg,image/png,image/webp'
 const release=button('移除照片',clear)
 filter.append(stack(field('选择本地 JPEG、PNG 或 WebP',pick),line('读数来自浏览器显示的 sRGB 预览，最长边 1,600 像素。请用普通 SDR 静态照片。HDR、透明、动图、色域转换和缩放都会影响判断。'),release))
 let version=0
 let drop=()=>{}
 function clear(){
    version++
    drop()
    drop=()=>{}
    pick.value=''
    result.replaceChildren()
    statusline.textContent='已清空。'
 }
 releaseImage=clear
 pick.addEventListener('change',async()=>{
   const file=pick.files[0]
   if(!file)return clear()
   version++
   const op=version
   drop()
   drop=()=>{}
   result.replaceChildren()
   statusline.textContent='正在本机读取显示预览…'
   let bitmap=null
   try{
     if(!pick.isConnected||!['image/jpeg','image/webp','image/png'].includes(file.type))
       throw Error('请选 JPEG、PNG 或 WebP 静态照片。')
     if(typeof createImageBitmap!=='function')throw Error('当前预览器不支持本机读图。可将此 HTML 文件交给完整浏览器打开。')
     if(file.size>64*1024*1024)throw Error('请使用 64 MiB 以内的普通预览，避免手机内存不足。')
     bitmap=await createImageBitmap(file)
     if(op!==version)return
     const factor=Math.min(1,1600/Math.max(bitmap.width,bitmap.height))
     const w=Math.max(1,Math.round(bitmap.width*factor)),h=Math.max(1,Math.round(bitmap.height*factor))
     if(Math.min(w,h)<12)throw Error('画面太窄，无法比较局部。')
     const cv=nodes('canvas')
     cv.width=w
     cv.height=h
     cv.id='localview'
     cv.setAttribute('role','img')
     cv.setAttribute('aria-label','本地照片。可点选观察区，也可在下方调整横纵位置。')
     const ctx=cv.getContext('2d',{colorSpace:'srgb',willReadFrequently:true})
     if(!ctx)throw Error('未能打开本地画布。')
     ctx.drawImage(bitmap,0,0,w,h)
     const rgba=ctx.getImageData(0,0,w,h)
     for(let i=3;i<rgba.data.length;i+=4)if(rgba.data[i]!==255)throw Error('含透明像素。请换普通不透明照片。')
     const src={data:rgba.data,profile:'srgb',info:{width:w,height:h,channels:4}}
     const summary=probe.sourceCard(src)
     drop=()=>{src.data.fill(0);cv.width=1;cv.height=1}
     statusline.textContent='本机预览 '+w+' × '+h+'　·　整图取样 '+summary.count.toLocaleString('zh-CN')+' 点'
     result.replaceChildren(nodes('div','stack',rows(['暗处 ¼','中间 ½','亮处 ¼'],[[fmt(summary.D),fmt(summary.M),fmt(summary.H)]]),
        line('第 5、50、95 百分位为 '+[summary.P05,summary.P50,summary.P95].map(fmt).join('、')+'。亮度 ≥245 的面积 '+summary.Y245+'%，任一通道 ≥250 的面积 '+summary.RGB250+'%。'),
        line('画面亮度以 0 至 255 估算。接近上限请看纹理。大片黑衣会拉低全图亮度，先看脸或白衣本来的光。')))
     const cleanup=placesOnPhoto(src,cv,bitmap.width,bitmap.height)
     drop=()=>{cleanup();src.data.fill(0);cv.width=1;cv.height=1}
   } catch(e) {
     if(op!==version)return
     statusline.textContent=e.name==='Error'?e.message:'这个浏览器没能解码所选文件，试试普通的 JPEG。'
     result.replaceChildren()
     drop()
     pick.value=''
   } finally {bitmap?.close()}
 })
}
function placesOnPhoto(src,cv,rawW,rawH){
 const {width:w,height:h}=src.info
 const roles=['想改善','同光参照','想保护'],tag=['①','②','③']
 const frame=nodes('div','pictureFrame',cv)
 const anchors=roles.map((label,i)=>{
   const m=nodes('div','marker',nodes('span','',String(i+1)))
   m.setAttribute('aria-hidden','true')
   frame.append(m)
   return m
 })
 const pts=[null,null,null]
 const choose=select('mark',roles.map((s,i)=>[i,tag[i]+' '+s]),0,redraw)
 const scale=select('side',[[2,'小框 · 短边 2%'],[5,'中框 · 短边 5%'],[10,'大框 · 短边 10%']],5,redraw)
 const report=stack()
 report.id='patches'
 report.setAttribute('aria-live','polite')
 function range(name){
    const s=nodes('input')
    s.id=name
    s.type='range'
    s.min=0
    s.max=1000
    s.value=500
    s.step=1
    s.addEventListener('input',()=>pick(Number(xx.value)/1000,Number(yy.value)/1000,false))
    return s
 }
 const xx=range('across'),yy=range('down')
 const where=nodes('details','',nodes('summary','','用滑杆移动当前取样框'),
    stack(field('横向位置，从左到右',xx),field('纵向位置，从上到下',yy),
     nodes('div','row',button('放在当前坐标',()=>pick(Number(xx.value)/1000,Number(yy.value)/1000,false)),
     button('清除当前框',()=>{pts[Number(choose.value)]=null;redraw()}))))
 const pair=comparisonControls(src,cv,rawW,rawH,redraw)
 result.append(stack(pair.box,nodes('div','duo',field('下一处',choose),field('范围',scale)),frame,
         line('依次轻点画面中的实物。三处都选好后，可在上方更换要移动的框。框贴近边缘时会向内移。未确认对齐前，下方只显示原片读数。'),pair.whole,report,where,
         guide('先看两组关系','面颊和白衣是否都在受光。白衣和亮天是否还分得开。若同一块皮肤含有眼镜或发丝，换小框再看。'),
         line('两条亮度读数相近时，纹理和色偏仍可能不同。百分位间距也受轮廓影响，不能当作清晰度。靠近上限的面积不等于损坏的面积。')))
 function pick(x,y,next){
    const i=Number(choose.value)
    pts[i]=[x,y]
    if(next&&pts.includes(null))choose.value=String(pts.indexOf(null))
    redraw()
 }
 cv.addEventListener('click',ev=>{
    const a=cv.getBoundingClientRect()
    pick((ev.clientX-a.left)/a.width,(ev.clientY-a.top)/a.height,true)
 })
 function redraw(){
    const ix=Number(choose.value)
    const active=pts[ix]||[.5,.5]
    xx.value=Math.round(active[0]*1000)
    yy.value=Math.round(active[1]*1000)
    const side=Math.max(4,Math.round(Math.min(w,h)*Number(scale.value)/100))
    const labs=[]
    const values=[]
    const colors=[]
    const afterValues=[],second=pair.second()
    for(let i=0;i<3;i++){
      const pt=pts[i],m=anchors[i]
      m.hidden=!pt
      if(!pt)continue
      m.classList.toggle('selected',ix===i)
      const l=Math.max(0,Math.min(w-side,Math.round(pt[0]*w-side/2)))
      const t=Math.max(0,Math.min(h-side,Math.round(pt[1]*h-side/2)))
      m.style.cssText='left:'+l/w*100+'%;top:'+t/h*100+'%;width:'+side/w*100+'%;height:'+side/h*100+'%'
      m.classList.toggle('low',t/h<.14)
      m.classList.toggle('onRight',l/w>.83)
      const q=probe.sourceCard(src,[l,t,l+side,t+side])
      labs.push([tag[i]+roles[i],fmt(q.mean),fmt(q.P10)+'–'+fmt(q.P90),fmt(q.RGB250)+'%'])
      values[i]=q.mean
      const swatch=nodes('i','swatch')
      swatch.style.background='rgb('+q.rgb.join(',')+')'
      if(second){
        const other=probe.sourceCard(second,[l,t,l+side,t+side])
        afterValues[i]=other.mean
        const spot=nodes('i','swatch')
        spot.style.background='rgb('+other.rgb.join(',')+')'
        colors.push(line(hl(tag[i]+' 平均色　'),swatch,q.rgb.map(fmt).join(' / '),'　→　',spot,other.rgb.map(fmt).join(' / ')),
          line('这一处中间 80%　'+fmt(q.P10)+'–'+fmt(q.P90)+' → '+fmt(other.P10)+'–'+fmt(other.P90)+'。通道 ≥250　'+fmt(q.RGB250)+'% → '+fmt(other.RGB250)+'%。'))
      }else{
        colors.push(line(swatch,tag[i]+' 平均 RGB　'+q.rgb.map(fmt).join(' / ')))
      }
    }
    if(!labs.length){report.replaceChildren(p('先选一处想改变的地方。'));return}
    if(second){
      const linked=[]
      const relation=[]
      for(const [i,j]of [[0,1],[1,2],[0,2]])if(pts[i]&&pts[j]){
        const x=values[i]-values[j],y=afterValues[i]-afterValues[j]
        relation.push([tag[i]+' − '+tag[j],delta(x),delta(y),delta(y-x)])
      }
      for(let i=0;i<3;i++)if(pts[i])linked.push([tag[i]+roles[i],fmt(values[i]),fmt(afterValues[i]),delta(afterValues[i]-values[i])])
      report.replaceChildren(hl('同一位置的亮度'),rows(['位置','原片','回图','变化'],linked))
      if(relation.length)report.append(hl('两处的亮度差'),rows(['哪两处','原片','回图','变化'],relation),
          line('差从 −20 到 −5，表示前者仍暗，两处更接近。两处的亮度都可能在变化。'))
      report.append(...colors)
      return
    }
    const gaps=[]
    for(const [i,j]of [[0,1],[1,2],[0,2]])if(pts[i]&&pts[j])gaps.push(tag[i]+' 减 '+tag[j]+' 为 '+delta(values[i]-values[j]))
    report.replaceChildren(rows(['位置','亮度','中间 80%','通道 ≥250'],labs),...colors)
    if(gaps.length)report.append(p('亮度差　'+gaps.join('，')+'。'))
 }
 redraw()
 return pair.clear
}
function comparisonControls(before,cv,rawW,rawH,redraw){
 const {width:w,height:h}=before.info
 const ctx=cv.getContext('2d')
 const shown=nodes('span','eyebrow','画面　原片')
 shown.id='visibleframe'
 const input=nodes('input')
 input.type='file'
 input.accept='image/jpeg,image/png,image/webp'
 input.id='secondphoto'
 const alert=line('')
 alert.id='secondmsg'
 alert.setAttribute('role','status')
 let after=null,stamp=0,seen=false,accepted=false,displayed=false,global=null
 function show(target){
   if(target&&!after)return
   const visible=target?after:before
   ctx.putImageData(new ImageData(visible.data,w,h),0,0)
   displayed=target
   seen=seen||target
   shown.textContent='画面　'+(displayed?'回图':'原片')
   cw.setAttribute('aria-pressed',String(displayed))
   cc.setAttribute('aria-pressed',String(!displayed))
   check.disabled=!seen
 }
 const cc=button('看原片',()=>show(false))
 const cw=button('看回图',()=>show(true))
 cw.id='viewsecond'
 cc.id='viewfirst'
 const check=button('两图实物对齐，比较读数',()=>{
   if(!seen||!after)return
   accepted=!accepted
   if(accepted&&!global)global=probe.pairedCard(before,after)
   check.setAttribute('aria-pressed',String(accepted))
   check.textContent=accepted?'取消对齐确认':'两图实物对齐，比较读数'
   render()
   redraw()
 })
 check.id='confirmalign'
 const reset=button('移除回图',()=>resetPair(false))
 reset.id='removesecond'
 const tools=stack(line('先切换两图。确认墙角、眼睛或衣纹在同一位置。若有裁切、角度变化或轻微错位，请只看单张。'),
      nodes('div','row',cc,cw,shown),nodes('div','row',check,reset))
 tools.hidden=true
 const whole=stack()
 whole.id='bothframes'
 const box=stack(field('可选　加入原尺寸、未裁切的同一张回图',input),alert,tools)
 function resetPair(keepInput,final=false){
   stamp++
   if(after){
     if(displayed&&!final)show(false)
     after.data.fill(0)
   }
   after=null
   if(!keepInput)input.value=''
   accepted=false
   global=null
   seen=false
   displayed=false
   check.disabled=true
   check.textContent='两图实物对齐，比较读数'
   check.setAttribute('aria-pressed','false')
   tools.hidden=true
   whole.replaceChildren()
   alert.textContent=''
   if(!final)redraw()
 }
 function render(){
    if(!accepted||!after){whole.replaceChildren();return}
    const {original:o,changed:c,delta:d,overall}=global
    whole.replaceChildren(hl('整张亮度变化　'+delta(overall)),
       rows(['原片分区','暗处 ¼','中间 ½','亮处 ¼'],[['同位置变化',...d.map(delta)]]),
       line('按原片划分三段，回图在相同位置取样。任一通道 ≥250 的面积从 '+o.RGB250+'% 到 '+c.RGB250+'%。'),
       line('取样变化不能换算为参数值。若两图没有严格对齐，读数可能来自不同物体。'))
 }
 input.addEventListener('change',async()=>{
    resetPair(true)
    const f=input.files[0],op=stamp
    if(!f)return
    let b
    try{
       if(!['image/jpeg','image/webp','image/png'].includes(f.type)||f.size>64*1024*1024)throw Error('请选择 64 MiB 以内的普通照片。')
       alert.textContent='正在读取第二张…'
       b=await createImageBitmap(f)
       if(stamp!==op||!input.isConnected)return
       if(rawW!==b.width||rawH!==b.height)throw Error('回图的像素尺寸或方向不同。请用原尺寸、未裁切的同一张。')
       const holder=nodes('canvas')
       holder.width=w
       holder.height=h
       const c=holder.getContext('2d',{colorSpace:'srgb',willReadFrequently:true})
       c.drawImage(b,0,0,w,h)
       const {data}=c.getImageData(0,0,w,h)
       holder.width=holder.height=1
       for(let i=3;i<data.length;i+=4)if(data[i]!==255)throw Error('回图有透明像素。请换普通不透明的照片。')
       after={profile:'srgb',info:before.info,data}
       tools.hidden=false
       show(false)
       alert.textContent='回图已读入。尺寸相同仍需目测对齐。'
    }catch(e){
       if(stamp===op){
          resetPair(false)
          alert.textContent=e.name==='Error'?e.message:'无法读取回图，请另选兼容的静态图。'
       }
    }finally{b?.close()}
 })
 return {box,whole,second:()=>accepted?after:null,clear:()=>resetPair(false,true)}
}
