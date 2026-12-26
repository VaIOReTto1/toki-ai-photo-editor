'use strict'
const {test}=require('node:test'),assert=require('node:assert/strict'),sharp=require('sharp')
const {calculate,render}=require('./brush.cjs')
const frame={profile:'srgb',data:Buffer.alloc(16*8*3,155),info:{width:16,height:8}}
const regions={
  target:{label:'center',rect:[.42,0,.58,1]},
  reference:{label:'right',rect:[.78,0,1,1]},
  protect:{label:'left',rect:[0,0,.125,1]}}
const stroke={path:[[5,3],[9,3]],radius:3,feather:2}
const spec={add:[stroke],protect:[],mix:1}
test('round caps, feather and overlapping strokes are independent of drawing order',async()=>{
  const a=calculate(frame,spec,regions),idx=(x,y)=>16*y+x
  for(const [x,y,v] of [[8,3,255],[7,2,255],[7,1,128],[7,0,0],[3,3,128],[11,3,128],[12,3,0]]){
    assert.equal(a.map[idx(x,y)],v)
  }
  assert.equal(a.coverage.windows.protect.peak,0)
  assert.equal(a.coverage.windows.target.peak,255)
  assert.deepEqual(calculate(frame,{...spec,add:[stroke,stroke]},regions),a)
  const {map}=calculate(frame,{...spec,protect:[{path:[[7,3]],radius:2,feather:1}]})
  assert.equal(map[idx(7,3)],0)
  assert.equal(map[idx(8,3)],0)
  assert.equal(map[idx(9,3)],255)
  const {png}=await render(frame,spec,regions)
  const meta=await sharp(png).metadata()
  assert.deepEqual([meta.format,meta.width,meta.height,meta.channels,meta.depth],['png',16,8,1,'uchar'])
  assert.ok(a.map.equals(await sharp(png).extractChannel(0).raw().toBuffer()))
})
test('combine spatial, native luminance and hue gates, without filling neutral pixels',()=>{
  const data=Buffer.from(frame.data),i=(x)=>16*3+x
  for(const [x,rgb]of [[5,[255,0,0]],[6,[0,255,0]],[7,[250,0,11]],[8,[35,0,0]]])data.set(rgb,3*i(x))
  const brush={...spec,mix:.6,hue:[0,5,25],range:[32,42,72,85]}
  const {map}=calculate({...frame,data},brush)
  assert.deepEqual([5,6,7,8,9].map(x=>map[i(x)]),[153,0,153,0,0])
  const p3=calculate({...frame,data,profile:'p3'},{...brush,range:[55,56,70,77]})
  assert.equal(p3.map[i(5)],153)
  assert.throws(()=>calculate({...frame,data},{...brush,range:[55,56,70,77]}),/useful/)
})
test('reject empty, full and misplaced marks, missing or touched protected window',()=>{
  const guard={...spec,requireZero:true}
  const over={path:[[1,2]],radius:4,feather:3}
  calculate(frame,guard,regions)
  assert.throws(()=>calculate(frame,guard),/Protect window/)
  assert.throws(()=>calculate(frame,{...guard,add:[over]},regions),/Protect window/)
  for(const patch of [{add:[]},{add:[{...stroke,path:[[16,4]]}]},{protect:[{...stroke,feather:0}]},{mix:0},
    {range:[1,1,2,3]},{range:[1,3,2,4]},{hue:[-1,0,2]},{hue:[20,10,10]},{random:true},
    {add:[{...stroke,radius:17,feather:0}]},{add:[{...stroke,feather:4}]},{requireZero:'true'}]){
    assert.throws(()=>calculate(frame,{...spec,...patch},regions),JSON.stringify(patch))
  }
})
