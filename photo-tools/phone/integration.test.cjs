'use strict'
const test=require('node:test'),assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),os=require('node:os')
const {promisify}=require('node:util'),exec=promisify(require('node:child_process').execFile)
const sharp=require('sharp')
const {chart}=require('./probe.cjs')
const {stamp,withStudio}=require('./studio.cjs')
const {prepare,localProof,gate}=require('./process.cjs')
const {run}=require('./room.cjs')
const {run:diagnose}=require('./edges.cjs')
const compare=require('../../sites/film-room/desk/compare.cjs')
const {raw,w,h}=chart()
async function fixture(t,icc){
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'phone-chart-'))
  const old=process.env.TOKI_ROLLS
  process.env.TOKI_ROLLS=root
  t.after(()=>{
    if(old===undefined)delete process.env.TOKI_ROLLS
    else process.env.TOKI_ROLLS=old
    fs.rmSync(root,{recursive:true,force:true})
  })
  const d=path.join(root,'trial','strip')
  fs.mkdirSync(d,{recursive:true})
  const file=n=>path.join(d,n), bytes=n=>fs.readFileSync(file(n)), read=n=>JSON.parse(bytes(n))
  const put=(n,b)=>fs.writeFileSync(file(n),Buffer.isBuffer(b)?b:JSON.stringify(b))
  const chart=sharp(raw,{raw:{width:w,height:h,channels:3}})
  const original=await (icc?chart.withIccProfile(icc):chart).png().toBuffer()
  const sha=stamp(original)
  put('original',original)
  put('info.json',{sha,expires:Date.now()/1000+1200})
  put('photo-plan.json',{source:{sha,pixels:[w,h],profile:icc||'srgb'},trial:{regions:{}}})
  put('vision.json',{photo:{sha},trial:{regions:{}}})
  const values=Buffer.from(Uint8Array.from({length:w*h},(_,i)=>Math.max(0,Math.min(255,(i%w)-128))))
  const mask=await sharp(values,{raw:{width:w,height:h,channels:1}}).toColourspace('b-w').png().toBuffer()
  put('weight.png',mask)
  const local={mask:'weight.png',reason:'测试色块的局部反差',area:'右侧柔边',protect:'左侧零值块',
    options:{chroma:.87,curve:[[0,0],[128,121],[255,255]]}}
  return {d,file,bytes,read,put,original,mask,local}
}

async function journal(d,n,base='none') {
  const code=`import review_photo as r,steps,sys
from pathlib import Path
d=Path(sys.argv[1])
name=sys.argv[2]
plan=r.read(d,'photo-plan.json')
plan['baseline']=sys.argv[3]
log=r.read(d,name+'.steps.json')
steps.check_external(log,r.digest(r.file(d,'original')),r.digest(r.file(d,name)))
steps.check_phone(d,name,log,plan,None,True,r.read,r.file,r.digest)`
  await exec('python3',['-c',code,d,n,base],{cwd:path.join(__dirname,'../../sites/film-room/desk')})
}

