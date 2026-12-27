'use strict'
const assert=require('node:assert/strict')
const test=require('node:test')
const {inspect,errors}=require('./alignment.cjs')
const w=96
function synthetic(fn,width=w,height=w){
 const bytes=Buffer.alloc(width*height*3)
 for(let y=0;y<height;y++)for(let x=0;x<width;x++)
   bytes.fill(Math.max(0,Math.min(255,Math.round(fn(x,y)))),3*(y*width+x),3*(y*width+x+1))
 return {bytes,raw:{width,height,channels:3}}
}
const scene=(x,y)=>Math.max(24,Math.min(196,70+(x>40&&y<23?87:0)+(x<15&&y>42?62:0)+.5*x-15*Math.sin(y/4)+((7*x*y)%19)))
const sample=synthetic(scene)
test('native geometry and a monotone tone change are accepted',()=>{
 const r=inspect(sample,synthetic((x,y)=>scene(x,y)*.87+24))
 assert.equal(r.status,'pass');assert.equal(r.index,0)
 assert(r.zero>.99&&r.corr>.99)
 assert.equal(inspect(sample,sample).status,'pass')
})
test('blank, wrong geometry and mirrored boards are kept out of reference measurements',()=>{
 assert.equal(inspect(sample,synthetic(()=>15)).status,'weak')
 assert.equal(inspect(sample,synthetic(scene,80,96)).status,'size')
 for(const t of [(x,y)=>scene(w-1-x,y),(x,y)=>scene(y,x),(x,y)=>scene(y,w-1-x),(x,y)=>scene(w-1-x,w-1-y)])
   assert.equal(inspect(sample,synthetic(t)).status,'orientation')
})
test('a two-pixel shift cannot be silently aligned and counted',()=>{
 const r=inspect(sample,synthetic((x,y)=>scene(x-2,y)))
 assert.equal(r.status,'shift');assert.deepEqual(r.offset,[2,0])
})
test('errors carry separate luma and colour channels and no signed cancellation',()=>{
 assert.deepEqual(errors(Buffer.from([30,20,10]),Buffer.from([10,10,10])),[11.404,20,0,20])
 assert.deepEqual(errors(Buffer.from([9,9,9,2,2,2]),Buffer.from([2,2,2,9,9,9])),[7,0,0,0])
 assert.deepEqual(errors(sample.bytes,sample.bytes),[0,0,0,0])
})
test('a digest match or a missing reference never generates an error estimate',()=>{
 const {assess}=require('./references.cjs')
 const {hash}=require('../blind/replay.cjs')
 const q={id:'sample',grid:'s',pixels:hash(sample.bytes)}
 const same=assess(q,null,sample,sample,['s',q.pixels])
 assert.equal(same.status,'same-pixels')
 assert(!Object.hasOwn(same,'mae'))
 const alt=synthetic((x,y)=>scene(x,y)+1)
 const similar=assess(q,null,sample,alt,['s',hash(alt.bytes)])
 assert.equal(similar.status,'same-grid')
 assert.equal(assess(q,null,sample,null,null).status,'missing')
 assert.throws(()=>assess(q,null,sample,alt,['s',q.pixels]))
})
