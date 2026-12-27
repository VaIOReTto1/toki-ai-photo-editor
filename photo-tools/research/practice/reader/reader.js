'use strict'
const el=id=>document.getElementById(id)
const records=JSON.parse(el('records').textContent)
const fields={topic:'全部题材',verdict:'全部结果',tag:'全部环节'}
const names={all:'全部记录',base:'练前胜出',own:'练后胜出',new:'首批盲测',follow:'精简追测'}
const added=records.some(r=>r.kind==='follow')
if(!added)delete names.follow
const hasGlobal=records.some(r=>r.kind==='global')
if(hasGlobal)names.global='同题选底稿'
const text={
  global:'G 题固定原片 O 和两稿 A、B。自己回看及双人复选都与初选比较。共用底稿时也共用局部处理。先看底稿验收，再看成片验收。开合下方各栏可查原话和参数。',
  base:'旧两轮都选练前稿。复看隐藏稿名，与专家 C 稿的对照仅在揭晓后补记。',
  own:'旧两轮都选练后稿。这些相反案例用来判断同一种操作在什么条件下有效。',
  new:'两轮一致才记胜负。第三轮和四次多稿排序只供查因。下方的评语按每轮实际位置保留，字母只对该轮有效。',
  follow:'单独比较精简稿与现行稿，候选数量上限相同。第二轮逐题左右对调。第三轮仅供参照。题材沿用抽样标签，画面问题为揭晓后补记。',
  all:'旧两轮一致选练前或练后的题，另有首批盲测（T）'+(added?'和独立追测（R）':'')+(hasGlobal?'，以及独立的同题选底稿试验（G）':'')+'。各批比较条件不同，结果分开看。'
}
const norm=s=>s.toLowerCase().normalize('NFKC')
const items=records.map(r=>[r,norm(JSON.stringify(r))])
const isKey=w=>/^(?:[a-z]+\d+\.\d+|[trg]\d{3}|a\d{4}|\d+_\d+|(?:(?:train|val|test)\/)?img_\d+)$/i.test(w)
function matches(r,content,w){
  if(!isKey(w))return content.includes(w)
  return norm(r.key).split(' · ').some(k=>k===w||['train/','val/','test/'].some(prefix=>k===prefix+w))
}
let group='all', page=0
const size=8
function tag(name,s,cls) {
  const n=document.createElement(name)
  if(s!=null)n.textContent=s
  if(cls)n.className=cls
  return n
}
function card(r) {
  const box=tag('article')
  const selection=r.kind==='global'
  const trial=r.kind==='new'||r.kind==='follow'
  const meta=tag('div',null,'metadata')
  meta.append(tag('code',r.key),tag('span',r.topic),tag('strong',r.outcome))
  const tags=tag('div',null,'tags')
  for(const t of r.tags)tags.append(tag('span',t))
  const lesson=tag('p',null,'lesson')
  lesson.append(tag('b',r.kind==='new'?'漏选检查':r.kind==='follow'?'第二轮意见':selection?'成片验收':'下次试法'),document.createTextNode(r.lesson))
  box.append(meta,tag('h2',r.title,(trial||selection)?'long':''),tags,
             tag('p',(trial?'第一轮意见　':'')+r.summary),lesson)
  for(const [title,values]of r.sections){
    const d=tag('details'),body=tag('dl')
    for(const [k,v] of values)body.append(tag('dt',k),tag('dd',v))
    d.append(tag('summary',title),body)
    box.append(d)
  }
  return box
}
function filtered(){
  const words=norm(el('q').value.trim()).split(/\s+/).filter(Boolean)
  const ids=words.filter(isKey),terms=words.filter(w=>!isKey(w))
  const topic=el('topic').value,outcome=el('verdict').value,topicTag=el('tag').value
  const found=items.filter(([r,content])=>(group==='all'||r.kind===group)&&(!topic||r.topic===topic)
    &&(!outcome||r.outcome===outcome)&&(!topicTag||r.tags.includes(topicTag))&&terms.every(w=>matches(r,content,w)))
  if(!ids.length)return found
  return found.map(pair=>[pair,ids.findIndex(k=>matches(pair[0],pair[1],k))])
    .filter(([,index])=>index>=0).sort((a,b)=>a[1]-b[1]).map(([pair])=>pair)
}
function render(reset=true){
  if(reset)page=0
  const data=filtered(), n=data.length
  const count=Math.ceil(n/size)
  page=Math.max(0,Math.min(page,count-1))
  const start=page*size
  const out=el('results')
  out.replaceChildren()
  if(n){
    for(const [r]of data.slice(start,start+size))out.append(card(r))
  }else out.append(tag('p','当前条件下没有记录。可切换到全部记录，或清除部分条件。','empty'))
  el('status').textContent=n?'共 '+n+' 条 · 正在看 '+(start+1)+'–'+Math.min(n,start+size):'0 条'
  el('position').textContent=n?'第 '+(page+1)+' / '+count+' 页':'未找到结果'
  el('prev').disabled=page===0
  el('next').disabled=page+1>=count
}
function update(){
  const rows=records.filter(r=>group==='all'||r.kind===group)
  for(const b of el('tabs').children)b.setAttribute('aria-pressed',String(group===b.dataset.id))
  for(const [k,caption] of Object.entries(fields)){
    const values=rows.flatMap(r=>k==='tag'?r.tags:[k==='topic'?r.topic:r.outcome])
    const menu=el(k),init=tag('option',caption)
    init.value=''
    menu.replaceChildren(init)
    for(const v of [...new Set(values)].sort((a,b)=>a.localeCompare(b,'zh-CN')))menu.append(tag('option',v))
  }
  el('hint').textContent=text[group]
  render()
}
for(const [k,v] of Object.entries(names)){
  const n=records.filter(r=>k==='all'||r.kind===k).length
  const b=tag('button',v)
  b.dataset.id=k
  b.append(tag('span',String(n)))
  b.onclick=()=>{group=k;update()}
  el('tabs').append(b)
}
for(const f of Object.keys(fields))el(f).onchange=()=>render()
el('q').oninput=()=>render()
el('reset').onclick=()=>{el('q').value='';group='all';update();el('q').focus()}
for(const [k,v]of [['prev',-1],['next',1]])el(k).onclick=()=>{
  page+=v
  render(false)
  el('status').scrollIntoView({block:'start'})
}
const initial=location.hash.slice(1)
if(Object.hasOwn(names,initial))group=initial
else if(initial){
  try {
    const query=decodeURIComponent(initial).normalize('NFKC').trim()
    if(query.split(/\s+/).every(isKey))el('q').value=query
  } catch { /* Ignore malformed fragments. */ }
}
update()