test('filename, plan, expiry and metadata checks fail closed on synthetic data',async t=>{
  const {d,put,read,original}=await fixture(t)
  await assert.rejects(run(['init',d,'../x']))
  await run(['init',d,'a'])
  await assert.rejects(run(['init',d,'a']),/EEXIST/)
  await assert.rejects(run(['init-local',d,'l','unknown.png']))
  await assert.rejects(prepare(original,'p3'),/sRGB/)
  await assert.rejects(prepare(Buffer.concat([original,Buffer.from('hdrgm:')]),'srgb'),/HDR/)
  put('directions.json',{new:true})
  await assert.rejects(run(['global',d,'a']),/intention/)
  put('info.json',{...read('info.json'),expires:1})
  await assert.rejects(run(['init',d,'b']),/expired/)
})
test('skip blank, full or colour masks without invoking libvips',async t=>{
  const {original}=await fixture(t)
  const frame=await prepare(original,'srgb')
  await assert.rejects(localProof(frame,original,{}),/mask/)
  for(const v of [0,255]){
    const mask=await sharp(Buffer.alloc(w*h,v),{raw:{width:w,height:h,channels:1}}).toColourspace('b-w').png().toBuffer()
    await assert.rejects(localProof(frame,mask,{}),/protected/)
  }
})
test('CLI libvips on a declared reference: zero outside, bounded feather, original ICC',{skip:!process.env.TOKI_VIPS},async t=>{
  for(const icc of ['srgb','p3']){
    const {d,read,put,local,bytes,original}=await fixture(t,icc)
    const planVision=read('vision.json')
    planVision.trial.regions={protect:{label:'locked',rect:[0,0,.25,1]},
      target:{label:'edit',rect:[.75,0,1,1]},reference:{label:'test',rect:[.25,0,.75,1]}}
    put('vision.json',planVision)
    put('photo-plan.json',{...read('photo-plan.json'),trial:planVision.trial})
    const plan=await run(['init-apple',d,'test'])
    const r=read(plan)
    put(plan,{...r,...local})
    await assert.rejects(run(['local',d,'test']),/label/)
    r.basis.confirmation='仅为模拟手机已调稿的数值色块，不含实机数据'
    put(plan,{...r,...local})
    const name=await run(['local',d,'test'])
    const log=read(name+'.steps.json')
    assert.equal(log.steps.length,2)
    const v=log.steps[0].parameters
    assert.ok(v.report.changed>0)
    assert.equal(v.report.protectedPixels,129*h)
    assert.equal(v.report.feather,254*h)
    assert.equal(v.observations.profile,icc)
    assert.deepEqual(v.observations.after.protect,v.observations.before.protect)
    assert.notDeepEqual(v.observations.after.target,v.observations.before.target)
    assert.ok(v.unmaskedTrialStats && !('stats' in v))
    assert.ok(v.blendError<=1)
    assert.equal(log.steps[1].parameters.colour,stamp((await sharp(original).metadata()).icc))
    assert.ok(bytes('original').equals(original))
    await journal(d,name,'original')
    await assert.rejects(journal(d,name),/底稿/)
    const goodMask=bytes('weight.png')
    put('weight.png',original)
    await assert.rejects(journal(d,name,'original'),/蒙版/)
    await assert.rejects(diagnose([d,'test']),/Changed file/)
    put('weight.png',goodMask)
    const check=read(await diagnose([d,'test']))
    assert.equal(check.origin,'declared Apple export')
    assert.deepEqual(Object.keys(check.stages),['local'])
    const {protect,target}=check.stages.local
    assert.equal(protect.adjacent.all.merged+protect.adjacent.all.separated,0)
    assert.equal(protect.fromInput.affected,0)
    assert.equal(protect.adjacent.all.meanStepBefore,protect.adjacent.all.meanStepAfter)
    assert.ok(target.adjacent.all.pairs>0)
    assert.equal(target.fromBase,null)
    assert.ok(bytes('original').equals(original))
    t.diagnostic(JSON.stringify({icc,report:v.report,blendError:v.blendError}))
  }
})
test('monotone ramps still expose lost headroom and shrunken shadow separation',async()=>{
  const fake=async raw=>async()=>({rgb:raw.map(v=>Math.max(0,Math.min(255,Math.round((v-16)*255/204))))})
  const proof=await gate(fake,{})
  assert.equal(proof.drop,0)
  assert.deepEqual(proof.ranges[1],{span0to48:40,span180to220:50,span220to255:0,
    leftBlackPlateau:17,rightWhitePlateau:36})
})
test('offline shader, swapped base sheet and Vips roundtrip, synthetic fixture only',{skip:!process.env.TOKI_WEBGL || !process.env.TOKI_VIPS},async t=>{
  const {d,put,read,bytes,local}=await fixture(t,'srgb')
  const regions={target:{label:'warm strip',rect:[.7,0,1,.7]},protect:{label:'dark',rect:[0,0,.2,.5]},
    reference:{label:'mid',rect:[.35,0,.6,.52]}}
  for(const n of ['vision.json','photo-plan.json'])put(n,{...read(n),trial:{regions}})
  await withStudio(async studio=>{
    await assert.rejects(gate(studio.session,{'light.highlights':-40,'light.brilliance':32,'light.shadows':40}),/reversal/)
    const high=await gate(studio.session,{'light.highlights':32})
    assert.ok(high.ranges.every(v=>v.rightWhitePlateau>=36 && v.span220to255===0))
    t.diagnostic(JSON.stringify(high.ranges))
    for(const name of ['tone','tint']){
      const file=await run(['init',d,name])
      const plan=read(file)
      const values=name==='tone'?{'鲜明度':14,'高光':-7,'阴影':24}:{'色温':12,'色调':2}
      Object.assign(plan.studio,values)
      put(file,{...plan,name,reason:'合成数值阶梯',translation:'独立设置，仅测试软件'})
      const out=await run(['global',d,name],fn=>fn(studio))
      const log=read(out+'.steps.json')
      assert.equal(log.steps[0].parameters.neutralExact,true)
      assert.equal(log.steps[0].parameters.check.drop,0)
      await journal(d,out)
      await assert.rejects(run(['global',d,name]),/new candidate/)
      if(name==='tone'){
        const {run:probe}=require('./isolate.cjs')
        const off=['鲜明度','高光','鲜明度+高光','鲜明度+高光+阴影']
        const diagnose=(...v)=>probe([d,name,...v],fn=>fn(studio))
        const before=fs.readdirSync(d)
        await assert.rejects(diagnose('锐度'),/already at zero/)
        await assert.rejects(probe([d,name,'高光'],fn=>fn({...studio,env:{version:'changed'}})),/same software/)
        const saved=await diagnose(...off)
        assert.deepEqual(fs.readdirSync(d).filter(k=>!before.includes(k)),[saved])
        const q=read(saved)
        assert.deepEqual(q.overview.full,log.steps[0].parameters.observations.after)
        assert.equal(q.trials.length,4)
        assert.deepEqual(q.trials.at(-1).offReadings,q.overview.source)
        assert.deepEqual(q.trials.at(-1).byRegion.all.addingBack,log.steps[0].parameters.stats.limits)
        assert.equal(q.trials[0].byRegion.target.onlyWith.high.length,3)
        assert.ok(q.trials[0].byRegion.all.fullMinusOff.maxChannelError>0)
        await assert.rejects(diagnose(...off),/saved diagnostic/)
        t.diagnostic('full minus off on numeric chart '+JSON.stringify(q.trials.map(t=>[
          t.off,t.byRegion.all.fullMinusOff.biasY,t.byRegion.target.fullMinusOff.biasY,t.byRegion.protect.fullMinusOff.biasY,
          t.byRegion.all.onlyWith.high,t.byRegion.all.onlyWith.low])))
      }
    }
  })
  const base=await compare.run(['base',d,'tone.png','tint.png'])
  const {key,focus}=JSON.parse(fs.readFileSync(base+'.json'))
  const name=path.basename(base)
  await assert.rejects(run(['init-local',d,'finish',name]),/both visual/)
  compare.run(['reveal',base,String(key.findIndex(c=>c.name==='tone.png')+1),'测试第一记录'])
  compare.run(['confirm',base,String(focus.order.indexOf('tone.png')+1),'测试第二记录'])
  const two=await run(['init-local',d,'two',name])
  assert.equal(read(two).basis.base,'tone.png')
  const triple=await compare.run(['cycle',d,'tone.png','tint.png'])
  const sheet=path.basename(triple)
  const m=read(sheet+'.json')
  const pick=order=>String(order.indexOf('tone.png')+1)
  compare.run(['reveal',triple,pick(m.key.map(c=>c.name)),'第一眼看到的地方'])
  compare.run(['confirm',triple,pick(m.focus.order),'换位后核实的反例'])
  await assert.rejects(run(['init-local',d,'finish',sheet]),/visual choices/)
  compare.run(['complete',triple,pick(m.focus.cycle.order),'末次观察的具体位置'])
  const plan=await run(['init-local',d,'finish',sheet])
  put(plan,{...read(plan),...local})
  const out=await run(['local',d,'finish'])
  const log=read(out+'.steps.json')
  assert.deepEqual(log.steps.map(s=>s.action),['global','local','export'])
  assert.equal(log.steps[1].parameters.basis.baseHash,stamp(bytes('tone.png')))
  await journal(d,out,'tone.png')
  await assert.rejects(journal(d,out,'tint.png'),/底稿/)
  for(const [suffix,problem] of [['.cycle.png',/对照页/],['.focus.png',/对照页/],
    ['.second.json',/意见/],['.first.json',/意见/],['.json',/清单/]]){
    const token=sheet+suffix
    const original=bytes(token)
    put(token,suffix==='.second.json'?{...read(token),response:{}}:Buffer.concat([original,Buffer.from(' ')]))
    await assert.rejects(journal(d,out,'tone.png'),problem)
    put(token,original)
  }
  await journal(d,out,'tone.png')
  await assert.rejects(compare.run(['base',d,'finish.png','tint.png']),/local edit/)
  const originalRecipe=bytes('tone.phone.json')
  const qp=read(await diagnose([d,'tone']))
  assert.deepEqual(Object.keys(qp.stages),['global'])
  const sheetBefore=bytes(sheet+'.review.json')
  put(sheet+'.review.json',{...read(sheet+'.review.json'),baseChoice:'tint.png'})
  await assert.rejects(diagnose([d,'finish']))
  put(sheet+'.review.json',sheetBefore)
  const beforeFiles=fs.readdirSync(d)
  const complete=await diagnose([d,'finish'])
  assert.deepEqual(fs.readdirSync(d).filter(k=>!beforeFiles.includes(k)),[complete])
  const qa=read(complete)
  assert.deepEqual(qa.stages.global,qp.stages.global)
  assert.equal(qa.stages.local.protect.adjacent.all.merged,0)
  assert.equal(qa.stages.local.protect.fromInput.affected,0)
  assert.ok(qa.stages.local.all.fromBase)
  assert.equal(qa.files['tone.phone.json'],stamp(originalRecipe))
  await assert.rejects(diagnose([d,'finish']),/saved diagnostic/)
  for(const phase of ['global','local'])t.diagnostic('Saved transition report '+phase+' '+JSON.stringify(qa.stages[phase].all))
  put('tone.phone.json',{...read('tone.phone.json'),name:'changed'})
  await assert.rejects(compare.run(['base',d,'tone.png','tint.png']),/recipe/)
  await assert.rejects(journal(d,out,'tone.png'),/文件已变化/)
  t.diagnostic(JSON.stringify(log.steps[1].parameters.report))
})

