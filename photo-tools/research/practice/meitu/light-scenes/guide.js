// Local UI. Only explicit links can open a public page.
;(() => {
  const $=id=>document.getElementById(id)
  const e=x=>String(x??'').replace(/[&<>"']/g,s=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[s]))
  const url=(u,label='原文')=>u.startsWith('https://')
    ? '<a href="'+e(u)+'" target="_blank" rel="noopener noreferrer">'+e(label)+' ↗</a>':''
  const num=(n,d=1)=>Number(n.toFixed(d)).toString().replace('-','−')
  const sign=(n,d=1)=>(Number(n.toFixed(d))>0?'+':'')+num(n,d)
  const range=(a,d=2)=>a.map(n=>num(n,d)).join(' 至 ')
  const note=(s,cls='dim')=>'<p class="'+cls+'">'+e(s)+'</p>'
  const label=(s,kind='')=>'<span class="label '+kind+'">'+e(s)+'</span>'
  const sw=rgb=>'<i aria-hidden="true" class="sw" style="background:rgb('+rgb.map(x=>Number(x.toFixed(0))).join(',')+')"></i>'
  const btn=(t,data,attr='jump',cls='')=>'<button type="button" class="'+cls+'" data-'+attr+'="'+e(data)+'">'+e(t)+'</button>'
  const opts=(list,sel)=>list.map(x=>{
    const [k,t]=Array.isArray(x)?x:[x,x]
    return '<option value="'+e(k)+'"'+(String(k)===String(sel)?' selected':'')+'>'+e(t)+'</option>'
  }).join('')
  const select=(id,t,list,sel,cls='')=>'<label class="'+cls+'">'+e(t)+'<select id="'+id+'">'+opts(list,sel)+'</select></label>'
  const search=(id,t,s,p)=>'<label class="wide">'+e(t)+'<input id="'+id+'" type="search" placeholder="'+e(p)+'" value="'+e(s)+'"></label>'
  const fold=(t,s)=>'<details><summary>'+e(t)+'</summary>'+s+'</details>'
  const grid=(header,rows)=>'<table><thead><tr>'+header.map(t=>'<th scope="col">'+e(t)+'</th>').join('')+'</tr></thead><tbody>'+
    rows.map(row=>'<tr><th scope="row">'+row[0]+'</th>'+row.slice(1).map(t=>'<td>'+t+'</td>').join('')+'</tr>').join('')+'</tbody></table>'
  const names=['平均亮度 Y′','明暗跨度','相邻像素亮差','相距六像素亮差','通道差','任一通道接近上限','三通道接近白色','三通道接近黑色']
  const units=['RGB 编码值的加权平均，范围为 0 至 255。','第 90 与第 10 百分位之差。边线和杂物也会改变跨度。',
    '水平、垂直相邻点的亮差。不能据此断定细节增加。','横竖相隔六像素的亮差，同时受轮廓和明暗影响。','各像素中最大与最小通道之差再平均，不能当成饱和度滑块。',
    '至少一个通道 ≥250 的面积比例。','三个通道都 ≥250 的面积比例。','三个通道都 ≤5 的面积比例。']
  const metric=(k)=>select('metric','观察指标',names.map((n,i)=>[i,n]),k)
  const levels={direct:'同项截图',context:'有前提',mixed:'混合调整',held:'终点停留',cut:'拖动切出',short:'短停留',null:'核验'}
  const byID=Object.fromEntries(db.catalog.map(r=>[r.id,r]))
  const directionNames=Object.keys(db.directions)
  const pretty=k=>k.slice(1).replaceAll('-',' · ')+(k.startsWith('+')?' ＋':' −')
  const keys=Object.keys(db.videos)
  const shortTitle={hat:'草帽人像',flower:'蓝紫花束',sunset:'日落城景',blossom:'手边粉花',duo:'双人白裙'}
  const top=(tag,t,s)=>{
    $('top').innerHTML=note(tag,'kicker')+'<h2 tabindex="-1">'+e(t)+'</h2>'+note(s,'')
  }
  const results=html=>{$('results').innerHTML=html}
  const meta=t=>{$('meta').textContent=t}
  const controls=html=>{$('controls').innerHTML=html}
  const change=(id,fn,ev='change')=>$(id).addEventListener(ev,event=>fn(event.currentTarget.value))
  let now='home', returnPage=null, oldTop=0
  let dir='+HSL-明度-红色',filter='',phrase='',searchAll=false
  let video='hat',step=2,ix=-1,met=0,ref='start'
  let pair='J08',group='',place='',m=0
  let query='雨夜便装人像',time='',role='',series='',weather='',page=0
  const unique=a=>[...new Set(a)]

  function ledger() {
    top('43 个字段 · 76 个方向','这项调节有多大把握','34 个方向有同项截图或选定停留，29 个仍待核，另外 13 个受前序、对象稀少或样本限制。能输入一项，不等于看清了它的独立效果。')
    const ranks=unique(directionNames.map(k=>db.directions[k][0]))
    const choices=directionNames.filter(k=>!filter||db.directions[k][0]===filter)
    if(!choices.includes(dir))dir=choices[0]
    controls(select('level','按证据筛选',[['','全部方向'],...ranks.map(t=>[t,t+' · '+directionNames.filter(k=>db.directions[k][0]===t).length])],filter)+
      select('direction','参数与方向',choices.map(k=>[k,pretty(k)]),dir)+
      '<div class="shortcuts wide">'+btn('当前方向','one','scope',searchAll?'':'current')+btn('全部 180 条','all','scope',searchAll?'current':'')+'</div>'+
      search('phrase','在记录里筛选',phrase,'如 玫瑰、逆光、V-hat-2'))
    change('direction',v=>{dir=v;phrase='';searchAll=false;ledger()})
    change('level',v=>{filter=v;phrase='';searchAll=false;ledger()})
    change('phrase',v=>{phrase=v;draw()},'input')
    function draw(){
      const [grade,...refs]=db.directions[dir]
      const words=phrase.trim().toLowerCase().split(/\s+/).filter(Boolean)
      const pool=searchAll?db.catalog:refs.map(x=>byID[x])
      const matches=pool.filter(r=>words.every(w=>[r.id,r.scene,r.control,r.note,levels[r.kind],r.setting].join(' ').toLowerCase().includes(w)))
      meta((searchAll?'全表含核验':pretty(dir)+' · '+grade)+'　'+matches.length+' / '+pool.length+' 条')
      const mismatch = !searchAll && grade==='待核'
      const opposite=(dir.startsWith('-')?'+':'-')+dir.slice(1)
      let html=searchAll?note('同一篇可有多个步骤，重复测量不另算独立图。数字只用来定位教程。'):
        (mismatch?note('目前没有可归入这个方向的画面对照。不要按相反方向镜像推算，也不要用相近名称的工具替代。','hint'):
        note('每条分别标出证据类型。拖动经过某一侧后可能又滑回另一侧。请核对前序。教程刻度不作导入建议。'))+
        (db.directions[opposite]?'<div class="shortcuts">'+btn('查看另一侧 '+pretty(opposite),'c:'+opposite)+'</div>':'')
      if(!matches.length&&words.length)html+=note('这次没有找到，请清空文字或改查全部记录。','hint')
      for(const r of matches) {
        const held=r.kind==='held'||r.kind==='direct'
        const videoRow=r.id.startsWith('V-')
        const action=videoRow?r.id.split('-').slice(1):[]
        const partial=!searchAll&&!r.tags.includes(dir)
        const windowList=videoRow?db.videos[action[0]].windows.filter(w=>w.step===+action[1]):[]
        const target=partial?windowList.findIndex(w=>w.kind!=='base'&&Math.sign(w.value)===(dir[0]==='-'?-1:1)):windowList.length-1
        const supported=target>0
        const badge=r.narrow?'目标稀少':searchAll?(r.refs[r.tags[0]]||levels[r.kind]):r.refs[dir]
        const name=e(r.id)+'　'+e(r.control)+'　'+label(badge,held&&!partial&&!r.narrow?'good':'')
        let help=''
        if(partial)help=note(supported?'所查方向在中间停留过。下方显示教程终点，按钮打开所查方向的中途读数。':'只在拖动途中经过这个方向，缺少可比较的停留读数。下方终点在另一侧。','hint')
        if(r.narrow)help=note('受影响的颜色在原图中较少，注意取样范围。','hint')
        html+='<article class="readcard"><h3>'+name+'</h3>'+note(r.scene,'')+note(r.setting,'myval')+help+note(r.note,'')+
        '<div class="source">'+r.urls.map((u,i)=>url(u,r.urls.length>1?'来源 '+(i+1):'查看教程')).join('　')+'</div>'+
        (supported?'<div class="shortcuts">'+btn(partial?'查看中途 '+sign(windowList[target].value,0)+' →':'看分区读数 →','v:'+action.join(':')+':'+target)+'</div>':'')+'</article>'
      }
      results(html)
    }
    draw()
  }

  function compare(a,b,i,k,limit){
    const gap=+Math.max(b.low[i][k]-a.high[i][k],a.low[i][k]-b.high[i][k]).toFixed(4)
    if(gap<=0)return '区间相交'
    if(gap<=limit)return '未超波动'
    if(Math.min(a.frames.length,b.frames.length)<3)return '短窗口'
    return '本次可分'
  }
  const dial=(p,w)=>p.control==='智能补光'?(w.value===0?'关':'第二档'):sign(w.value,0)
  function videoView() {
    const v=db.videos[video]
    const steps=unique(v.windows.map(w=>w.step))
    if(!steps.includes(step))step=steps[0]
    const p=v.steps[step-1], w=v.windows.filter(t=>t.step===step)
    if(ix<1||ix>=w.length)ix=w.length-1
    if(ix<2)ref='start'
    const show=w=>dial(p,w)+'　帧 '+w.frames[0]+'–'+w.frames.at(-1)
    top('5 段演示 · 42 个可查步骤','同一张图里，哪里先变了','每次只比同一项。前序保留在两端。42 步里可读到 68 段非零停留，另两个切出步骤见查参数。')
    controls(select('clip','选教程',keys.map(k=>[k,shortTitle[k]]),video)+
      select('step','操作顺序',steps.map(n=>[n,'第 '+n+' 步 · '+v.steps[n-1].control]),step)+
      select('ending','选择读数',w.slice(1).map((t,j)=>[j+1,show(t)]),ix)+
      select('reference','与哪一段比',[['start','该步起点 '+dial(p,w[0])],...(ix>1?[['prev','上一段 '+dial(p,w[ix-1])]]:[])],ref)+
      metric(met)+'<div class="shortcuts" style="align-items:end">'+btn('看明暗','0','metric')+btn('看跨度','1','metric')+'</div>')
    change('clip',s=>{video=s;ix=-1;step=0;videoView()})
    change('step',s=>{step=+s;ix=-1;videoView()})
    change('ending',s=>{ix=+s;videoView()})
    change('reference',s=>{ref=s;videoView()})
    change('metric',s=>{met=+s;videoView()})
    const a=ref==='prev'?w[ix-1]:w[0], b=w[ix],k=met
    const crossed=v.keys.filter(f=>f>a.frames[0]&&f<=b.frames.at(-1))
    const prec=k===2||k===3?4:2
    const f=x=>num(x,prec)+(k>=5?'%':'')
    const state=v.regions.map((r,i)=>compare(a,b,i,k,v.limits[i][k]))
    meta(shortTitle[video]+' · '+p.control+'　'+dial(p,a)+' → '+dial(p,b)+'　'+state.filter(x=>x==='本次可分').length+' / '+state.length+' 处可分')
    let html=note(v.scene,'')+note('前序　'+(p.prior.map(t=>t.replace('智能补光 2','智能补光 第二档')).join('、')||'教程未列出更多前序。'))+
      note((ix<w.length-1?'整步记录，含后续动作　':'本步原记录　')+p.note,'take')+
      (ix<w.length-1?note('当前查看中途位置。以下读数只比较选中的两段。','hint'):'')+
      note(show(a)+'　→　'+show(b))+
      (crossed.length?note('录屏的关键帧 '+crossed.join('、')+' 落在比较跨度内。纹理变化也可能来自压缩与预览延迟。','hint'):'')+
      (video==='sunset'&&step===7?note('本片远雾在另一次滑杆同值时也有微小亮差变化。只保留雾变暗的观察，细节是否增加仍不确定。','hint'):'')+
      (video==='flower'&&step===5?note('末尾 +55 停留太短，仅比较能确认的中间段。','hint'):'')+
      '<h3>'+e(names[k])+'</h3>'+note(units[k])
    for(let i=0;i<v.regions.length;i++){
      const name=v.regionNotes[v.regions[i]]
      const fmt=t=>range([t.low[i][k],t.high[i][k]],prec)
      const status=label(state[i],state[i]==='本次可分'?'good':'')
      html+='<div class="ranges"><span>'+status+'</span><strong>'+f(a.middle[i][k])+' → '+f(b.middle[i][k])+'</strong><div>'+e(name)+'</div>'+
        '<div class="dim">'+fmt(a)+'　→　'+fmt(b)+'<br>本片同处参考波动 '+num(v.limits[i][k],4)+'</div></div>'
    }
    html+=fold('怎样判断可分',note('读数用多帧中心值，范围包含时间和取样框移动。两个范围有交集，或间隔未超过同片同位置的参考波动，都保留不确定。任一端少于三帧也单列。')+
      note('把滑杆数字相同时跨关键帧的额外波动也算入。可分仅限本次样本，不能证明因果、肉眼能看见或成片更好看。')+
      note('本次抽样帧号　'+a.frames.join('、')+' 与 '+b.frames.join('、'))+note(v.basis))+
      '<div class="source">'+url(v.url,v.title)+'</div>'
    results( progress(v,k)+html )
    connect(v,k)
  }


  function plot(frame){
    const a=frame.id, [W,H]=frame.size
    const items=Object.entries(db.boxes[a])
    const tags=items.map(([name],i)=>btn(name,a+'-'+i,'pin',i===0?'current':'')).join('')
    const marks=items.map(([name,[x,y,r,b]],i)=>{
      const c=db.field[a][name].rgb.map(n=>Math.round(n)).join(',')
      return '<i class="'+(i===0?'focus':'')+'" style="left:'+100*x/W+'%;top:'+100*y/H+'%;width:'+100*(r-x)/W+'%;height:'+100*(b-y)/H+'%;background:rgb('+c+')"></i>'
    }).join('')
    return '<div class="map" id="map'+a+'">'+note('选一个部位，红框标出它在原图中的位置。底图只画三分线与取样均色，点原文可核对实景。')+
      '<div class="shortcuts">'+tags+'</div>'+
      '<div class="chart" aria-hidden="true" style="aspect-ratio:'+W+'/'+H+';width:min(100%,'+Math.min(410,276*W/H)+'px)">'+marks+'</div>'+
      '<div class="pinread" aria-live="polite">'+pinInfo(a,0)+'</div></div>'
  }

  function pinInfo(a,i) {
    const [name]=Object.keys(db.boxes[a]).slice(i,i+1),q=db.field[a][name]
    const fmt=n=>num(n,1)+'%'
    return e(name)+'　'+sw(q.rgb)+q.rgb.map(c=>num(c,0)).join(' / ')+
      '<br>较暗、中间、较亮　'+q.p10_50_90.map(n=>num(n,1)).join(' / ')+
      '<br>任一通道近上限 '+fmt(q.brightChannelPct)+'　近白 '+fmt(q.nearWhitePct)
  }

  function pin(selection) {
    const [a,n]=selection.split('-'),i=+n,container=$('map'+a)
    container.querySelectorAll('[data-pin]').forEach((b,j)=>{b.classList.toggle('current',j===i);b.setAttribute('aria-pressed',String(i===j))})
    container.querySelectorAll('.chart i').forEach((b,j)=>b.classList.toggle('focus',j===i))
    container.querySelector('.pinread').innerHTML=pinInfo(a,i)
  }

  const preset={hat:[1,3],flower:[7,2],blossom:[1,5],duo:[0,4],sunset:[1,3]}
  function pathTable(v,k,pos) {
    const f=x=>num(x,k===2||k===3?3:1)+(k>4?'%':'')
    const rows=v.steps.map((p,j)=>{
      const w=v.windows.filter(x=>x.step===j+1)
      const a=w[0],b=w.find(x=>x.kind==='end'||x.kind==='endFull')
      const name=(j+1)+'　'+e(p.control)+(b?'<br>'+dial(p,b):'')
      if(!b)return [name,'结束段过短','跳过']
      return [name,...pos.map(i=>{
        const state=compare(a,b,i,k,v.limits[i][k])
        return '<b>'+f(a.middle[i][k])+' →</b><b>'+f(b.middle[i][k])+'</b><small class="'+(state==='本次可分'?'good':'')+'">'+state+'</small>'
      })]
    })
    return grid(['步骤','甲','乙'],rows)
  }

  function progress(v,k) {
    const regions=v.regions.map((r,i)=>[i,v.regionNotes[r].split('，')[0]])
    const pos=preset[video]
    return '<details class="trendgroup"><summary>并排追踪两处 · '+e(names[k])+'</summary>'+
      note('同一行从本步起点读到选定终点，随上方指标切换。步骤之间可能有未显示的动作或延迟，不能把变化直接相加。')+
      select('partA','甲',regions,pos[0])+select('partB','乙',regions,pos[1])+
      '<div id="trend">'+pathTable(v,k,pos)+'</div>'+
      note('逐步观察保留前序，不能推断两项交换次序的效果。短窗口、压缩与平移限制同下。')+'</details>'
  }
  function connect(v,k) {
    const pair=(s,which)=>{
      const pos=preset[video],old=pos[which]
      pos[which]=+s
      if(pos[0]===pos[1]){pos[1-which]=old;$(which?'partA':'partB').value=String(old)}
      $('trend').innerHTML=pathTable(v,k,pos)
    }
    change('partA',s=>pair(s,0));change('partB',s=>pair(s,1))
  }

  function japan() {
    top('日本摄影师 · 14 组同图前后','作者在画面里保留了什么','先看作者希望读者注意哪里，再比同一处的光线。只有夕阳和甲板两组有分段读数。多种软件的组合处理无法换成美图配方。')
    const p=db.pairs.find(q=>q.id===pair)
    const paths=db.stages.filter(q=>q.case===pair)
    const path=paths.find(q=>q.id===group)
    if(!path)group=''
    let local=''
    if(path) {
      const places=Object.keys(path.series[0].readings)
      if(!places.includes(place))place=places.includes('公路暗面')?'公路暗面':places.includes('左边蓝衣')?'左边蓝衣':places[0]
      local=select('spot','观察位置',places,place)+metric(m)
    }
    controls(select('pair','题材',db.pairs.map(q=>[q.id,q.id+'　'+q.short.name]),p.id,paths.length?'':'wide')+
      (paths.length?select('segment','查看过程',[['','起图与成片'],...paths.map(q=>[q.id,q.title])],group):'')+
      '<div class="shortcuts wide">'+['J01','J08','J09','J11','J12','J14'].map(id=>btn(db.pairs.find(q=>q.id===id).short.name,'j:'+id,'jump',id===pair?'current':'')).join('')+'</div>'+local)
    change('pair',v=>{pair=v;group='';japan()})
    if(paths.length)change('segment',v=>{group=v;place='';japan()})
    if(path) {
      change('spot',v=>{place=v;japan()})
      change('metric',v=>{m=+v;japan()})
    }
    meta(p.id+' · '+p.author+' · '+p.title+'　'+(path?path.series.length+' 个阶段':p.order))
    let html=note(p.source,'')+note(p.short.use,'take')
    if(!path) {
      html+=note(p.short.evidence,'')+note(p.limit,'hint')+
        '<h3>同一处的起图与成片</h3>'+note('色块是取样框的平均 RGB。亮度变化范围来自两端独立移动取样框，跨零时保留不确定。跨度只报原位置。')
      for (const [name,[u,v]] of Object.entries(p.readings.regions)) {
        const delta=p.readings.deltaY[name]
        const unknown=delta[0]<=0&&delta[1]>=0
        const width=q=>num(q.p10_50_90[2]-q.p10_50_90[0])
        html+='<div class="ranges"><span>'+e(name)+'</span><strong>'+sw(u.rgb)+num(u.y,2)+' → '+sw(v.rgb)+num(v.y,2)+'</strong>'+
          '<div>'+label(unknown?'方向未定':delta[0]>0?'较亮':'较暗',unknown?'attn':'good')+
          '　亮度差 '+delta.map(x=>sign(x,3)).join(' 至 ')+'</div><div class="dim">明暗跨度 '+width(u)+' → '+width(v)+'　·　近白 '+num(u.nearWhitePct)+'% → '+num(v.nearWhitePct)+'%</div></div>'
      }
    } else {
      const k=m, d=k===2||k===3?3:1
      html+=note(pair==='J09'?'裁前和裁后分别定位，不把两段接缝当成调色效果。':'甲板全景和局部放大分开读取。白鞋框很小，前两步的跨度移框后有重叠。','hint')+
        '<h3>'+e(place)+' · '+e(names[k])+'</h3>'+note(units[k])+
        grid(['作者的阶段','读数','轻移范围'],path.series.map(t=>{
          const r=t.readings[place]
          return [sw(r.rgb)+e(t.label),num(r.middle[k],d)+(k>=5?'%':''),range([r.low[k],r.high[k]],d)]
        }))+note('色块为该区域的均色。若两步范围交叠，单看原位不能确定变化。')
      for(const t of path.series) html+='<h4>'+e(t.label)+'</h4>'+note(t.note,'')
    }
    html+=fold('查看取舍和边界',note(p.check,'')+note(p.limit))+'<div class="source">'+url(p.url,p.author+' 的原文')+'</div>'
    results(html)
  }

  function field() {
    top('93 张公开成片 · 628 个区域','从相似光线开始找','单人、双人和多人归入人像。背影、剪影和纪实另列。雨景也包含雨后与雨具线索。现场读数用来找观察位置，无法反推软件参数。')
    const plus=(all,terms)=>[['',all],...terms]
    controls(search('query','搜场景或编号，可用空格组合',query,'例　雨夜便装人像、猫、F08')+
      '<div class="shortcuts wide">'+['全部','夜晚便装双人','雨夜便装人像','白天人像','白衣','窗边','水族馆','餐食','猫'].map(t=>btn(t,t==='全部'?'':t,'scene',(!query&&t==='全部')||t===query?'current':'')).join('')+'</div>'+
      select('time','时间或空间',plus('全部时段',lightStudy.times),time)+
      select('role','人物',plus('全部人物类型',['人像',...lightStudy.roles]),role)+
      select('series','题材',plus('全部题材',unique(db.frames.map(q=>q.series))),series)+
      select('weather','天气线索',plus('全部天气',unique(db.frames.map(q=>q.weather))),weather))
    change('query',s=>{query=s;page=0;renderField()},'input')
    for(const id of ['time','role','series','weather'])change(id,()=>{
      time=$('time').value;role=$('role').value;series=$('series').value;weather=$('weather').value
      page=0;renderField()
    })
    renderField()
  }

  function renderField(){
    const all=lightStudy.search(db.frames,query,{role,time,series,weather})
    const pages=Math.ceil(all.length/10)
    if(page>=pages)page=0
    document.querySelectorAll('[data-scene]').forEach(x=>x.classList.toggle('current',x.dataset.scene===query&&!time&&!role&&!series&&!weather))
    meta('找到 '+all.length+' 张'+(pages?'　·　第 '+(page+1)+' / '+pages+' 页':''))
    let out=all.length?'':note('此组合没有记录。清空关键词或减少筛选项。','hint')+btn('查看全部','','scene')
    for (const a of all.slice(page*10,page*10+10)) {
      const rows=Object.entries(db.field[a.id]).map(([name,t])=>[sw(t.rgb)+e(name),num(t.y),range(t.yAtOnePixel,1),num(t.nearWhitePct)+'%'])
      out+='<article class="readcard"><h3>'+e(a.id+'　'+a.site)+'</h3>'+
        note([a.time,a.role,a.weather,a.wear].filter(x=>x&&x!=='未标').join(' · '))+note(a.observation,'')+note(a.check,'take')+
        fold('光线与取景',note(a.light,'')+note(a.framing,'')+note(a.limit))+
        fold('在原图中定位取样处',plot(a))+
        fold('看 '+rows.length+' 处均色与亮度',grid(['位置','亮度','移框范围','近白'],rows)+
          note('色块取框内 RGB 平均值。亮度为 Y′，轻移范围沿两轴各一像素。近白是三个通道都 ≥250 的面积比例。'))+
        '<div class="source">'+url(a.url,a.title)+'<br>'+e([a.author,a.figure].filter(Boolean).join(' · '))+'</div></article>'
    }
    if(pages>1)out+='<div class="pager"><button type="button" data-page="-1" '+(!page?'disabled':'')+'>上一页</button><span>'+(page+1)+' / '+pages+'</span><button type="button" data-page="1" '+(page===pages-1?'disabled':'')+'>下一页</button></div>'
    results(out)
  }

  const render={ctrl:ledger,video:videoView,pair:japan,field}
  function changeView(which) {
    if(now==='home'&&which!=='home')oldTop=scrollY
    now=which
    document.querySelectorAll('nav button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===now)))
    $('tools').hidden=now==='home'
    $('home').hidden=now!=='home'
    if(now==='home'){
      if(returnPage)$(returnPage).scrollIntoView()
      else window.scrollTo(0,oldTop)
      returnPage=null
      return
    }
    render[which]()
    window.scrollTo(0,0)
  }
  function setScene(value) {
    query=value;role=time=series=weather='';page=0
    changeView('field')
  }
  function jump(target) {
    const [key,s,t,pick]=target.split(':')
    if(key==='f')setScene(s)
    if(key==='c'){dir=s;filter=phrase='';searchAll=false;changeView('ctrl')}
    if(key==='v'){video=s;step=t==='last'?db.videos[s].windows.at(-1).step:+t;ix=pick?+pick:-1;met=0;ref='start';changeView('video')}
    if(key==='j'){pair=s;group='';changeView('pair')}
  }
  document.addEventListener('click',event=>{
    const b=event.target.closest('button')
    if(!b||b.disabled)return
    const data=b.dataset
    if(b.id==='up'){window.scrollTo(0,0);return}
    if(data.view) {
      if(now===data.view){window.scrollTo(0,0);return}
      changeView(data.view)
    }
    if(data.jump){if(now==='home')returnPage=b.closest('article').id;jump(data.jump)}
    if(data.scope){searchAll=data.scope==='all';phrase='';ledger()}
    if(data.pin)pin(data.pin)
    if(data.scene!==undefined)setScene(data.scene)
    if(data.metric!==undefined){met=+data.metric;videoView()}
    if(data.page){page+=+data.page;renderField();$('meta').scrollIntoView()}
  })
  window.addEventListener('scroll',()=>{$('up').hidden=scrollY<880},{passive:true})
  window.addEventListener('hashchange',()=>{if(location.hash.match(/^#p\d\d$/)&&now!=='home'){returnPage=location.hash.slice(1);changeView('home')}})
  document.body.classList.add('ready')
})()
