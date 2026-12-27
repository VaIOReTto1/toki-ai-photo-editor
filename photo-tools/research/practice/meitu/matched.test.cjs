'use strict'
const assert=require('node:assert/strict')
const test=require('node:test')
const {readCross}=require('./matched.cjs')
const {hash}=require('../blind/replay.cjs')
const {meter,small}=require('./evidence.cjs')
const {preview}=require('../../../phone/meitu-preview.cjs')
const {fromCode}=require('../../../phone/meitu.cjs')
const src={raw:{width:20,height:10,channels:3},bytes:Buffer.from(Array.from({length:600},(_,i)=>17+Math.floor(i/3)%20*11))}
const id='M601',pixels=hash(src.bytes),row={id,pixels}
const left=[0,0,50,100],right=[50,0,100,100],all=[0,0,100,100]
function make(boxes,code){
 const m=meter(src,boxes),source=small(m.source),record={id,source,M:{}}
 const author={id,boxes,width:20,height:10,options:{O:{code:'0',pixels}}}
 const choice={id,Q:code?'M':'O',key:{O:{pixels}}}
 if(code){
   for(const p of ['base','mild','strong']){
     const b=preview(src.bytes,src.raw,fromCode(code),p)
     record.M[p]={pixels:hash(b),areas:small(m.read(b))}
   }
   author.options.M={code,pixels:record.M.base.pixels}
   choice.key.M={pixels:record.M.base.pixels}
 }
 return {author,record,choice}
}
test('read both outputs in both windows, with source and identical variants',()=>{
 const a=make([left,all,right],'暗+20'),b=make([right,all,left],null)
 const v=readCross(src,row,[a,b])
 for(const p of ['base','mild','strong']){
   assert.deepEqual(v[p].QonB[0],a.record.M[p].areas[2])
   assert.deepEqual(v[p].BonQ[0],b.record.source[2])
   assert.notDeepEqual(v[p].QonB[0],a.record.M[p].areas[0])
 }
 const same=make([right,all,left],'暗+20')
 assert.deepEqual(readCross(src,row,[a,same]).base.BonQ,a.record.M.base.areas)
 same.record.M.mild.areas[0][0]++
 assert.throws(()=>readCross(src,row,[a,same]))
})
