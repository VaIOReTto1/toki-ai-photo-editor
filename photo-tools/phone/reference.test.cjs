'use strict'
const assert=require('node:assert/strict'),test=require('node:test')
const fs=require('node:fs'),os=require('node:os'),path=require('node:path')
const sharp=require('sharp')
const {compare,run,valuesReport}=require('./reference.cjs')
const {names,zero}=require('./settings.cjs')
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
test('unadjusted export drift is distinct from an edit and never excuses the actual rendered gap',()=>{
  const v=n=>frame(Buffer.alloc(96,n))
  const measured=compare(v(126),v(140),v(130),regions,v(136))
  const target=measured.deltas.target
  assert.equal(target.candidateToReference.meanAbsRGB,10)
  assert.equal(target.control.neutralExportMinusInput.biasY,10)
  const bins=target.control.changesByInputY
  assert.deepEqual(bins.map(b=>b.n),[0,8,0])
  assert.deepEqual(bins.map(b=>b.deviceDeltaY),[null,4,null])
  assert.equal(bins[1].studioDeltaY,4)
  assert.equal(bins[1].meanAbsChangeDifferenceRGB,0)
  assert.equal(bins[1].meanAbsChangeDifferenceY,0)
  assert.equal(measured.sameRGB,false)
  assert.equal(measured.control.neutralEqualsOriginal,false)
  assert.equal(compare(v(126),v(140),v(130),regions).control,null)
  assert.throws(()=>compare(v(126),v(140),v(130),regions,{...v(130),icc:Buffer.from('new')}),/profiles/)
})
test('equal outputs need not have the same signed change and opposite errors can cancel',()=>{
  const v=n=>frame(Buffer.alloc(96,n))
  const m=compare(v(126),v(130),v(130),regions,v(134))
  assert.equal(m.sameRGB,true)
  const b=m.deltas.all.control.changesByInputY[1]
  assert.equal(b.oppositeAtLeastTwo,32)
  assert.equal(b.meanAbsChangeDifferenceY,8)
  const u=v(128),x=v(128),y=v(128)
  for(let k=0;k<96;k+=3)for(let j=0;j<3;j++){
    u.data[k+j]=[63,64,191,192][(k/3)%4]
    const d=(k/3)%8>=4?-2:2
    x.data[k+j]=u.data[k+j]+d
    y.data[k+j]=u.data[k+j]-d
  }
  const diff=compare(u,x,y,regions,u).deltas.all.control.changesByInputY
  assert.deepEqual(diff.map(b=>b.n),[8,16,8])
  for(const q of diff){
    assert.equal(q.oppositeAtLeastTwo,q.n)
    assert.equal(q.studioDeltaY,0)
    assert.equal(q.deviceDeltaY,0)
    assert.equal(q.meanAbsChangeDifferenceY,4)
  }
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
  assert.equal(v.entryMethod,'unknown')
  assert.deepEqual(v.actualPhoneValues,Object.fromEntries(names.map(k=>[k,null])))
  v.entryMethod='paste'
  v.actualPhoneValues.曝光=7
  put('control.png',original)
  Object.assign(v,{confirmed:true,deviceAndOS:'测试控制',alignmentCheck:'完全相同的数值阶梯',
    colourCheck:'相同编码',reference:'control.png'})
  const neutral={file:'neutral.png',confirmedZero:false,exportCheck:'合成同源对照，无真实设备'}
  put(form,{...v,neutralExport:neutral})
  await assert.rejects(run(['measure',d,'v']),/no edits/)
  neutral.confirmedZero=true
  put(form,{...v,neutralExport:{...neutral,file:'control.png'}})
  await assert.rejects(run(['measure',d,'v']),/separate/)
  put(form,{...v,neutralExport:{...neutral,file:'../other.png'}})
  await assert.rejects(run(['measure',d,'v']))
  put('neutral.png',original)
  put(form,{...v,neutralExport:neutral})
  const report=read(await run(['measure',d,'v']))
  assert.equal(report.neutralFileHash,sha)
  assert.equal(report.measurements.control.neutralEqualsReference,true)
  assert.equal(report.measurements.control.neutralEqualsOriginal,true)
  assert.equal(report.measurements.deltas.all.candidateToReference.p95MaxChannelError,2)
  assert.equal(report.referenceDecl.actualPhoneValues.曝光,7)
  assert.equal(report.suggestion.曝光,4)
  assert.equal(report.reportedValues.reported,1)
  assert.equal(report.reportedValues.unread.length,14)
  assert.equal(report.reportedValues.valuesEqual,false)
  assert.equal(report.reportedValues.method,'paste')
  assert.deepEqual(report.reportedValues.differences,[{control:'曝光',suggested:4,actual:7}])
  assert.equal(stamp(fs.readFileSync(file('original'))),sha)
  await assert.rejects(run(['measure',d,'v']),/EEXIST/)
})

test('copied, incomplete and prefilled slider reports cannot become matched manual reference values',()=>{
  const s={...zero(),曝光:12,黑点:-6,鲜明度:32}
  const check=(entryMethod,actualPhoneValues)=>valuesReport({entryMethod,actualPhoneValues},s)
  const complete=check('manual',s)
  assert.equal(complete.manualAndAllValuesEqual,true)
  assert.equal(complete.valuesEqual,true)
  assert.equal(complete.reported,15)
  assert.equal(complete.unread.length,0)
  for(const method of ['paste','mixed','unknown']){
    const r=check(method,s)
    assert.equal(r.valuesEqual,true)
    assert.equal(r.manualAndAllValuesEqual,false)
  }
  const some=check('manual',{...s,亮度:null})
  assert.equal(some.valuesEqual,null)
  assert.deepEqual(some.unread,['亮度'])
  assert.equal(some.reported,14)
  assert.equal(some.manualAndAllValuesEqual,false)
  const old=valuesReport({actualPhoneValues:s},s)
  assert.equal(old.legacy,true)
  assert.equal(old.reported,0)
  assert.equal(old.valuesEqual,null)
  const different=check('mixed',{...s,曝光:0,黑点:null})
  assert.equal(different.valuesEqual,false)
  assert.equal(different.differences[0].actual,0)
  assert.throws(()=>check('guess',s))
  assert.throws(()=>check('manual',{...s,黑点:-101}))
  assert.throws(()=>check('manual',{...s,亮度:'0'}))
  assert.throws(()=>check('manual',{...s,额外:0}))
  assert.throws(()=>check('manual',{曝光:12}))
})