test('a custom selection is locked to one approved baseline, checked before the local step and journaled',async t=>{
  const {d,bytes,put,read,local}=await fixture(t,'srgb')
  const vision=read('vision.json')
  vision.trial.regions={protect:{label:'left',rect:[0,0,.21,1]},target:{label:'right',rect:[.62,.2,.8,.75]},
    reference:{label:'mid',rect:[.32,0,.52,1]}}
  put('vision.json',vision)
  const path=await run(['init-apple',d,'pick'])
  const recipe=read(path)
  recipe.basis.confirmation='模拟输入，无手机来源'
  const task={...recipe,...local,mask:'pick-mask.png'}
  put(path,task)
  await assert.rejects(run(['mask',d,'pick']),/explicit brush/)
  const brush={mix:.55,add:[{radius:47,feather:26,path:[[302,19],[374,125]]}],
    range:[28,88,216,252],protect:[{path:[[344,98]],radius:19,feather:6}],requireZero:true}
  put(path,{...task,brush})
  const saved=await run(['mask',d,'pick'])
  assert.equal(saved,'pick-mask.png')
  const original=bytes(saved)
  await assert.rejects(run(['mask',d,'pick']),/EEXIST/)
  put(path,{...task,brush:{...brush,mix:.8}})
  await assert.rejects(run(['local',d,'pick']),/brush changed/)
  put(path,{...task,brush})
  put(saved,bytes('weight.png'))
  await assert.rejects(run(['local',d,'pick']),/brush changed/)
  put(saved,original)
  if(!process.env.TOKI_VIPS)return
  const file=await run(['local',d,'pick'])
  const log=read(file+'.steps.json')
  const values=log.steps[0].parameters
  assert.deepEqual(values.brush,brush)
  assert.equal(values.coverage.zero,values.report.protectedPixels)
  assert.equal(values.coverage.windows.protect.peak,0)
  assert.ok(values.coverage.windows.target.selected>0)
  await journal(d,file,'original')
  values.brush.mix=.33
  put(file+'.steps.json',log)
  await assert.rejects(journal(d,file,'original'),/笔触/)
})

