'use strict'
const {distance,whole,inspect,plan}=require('./probe.cjs')
const {lines}=require('./stock.cjs')
const {spec}=require('./small-step.cjs')
const test=require('node:test'),assert=require('node:assert/strict')
test('fixed window and whole-frame values cannot conflate a miss with zero effect',()=>{
 const a=Buffer.from([0,0,0, 20,10,15, 1,1,1, 15,25,50])
 const b=Buffer.from([0,0,0, 20,7,17, 1,1,1, 14,25,52])
 assert.deepEqual(whole(a,b),[2,5,3,1])
 assert.deepEqual(whole(a,a),[0,0,0,0])
 assert.deepEqual(distance(a,b,2,{x1:0,x2:1,y1:0,y2:2}),[0,0])
 assert.deepEqual(distance(a,b,2,{x1:1,x2:2,y1:0,y2:2}),[2,5])
 assert.throws(()=>whole(a,b.subarray(0,6)))
})
test('decrement only positive light controls, bounded by the smallest in a frame',()=>{
 const id='trial'
 const prep=params=>spec({row:{id},params,key:'M'})
 assert.equal(prep({亮度:3,暗部:0,高光:7,曝光:-4}),null)
 assert.deepEqual(prep({曝光:22,暗部:3,亮度:4,光感:-8,颗粒:2}),{id,key:'M',step:3,fields:['亮度','曝光','暗部']})
 assert.equal(prep({暗部:9,弱光:6}).step,5)
})
test('picks, off-control probes and all decrement targets remain linked to their text',()=>{
 const tasks=plan()
 const data=lines('probe'),reduced=lines('small-step')
 const dec=tasks.map(spec).filter(Boolean)
 assert.equal(data.length,tasks.length)
 assert.equal(reduced.length,dec.length)
 for(const [i,t] of tasks.entries())inspect(t,data[i])
 for(const [i,record]of reduced.entries()){
   const {id,key,step,fields}=record
   assert.deepEqual({id,key,step,fields},dec[i])
 }
 const wrong=structuredClone(data[0])
 wrong.base.whole[0]=0
 assert.throws(()=>inspect(tasks[0],wrong))
 assert.throws(()=>inspect(tasks[0],data[1]))
})
