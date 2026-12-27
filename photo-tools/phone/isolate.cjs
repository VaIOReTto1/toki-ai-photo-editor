'use strict'
// Optional diagnostic for a *saved global candidate*, before considering a local fix.
// Re-render the same source without each requested control (or group). No image
// files, decisions, inferred slider settings or acceptance thresholds are created.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const {stamp,withStudio}=require('./studio.cjs')
const {workroom}=require('./room.cjs')
const {fields,names,toStudio}=require('./settings.cjs')
const {prepare,endpoints}=require('./process.cjs')
const {difference}=require('./reference.cjs')
const {windows,referenceWindows}=require('../../sites/film-room/desk/relations.cjs')
const weights=[.2126,.7152,.0722]

function groups(args,controls){
  assert.ok(args.length>=1&&args.length<=15,'Name the controls to check')
  const list=args.map(q=>{
    const entries=q.split('+').map(s=>names.indexOf(s)).sort((a,b)=>a-b)
    assert.ok(entries[0]>=0&&entries.length===new Set(entries).size,'Unknown or repeated control')
    const copy={...controls}
    for(const i of entries){
      assert.ok(controls[fields[i]],'Cannot disable a control already at zero')
      copy[fields[i]]=0
    }
    return {off:entries.map(i=>names[i]),controls:copy}
  })
  assert.equal(new Set(list.map(q=>q.off.join('+'))).size,list.length,'Duplicate comparison')
  return list
}
function compareOff(source,omitted,whole,width,rect){
  assert.equal(source.length,omitted.length)
  assert.equal(source.length,whole.length)
  const without=endpoints(source,omitted,width,rect)
  const addingBack=endpoints(omitted,whole,width,rect)
  const fullMinusOff=difference(whole,omitted,width,rect)
  // Use three arrays to avoid counting an endpoint present on the source
  // as newly clipped, even when it returns only in the full render.
  const {x1,x2,y1,y2}=rect
  const onlyWith={high:[0,0,0],low:[0,0,0]}
  for(let y=y1;y<y2;y++)for(let i=(width*y+x1)*3;i<(width*y+x2)*3;i++){
    if(source[i]!==255&&omitted[i]!==255&&whole[i]===255)onlyWith.high[i%3]++
    if(source[i]!==0&&omitted[i]!==0&&whole[i]===0)onlyWith.low[i%3]++
  }
  return {fullMinusOff,onlyWith,without,addingBack}
}

async function run([dir,name,...args],runner=withStudio){
  assert.match(name,/^[a-zA-Z0-9_-]{1,64}$/)
  const {file,read,doc,locked,write}=workroom(dir)
  const png=name+'.png',recipe=name+'.phone.json',journal=png+'.steps.json'
  const steps=read(journal),record=JSON.parse(steps)
  assert.ok(record.phase==='global'&&record.workflow==='phone-v1','Reopen a saved global draft')
  assert.deepEqual(record.locked,locked)
  assert.equal(record.source,locked.source)
  assert.equal(locked.profile,'srgb')
  const config=doc(recipe)
  const {controls}=toStudio(config)
  const [first,output]=record.steps
  assert.equal(first.action,'global')
  assert.equal(output.action,'export')
  assert.deepEqual(first.parameters.controls,controls)
  const plan=groups(args,controls)
  const code=stamp(Buffer.from(JSON.stringify(plan.map(q=>q.off)))).slice(0,16)
  const report=name+'.isolate-'+code+'.json'
  assert.ok(!fs.existsSync(file(report)),'Read the saved diagnostic instead')
  const hashes={original:locked.source,[png]:record.result,[recipe]:record.recipe,[journal]:stamp(steps)}
  function unchanged(){
    for(const [n,h]of Object.entries(hashes))assert.equal(stamp(read(n)),h,'Recheck saved '+n)
    assert.deepEqual(doc('photo-plan.json').trial.regions,doc('vision.json').trial.regions)
  }
  unchanged()
  const input=await prepare(read('original'),locked.profile)
  const proof=await prepare(read(png),locked.profile)
  const {width,height}=input.info
  for(const q of [input,proof])assert.deepEqual([q.info.width,q.info.height,q.info.channels],[...locked.pixels,3])
  assert.deepEqual(Buffer.from(proof.icc||[]),Buffer.from(input.icc||[]))
  assert.equal(stamp(proof.data),output.parameters.rgb)
  const regions=doc('vision.json').trial.regions
  const meter=regions&&Object.keys(regions).length?referenceWindows({...input,weights},regions):null
  const rects=[{role:'all',x1:0,x2:width,y1:0,y2:height},...(meter?windows(regions,width,height):[])]
  const info=await runner(async({session,env})=>{
    assert.deepEqual(env,first.parameters.engine,'Check the same software and renderer first')
    const render=await session(input.data,width,height)
    assert.ok((await render({})).rgb.equals(input.data),'Neutral changed the source')
    const saved=await render(controls)
    assert.ok(saved.rgb.equals(proof.data),'Global result not reproduced')
    assert.deepEqual(saved.effective,first.parameters.effective)
    const trials=[]
    for(const off of plan){
      // Each render starts from the same unmodified input, never the previous result.
      const {rgb,effective}=await render(off.controls)
      assert.equal(rgb.length,input.data.length)
      if(!Object.values(off.controls).some(Boolean))assert.ok(rgb.equals(input.data))
      const byRegion={}
      for(const rect of rects)byRegion[rect.role]=compareOff(input.data,rgb,proof.data,width,rect)
      trials.push({...off,effective,rgb:stamp(rgb),offReadings:meter?.read(rgb)??null,byRegion})
    }
    assert.ok((await render(controls)).rgb.equals(proof.data),'Global result drifted')
    return {env,trials}
  })
  unchanged()
  const result={purpose:'diagnostic only, global proof versus the same render with named values zeroed',
    hashes,locked,controls,studioInput:config.studio,units:'encoded sRGB 8-bit, signed change = full minus off',
    overview:meter?{definition:meter.definition,source:meter.source,full:meter.read(proof.data)}:null,
    fullRGB:output.parameters.rgb,...info}
  write(report,JSON.stringify(result,null,2)+'\n')
  return report
}
module.exports={groups,compareOff,run}
if(require.main===module)run(process.argv.slice(2)).then(console.log).catch(e=>{console.error(e.message);process.exitCode=1})
