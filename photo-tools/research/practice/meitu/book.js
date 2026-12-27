'use strict'
const groups={new:'新题 · 对原片',paired:'同题 · 对旧全局稿',reserve:'留出 · 对原美图流程',transfer:'补测 · 修订对旧全局稿'}
const names={W:'两票胜',L:'两票负',split:'分歧',T:'均平',R:'均不留',same:'像素相同',display:'显示相同'}
const voteNames={A:'左',B:'右',T:'难分',R:'均不留'}
function tidy(s){return s.normalize('NFKC').toLowerCase().trim()}
function fields(r){
 return (r.paste||'').split('\n').filter(row=>row&&!row.endsWith(' 0'))
}
function entries(data){
 return data.map(r=>{
   const used=fields(r),active=used.join(' ')
   return [r,tidy([r.id,r.kind,r.start,r.quote,r.other,...r.intentions,active,...r.note.flat(),
     r.post?.title,r.post?.note,r.post?.caution,
     ...r.positions.map(z=>z[3])].join(' ')),new Map(used.map(line=>line.split(' ')))]
 })
}
function selected(r,t){
 switch(t){
  case '':return true
  case 'unchanged':return ['same','display'].includes(r.comp)
  case 'neutral':return ['T','R'].includes(r.comp)
  case 'keep':return r.end==='原片'
  case 'change':return r.first!==r.end
  case 'note':return r.note.length>0||!!r.post
  case 'caution':return !!r.post?.caution
  case 'probe':return !!r.post?.readings.length
  case 'small':return !!r.post?.small.length
  case 'retain':return r.post?.step==='留'
  case 'reduce':return r.post?.step==='退'
  case 'compare':return r.post?.step==='查'
  default:return r.comp===t
 }
}
function search(entries,{words='',group='',kind='',what='',field=''}={}){
 const parts=tidy(words).split(/\s+/).filter(Boolean)
 const ids=parts.filter(x=>/^[mx][0-9]{3}$/.test(x)),terms=parts.filter(x=>!ids.includes(x))
 const rows=entries.filter(([r,content,sliders])=>(!field||sliders.has(field))&&(!group||r.g===group)&&(!kind||r.kind===kind)
   &&(!ids.length||ids.includes(tidy(r.id)))&&terms.every(x=>content.includes(x))&&selected(r,what)).map(z=>z[0])
 if(ids.length)rows.sort((a,b)=>ids.indexOf(tidy(a.id))-ids.indexOf(tidy(b.id)))
 return rows
}
function counts(rows,key){
 const list=rows.filter(r=>r.g===key)
 const n=list.length,w=list.filter(r=>r.comp==='W').length,l=list.filter(r=>r.comp==='L').length
 return {n,w,l,u:n-w-l}
}
function openReader(document,clipboard,initial=''){
 const el=id=>document.getElementById(id)
 const data=JSON.parse(el('data').textContent),items=entries(data)
 const states=[]
 let page=0,group=''
 const size=8
 function tag(name,text='',style=''){
   const t=document.createElement(name)
   if(text!=='')t.textContent=text
   if(style)t.className=style
   return t
 }
 function disclosure(what){
   const d=tag('details')
   d.append(tag('summary',what))
   return d
 }
 const sliders=new Map()
 for(const [, ,used]of items)for(const key of used.keys())sliders.set(key,(sliders.get(key)||0)+1)
 for(const [key]of [...sliders].sort((a,b)=>b[1]-a[1])){
   const opt=tag('option',key)
   opt.value=key
   el('field').append(opt)
 }
 for(const [key,name]of Object.entries(groups)){
   const {n,w,l,u}=counts(data,key)
   const b=tag('button','','score'),bar=tag('span','','bar'),good=tag('i'),bad=tag('b')
   good.style.width=(n?100*w/n:0)+'%'
   bad.style.width=(n?100*l/n:0)+'%'
   bar.setAttribute('aria-hidden','true')
   bar.append(good,bad)
   const totals=tag('small')
   for(const [num,label,style] of [[w,' 胜','win'],[l,' 负','lose'],[u,' 未分胜负','']])totals.append(tag('span',num+label,style))
   b.append(tag('strong',name),bar,totals)
   b.onclick=()=>{group=group===key?'':key;resetPage()}
   el('scores').append(b)
   states.push([key,b])
 }
 // The first confirmed win and loss in each section were fixed before judging.
 const examples=el('examples')
 function pairButton(nav,name,label,ids){
    const b=tag('button',name)
    b.setAttribute('aria-label',label+' '+ids)
    b.onclick=()=>{
       el('q').value=ids
       el('kind').value=el('what').value=el('field').value=group=''
       resetPage()
       el('totals').focus()
       el('totals').scrollIntoView({block:'start'})
    }
    nav.append(b)
 }
 const noted=data.filter(r=>r.g==='transfer'&&r.note.some(z=>z[0]==='旧稿对照'))
 for(const kind of ['人像','多场景','手机']){
    const pair=['W','L'].map(c=>noted.find(r=>r.kind===kind&&r.comp===c))
    if(!pair.every(Boolean))continue
    const ids=pair.map(r=>r.id).join(' ')
    pairButton(examples,kind,'查补测中一胜一负的两张'+kind+'题',ids)
 }
 if(!noted.length)examples.hidden=true
 const topics=el('topics')
 const postIds=new Set(data.filter(r=>r.post).map(r=>r.id))
 for(const [question,pair]of [
   ['偏亮','X148 X176'],['高光','X226 X235'],['逆光','X186 X262'],['分色','X003 X050']
 ]){
    if(pair.split(' ').every(id=>postIds.has(id)))pairButton(topics,question,'复看'+question,pair)
 }
 if(!postIds.size)topics.hidden=true

 function addPaste(box,r){
   if(!r.paste){
     box.append(tag('p','复选留原，未生成导入段落。','win'))
     return
   }
   const d=disclosure('查看这张的一段美图参数')
   const warning=r.comp==='W'?'此组两轮胜出，只适用于当时的原片。':
      r.comp==='L'?'这份稿在两轮验收中落败，仅供复查。':'这份稿未分出明确胜负，仅供比较。'
   const area=tag('textarea'),bar=tag('div','','tools'),button=tag('button','复制整段')
   area.readOnly=true;area.rows=8;area.spellcheck=false
   area.value=r.paste
   area.setAttribute('aria-label',r.id+' 复选稿完整参数')
   const status=tag('span','','hint')
   status.setAttribute('aria-live','polite')
   button.onclick=async()=>{
      try{
         if(!clipboard||!clipboard.writeText)throw Error('manual')
         await clipboard.writeText(r.paste)
         status.textContent='已复制 '+r.id+' 的完整参数'
      }catch{
         area.focus()
         area.select()
         area.setSelectionRange(0,area.value.length)
         status.textContent='已选中参数，请手动复制'
      }
   }
   bar.append(button,status)
   d.append(tag('p',warning,r.comp==='W'?'hint':'lose'),bar,area)
   box.append(d)
 }

 function levels(values){
   const table=tag('table')
   table.append(tag('caption','原片与三个模拟力度下的平均亮度'))
   const tr=tag('tr')
   for(const key of ['区域','原片','较弱','基准','较强']){
     const th=tag('th',key)
     th.setAttribute('scope','col')
     tr.append(th)
   }
   const head=tag('thead'),body=tag('tbody')
   head.append(tr)
   ;['目标','参照','保护'].forEach((key,i)=>{
     const line=tag('tr'),th=tag('th',key)
     th.setAttribute('scope','row')
     line.append(th)
     for(const row of values)line.append(tag('td',row[i].toFixed(1)))
     body.append(line)
   })
   table.append(head,body)
   return table
 }
 function addReview(box,r){
   const post=r.post
   if(!post)return
   const panel=tag('section','','recheck')
   panel.append(tag('h3','事后初看 · '+post.title),tag('p',post.note))
   if(post.caution){
      const p=tag('p','','correction')
      p.append(tag('b','核对后　'),tag('span',post.caution))
      panel.append(p)
   }
   box.append(panel)
   if(!post.readings.length)return
   const [weak,base,strong]=post.readings
   const head=['区域','较弱','基准','较强']
   const buildTable=(title,cols,body)=>{
     const table=tag('table','','probe')
     table.append(tag('caption',title))
     const line=tag('tr')
     for(const v of cols){
       const t=tag('th',v)
       t.setAttribute('scope','col')
       line.append(t)
     }
     const thead=tag('thead'),tbody=tag('tbody')
     thead.append(line)
     for(const [label,...values]of body){
        const tr=tag('tr'),th=tag('th',label)
        th.setAttribute('scope','row')
        tr.append(th)
        for(const v of values)tr.append(tag('td',String(v)))
        tbody.append(tr)
     }
     table.append(thead,tbody)
     return table
   }
   const details=disclosure('只撤初看标出的这一项，会变多少')
   details.append(tag('p','单独把该项归零，其他值不动。下表为归零后的读数减完整复选稿。正数表示更亮或明暗距更大。均为模拟，单位是 8 位编码级。','hint'))
   details.append(buildTable('同一项在三档模拟中的变化',head,
       ['目标亮度','目标明暗距','保护亮度','目标移动','保护移动']
       .map((name,i)=>[name,weak[i],base[i],strong[i]])))
   const [moving,,peak,three]=post.whole[1]
   const number=n=>n.toLocaleString('zh-CN')
   details.append(tag('p','基准档整图 '+number(post.pixels)+' 个像素，有 '+number(moving)+' 个改变，最大单通道差 '+peak+' 级，有 '+number(three)+' 个差值达到 3 级。'))
   details.append(tag('p','明暗距以原片的亮、暗两组像素为准。移动量取每个像素 RGB 三通道中最大绝对变化，再求区域平均。0.0 可能是舍入，破折号表示没有可比读数。3 级只用于计数。'+
      (post.overlap?'这张的目标和保护框有重叠。':'这张的目标和保护框没有重叠。'),'hint'))
   box.append(details)
   if(!post.small.length)return
   const delta=disclosure('有多项提亮时，每次只退一点')
   delta.append(tag('p','每行从同一份复选稿单独减一项，右侧数值为改后减改前。同样步数对亮度的影响可以不同。','hint'))
   delta.append(buildTable('只比较基准模拟',
     ['单项','从原值退到','目标亮度','目标明暗距','保护亮度'],
      post.small.map(([k,a,b,u,v,w])=>[k,a+' → '+b,u,v,w])))
   delta.append(tag('p','原值指本题复选记录。单项变化不能相加。这些数字用于复盘，不分次导入。','hint'))
   box.append(delta)
 }
 function result(r){
   const box=tag('article'),meta=tag('div','','meta')
   meta.append(tag('code',r.id),tag('span',r.kind),tag('span',groups[r.g]),
      tag('span',names[r.comp],'badge '+(r.comp==='W'?'win':r.comp==='L'?'lose':'')))
   box.append(meta,tag('h2',r.start),tag('span','作者初选 '+r.first+'　复选保留 '+r.end,'tone'))
   const active=el('field').value
   if(active){
      const setting=fields(r).find(x=>x.startsWith(active+' '))
      box.append(tag('p','本题复选值　'+setting,'both'))
   }
   for(const [name,s] of r.note){
     const row=tag('p','','both')
     row.append(tag('b',name+'　'),tag('span',s))
     box.append(row)
   }
   addReview(box,r)
   const why=disclosure('两种设想和换位评语')
   const options=tag('div','','actions')
   r.intentions.forEach((v,j)=>{
     const section=tag('div','','path')
     section.append(tag('b',j===0?'第一稿':'另一稿'),tag('p',v))
     options.append(section)
   })
   why.append(options,tag('h3','作者初选 '+r.chosen),tag('p','左至右　'+r.order,'hint'),tag('p',r.quote))
   why.append(tag('h3','同图对照'),tag('p',r.other,'both'))
   if(!r.positions.length)why.append(tag('p','两边画面相同，没有额外投票。'))
   for(const [i,[order,at,conf,reason]] of r.positions.entries()){
     why.append(tag('h3','第 '+(i+1)+' 轮，'+(['T','R'].includes(at)?'':'选')+voteNames[at]+'，把握'+conf),
       tag('p','左至右　'+order,'hint'),tag('p',reason))
   }
   why.append(tag('p','参考核查　'+r.ref,'hint'))
   box.append(why)
   if(r.steps.length){
     const ops=disclosure('复选稿的分组操作和回退测量')
     ops.append(levels(r.levels),tag('p','基准列是盲评使用的模拟稿。另两列只是假设变化，不能代表手机效果的上下限。','hint'))
     ops.append(tag('p','加入时看本步相对上一步，撤回时看最终稿单独关闭这一组后的变化。单位为 8 位编码值，破折号表示无可比分组。','hint'))
     for(const [i,[title,settings,focus,guard,off,spread,colour]]of r.steps.entries()){
        const b=tag('div','','path')
        b.append(tag('b',(i+1)+'　'+title),tag('p',settings),
          tag('p','加入后　目标亮度 '+focus+'，保护亮度 '+guard),
          tag('p','撤回后　目标亮度 '+off+'，目标明暗距 '+spread+'，保护区色彩跨度 '+colour))
        ops.append(b)
     }
     box.append(ops)
   }
   addPaste(box,r)
   return box
 }
 function draw(){
   const rows=search(items,{group,field:el('field').value,what:el('what').value,kind:el('kind').value,words:el('q').value})
   const total=rows.length,n=Math.ceil(total/size),offset=page*size
   const tiles=rows.slice(offset,offset+size).map(result)
   el('list').className=total===2?'duo':''
   el('found').textContent=total?'共 '+total+' 张　显示 '+(offset+1)+'–'+(offset+tiles.length):'没有匹配的记录'
   for(const [k,b] of states)b.setAttribute('aria-pressed',k===group?'true':'false')
   el('list').replaceChildren(...(tiles.length?tiles:[tag('p','可以改用画面里看得见的词，或清空筛选后直接输入题号。')]))
   el('prev').disabled=page===0
   el('next').disabled=page+1>=n
   el('pages').textContent=n?(page+1)+' / '+n:'0 / 0'
 }
 function resetPage(){page=0;draw()}
 function turn(d){page+=d;draw();el('totals').focus();el('totals').scrollIntoView({block:'start'})}
 el('prev').onclick=()=>{if(!el('prev').disabled)turn(-1)}
 el('next').onclick=()=>{if(!el('next').disabled)turn(1)}
 el('field').onchange=el('what').onchange=el('kind').onchange=el('q').oninput=resetPage
 el('reset').onclick=()=>{el('q').value=el('field').value=el('kind').value=el('what').value=group='';resetPage();el('q').focus()}
 if(/^#[mx][0-9]{3}$/i.test(initial))el('q').value=initial.slice(1)
 resetPage()
}
if(typeof document==='object')openReader(document,navigator.clipboard,location.hash)
if(typeof module==='object')module.exports={openReader,search,counts,entries}
