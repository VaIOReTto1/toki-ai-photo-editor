'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const {check,load,readPatches,patches,centers}=require('./chart.cjs')
const {run}=require('./chart-fit.cjs')
const {variants,quantize,quarter,build}=require('./transfer.cjs')
test('Count alignment marks, reject a changed control or swapped patch ranges',()=>{
 const x=load()
 assert.equal(patches.length,72)
 assert.equal(Object.keys(x).length,12)
 const [control,measure]=[x.unchanged.rows[0],x.dark.rows[0]]
 assert.throws(()=>readPatches(Buffer.alloc(10)))
 x.unchanged.rows[0]=x.chart.rows[1]
 assert.throws(()=>check(x))
 x.unchanged.rows[0]=control
 x.dark.rows[0]=[[-1,2,3],[4,5,6],[7,8,9]]
 assert.throws(()=>check(x))
 x.dark.rows[0]=measure
 check(x)
 x.stopB.record.alignment.marks--
 assert.throws(()=>check(x))
})
test('Single-point matching still leaves errors on independent settings',()=>{
 const report=run(),data=load()
 const value=(n,id)=>centers(data,id)[patches.findIndex(p=>p.id==='N'+n)][0]
 assert.equal(value(128,'stop'),175)
 assert.equal(value(192,'stop'),255)
 assert.equal(value(128,'down'),93)
 assert.equal(report.base.correction.saturation.ties,69)
 for(const set of Object.values(report)){
   for(const z of Object.values(set.results))assert(z.adjusted.mae>0)
   for(const k of ['stopB','down','together','subtle']){
      const z=set.results[k]
      assert(z.copy.mae>z.adjusted.mae)
   }
   assert(set.results.sat.adjusted.mae>set.results.sat.copy.mae)
 }
})
test('Signed rounding, limits and missing Lightroom fields have distinct meanings',()=>{
 assert.equal(quantize('-0.50').value,-1)
 assert.equal(quantize('+0.50').value,1)
 assert.equal(quantize('0.4999').value,0)
 assert.equal(quantize('-0.0').zero,false)
 assert.deepEqual(quantize('100.49'),{value:100,zero:false,roundedOut:false,out:true})
 assert.equal(quantize('-100.5').roundedOut,true)
 assert.equal(quantize('-100.5').value,-100)
 for(const p of ['NaN','',null,' -5','23.1x',5])assert.throws(()=>quantize(p))
 assert.throws(()=>variants({Shadows:'10'}))
 const q=variants({Exposure:'-0.25',Brightness:'0',Contrast:'10'})
 assert.deepEqual(q.D0.zero,['Exposure'])
 assert.deepEqual(q.D2.settings,{曝光:-12,亮度:0,对比度:7})
 assert.deepEqual(variants({Saturation:'-60',Exposure:'3'}).D2.limit,['Exposure','Saturation'])
})
test('Quantile tails keep one quarter on constant, tied and odd shapes',()=>{
 for(const v of [[3],[3,3,3,3],[1,2,2,2,4,4,4,5,6],[0,0,1,2,2,3,3]]){
   for(const high of [false,true]){
     const q=quarter(Float64Array.from(v),high)
     assert(Math.abs(q.reduce((x,y)=>x+y,0)-v.length/4)<1e-9)
     for(let i=1;i<q.length;i++){
       if(v[i]===v[i-1])assert.equal(q[i],q[i-1])
       else assert(high?q[i]>=q[i-1]:q[i]<=q[i-1])
     }
   }
 }
})
test('Held-out truth cannot change source-tail membership',()=>{
 const g=v=>Buffer.from(v.flatMap(k=>[k,k,k]))
 const a=g([8,50,120,220]),b=g([56,50,120,160])
 const probe=build(a,b),m=probe(a)
 assert.deepEqual(m.tails,[48,60])
 assert.deepEqual(m.mae,[27,0,0,0])
 assert.deepEqual(probe(b).mae,[0,0,0,0])
 const z=probe(g([0,1,250,255]))
 assert.deepEqual(z.events,[2,2,1,1])
 assert.throws(()=>probe(g([10])))
})
