const test=require('node:test')
const assert=require('node:assert/strict')
const {locate}=require('./inspect.cjs')
const regions={
  target:{label:'top left',rect:[0,0,.5,.5]},
  reference:{label:'top right',rect:[.5,0,1,.5]},
  protect:{label:'bottom row',rect:[0,.5,1,1]}
}
const data=Buffer.from([115,104,90, 25,35,45, 180,20,20, 50,50,50])
const frame={data,info:{width:2,height:2},weights:[.5,.5,0]}

test('a nonempty spatial mask can hit zero pixels after hue selection',()=>{
  const layer={mix:1,mask:Buffer.from([255,255,0,0]),hue:[120,5,10]}
  const {summary:s,raw}=locate(frame,data,data,layer,regions)
  assert.equal(s.spatial,2)
  assert.equal(s.selected,0)
  assert.equal(s.changed,0)
  assert.equal(s.centerPercent,null)
  assert.equal(raw[0],raw[1])
  assert.equal(s.areas.target.percent,0)
})
test('the locator counts native pixels and uses maximum RGB delta, even at constant lightness',()=>{
  const after=Buffer.from(data)
  after[0]+=8
  after[1]-=8
  after[11]+=24
  const {summary:s,raw,info}=locate(frame,data,after,null,regions,1)
  assert.deepEqual(s.centerPercent,[62.5,62.5])
  assert.equal(s.areas.reference.changed,0)
  assert.equal(s.areas.protect.percent,50)
  assert.equal(s.areas.protect.meanMaxChannelDelta,12)
  assert.equal(s.areas.target.changed,1)
  assert.equal(s.changed,2)
  assert.equal(s.peak,24)
  assert.equal(info.width,1)
  assert.deepEqual([...raw],[255,64,135])
  assert.throws(()=>locate(frame,data,after,null,{...regions,target:{rect:[0,0,1,5]}}))
})
