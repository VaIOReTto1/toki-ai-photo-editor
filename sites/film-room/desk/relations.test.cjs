const {test}=require('node:test')
const assert=require('node:assert/strict')
const {referenceWindows,movement,windows}=require('./relations.cjs')
const mono=values=>Buffer.from(values.flatMap(v=>[v,v,v]))
const frame={
  info:{width:6,height:2},weights:[.2126,.7152,.0722],
  data:mono([10,40,90,90,220,240, 20,50,90,90,210,250])
}
const regions={
  target:{label:'face',rect:[0,0,1/3,1]},
  reference:{label:'cloth',rect:[1/3,0,2/3,1]},
  protect:{label:'window',rect:[2/3,0,1,1]}
}
test('same histogram but reversed lighting keeps original pixel membership',()=>{
  const meter=referenceWindows(frame,regions)
  const b=meter.read(mono([50,40,90,90,220,240,20,10,90,90,210,250]))
  assert.equal(meter.source.target.p90,b.target.p90)
  assert.equal(meter.source.target.sourceBandGap,40)
  assert.equal(b.target.sourceBandGap,-40)
  assert.equal(movement(meter.source,b).target.sourceBandGap,-80)
  assert.equal(meter.source.target.neighborStep,20)
  assert.equal(meter.source.reference.sourceBandGap,null)
  assert.equal(movement(meter.source,b).reference.sourceBandGap,null)
  assert.equal(meter.source.gaps['target-reference'].meanY,-60)
})
test('uniform lift and an isolated lift have different costs',()=>{
  const meter=referenceWindows(frame,regions)
  const b=meter.read(frame.data.map(v=>v+5))
  const c=meter.read(mono([15,45,90,90,220,240,25,55,90,90,210,250]))
  assert.equal(movement(meter.source,b).gaps['target-protect'].meanY,0)
  assert.equal(movement(meter.source,b).protect.any255,1)
  assert.equal(movement(meter.source,c).gaps['target-protect'].meanY,5)
  assert.deepEqual(c.protect,meter.source.protect)
})
test('constant Y can hide a colour reversal and a single pixel has no neighbors',()=>{
  const data=Buffer.from([25,15,5,30,30,30])
  const regs={...regions,target:{label:'small',rect:[0,0,.5,1]}}
  const m=referenceWindows({info:{width:2,height:1},data,weights:[.5,0,.5]},regs)
  const b=m.read(Buffer.from([5,15,25,30,30,30]))
  const d=movement(m.source,b)
  assert.equal(d.target.meanY,0)
  assert.equal(d.target.redMinusBlue,-40)
  assert.equal(d.target.neighborStep,null)
  assert.equal(m.definition[0].count,1)
  assert.throws(()=>m.read(Buffer.alloc(4)))
  assert.throws(()=>windows({...regs,target:{rect:[.5,0,.5,1]}},2,1))
  assert.throws(()=>referenceWindows({...frame,weights:[1,1,1]},regs))
})
test('no row-edge wrap and no cross-window neighbors',()=>{
  const m=referenceWindows({...frame,data:mono([50,50,220,220,0,0,50,50,220,220,0,0])},regions)
  assert.equal(m.source.target.neighborStep,0)
  assert.equal(m.source.reference.neighborStep,0)
  assert.equal(m.source.protect.neighborStep,0)
  const p=referenceWindows({...frame,weights:[.228975,.691739,.079286]},regions)
  assert.equal(p.source.target.meanY,30)
})

const {cross}=require('./cross.cjs')
test('independent palette and curve variants are complete, not additive edits',()=>{
  const x={curve:[[0,0],[103,124],[255,255]],balance:[2,3,0]}
  const y={chroma:1.2,balance:[1,0,-1]}
  const variants=cross(x,y)
  assert.deepEqual(variants.map(v=>v.variants),[['00'],['11'],['01'],['10']])
  assert.deepEqual(variants[2].global,{curve:x.curve,...y})
  assert.deepEqual(variants[3].global,{curve:[[0,0],[255,255]],balance:x.balance,chroma:1})
  variants[2].global.balance[0]=40
  assert.equal(y.balance[0],1)
  assert.equal(cross({},{}).length,1)
  assert.equal(cross({},y).length,2)
  assert.throws(()=>cross({layers:[]},y))
  assert.throws(()=>cross({chroma:10},y))
})
