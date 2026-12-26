'use strict'
const assert=require('node:assert/strict'),test=require('node:test')
const fs=require('node:fs'),os=require('node:os'),path=require('node:path')
const sharp=require('sharp')
const {compare,run}=require('./reference.cjs')
const {chart}=require('./probe.cjs')
const {stamp}=require('./studio.cjs')
const room=require('./room.cjs')
const regions={
  target:{rect:[0,0,.5,.5],label:'left'},
  reference:{rect:[.5,0,1,.5],label:'right'},
  protect:{rect:[0,.5,1,1],label:'bottom'}
}
const frame=data=>({data,info:{width:8,height:4,channels:3},profile:'srgb'})
test('a good global average can hide a bad region and cancelling colour casts',()=>{
  const a=frame(Buffer.alloc(96,128)),b=frame(Buffer.from(a.data))
  for(let i=0;i<16;i++)b.data[3*i]+=i%8<4?10:-10
  const m=compare(a,a,b,regions)
  assert.equal(m.sameRGB,false)
  assert.equal(m.deltas.all.candidateToReference.biasY,0)
  assert.equal(m.deltas.all.candidateToReference.equal,16)
  assert.equal(m.deltas.target.candidateToReference.biasRedMinusBlue,10)
  assert.equal(m.deltas.reference.candidateToReference.biasRedMinusBlue,-10)
  assert.equal(m.deltas.protect.candidateToReference.maxChannelError,0)
  assert.equal(m.deltas.all.candidateToReference.p95MaxChannelError,10)
  assert.equal(compare(a,a,a,regions).sameRGB,true)
  assert.throws(()=>compare(a,{...a,icc:Buffer.from('tag')},b,regions),/profiles/)
  assert.throws(()=>compare(a,{...a,info:{width:4,height:8,channels:3}},b,regions),/dimensions/)
})
test('diagnostic needs a confirmed export and reports separate values, without invoking a phone',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'reference-blocks-'))
  const old=process.env.TOKI_ROLLS
  process.env.TOKI_ROLLS=root
  t.after(()=>{
    if(old===undefined)delete process.env.TOKI_ROLLS
    else process.env.TOKI_ROLLS=old
    fs.rmSync(root,{recursive:true,force:true})
  })
  const d=path.join(root,'test','chart')
  fs.mkdirSync(d,{recursive:true})
  const file=k=>path.join(d,k),read=k=>JSON.parse(fs.readFileSync(file(k)))
  const put=(k,v)=>fs.writeFileSync(file(k),Buffer.isBuffer(v)?v:JSON.stringify(v))
  const {raw,w,h}=chart()
  const original=await sharp(raw,{raw:{width:w,height:h,channels:3}}).png().toBuffer()
  const sha=stamp(original)
  put('original',original)
  put('info.json',{sha,expires:Date.now()/1000+100})
  put('vision.json',{photo:{sha},trial:{regions}})
  put('photo-plan.json',{source:{sha,pixels:[w,h],profile:'srgb'},trial:{regions}})
  const name=await room.run(['init',d,'v'])
  const r=read(name)
  r.studio.曝光=.1
  r.ios.曝光=4
  Object.assign(r,{name:'数值阶梯',reason:'测试同帧',translation:'非真机测试'})
  put(name,r)
  // Synthetic transform only, to exercise the journal contract without WebGL or device data.
  const runner=async f=>f({env:{version:'test'},session:async raw=>async s=>({
    rgb:s['light.exposure']?raw.map(v=>Math.min(255,v+2)):raw,effective:{test:true}})})
  await room.run(['global',d,'v'],runner)
  const change=read('v.png.steps.json').steps[0].parameters
  assert.equal(change.observations.before.target.meanY,63.5)
  assert.equal(change.observations.change.target.meanY,2)
  assert.equal(change.observations.definition[2].label,'bottom')
  assert.equal(change.check.ranges[0].rightWhitePlateau,3)
  const form=await run(['init',d,'v'])
  await assert.rejects(run(['measure',d,'v']),/Confirm/)
  const v=read(form)
  v.actualPhoneValues.曝光=7
  put('control.png',original)
  Object.assign(v,{confirmed:true,deviceAndOS:'测试控制',alignmentCheck:'完全相同的数值阶梯',
    colourCheck:'相同编码',reference:'control.png'})
  put(form,v)
  const report=read(await run(['measure',d,'v']))
  assert.equal(report.measurements.deltas.all.candidateToReference.p95MaxChannelError,2)
  assert.equal(report.referenceDecl.actualPhoneValues.曝光,7)
  assert.equal(report.suggestion.曝光,4)
  assert.equal(stamp(fs.readFileSync(file('original'))),sha)
  await assert.rejects(run(['measure',d,'v']),/EEXIST/)
})