test('transition diagnostic checks files before writing, rejects a stale plan and never modifies a candidate',async t=>{
  const {d,put,bytes,read,original}=await fixture(t,'srgb')
  const plan=await run(['init',d,'range'])
  const q=read(plan)
  q.studio.曝光=.13
  put(plan,{...q,name:'Synthetic',translation:'Only checking a test journal',reason:'Numeric chart'})
  // A one-code merge on the upper end of the reference ramp.
  const stub=async f=>f({env:{version:'test'},session:async data=>async controls=>({
    rgb:controls['light.exposure']?data.map(v=>Math.min(255,v+1)):data,effective:{test:true}})})
  const result=await run(['global',d,'range'],stub)
  const check=()=>diagnose([d,'range'])
  const saved=bytes(result),prior=bytes(plan),before=bytes('photo-plan.json')
  await assert.rejects(diagnose([d,'../outside']))
  put(result,original)
  await assert.rejects(check(),/Changed file/)
  put(result,saved)
  put(plan,q)
  await assert.rejects(check(),/Changed file/)
  put(plan,prior)
  put('photo-plan.json',{...JSON.parse(before),trial:{regions:{target:{}}}})
  await assert.rejects(check())
  put('photo-plan.json',before)
  const log=read(result+'.steps.json')
  put(result+'.steps.json',{...log,steps:[log.steps[0],{...log.steps[1],parameters:{...log.steps[1].parameters,rgb:'wrong'}}]})
  await assert.rejects(check(),/RGB does not match/)
  put(result+'.steps.json',log)
  const report=read(await check())
  const all=report.stages.global.all
  assert.equal(all.adjacent.all.merged,all.adjacent.all.mergedByOne)
  assert.ok(all.adjacent.bright.merged>0)
  assert.equal(all.adjacent.all.pairs,2*w*h-w-h)
  assert.ok(bytes(result).equals(saved))
  assert.ok(bytes('original').equals(original))
  assert.deepEqual(Object.keys(report.stages.global),['all'])
  assert.equal(report.files[result],stamp(saved))
  await assert.rejects(check(),/already exists/)
})
