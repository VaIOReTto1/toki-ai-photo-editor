'use strict'
// One-at-a-time diagnostics for locked examples and ALL losses to an original.
// No feedback into selection. When O is retained, only a rejected first draft is examined.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {lines,pad,table,loadCache}=require('./stock.cjs')
const {isolate}=require('./evidence.cjs')
const {stages}=require('../../../phone/meitu-preview.cjs')
const {fromCode}=require('../../../phone/meitu.cjs')
function picks(catalog=table()){
 const first=['M012','M102','M270','M039','M427','M439']
 const contest=lines('comparisons/k')
 const chosen=new Set(first)
 const pairs=new Set()
 const loss=new Set()
 for(const x of [...lines('comparisons/j'),...contest]){
   if(['new-QO','reserve-QO'].includes(x.test)&&x.result==='L'){chosen.add(x.id);loss.add(x.id)}
 }
 const sorted=catalog.slice().sort((a,b)=>a.id.localeCompare(b.id))
 const head=contest.filter(r=>r.test==='reserve-QB')
 assert.equal(head.length,300)
 for(const group of ['portrait','scene','mobile'])for(const result of ['W','L']){
    const r=sorted.find(a=>a.group===group&&head.some(p=>p.id===a.id&&p.result===result))
    if(r){chosen.add(r.id);pairs.add(r.id)}
 }
 const votes=Object.fromEntries(['c','d','e'].map(k=>[k,new Map(lines('decisions/'+k).map(x=>[x.id,x.Q]))]))
 const tasks=[]
 for(const id of [...chosen].sort()){
   const row=catalog.find(x=>x.id===id)
   const {cell}=row
   for(const phase of (cell<26?['c']:pairs.has(id)?['d','e']:['d'])){
     const Q=votes[phase].get(id)
     assert(['M','N','O'].includes(Q))
     if(loss.has(id)&&phase!=='e')assert.notEqual(Q,'O')
     const src=(phase==='e'?'control/':'')
     const rec=folder=>lines(src+folder+'/'+pad(cell)).find(v=>v.id===id)
     tasks.push({row,phase,loss:loss.has(id),pair:pairs.has(id),first:first.includes(id),Q,key:Q==='O'?'M':Q,
        a:rec('authors'),ev:rec('measure')})
   }
 }
 return tasks
}
function check(t,e){
 const {row,a,ev,key,phase}=t
 assert.equal(e.phase,phase)
 assert.equal(e.id,row.id)
 assert.equal(e.source,row.pixels)
 assert.equal(e.key,key)
 assert.equal(e.pixels,ev[key].base.pixels)
 assert.deepEqual(e.areas,ev.source)
 const input=fromCode(a.options[key].code)
 const fields=Object.entries(stages).flatMap(([g,n])=>n.filter(v=>input[v]!==0).map(v=>[g,v]))
 assert.equal(e.logs.length,fields.length)
 let prev=e.source
 for(const [i,log]of e.logs.entries()){
   const [g,name]=fields[i]
   assert.equal(log.group,g)
   assert.deepEqual(log.settings,{[name]:input[name]})
   assert.equal(log.prior,prev)
   assert.match(log.applied,/^[0-9a-f]{64}$/u)
   assert.match(log.without,/^[0-9a-f]{64}$/u)
   for(const area of [log.offAreas,log.areas]){
     assert.equal(area.length,3)
     for(const box of area)assert(box.length===8&&box.every((v,j)=>Number.isFinite(v)||(v===null&&j===1)))
   }
   if(i===fields.length-1)assert.equal(log.without,prev)
   prev=log.applied
 }
 assert.equal(prev,e.pixels)
 assert.deepEqual(e.logs.at(-1).areas,ev[key].base.areas)
}
const diff=(a,b)=>a===null||b===null?'—':(a-b).toFixed(1).replace(/^-0\.0$/,'0.0')
function describe(t,e){
 const label={c:'首测',d:'修订',e:'原流程对照'}[t.phase]
 const id=t.row.id
 const box=z=>z.join('、')
 const title=t.Q==='O'?'留原，拆解落选第一稿':(t.key==='M'?'第一稿':'另一稿')
 const tags=[t.first?'首测六问':'',t.pair?'同图示例':'',t.loss&&t.phase!=='e'?'两轮不敌原片':''].filter(Boolean).join('，')
 const out=['## '+id+' · '+label+' · '+title,'',
    '['+tags+'](cases/'+pad(t.row.cell)+'.md#'+id.toLowerCase()+')。目标框（'+box(t.a.boxes[0])+'），保护框（'+box(t.a.boxes[2])+'）。','',
    '| 步 | 字段 | 数值 | 加后目标亮度 | 撤后目标亮度 | 撤后目标间距 | 撤后保护亮度 | 撤后保护间距 | 撤后保护色彩跨度 |',
    '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
 const base=t.ev[t.key].base.areas
 let prev=e.areas
 for(const [i,log]of e.logs.entries()){
   const sig=(a,b)=>diff(log.offAreas[a][b],base[a][b])
   const [[k,n]]=Object.entries(log.settings)
   const cells=[i+1,k,(n>0?'+':'')+n,diff(log.areas[0][0],prev[0][0]),sig(0,0),sig(0,1),sig(2,0),sig(2,1),sig(2,3)]
   out.push('| '+cells.join(' | ')+' |')
   prev=log.areas
 }
 return out.join('\n')
}
function compare(name,txt,record){
 const p=path.join(__dirname,name)
 if(record&&!fs.existsSync(p))fs.writeFileSync(p,txt,{flag:'wx'})
 assert.equal(fs.readFileSync(p,'utf8'),txt)
}
function run(root,record=false){
 const tasks=picks()
 const data=root?tasks.map(t=>({phase:t.phase,...isolate(loadCache(root,t.row),t.a,t.key,true)})):lines('single-step')
 assert.equal(data.length,tasks.length)
 const pages=tasks.map((t,i)=>{
   check(t,data[i])
   return describe(t,data[i])
 })
 const questions=new Set(tasks.map(t=>t.row.id)).size
 const steps=data.reduce((n,e)=>n+e.logs.length,0)
 const result=['# 哪个滑杆改变了原本想保护的部分',
   '补充诊断。取[首测的六问](case-questions.md)、[留出示例](followup-plan.md)，以及首测新题和留出修订稿两轮都输给原片的全部照片，去重后共 '+questions+' 张。留出示例两种流程各看一稿。若作者最后保留了原片，只分析未入选的第一稿。共 '+tasks.length+' 份研究参数，'+steps+' 个非零单项。没有追加评分、重选或实机操作。',
   '每次都从同一原片计算。加入列采用固定分析次序，记录在前面各项基础上再加这一项的变化。撤后各列保留其他所有数值，单把该项归零，读数减完整稿。撤后为正表示关掉该项会变亮、间距拉大或色彩跨度增加。单项变化不能相加预测全套。每张实际给用户的参数仍然一次完整导入。',
   '框为制稿时选的左、上、右、下四个百分数，按小样方向。每种流程用自己的框，不能直接跨表相减，换框对照见[同区域检查办法](same-window-plan.md)。间距为原片偏亮和偏暗两组像素的亮度差，色彩跨度为三通道最大减最小的均值。均为 8 位编码值，差异保留一位小数，缺失为破折号。0.0 不等于颜色、纹理和其他区域没变。',
   '每张记录[逐项测量](single-step.jsonl)，原片、高光、袖口或天空仍需看片。先问这处代价是否值得，再考虑回退，不能按数字最大者直接撤掉。',...pages].join('\n\n')+'\n'
 compare('single-step.jsonl',data.map(x=>JSON.stringify(x)).join('\n')+'\n',record)
 compare('single-step.md',result,record)
 console.log('Checked',questions,'examples',tasks.length,'versions',steps,'individual controls',root?'from RGB caches':'from recorded trails')
}
module.exports={check,describe,diff,picks,run}
if(require.main===module){
 const [root,flag,...rest]=process.argv.slice(2)
 assert(!rest.length&&(!flag||flag==='--record')&&root!=='--record')
 run(root,flag==='--record')
}
