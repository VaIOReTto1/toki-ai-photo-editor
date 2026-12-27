'use strict'
const test=require('node:test'),assert=require('node:assert/strict')
const {check,diff,picks,describe}=require('./single-step.cjs')
const {lines}=require('./stock.cjs')
function cases(){
 const a=picks()
 const b=lines('single-step')
 assert.equal(b.length,a.length)
 return a.map((t,i)=>[t,b[i]])
}
test('single controls include every loss to the original, both flow directions and first locked examples',()=>{
 const catalog=cases()
 assert.equal(catalog.filter(([v])=>v.first).length,6)
 assert.equal(catalog.filter(([v])=>v.pair).length,12)
 const lost=catalog.filter(([v])=>v.loss&&v.phase!=='e').map(([v])=>v.row.id)
 assert.equal(lost.length,23)
 const all=new Set(catalog.map(([v])=>v.row.id))
 assert.equal(all.size,35)
 assert.equal(catalog.reduce((n,v)=>n+v[1].logs.length,0),238)
 for(const [t,b]of catalog){
   check(t,b)
   if(t.Q==='O')assert(describe(t,b).includes('留原，拆解落选第一稿'))
 }
})
test('omitted field, stale vote, wrong setting, wrong removal, wrong box count and different source fail',()=>{
 const [t,b]=cases().find(([t,b])=>t.Q!=='O'&&b.logs.length>1)
 for(const mutate of [
   i=>i.logs.pop(),i=>i.phase='z',i=>i.logs[0].settings={对比度:101},
   i=>i.logs.at(-1).without=i.pixels,i=>i.logs[0].offAreas.pop(),i=>i.source=i.pixels]){
    const copy=structuredClone(b)
    mutate(copy)
    assert.throws(()=>check(t,copy))
 }
 assert.equal(diff(128,119.5),'8.5')
 assert.equal(diff(42,42.004),'0.0')
 assert.equal(diff(50,null),'—')
})
