'use strict'
const test=require('node:test'),assert=require('node:assert/strict')
const path=require('node:path'),fs=require('node:fs')
const {format,parse}=require('../../../phone/meitu.cjs')
const {openReader,search,counts,entries}=require('./book.js')

function view(data,clipboard,hash){
 const els={}
 function node(tagName){
  return {children:[],style:{},tagName,value:'',textContent:'',append(...a){this.children.push(...a)},
    replaceChildren(...a){this.children=a},setAttribute(k,v){this[k]=v},focus(){this.focused=true},
    select(){this.selected=true},setSelectionRange(a,b){this.range=[a,b]},scrollIntoView(){}}
 }
 const doc={createElement:node,getElementById(id){return els[id]??=node(id)}}
 doc.getElementById('data').textContent=JSON.stringify(data)
 openReader(doc,clipboard,hash)
 return els
}
const data=Array.from({length:20},(_,j)=>({
  id:'M'+String(j+1).padStart(3,'0'),g:['new','paired','reserve'][j%3],kind:j%2?'手机':'多场景',
  comp:['W','L','T','R','split','same','display'][j%7],
  start:j%2?'白裙 逆光':'路边 树影',first:'另一稿',end:j?'第一稿':'原片',note:j?[]:[['勘误','树枝在左边']],
  intentions:['稳住树影','点亮枝头'],quote:'<h1>树影</h1>',order:'第一稿 · 原片 · 另一稿',chosen:'C',
  positions:[['第一稿 · 原片','A','高','树荫与影子']],steps:[],ref:'拦截',
  paste:j?format({亮度:j,'HSL-饱和度-紫色':-20}):null
}))

