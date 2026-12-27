'use strict'
function normalized(x){return x.normalize('NFKC').toLowerCase().trim()}
function fields(r){return r.new.used.map(v=>v.split(' ')[0])}
function matches(r,status){
 switch(status){
 case '':return true
 case 'W':case 'L':case 'split':return r.main===status
 case 'retained':return r.new.pick==='O'
 case 'loss':return r.original==='L'
 case 'local':return Boolean(r.zone)
 case 'revisit':return Boolean(r.review)
 default:return false
 }
}
function prepare(rows){
 return rows.map(r=>[r,normalized(JSON.stringify(r)),new Set(fields(r))])
}
function filter(data,{term='',source='',outcome='',control='',rollback=''}={}){
 const query=normalized(term).split(/\s+/).filter(Boolean)
 const ids=new Set(query.filter(x=>/^l\d{3}$/.test(x)))
 return data.filter(([r,x,f])=>(!ids.size||ids.has(normalized(r.id)))&&(!source||source===r.group)&&matches(r,outcome)&&
   (!control||f.has(control))&&(!rollback||rollback===r.learning?.group)&&query.every(s=>ids.has(s)||x.includes(s))).map(([r])=>r)
}
function render(doc){
 const el=k=>doc.getElementById(k)
 const data=JSON.parse(el('study').textContent)
 const {charts,rows,notes}=data
 const node=(n,label='',cls='')=>{
   const e=doc.createElement(n)
   e.textContent=label
   if(cls)e.className=cls
   return e
 }
 const opt=(k,label)=>{
    const e=node('option',label);e.value=k;return e
 }
 const button=(text,fn)=>{
    const k=node('button',text);k.type='button';k.addEventListener('click',fn);return k
 }
 const text=(k,t)=>el(k).textContent=t
 const label=v=>v===0?'0':v>0?'+'+v:String(v)
 const rgb=v=>'rgb('+v.map(Math.round).join(',')+')'
 const showColour=v=>v.map(x=>Number(x).toFixed(1)).join(' · ')
 let active=charts.patches.findIndex(q=>q.id==='N128')
 function choose(i){active=i;swatch()}
 const tiles=charts.patches.map(({id,rgb:v},i)=>{
    const b=button('',()=>choose(i))
    b.title=id+' · '+v.join(' / ')
    b.setAttribute('aria-label',b.title)
    b.style.backgroundColor=rgb(v)
    el('swatches').append(b)
    return b
 })
 for(const [id,t] of Object.entries(charts.options))el('setting').append(opt(id,t.name))
 for(const [id,t]of [['N64','深灰'],['N128','中灰'],['N192','浅灰'],['MH0','红'],['MH180','青'],['MH30','橙'],['MH330','红邻色 330°']]){
   el('tones').append(button(t,()=>choose(charts.patches.findIndex(q=>q.id===id))))
 }
 function swatch(){
    const z=charts.options[el('setting').value],s=z.model[el('model').value]
    const r=charts.patches[active]
    text('swatch-name',r.id+(r.anchor?' · 用于对齐':' · 用于检验'))
    tiles.forEach((e,i)=>e.setAttribute('aria-pressed',String(i===active)))
    const box=el('bars');box.replaceChildren()
    const form=q=>Object.entries(q).map(([k,v])=>k+' '+label(v)).join('、')
    const panel=[['输入',r.rgb],['Adobe 实测',z.actual[active]],['模拟照写',s.copy.rgb[active]],['模拟单点对齐',s.adjusted.rgb[active]]]
    const joint=el('setting').value==='together'?charts.stack[active]:null
    if(joint)panel.splice(2,0,['单项变化相加',joint.added])
    text('joint',joint?'六项的通道变化分别与原图比较，再加到原图并限幅。与一起调的最大通道差为 '+Math.max(...joint.diff).toFixed(1)+' 级。'+(joint.inside?'这里各格中心均未触及黑白极限。':'部分读数或预测触及黑白极限。'):'')
    for(const [title,c]of panel){
      const part=node('div'),line=node('div','','row')
      line.append(node('strong',title),node('span',showColour(c),'num note'))
      const block=node('div','','swatch')
      block.style.backgroundColor=rgb(c)
      part.append(line,block);box.append(part)
    }
    text('operation','测试设置为'+z.note+'。')
    el('adjacent').hidden=el('setting').value!=='red'
    if(!el('adjacent').hidden){
      const delta=rgb=>{
        const span=v=>Math.max(...v)-Math.min(...v)
        const y=([u,v,w])=>.2126*u+.7152*v+.0722*w
        const fmt=n=>{const value=Number(n.toFixed(2));return value>0?'+'+value:String(value)}
        return '通道跨度 '+fmt(span(rgb)-span(r.rgb))+'，亮度 '+fmt(y(rgb)-y(r.rgb))
      }
      text('adjacent','与输入相比，Adobe 实测'+delta(z.actual[active])+'。模拟照写'+delta(s.copy.rgb[active])+
        '。跨度按最大通道减最小通道计算。本地近似让 30° 橙块不受红色项影响，实测中橙块也跟着变。没有美图实机数据。')
    }else text('adjacent','')
    const lim=charts.bounds[el('setting').value]?.[el('model').value]
    el('bound-test').hidden=!lim
    if(lim){
       const probe=lim.single.length===3?'深灰 64、中灰 128、浅灰 192':'中亮度红色和青色'
       text('bound-text',z.name+'。单独看'+probe+'，分别有 '+lim.single.map(t=>t.at2).join('、')+
         ' 个可选值。要求同一个值兼顾这几块，还剩 '+lim.together.at2+' 个。把差得最多的一处尽量拉近，仍差 '+
         lim.together.min.toFixed(2)+' 级。考虑所有 72 块时，这个最小误差是 '+lim.entire.min.toFixed(2)+' 级。')
    }else text('bound-text','')
    text('residual',z.control?'两种模拟均保留原数值，Adobe 零调整像素与输入逐字节一致。':
       '其余 67 个色块的平均通道绝对差，照写为 '+s.copy.mae.toFixed(2)+'，单点对齐后为 '+s.adjusted.mae.toFixed(2)+'。')
    text('dose',z.control?'基础对照，无调节。':'模拟照写用'+form(s.copy.settings)+'。单点对齐用'+form(s.adjusted.settings)+'。')
 }
 for(const k of ['setting','model'])el(k).addEventListener('change',swatch)
 swatch()
 // A pair of real measured gray patches. Independent of the approximation controls.
 const ladder=charts.whites
 function pair(){
   const k=+el('range').value
   const j=+el('greys').value
   const list=ladder.groups[k]
   const [a,b]=ladder.values[k]
   text('two-steps','曝光 +'+a+'，高光 '+b+'。两步版本把上一步实际保存的 PNG 当作下一次输入。')
   const box=el('readings')
   box.replaceChildren()
   const titles=['原始输入','只调曝光','只调高光','两项一起','曝光后再压高光','压高光后再曝光']
   for(const [i,id]of ['chart',...list].entries()){
     const spec=ladder.series[id],left=spec.grey[j],right=spec.grey[j+1]
     const area=node('div','','tone')
     const line=node('div','','row')
     line.append(node('strong',titles[i]),node('small',left.toFixed(1)+' / '+right.toFixed(1),'num'))
     const strip=node('div','','step')
     for(const value of [left,right]){
       const s=node('span')
       s.style.backgroundColor=rgb([value,value,value])
       strip.append(s)
     }
     const merged=ladder.samples[j]>=spec.from
     area.append(line,strip,node('small',merged?'两块中心均为纯白':'中心平均值相差 '+Math.abs(right-left).toFixed(2)+' 级',merged?'alert':'note'))
     box.append(area)
   }
   const joint=ladder.series[list[2]],rev=ladder.series[list[4]]
   text('two-summary','一起调时，从 '+joint.from+' 起连续 '+joint.total+' 块灰阶中心都为纯白。先压高光再加曝光，纯白从 '+rev.from+' 起。36 个彩色块中，至少有一个通道整块触顶的数量分别是 '+joint.colors+' 和 '+rev.colors+'。')
 }
 for(const [j,x]of ladder.samples.entries()){
   if(j+1<ladder.samples.length)el('greys').append(opt(j,x+' 与 '+ladder.samples[j+1]))
 }
 function locate(){el('greys').value=String(ladder.samples.indexOf(el('range').value==='0'?192:248));pair()}
 el('range').addEventListener('change',locate)
 el('greys').addEventListener('change',pair)
 locate()
 text('finding',notes.finding);text('scope',notes.scope);text('caution',notes.caution)
 for(const [title,val,foot] of notes.stats){
   const tile=node('div','','number')
   tile.append(node('small',title),node('strong',val),node('small',foot))
   el('stats').append(tile)
 }

 const groups={portrait:'人像',mobile:'手机',scene:'多场景'}
 const outcome={W:'胜',L:'负',same:'相同',display:'显示相同',T:'均平',R:'均弃',split:'分歧'}
 const picks={O:'原片',M:'第一稿',N:'第二稿'}
 const index=prepare(rows),size=6
 let page=0
 const keys=['term','source','outcome','control','rollback']
 const groupsChecked={light:'基础明暗',assist:'辅助光',colour:'全局颜色',hsl:'单色 HSL',split:'分离色调',finish:'细节和边缘'}
 for(const [k,title]of Object.entries(groupsChecked)){
   const used=rows.filter(r=>r.learning?.group===k).length
   if(used)el('rollback').append(opt(k,title+' ('+used+')'))
 }
 const counts=new Map()
 for(const r of rows)for(const f of fields(r))counts.set(f,1+(counts.get(f)||0))
 for(const [k,n]of [...counts].sort((a,b)=>b[1]-a[1])){
   el('control').append(opt(k,k+' ('+n+')'))
 }
 function clear(){keys.forEach(k=>el(k).value='');page=0}
 for(const [name,ids]of notes.examples){
    el('quick').append(button(name,()=>{clear();el('term').value=ids.join(' ');draw()}))
 }
 function section(card,title,body){
   const area=node('details')
   area.append(node('summary',title))
   body(area)
   card.append(area)
 }
 function vote(card,arm,title){
   section(card,title+' · '+picks[arm.pick],box=>{
      box.append(node('p',arm.intent))
      for(const [i,record]of arm.drafts.entries()){
        box.append(node('strong',['第一稿','第二稿'][i]),node('p',record[0]),node('p',record[1],'note'))
      }
      box.append(node('p',arm.decision))
      for(const v of arm.review)box.append(node('p',v,'note'))
   })
 }
 function article(r){
   const card=node('article'),head=node('h3')
   head.append(node('code',r.id,'solid'),node('span',groups[r.group]+' · '+r.category))
   card.append(head,node('p','新对旧 '+outcome[r.main]+'　新对原片 '+outcome[r.original]+'　旧对原片 '+outcome[r.prior],'note'))
   card.append(node('p',r.new.intent))
   card.append(node('p','新选'+picks[r.new.pick]+'，旧选'+picks[r.old.pick]+'。','solid'))
   if(r.review)card.append(node('p',r.review,'hint'))
   if(r.zone)card.append(node('p',r.zone,'note'))
   if(r.new.used.length){
      card.append(node('p',r.new.used.join('、'),'note'))
      section(card,'新稿 · 一次导入文字',box=>{
         const t=node('textarea')
         t.readOnly=true;t.rows=9;t.value=r.paste
         t.setAttribute('aria-label',r.id+' 的一整段美图参数')
         const pick=button('选中整段',()=>{t.focus();t.select()})
         box.append(node('p','仅供本题对照。请勿直接套用其他照片。','note'),t,pick)
      })
   }else card.append(node('p','新流程保留原片，无需导入。','note'))
   if(r.learning)section(card,'撤回检查 · '+groupsChecked[r.learning.group]+' · 变化'+r.learning.clarity,b=>{
     b.append(node('p',r.learning.title,'solid'))
     for(const v of r.learning.body)b.append(node('p',v))
   })
   vote(card,r.new,'新流程');vote(card,r.old,'旧流程')
   section(card,'两轮验收',b=>{
     for(const v of r.votes)b.append(node('p',v))
   })
   section(card,'参考对照与亮度代价',b=>{
     for(const v of r.info)b.append(node('p',v))
   })
   return card
 }
 function draw(){
   const s=Object.fromEntries(keys.map(k=>[k,el(k).value]))
   const selected=filter(index,s)
   const total=selected.length
   const n=Math.ceil(total/size)
   page=Math.max(0,Math.min(page,n-1))
   el('cards').replaceChildren(...selected.slice(page*size,(page+1)*size).map(article))
   text('notice',total?'找到 '+total+' 张，当前显示第 '+(page*size+1)+' 至 '+Math.min(total,(page+1)*size)+' 张。':'没有相符的记录。可减少筛选条件。')
   text('page',total?(page+1)+' / '+n:'0 / 0')
   el('prev').disabled=page===0
   el('next').disabled=page+1>=n
 }
 function turn(d){page+=d;draw();el('notice').focus();el('notice').scrollIntoView({block:'start'})}
 for(const k of keys)el(k).addEventListener(k==='term'?'input':'change',()=>{page=0;draw()})
 el('prev').addEventListener('click',()=>turn(-1))
 el('next').addEventListener('click',()=>turn(1))
 el('clear').addEventListener('click',()=>{clear();draw()})
 draw()
}
if(typeof module!=='undefined')module.exports={prepare,fields,matches,filter,render}
else render(document)
