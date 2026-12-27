// The directory belongs to one live offline/desk session. No site or queue access.
'use strict'
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {stamp}=require('./studio.cjs')
const {active,child}=require('../../sites/film-room/desk/compare.cjs')
const evidence=require('../../sites/film-room/desk/base-evidence.cjs')
const {prepare,globalProof,localProof}=require('./process.cjs')
const {blank,line}=require('./settings.cjs')
const serialize=o=>JSON.stringify(o,null,2)+'\n'
const step=(n,action,area,reason,parameters)=>({n,action,area,reason,parameters,decision:'keep'})

function workroom(folder){
  const dir=fs.realpathSync(folder)
  const info=active(dir)
  const file=n=>path.join(dir,n)
  const read=n=>fs.readFileSync(child(dir,n))
  const doc=n=>JSON.parse(read(n))
  function state(){
    const current=active(dir)
    assert.equal(current.sha,info.sha)
    assert.equal(current.expires,info.expires)
    const vision=read('vision.json'),plan=doc('photo-plan.json')
    assert.equal(JSON.parse(vision).photo.sha,current.sha)
    assert.equal(plan.source.sha,current.sha)
    return {source:current.sha,vision:stamp(vision),
      direction:fs.existsSync(file('directions.json'))?stamp(read('directions.json')):null,
      pixels:plan.source.pixels,profile:plan.source.profile}
  }
  const locked=state()
  const write=(name,b)=>{
    assert.deepEqual(state(),locked)
    fs.writeFileSync(file(name),b,{flag:'wx',mode:0o600})
  }
  return {dir,file,read,doc,locked,write}
}

function localBasis(room,kind,sheet){
  if(kind==='apple'){
    assert.ok(!sheet,'Already edited on the phone, no Toki base sheet')
    return {kind,base:'original',baseHash:room.locked.source,confirmation:''}
  }
  assert.equal(kind,'chosen')
  assert.match(sheet,/^compare-[0-9a-f]{12}\.png$/)
  const decision=evidence.check(room.file(sheet))
  const selected=room.doc(sheet+'.review.json').baseChoice
  assert.ok(selected,'The planned views did not agree on a base')
  const baseHash=stamp(room.read(selected))
  const record={kind,sheet,decision:decision.decision,base:selected,baseHash}
  if(selected!=='original'){
    const log=room.read(selected+'.steps.json'),prior=JSON.parse(log)
    assert.equal(prior.phase,'global','Select a Photo Studio global draft or original')
    assert.deepEqual(prior.locked,room.locked)
    assert.equal(prior.result,baseHash)
    assert.equal(prior.source,room.locked.source)
    record.journal=stamp(log)
  }
  return record
}

