'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const {hue}=require('./meitu-bands.cjs')
const {measure,report}=require('./meitu-spots.cjs')

const area={
  target:{label:'红衣',rect:[0,0,1/3,1]},
  reference:{label:'灰墙',rect:[1/3,0,2/3,1]},
  protect:{label:'脸颊',rect:[2/3,0,1,1]}
}
const make=(list,profile='srgb')=>({info:{width:list.length,height:1,channels:3},data:Buffer.from(list.flat()),profile})
const red=[170,30,60],pink=[193,140,124],grey=[130,130,130],blue=[60,40,180]
test('circular hue and achromatic limits are explicit',()=>{
  assert.equal(hue(0,0,0),null)
  assert.equal(hue(230,230,230),null)
  for(const [rgb,y] of [[[255,0,0],0],[[255,255,0],60],[[0,255,0],120],[[0,255,255],180],
      [[0,0,255],240],[[255,0,255],300],[[240,0,120],330]])assert.equal(hue(...rgb),y)
})
test('source and protect can share an RGB sector, including wraparound. No auto recommendation',()=>{
  const src=make([red,[240,0,120],grey,[88,87,89],[255,0,0],pink])
  const copy=Buffer.from(src.data)
  const m=measure(src,area)
  assert.deepEqual(m.colour.areas.reference,{low:2,bands:[]})
  assert.equal(m.colour.areas.target.bands.length,2)
  assert(m.colour.shared.some(r=>r.target===330&&r.protect===0))
  assert(m.colour.shared.some(r=>r.target===0&&r.protect===0))
  assert.equal(m.colour.areas.target.bands[0].after,null)
  assert.deepEqual(src.data,copy)
  assert.match(report(m),/同色或邻色/)
  assert.doesNotMatch(report(m),/HSL-|推荐值|导入参数/)
})
test('keep the same source pixels even if hue changes or saturation vanishes',()=>{
  const src=make([red,red,grey,grey,blue,blue])
  const next=make([grey,grey,blue,blue,pink,red])
  const record=measure(src,area,next)
  const t=record.colour.areas.target.bands[0]
  assert.equal(t.center,0)
  assert.equal(t.source[1],140)
  assert.deepEqual(t.after,[130,0])
  assert.deepEqual(record.colour.shared,[])
  assert.equal(record.colour.areas.reference.low,2)
  assert.equal(record.colour.areas.reference.bands.length,0)
  assert.notEqual(record.source.reference.redMinusBlue,record.after.reference.redMinusBlue)
  assert.match(report(record),/不强判色相/)
})
test('keep weak hues distinguishable from neutral and count all window pixels, including P3',()=>{
  const src=make([[140,133,133],[140,132,132],[140,113,113],[140,112,112],grey,grey],'p3')
  const c=measure(src,area).colour
  assert.equal(c.areas.target.low,1)
  for(const a of Object.values(c.areas))assert.equal(a.low+a.bands.reduce((n,b)=>n+b.count,0),2)
  assert.equal(c.areas.target.bands[0].strong,0)
  assert.equal(c.areas.reference.bands[0].strong,1)
  assert.equal(c.areas.target.bands[0].source[0],133.8)
})
test('a change of colour may send encoded luma and relative luminance in opposite directions',()=>{
  for(const profile of ['srgb','p3']){
    const pure=[255,0,0],flat=[100,100,100]
    const src=make([pure,pure,grey,grey,blue,blue],profile)
    const dest=make([flat,flat,grey,grey,blue,blue],profile)
    const initial=measure(src,area).colour.areas.target.bands[0]
    assert.equal(initial.next,null)
    assert.equal(initial.opposite,false)
    const result=measure(src,area,dest)
    const t=result.colour.areas.target.bands[0]
    assert.equal(t.light,profile==='srgb'?21.26:22.9)
    assert.equal(t.next,12.74)
    assert(t.source[0]<t.after[0]&&t.opposite)
    assert(!result.colour.areas.protect.bands[0].opposite)
    assert.match(report(result),/明暗方向相反/)
  }
})
