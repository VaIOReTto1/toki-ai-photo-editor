// No image assets. Lock the meaning of the descriptive measurements on synthetic RGB.
const assert=require('node:assert/strict')
const {compare,luminanceCorrelation,selected}=require('./reference.cjs')
const {check,match}=require('./check-pixels.cjs')
const width=16,height=16
const x=Buffer.alloc(3*256)
for(let i=0;i<256;i++)x.fill(i,i*3,i*3+3)
const inv=Buffer.from(x.map(v=>255-v))
const mono=Buffer.alloc(x.length,100)
assert.equal(luminanceCorrelation(x,x,width,height),1)
assert.equal(luminanceCorrelation(x,inv,width,height),-1)
assert.equal(luminanceCorrelation(mono,x,width,height),null)
const a=compare(x,x,width,height)
assert.deepEqual(a,{maeY:0,maeRGB:0,maeRB:0,dY:0,p10:25,p90:230,neighbor:8.5})
const red=Buffer.from(mono)
for(let i=0;i<red.length;i+=3)red[i]+=30
assert.deepEqual(compare(mono,red,width,height),{
  maeY:6.378,maeRGB:10,maeRB:30,dY:6.378,p10:106,p90:106,neighbor:0})
assert.throws(()=>match('T000'))
assert.throws(()=>match('T301'))
assert.throws(()=>match('not-an-identifier'))
assert.throws(()=>check(match('T001')[0],x),/Expected the original/)
for(const id of ['T001','T162','T300']){
  for(const r of match(id))assert.equal(selected(r).pixels,r.final.pixels)
}