async function run([cmd,folder,name,sheet,...extras],runner){
  assert.ok(['init','init-local','init-apple','global','mask','local'].includes(cmd))
  assert.ok(!extras.length && (cmd==='init-local'?!!sheet:!sheet))
  assert.ok(/^[a-zA-Z0-9_-]{1,64}$/.test(name||'')&&!/^(original|before|after|vision|info|pair|photo-plan|directions|compare-.*)$/.test(name))
  const room=workroom(folder),{dir,file,read,doc,locked,write}=room
  const recipeName=name+'.phone.json',pngName=name+'.png',logName=pngName+'.steps.json'
  if(cmd.startsWith('init')){
    const draft=cmd==='init'?blank():{basis:localBasis(room,cmd==='init-apple'?'apple':'chosen',sheet),
      mask:'',area:'',reason:'',protect:'',options:{}}
    if(cmd==='init-apple'){
      assert.equal(stamp(read('original')),locked.source)
      if(require.main===module)console.error('核对本工作目录 original 已是手机确认稿。不会自动使用旁边的参考文件。输入',
        locked.source.slice(0,12),locked.pixels.join('×'),locked.profile)
    }
    write(recipeName,serialize({...draft,...locked}))
    return recipeName
  }
  for(const n of [pngName,logName,pngName+'.proof.json'])assert.ok(!fs.existsSync(file(n)),'Use a new candidate name')
  const recipe=read(recipeName),r=JSON.parse(recipe)
  for(const k of Object.keys(locked))assert.deepEqual(r[k],locked[k],'Different source or intention')
  const source=read('original')
  assert.equal(stamp(source),locked.source)
  const regions=doc('vision.json').trial?.regions
  const reason=line(r.reason)
  const steps=[]
  let result,basis,mask
  if(cmd==='global'){
    assert.deepEqual(Object.keys(r).sort(),Object.keys({...blank(),...locked}).sort())
    const frame=await prepare(source,locked.profile)
    assert.deepEqual([frame.info.width,frame.info.height],locked.pixels)
    result=await globalProof(frame,r,runner,regions)
    steps.push(step(1,'global','全幅',reason,result.values))
  }else{
    const b=r.basis
    basis=localBasis(room,b.kind,b.sheet)
    if(b.kind==='apple')basis.confirmation=line(b.confirmation)
    assert.deepEqual(b,basis,'Unconfirmed or modified baseline')
    const base=read(b.base)
    assert.equal(stamp(base),b.baseHash)
    if(b.journal){
      const log=doc(b.base+'.steps.json')
      assert.equal(log.steps.at(-1).action,'export')
      steps.push(...log.steps.slice(0,-1))
    }
    assert.match(r.mask,/^[a-zA-Z0-9_-]+\.png$/)
    assert.ok(![pngName,b.base].includes(r.mask))
    const protect=line(r.protect),area=line(r.area)
    const frame=await prepare(base,locked.profile,false)
    assert.deepEqual([frame.info.width,frame.info.height],locked.pixels)
    let drawing={}
    if(Object.hasOwn(r,'brush')){
      assert.equal(r.mask,name+'-mask.png','Draw into a new candidate-specific mask')
      const drawn=await require('./brush.cjs').render(frame,r.brush,regions)
      if(cmd==='mask'){
        assert.equal(stamp(read(recipeName)),stamp(recipe))
        assert.equal(stamp(read(b.base)),b.baseHash)
        assert.deepEqual(localBasis(room,basis.kind,basis.sheet),
          basis.kind==='apple'?{...basis,confirmation:''}:basis)
        write(r.mask,drawn.png)
        if(require.main===module)console.error('只写入灰度选区。请检查位置和边缘。',JSON.stringify(drawn.coverage))
        return r.mask
      }
      mask=read(r.mask)
      assert.ok(drawn.png.equals(mask),'Selection or brush changed since inspection')
      drawing={brush:r.brush,coverage:drawn.coverage}
    }else{
      assert.ok(cmd==='local','Provide explicit brush instructions before drawing a mask')
      mask=read(r.mask)
    }
    result=await localProof(frame,mask,r.options,dir,regions)
    steps.push(step(steps.length+1,'local',area,reason,{...result.values,...drawing,protect,basis,
      maskFile:r.mask,software:result.tool,version:result.toolVersion}))
  }
  const {png,tool,toolVersion,output}=result
  assert.equal(stamp(read(recipeName)),stamp(recipe))
  assert.equal(stamp(read('original')),locked.source)
  if(basis){
    assert.equal(stamp(read(r.mask)),stamp(mask))
    assert.deepEqual(localBasis(room,basis.kind,basis.sheet),
      basis.kind==='apple'?{...basis,confirmation:''}:basis)
  }
  assert.deepEqual(output.dimensions,locked.pixels)
  steps.push(step(steps.length+1,'export','全幅','检查无损候选、原尺寸与原色彩配置',output))
  const log={version:1,workflow:'phone-v1',phase:cmd,source:locked.source,result:stamp(png),locked,recipe:stamp(recipe),
    tool,toolVersion,steps,recordedAt:new Date().toISOString(),status:'candidate only'}
  write(pngName,png)
  write(logName,serialize(log))
  return pngName
}
module.exports={run,workroom,localBasis}
if(require.main===module)run(process.argv.slice(2)).then(console.log).catch(e=>{console.error(e.message);process.exitCode=1})
