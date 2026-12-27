'use strict'
// Read the saved tiles on each board separately from the team's answer.
const assert=require('node:assert/strict')
const original=require('./stock.cjs')
const {hash}=require('../blind/replay.cjs')
const {fromCode,format,parse}=require('../../../phone/meitu.cjs')
const {stages}=require('../../../phone/meitu-preview.cjs')
const {outcome,contrasts,consensus}=require('./policy.cjs')
const {reserveTests,combine}=require('./control.cjs')
const same=(a,b)=>assert.deepEqual(a,b)
const digest=s=>assert.match(s,/^[a-f0-9]{64}$/)
function unique(arr,key) {
 const m=new Map()
 for(const v of arr){const k=key(v);assert(!m.has(k),'duplicate '+k);m.set(k,v)}
 return m
}
function verifyVote(v,labels){
 assert(v.at.length===1&&labels.includes(v.at))
 assert(['高','中','低'].includes(v.conf)&&typeof v.reason==='string'&&v.reason.trim().length>=12)
}
function checkTile(t,title){
 same(t.title,title)
 digest(t.tile);digest(t.pixels)
}
function page(b) {
 const n=b.ids.length
 assert(n>=1&&n<=6)
 assert.equal(b.proof.length,n)
 assert.equal(new Set(b.ids).size,n)
 const w=b.proof[0].length
 assert(w>=1&&w<=3&&b.proof.every(r=>r.length===w))
 digest(b.sha)
 same(b.width,w===1?1035:(271*w+12)*2)
 same(b.height,w===1?Math.ceil(n/3)*355:Math.ceil(n/2)*293)
}
function checkRecipe(a,meas,q,code,rec){
 const proposal=a.options[code],report=meas[code]
 assert.equal(proposal.pixels,report.base.pixels)
 const d=fromCode(proposal.code)
 const text=format(d)
 same(parse(text),d)
 same(hash(Buffer.from(text)),report.text)
 same(Object.keys(d).length,43)
 assert(!d.颗粒&&!d.色散)
 let prev=q.pixels
 const labels=Object.keys(stages).filter(g=>stages[g].some(k=>d[k]))
 same(rec.logs.map(v=>v.group),labels)
 same(rec.key,code);same(rec.id,q.id);same(rec.source,prev);same(rec.areas,meas.source)
 for(const entry of rec.logs){
   const current=Object.fromEntries(stages[entry.group].filter(k=>d[k]).map(k=>[k,d[k]]))
   same(current,entry.settings)
   same(entry.prior,prev);digest(entry.applied);digest(entry.without)
   for(const r of [entry.addition,entry.marginal]){
     same(r.n,a.width*a.height)
     assert(r.change>=0&&r.change<=r.n&&Math.abs(r.shift)<=r.abs+.0001)
   }
   prev=entry.applied
 }
 same(prev,proposal.pixels);same(prev,rec.pixels);same(rec.logs.at(-1).areas,report.base.areas)
 for(const p of ['mild','base','strong']){
   digest(report[p].pixels)
   same(report[p].areas.length,3)
   assert(report[p].areas.every(v=>v.length===8))
   same(report[p].all.n,a.width*a.height)
   assert(report[p].all.change>0||p!=='base')
 }
}
function authors(i,arm='a',stock=original){
 const {table,lines,pad,baseline}=stock
 const secondary=stock===original ? i>=26&&i<=50 : stock.experiment==='lightroom'&&i>=1&&i<=25
 assert(arm==='a'||(arm==='b'&&secondary))
 const base=arm==='b'?'control/':''
 const qlist=table().filter(q=>q.cell===i)
 const t=pad(i),rows=lines(base+'authors/'+t),boards=lines(base+'boards/'+arm+t)
 same(qlist.map(q=>q.id),rows.map(r=>r.id))
 same(boards.length,rows.length/3)
 boards.forEach(page)
 const measures=lines(base+'measure/'+t),steps=lines(base+'steps/'+t)
 same(measures.map(z=>z.id),rows.map(r=>r.id))
 same(steps.length,rows.length*2)
 for(const [j,q] of qlist.entries()){
   const row=rows[j],idx=j%6,k=Math.floor(j/6)
   const b=boards[2*k],p=boards[2*k+1]
   same([b.team,p.team,b.step,p.step],[arm+t,arm+t,'g'+(k+1),'p'+(k+1)])
   same([b.ids[idx],p.ids[idx]],[q.id,q.id])
   same(b.proof[idx].length,1)
   const src=b.proof[idx][0]
   digest(src.tile);same(src.pixels,q.pixels)
   assert(src.title.startsWith((idx+1)+' | '))
   same(row.options.O.pixels,q.pixels);same(row.options.O.code,'0')
   same(row.boxes.length,3)
   assert(row.boxes.every(z=>z.length===4&&z[0]<z[2]&&z[1]<z[3]&&z.every(u=>Number.isInteger(u)&&u>=0&&u<=100)))
   assert(row.intent.length>=24)
   same([...row.order].sort(),['M','N','O'])
   same(p.proof[idx].length,3)
   for(const [c,tile]of p.proof[idx].entries()){
     checkTile(tile,(idx+1)+' '+'ABC'[c])
     same(tile.tile,row.tiles[c]);same(tile.pixels,row.options[row.order[c]].pixels)
   }
   same(new Set([...row.order].map(key=>row.options[key].pixels)).size,3)
   verifyVote(row.vote,'ABC')
   same(row.S,row.order['ABC'.indexOf(row.vote.at)])
   for(const [u,key] of ['M','N'].entries())checkRecipe(row,measures[j],q,key,steps[2*j+u])
   if(q.wave==='paired')same(measures[j].P.pixels,baseline(q).pixels)
 }
 return rows
}
function phaseRows(phase,rows,view,stock=original){
 const {lines}=stock
 const votes=lines('votes/'+phase),boards=lines('boards/'+phase)
 const map=unique(votes,v=>v.team+'/'+v.page+'/'+v.line)
 const covered=new Set(),seen=new Set(),sessions=new Map(),passes=new Map()
 unique(boards,b=>b.team+'/'+b.step)
 for(const b of boards){
   page(b)
   for(const [j,id]of b.ids.entries()){
    const key=b.team+'/'+b.step.slice(1)+'/'+(j+1)
    const vote=map.get(key)
    assert(!covered.has(key)&&vote&&vote.id===id&&rows.has(id))
    covered.add(key)
    assert(!seen.has(b.team+'/'+id))
    seen.add(b.team+'/'+id)
    assert([1,2].includes(vote.pass))
    if(sessions.has(b.team))same(sessions.get(b.team),vote.pass)
    sessions.set(b.team,vote.pass)
    const frame=b.proof[j]
    same(frame.length,vote.order.length)
    assert(frame.length===2||frame.length===3)
    verifyVote(vote.vote,frame.length===2?'ABTR':'ABCT')
    same(vote.selected,vote.order['ABC'.indexOf(vote.vote.at)]||vote.vote.at)
    for(const [u,tile] of frame.entries()){
      checkTile(tile,(j+1)+' '+'ABC'[u])
      same(vote.tiles[u],tile.tile)
      const sample=view(id,vote.order[u])
      same(sample.pixels,tile.pixels)
      if(sample.tile)same(sample.tile,tile.tile)
    }
    const slot=passes.get(vote.ticket)||[null,null]
    assert(!slot[vote.pass-1])
    slot[vote.pass-1]=vote;passes.set(vote.ticket,slot)
   }
 }
 same(map.size,covered.size)
 for(const [v,w]of passes.values()){
   assert(v&&w&&v.team!==w.team&&v.id===w.id)
   same([...v.order].sort(),[...w.order].sort())
   assert(v.order.every((key,i)=>w.order[i]!==key))
 }
 return passes
}
function first(q,a,key){
 if(key==='P')return original.baseline(q)
 assert(['O','M','N'].includes(key))
 return {pixels:a.options[key].pixels,tile:a.tiles[a.order.indexOf(key)]}
}
function finalists(roster,auth,phase,stock=original){
 const {lines,baseline}=stock
 const votes=phaseRows(phase,roster,(id,key)=>first(roster.get(id),auth.get(id),key),stock)
 const choices=unique(lines('decisions/'+phase),r=>r.id)
 same(choices.size,roster.size);same(votes.size,roster.size)
 for(const q of roster.values()){
   const a=auth.get(q.id),v=votes.get(q.id),r=choices.get(q.id)
   assert(r&&v)
   for(const vote of v) {
    same(vote.id,q.id)
    same([...vote.order].sort(),['M','N','O'])
    assert(vote.order.every((k,i)=>a.order[i]!==k))
   }
   const pair=v.map(x=>x.selected),repeat=new Set(a.tiles).size<3
   const Q=consensus(a.S,...pair,repeat)
   const old=q.wave==='paired'?baseline(q):null
   const key=Object.fromEntries([...'OMN'].map(k=>[k,first(q,a,k)]))
   if(old)key.P={pixels:old.pixels,tile:old.tile}
   key.Q=key[Q];key.S=key[a.S]
   same(r,{id:q.id,cell:q.cell,group:q.group,wave:q.wave,S:a.S,independent:pair,Q,repeat,old:old?.sel||null,key})
 }
 return choices
}
function pairs(roster,choices,phase,recipe=contrasts,stock=original){
 const {lines}=stock
 const tickets=phaseRows(phase,roster,(id,k)=>choices.get(id).key[k],stock)
 return checkCrosswalk(roster,choices,tickets,lines('comparisons/'+phase),recipe)
}
function checkCrosswalk(roster,choices,tickets,observations,recipe){
 const records=unique(observations,r=>r.test+'/'+r.id)
 const uniquePairs=new Map(),seen=new Set()
 let n=0
 for(const row of roster.values())for(const [test,pair]of Object.entries(recipe(row.wave))){
   n++
   const r=records.get(test+'/'+row.id)
   const [v,w]=[...pair].map(k=>choices.get(row.id).key[k])
   const duplicate=v.pixels===w.pixels,display=!duplicate&&v.tile===w.tile
   same(r.pair,pair);same(r.same,duplicate);same(r.display,display);same(r.cell,row.cell)
   if(duplicate||display){
    same(r.ticket,null);same(r.votes,[])
   }else{
    const code=row.id+'/'+[v.tile,w.tile].sort().join('/')
    if(uniquePairs.has(code))same(uniquePairs.get(code),r.ticket)
    uniquePairs.set(code,r.ticket);seen.add(r.ticket)
    const votes=tickets.get(r.ticket)
    assert(votes)
    for(const x of votes){
      same(x.id,row.id)
      same([...x.tiles].sort(),[v.tile,w.tile].sort())
    }
    same(r.votes,votes.map(x=>['T','R'].includes(x.vote.at)?x.vote.at:
      x.tiles['AB'.indexOf(x.vote.at)]===v.tile?'W':'L'))
   }
   same(r.result,outcome(duplicate,display,r.votes))
 }
 same(n,records.size);same(uniquePairs.size,tickets.size);same(seen.size,tickets.size)
 return {rows:n,tickets:seen.size}
}
function sensitivity(roster,choices,phase='s',wave='new'){
 const {lines,pad}=original
 const data=unique([...new Set([...roster.values()].map(q=>q.cell))]
   .flatMap(i=>lines('measure/'+pad(i))),q=>q.id)
 const wanted=new Map([...roster].filter(([id,q])=>q.wave===wave&&choices.get(id).Q!=='O'))
 const votes=phaseRows(phase,wanted,(id,k)=>{
   const z=choices.get(id)
   if(k==='O')return z.key.O
   const [which,strength,...rest]=k.split('/')
   same(which,z.Q)
   assert(!rest.length&&['mild','strong'].includes(strength))
   return data.get(id)[which][strength]
 })
 same([...votes.keys()].sort(),[...wanted.keys()].sort())
 const stats={O:0,mild:0,strong:0,T:0,split:0,repeat:0}
 for(const [id,[v,w]]of votes){
   const Q=choices.get(id).Q
   const requested=['O',Q+'/mild',Q+'/strong']
   same(v.id,id);same([...v.order].sort(),requested.sort())
   for(const k of requested)same(v.tiles[v.order.indexOf(k)],w.tiles[w.order.indexOf(k)])
   const winner=v.selected===w.selected?v.selected.split('/').at(-1):'split'
   stats[new Set(v.tiles).size===3?winner:'repeat']++
 }
 same(Object.values(stats).reduce((n,c)=>n+c,0),wanted.size)
 return stats
}
function reserve(){
 const {table}=original
 const roster=unique(table().filter(r=>r.wave==='reserve'),q=>q.id)
 const finish=(arm,review)=>{
   const maps=unique(Array.from({length:25},(_,i)=>authors(i+26,arm)).flat(),q=>q.id)
   same(maps.size,roster.size)
   return finalists(roster,maps,review)
 }
 const d=finish('a','d'),e=finish('b','e')
 const finalist=new Map([...roster.keys()].map(k=>[k,combine(d.get(k),e.get(k))]))
 return pairs(roster,finalist,'k',reserveTests)
}
module.exports={authors,unique,phaseRows,finalists,pairs,checkCrosswalk,sensitivity,reserve}
if(require.main===module){
 const {table}=original
 if(process.argv[2]==='--reserve'){
    console.log('Both isolated workflows and paired holdout votes verified',reserve())
    process.exitCode=0
 }else{
 const end=Number(process.argv[2]||25)
 const arm=process.argv[3]||'a'
 const first=arm==='b'||end>25?26:1
 assert(Number.isInteger(end)&&first<=end&&end<=50)
 const part=table().filter(q=>q.cell>=first&&q.cell<=end)
 const roster=unique(part,q=>q.id)
 const auth=unique(Array.from({length:end-first+1},(_,i)=>authors(i+first,arm)).flat(),q=>q.id)
 same(auth.size,roster.size)
 console.log('Verified originals, previews, author choices, and parameter steps:',auth.size)
 if(!process.argv[2]){
  const choices=finalists(roster,auth,'c')
  console.log('Verified independent re-selection and comparisons:',pairs(roster,choices,'j'))
  if(require('node:fs').existsSync(__dirname+'/votes/s.jsonl'))
    console.log('Verified anonymous response check:',sensitivity(roster,choices))
 }
 }
}
