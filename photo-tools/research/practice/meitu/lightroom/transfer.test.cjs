'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const {check,load,readPatches,patches,centers}=require('./chart.cjs')
const {run}=require('./chart-fit.cjs')
const {variants,quantize,quarter,build}=require('./transfer.cjs')
test('Red-only changes do not have identical luminance or hue coverage',()=>{
 const {inspect,changed}=require('./red.cjs')
 const items=inspect(),pick=id=>items.find(t=>t.id===id)
 const red=pick('MH0'),orange=pick('MH30')
 assert.deepEqual(changed(red.out,red.before),[9.559,-35])
 assert.deepEqual(changed(red.models.base.copy,red.before),[.346,-36])
 assert.deepEqual(orange.out,[203,127,52])
 assert.deepEqual(orange.before,[212,128,44])
 for(const entry of Object.values(orange.models)){
   assert.equal(entry.closest,9)
   assert.equal(entry.versions,1)
   assert.deepEqual(entry.adjusted,orange.before)
 }
})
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

test('Compromise errors have to hold for all specified patches at once',()=>{
 const {bound}=require('./bounds.cjs')
 const x=[[0,9],[9,0],[5,1],[1,5]]
 assert.deepEqual(bound(x,[0]),{min:0,count:1,at2:2,at5:3})
 assert.deepEqual(bound(x,[1]),{min:0,count:1,at2:2,at5:3})
 assert.deepEqual(bound(x,[0,1]),{min:5,count:2,at2:0,at5:2})
 assert.throws(()=>bound(x,[]))
})
test('Nonspatial proxy swatches agree with each full-size chart center',()=>{
 const {chart}=require('../../../../phone/meitu-device.cjs')
 const {preview}=require('../../../../phone/meitu-preview.cjs')
 const {predict}=require('./chart-fit.cjs')
 const input=chart()
 for(const [m,d]of [['mild',{曝光:-63}],['base',{对比度:20,曝光:46,高光:-11,暗部:5,饱和度:32,'HSL-饱和度-红色':-13}],['strong',{饱和度:15}]]){
    const raster=preview(input,{width:896,height:512,channels:3},d,m)
    const samples=readPatches(raster),sim=predict(d,m)
    for(const [i,[total,min,max]] of samples.entries()){
       assert.deepEqual(min,max)
       assert.deepEqual(min,sim[i])
       assert.deepEqual(total,min.map(x=>x*1024))
    }
 }
})
