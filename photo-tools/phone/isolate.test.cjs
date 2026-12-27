'use strict'
const assert=require('node:assert/strict'),test=require('node:test')
const {groups,compareOff}=require('./isolate.cjs')
const {toStudio,blank}=require('./settings.cjs')

test('a named test changes only the tested controls, including the translated vignette sign',()=>{
  const recipe=blank()
  Object.assign(recipe,{name:'synthetic',reason:'test',translation:'only numeric'})
  Object.assign(recipe.studio,{曝光:.15,晕影:10,黑点:-3})
  const {controls:c}=toStudio(recipe)
  const g=groups(['曝光','晕影+黑点'],c)
  assert.deepEqual(g[0].controls,{...c,'light.exposure':0})
  assert.equal(g[0].controls['effects.vignette'],-10)
  assert.deepEqual(g[1].controls,{...c,'effects.vignette':0,'light.blackPoint':0})
  assert.equal(c['light.exposure'],.15)
  for(const args of [[],['晕影+黑点','黑点+晕影'],['曝光+曝光'],['曝光+'],['锐度'],['none']])
    assert.throws(()=>groups(args,c))
})
test('a return to a source endpoint does not count as newly clipped by this control',()=>{
  const original=Buffer.from([255,2,1, 217,234,250, 23,189,0, 1,0,0])
  const omitted=Buffer.from([245,2,1, 222,255,243, 23,182,4, 0,1,2])
  const full=Buffer.from([255,2,1, 255,255,254, 20,0,0, 0,0,0])
  const data=compareOff(original,omitted,full,2,{x1:0,y1:0,x2:2,y2:2})
  assert.deepEqual(data.onlyWith,{high:[1,0,0],low:[0,1,0]})
  assert.deepEqual(data.addingBack.high.enteredRGB,[2,0,0])
  assert.deepEqual(data.without.high.enteredRGB,[0,1,0])
  const r=compareOff(original,omitted,full,2,{x1:0,y1:0,x2:1,y2:1})
  assert.deepEqual(r.onlyWith.high,[0,0,0])
  assert.equal(r.fullMinusOff.biasRedMinusBlue,10)
  assert.equal(r.fullMinusOff.count,1)
  assert.equal(compareOff(original,full,full,2,{x1:0,y1:0,x2:2,y2:2}).fullMinusOff.equal,4)
})

test('the diagnostic stops on mismatched proof, changed pixels or expired inputs, without creating another photo',async t=>{
  const fs=require('node:fs'),os=require('node:os'),path=require('node:path')
  const sharp=require('sharp')
  const room=require('./room.cjs')
  const {stamp}=require('./studio.cjs')
  const {chart}=require('./probe.cjs')
  const {run}=require('./isolate.cjs')
  const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'isolate-test-'))
  const old=process.env.TOKI_ROLLS
  process.env.TOKI_ROLLS=tmp
  t.after(()=>{
    if(old===undefined)delete process.env.TOKI_ROLLS
    else process.env.TOKI_ROLLS=old
    fs.rmSync(tmp,{recursive:true,force:true})
  })
  const d=path.join(tmp,'sample','chart'),file=n=>path.join(d,n)
  fs.mkdirSync(d,{recursive:true})
  const put=(n,q)=>fs.writeFileSync(file(n),Buffer.isBuffer(q)?q:JSON.stringify(q))
  const get=n=>JSON.parse(fs.readFileSync(file(n)))
  const {raw,w,h}=chart()
  const original=await sharp(raw,{raw:{width:w,height:h,channels:3}}).png().toBuffer()
  const sha=stamp(original)
  put('original',original)
  put('info.json',{sha,expires:Date.now()/1000+600})
  put('photo-plan.json',{source:{sha,pixels:[w,h],profile:'srgb'},trial:{regions:{}}})
  put('vision.json',{photo:{sha},trial:{regions:{}}})
  const name=await room.run(['init',d,'trial']),r=get(name)
  Object.assign(r,{name:'诊断',reason:'仅测试',translation:'色阶测试'})
  r.studio.曝光=.1
  put(name,r)
  let drift=0,wrong=false
  const runner=async action=>action({env:{version:'mock'},session:async data=>async c=>{
    const v=c['light.exposure']?wrong?3:2:0
    drift++
    return {rgb:data.map(k=>Math.min(255,k+v)),effective:{test:true}}
  }})
  await room.run(['global',d,'trial'],runner)
  const probe=()=>run([d,'trial','曝光'],runner)
  const files=()=>fs.readdirSync(d)
  const before=files()
  wrong=true
  await assert.rejects(probe(),/not reproduced/)
  wrong=false
  put(name,{...r,reason:'different'})
  await assert.rejects(probe(),/saved trial/)
  put(name,r)
  assert.deepEqual(files(),before)
  const count=drift
  const diagnostic=await probe()
  assert.equal(drift-count,4)
  const q=get(diagnostic)
  assert.equal(q.overview,null)
  assert.equal(q.trials[0].rgb,stamp(raw))
  assert.equal(q.trials[0].byRegion.all.fullMinusOff.maxChannelError,2)
  assert.deepEqual(files().filter(n=>!before.includes(n)),[diagnostic])
  put('info.json',{sha,expires:1})
  await assert.rejects(probe(),/expired/)
})
