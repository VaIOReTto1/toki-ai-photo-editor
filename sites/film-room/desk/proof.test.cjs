const test=require('node:test'),assert=require('node:assert/strict')
const {compile,develop,render}=require('./proof.cjs')
const sharp=require('sharp')
const pixels=Buffer.from([0,0,0, 12,28,62, 100,100,100, 211,194,49, 255,255,255])
const apply=(layers=[],global={})=>develop(pixels,compile(global),layers,[.2126,.7152,.0722])
test('no change is identical, including black and white',()=>assert.deepEqual(apply().out,pixels))
test('coincident masks retain the strongest weight, never accumulate',()=>{
  const l={...compile({balance:[10,10,10]}),mix:.5,mask:[0,0,255,0,0]}
  const one=apply([l]),three=apply([l,l,l])
  assert.deepEqual(one.out,three.out)
  assert.equal(three.stats.overlap,1)
  assert.equal(one.out[6],105)
  assert.deepEqual(one.out.subarray(0,6),pixels.subarray(0,6))
})
test('reject nonmonotone curves and surface compressed highlights before clipping',()=>{
  assert.throws(()=>compile({curve:[[0,0],[10,42],[11,34],[255,255]]}))
  assert.deepEqual(compile({curve:[[0,0],[154,162],[188,182],[255,255]]}).compressed,[[154,188]])
  assert.ok(apply([],{chroma:3}).stats.gamut>0)
})
test('hue treatment preserves neutrals and selects only the specified hue',()=>{
  const l={...compile({chroma:.5}),mix:1,hue:[54,15,25]}
  const {out}=apply([l])
  assert.deepEqual(out.subarray(0,9),pixels.subarray(0,9))
  assert.notDeepEqual(out.subarray(9,12),pixels.subarray(9,12))
})
test('read back untagged and tagged RGB, validate mask dimensions and per-channel identity',async()=>{
  for(const icc of [undefined,'srgb','p3']){
    const src=sharp(pixels,{raw:{width:5,height:1,channels:3}})
    if(icc)src.withIccProfile(icc)
    const buf=await src.png().toBuffer()
    const result=await render(buf,{global:{},layers:[]},null,icc||'srgb')
    assert(result.identical)
    await assert.rejects(render(buf,{global:{},layers:[{mask:'wrong.png'}]},()=>buf,icc||'srgb'),/grayscale/)
  }
})