function find(node,tagName){
 return [node,...node.children.flatMap(n=>find(n,tagName))].filter(e=>e.tagName===tagName)
}
test('case filters can combine numbers or words, with zero omitted and opposite outcomes preserved',()=>{
 const db=entries(data)
 assert.equal(search(db,{words:'白裙 逆光',kind:'手机'}).length,10)
 assert.equal(search(db,{words:'饱和度-紫色'}).length,19)
 assert.equal(search(db,{words:'智能补光'}).length,0)
 assert.equal(search(db,{field:'HSL-饱和度-紫色'}).length,19)
 assert.equal(search(db,{field:'饱和度'}).length,0)
 assert.equal(search(db,{field:'亮度',what:'keep'}).length,0)
 assert.equal(search(db,{what:'keep'}).length,1)
 assert.equal(search(db,{what:'note'}).length,1)
 assert.equal(search(db,{what:'unchanged'}).length,5)
 assert.deepEqual(search(db,{words:'Ｍ００２ m001'}).map(z=>z.id),['M002','M001'])
 assert.deepEqual(search(db,{words:'m001',group:'reserve'}),[])
 for(const key of ['new','paired','reserve']){
   const {n,w,l,u}=counts(data,key)
   assert.equal(n,l+u+w)
 }
})
test('one-paste only, no hidden label, no reliance on clipboard permission',async()=>{
 let value=''
 const r=view(data,{async writeText(s){value=s}},'#M002')
 assert.equal(r.list.children.length,1)
 const area=find(r.list,'textarea')[0]
 assert(area.readOnly)
 assert.equal(area.value,data[1].paste)
 await find(r.list,'button')[0].onclick()
 assert.equal(value,data[1].paste)
 assert.equal(parse(value).亮度,1)
 const alt=view(data,undefined,'#m003')
 await find(alt.list,'button')[0].onclick()
 assert.deepEqual(find(alt.list,'textarea')[0].range,[0,data[2].paste.length])
 const original=view(data,undefined,'#m001')
 assert.equal(find(original.list,'textarea').length,0)
 assert.equal(find(original.list,'button').length,0)
})
test('pagination, clear, film selection and no results are accessible',()=>{
 const d=view(data)
 assert.equal(find(d.list,'article').length,8)
 assert(d.prev.disabled)
 d.next.onclick();d.next.onclick()
 assert.equal(find(d.list,'article').length,4)
 assert(d.next.disabled)
 d.prev.onclick()
 assert.equal(d.pages.textContent,'2 / 3')
 d.scores.children[1].onclick()
 assert.equal(find(d.list,'article').length,7)
 assert.equal(d.scores.children[1]['aria-pressed'],'true')
 d.q.value='M001'
 d.q.oninput()
 assert.equal(find(d.list,'article').length,0)
 d.reset.onclick()
 assert.equal(find(d.list,'article').length,8)
 assert.deepEqual(d.field.children.map(opt=>opt.value),['亮度','HSL-饱和度-紫色'])
 d.field.value='HSL-饱和度-紫色'
 d.field.onchange()
 assert.equal(find(d.list,'textarea').length,8)
 d.reset.onclick()
 assert.equal(d.field.value,'')
 d.what.value='keep'
 d.what.onchange()
 assert.equal(find(d.list,'article').length,1)
})
if(process.env.TOKI_MEITU_BOOK==='1')test('check the exact baked payload and every copyable recipe against the recorded result',()=>{
 const get=f=>fs.readFileSync(path.join(__dirname,f),'utf8')
 const js=get('book.js')
 const [before,after]=get('book-template.html').replace('%%APP%%',()=>js).split('%%DATA%%')
 const raw=get('meitu-book.html')
 assert(raw.startsWith(before)&&raw.endsWith(after))
 const inner=raw.slice(before.length,-after.length)
 assert(!/[<>]/.test(inner))
 const items=JSON.parse(inner)
 assert.equal(items.length,1200)
 assert(before.includes(items.length.toLocaleString('en-US')+' 张 · 离线研究'))
 const db=entries(items)
 const src=new Map()
 for(const prefix of ['','transfer/'])for(let i=1;i<=(prefix?25:50);i++) {
   const file=String(i).padStart(2,'0')+'.jsonl'
   const read=f=>get(prefix+f+'/'+file).trim().split('\n').map(t=>JSON.parse(t))
   const records=read('authors'),measures=read('measure')
   records.forEach((z,j)=>src.set(z.id,{a:z,ev:measures[j]}))
 }
 const picks=new Map(['decisions/c','decisions/d','transfer/decisions/c'].flatMap(z=>get(z+'.jsonl').trim().split('\n').map(s=>{const v=JSON.parse(s);return [v.id,v.Q]})))
 assert.equal(picks.size,1200)
 assert.equal(src.size,1200)
 assert.deepEqual(search(db,{words:'Ｘ０１０ ｍ０５０'}).map(v=>v.id),['X010','M050'])
 assert.equal(view(items,undefined,'#X010').list.children.length,1)
 for(const row of items){
    const k=picks.get(row.id),source=src.get(row.id)
    assert.equal(source.a.intent,row.start)
    if(k==='O'){
       assert.equal(row.paste,null)
       assert.equal(row.steps.length,0)
       assert.deepEqual(row.levels,[])
    }else{
       const measures=[source.ev.source,...['mild','base','strong'].map(z=>source.ev[k][z].areas)]
       assert.deepEqual(row.levels,measures.map(areas=>areas.map(a=>a[0])))
       assert(row.levels.every(set=>set.length===3&&set.every(x=>Number.isFinite(x)&&x>=0&&x<=255)))
       assert.equal(format(parse(row.paste)),row.paste)
       assert.equal(require('node:crypto').createHash('sha256').update(row.paste).digest('hex'),source.ev[k].text)
    }
 }
 for(const [g,k]of [['new','new-QO'],['paired','paired-QP'],['reserve','reserve-QB'],['transfer','x-QP']]){
   const {w,l,n}=counts(items,g)
   const saved=JSON.parse(get(g==='reserve'?'confirmation.json':g==='transfer'?'transfer/results.json':'results.json')).primary[k]
   assert.deepEqual([w,l,n],[saved.w,saved.l,saved.n])
 }
 const checks=get('transfer/review.jsonl').trimEnd().split('\n').map(x=>JSON.parse(x))
 const corrections=JSON.parse(get('transfer/cautions.json'))
 const records=get('transfer/probe.jsonl').trimEnd().split('\n').map(x=>JSON.parse(x))
 const recorded=new Map(records.map(x=>[x.id,x]))
 const decline=new Map(get('transfer/small-step.jsonl').trimEnd().split('\n').map(x=>{const q=JSON.parse(x);return [q.id,q]}))
 assert.equal(checks.length,300)
 assert(items.slice(0,900).every(r=>!r.post))
 assert.equal(search(db,{group:'transfer',what:'note'}).length,300)
 assert.equal(items.filter(r=>r.note.some(x=>x[0]==='旧稿对照')).length,6)
 for(const [flag,count] of Object.entries({retain:60,reduce:78,compare:148,caution:31,probe:286,small:161})){
    const keep=search(db,{what:flag})
    assert.equal(keep.length,count)
    assert(keep.every(r=>r.g==='transfer'))
 }
 for(const [j,r] of items.slice(900).entries()){
    const ref=checks[j],{post}=r
    assert.equal(ref.id,r.id)
    assert.equal(post.step,ref.step)
    assert.equal(post.note,ref.note)
    assert.equal(post.caution,corrections[r.id]||'')
    if(!r.paste){
       assert.equal(post.step,'原')
       assert.deepEqual([post.readings,post.whole,post.small],[[],[],[]])
       continue
    }
    assert.equal(parse(r.paste)[ref.field],ref.value)
    assert(post.title.endsWith(ref.field+' '+(ref.value>0?'+':'')+ref.value))
    assert(post.readings.length===3&&post.readings.every(v=>v.length===5))
    assert.deepEqual(post.whole,['mild','base','strong'].map(k=>recorded.get(r.id)[k].whole))
    assert.equal(post.pixels,src.get(r.id).ev[picks.get(r.id)].base.all.n)
    const smaller=decline.get(r.id)
    assert.equal(post.small.length,smaller?.fields.length||0)
    for(const [i,[field,from,to]]of post.small.entries()){
       assert.equal(field,smaller.fields[i])
       assert.equal(from,parse(r.paste)[field])
       assert.equal(from-to,smaller.step)
    }
 }
 const menu=view(items)
 const shots=find(menu.topics,'button')
 assert.deepEqual(shots.map(x=>x.textContent),['偏亮','高光','逆光','分色'])
 shots[0].onclick()
 assert.deepEqual(find(menu.list,'code').map(x=>x.textContent),['X148','X176'])
 assert.equal(find(menu.list,'textarea').length,2)
 assert.equal(find(menu.list,'table').length,6)
 assert.equal(find(menu.list,'p').filter(x=>x.className==='correction').length,2)
 for(const area of find(menu.list,'textarea'))assert.equal(format(parse(area.value)),area.value)
 assert.equal(search(db,{words:'白包细带',what:'caution'})[0].id,'X185')
 assert.equal(search(db,{words:'X148',what:'small',field:'暗部'}).length,1)
 const demo=view(items)
 const pairs=find(demo.examples,'button')
 const kinds=['人像','多场景','手机']
 for(const kind of kinds){
    const chosen=['W','L'].map(c=>items.find(v=>v.g==='transfer'&&v.kind===kind&&v.comp===c))
    const action=pairs.find(b=>b.textContent===kind)
    if(!chosen.every(Boolean)){assert.equal(action,undefined);continue}
    assert(action)
    demo.field.value='对比度'
    demo.kind.value='人像'
    demo.what.value='split'
    action.onclick()
    assert.equal(demo.list.className,'duo')
    assert.equal(demo.q.value,chosen.map(x=>x.id).join(' '))
    assert.deepEqual(find(demo.list,'code').map(s=>s.textContent),chosen.map(x=>x.id))
    assert.equal(demo.field.value+demo.kind.value+demo.what.value,'')
 }
 const d=view(items,undefined,'#M012')
 assert.equal(find(d.list,'button').length,0)
 assert.equal(search(db,{words:'M102'})[0].comp,'L')
 assert.equal(search(db,{words:'M039'})[0].comp,'W')
})
