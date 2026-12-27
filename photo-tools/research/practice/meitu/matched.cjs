'use strict'
// Only after both locks, no reference rendering. Read Q and B under both authors' regions.
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path')
const {table,lines,loadCache,getVersion,pad}=require('./stock.cjs')
const {meter,small}=require('./evidence.cjs')
const {unlock}=require('./references.cjs')
const {hash}=require('../blind/replay.cjs')
const profiles=['base','mild','strong']

function readCross(src,q,arms){
 const out={id:q.id}
 const boxes=arms.map(({author,record,choice})=>{
   assert.equal(author.id,q.id)
   assert.equal(record.id,q.id)
   assert.equal(choice.id,q.id)
   assert.equal(choice.key.O.pixels,q.pixels)
   const m=meter(src,author.boxes)
   assert.deepEqual(small(m.source),record.source)
   return m
 })
 for(let p of profiles){
   const sides=arms.map(({author,record,choice},i)=>{
     const k=choice.Q
     const chosen=getVersion(src,q,author,k,p)
     const id=hash(chosen.bytes)
     if(p==='base')assert.equal(choice.key[k].pixels,id)
     assert.equal(id,k==='O'?q.pixels:record[k][p].pixels)
     const own=small(boxes[i].read(chosen.bytes))
     assert.deepEqual(own,k==='O'?record.source:record[k][p].areas)
     return {id,own,cross:small(boxes[1-i].read(chosen.bytes))}
   })
   const [a,b]=sides
   if(a.id===b.id) {
     assert.deepEqual(a.own,b.cross)
     assert.deepEqual(b.own,a.cross)
   }
   out[p]={QonB:a.cross,BonQ:b.cross}
 }
 return out
}
function run(root,record){
 unlock()
 const index=table().filter(q=>q.wave==='reserve')
 const sets=['d','e'].map((k,i)=>{
    const prefix=i?'control/':''
    const pool=f=>Array.from({length:25},(_,j)=>lines(prefix+f+'/'+pad(j+26))).flat()
    const a=pool('authors'),r=pool('measure'),c=lines('decisions/'+k)
    const choices=new Map(c.map(x=>[x.id,x]))
    assert.equal(choices.size,300)
    assert.equal(a.length,300)
    assert.equal(r.length,300)
    return a.map((x,j)=>({author:x,record:r[j],choice:choices.get(x.id)}))
 })
 assert.equal(index.length,300)
 const text=index.map((q,i)=>JSON.stringify(readCross(loadCache(root,q),q,sets.map(t=>t[i])))+'\n').join('')
 const dest=path.join(__dirname,'matched.jsonl')
 if(record&&!fs.existsSync(dest))fs.writeFileSync(dest,text,{flag:'wx'})
 assert.equal(hash(Buffer.from(text)),hash(fs.readFileSync(dest)))
 console.log('Checked 300 x 2 sets of windows x 2 variants x 3 profiles')
}
module.exports={readCross}
if(require.main===module){
 const [root,flag,...extra]=process.argv.slice(2)
 assert(!extra.length&&root&&(!flag||flag==='--record'))
 run(path.resolve(root),flag==='--record')
}
