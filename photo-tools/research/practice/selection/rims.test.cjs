'use strict'
const {rim}=require('./rims.cjs')
const {test}=require('node:test'),assert=require('node:assert/strict')
const white=255
const grey=v=>Buffer.from(v.flatMap(x=>[x,x,x]))
test('a brighter border can be created by darkening just the surrounding nonwhite pixels',()=>{
  const s=grey([white,white,190,white,white,180]),b=grey([251,251,180,251,251,175])
  const x=grey([251,251,171,251,251,171])
  const f=rim(s,b,x,3,2)
  assert.equal(f.core,4)
  assert.equal(f.edges,2)
  assert.equal(f.staysWhite,0)
  assert.equal(f.larger,2)
  assert.equal(f.fixedCoreDarkerNeighbor,2)
  assert.equal(f.after-f.before,130000)
  const z=rim(s,x,b,3,2)
  assert.equal(z.smaller,2)
  assert.equal(z.fixedCoreDarkerNeighbor,0)
  assert.equal(rim(s,s,s,3,2).affected,0)
})
test('shared squares count a pixel once, no row wrapping or diagonal edges',()=>{
  const s=grey([60,255,255,255,40,255,255,255])
  const a=grey([30,255,255,255,50,255,255,255])
  const f=rim(s,s,a,4,2)
  assert.deepEqual([f.core,f.whiteOnBase,f.edges,f.larger,f.smaller,f.staysWhite],[6,6,2,1,1,2])
  const impure=Buffer.from(s)
  impure[6]=254
  assert.equal(rim(impure,s,a,4,2).core,0)
  assert.equal(rim(s,grey([255,255,255,255,255,255,255,255]),a,4,2).edges,0)
})

const {measure}=require('../../../phone/edges.cjs')
test('match the separately frozen sRGB boundary counts on 80 seeded 2D arrays with overlap and border cases',()=>{
  let seed=317
  const next=()=>(seed=seed*16807%2147483647)%256
  for(let n=0;n<80;n++){
    const w=1+next()%15,h=1+next()%11
    const sample=()=>Buffer.from(Array.from({length:w*h},()=>next()<160?[255,255,255]:[next(),next(),next()]).flat())
    const input=sample(),b=n%2?sample():input,c=sample()
    const original=rim(input,b,c,w,h),r=measure(input,b,c,w,h,'srgb').all
    const pairs={core:'core',whiteOnBase:'whiteBefore',edges:'eligible',affected:'affected',
      larger:'wider',smaller:'narrower',equal:'equalGap',fixedCoreDarkerNeighbor:'fixedCoreDarkerNeighbor'}
    for(const [old,cur]of Object.entries(pairs))assert.equal(original[old],r.fromInput[cur])
    if(original.affected){
      assert.ok(Math.abs(original.before/10000/original.affected-r.fromInput.meanGapBefore)<.000501)
      assert.ok(Math.abs(original.after/10000/original.affected-r.fromInput.meanGapAfter)<.000501)
    }
    assert.equal(r.adjacent.all.pairs,2*w*h-w-h)
  }
})
