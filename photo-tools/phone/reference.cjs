// Optional numerical comparison with an actual, co-registered Apple render.
// No resampling, auto alignment, quality grade, adjustment, uploading or publication.
'use strict'
const assert=require('node:assert/strict')
const {workroom}=require('./room.cjs')
const {prepare}=require('./process.cjs')
const {stamp}=require('./studio.cjs')
const {check,line,names}=require('./settings.cjs')
const {windows,referenceWindows}=require('../../sites/film-room/desk/relations.cjs')
const weights=[.2126,.7152,.0722]
const round=x=>Math.round(x*1000)/1000
function percentile(hist,n){
  let count=0
  for(let i=0;i<hist.length;i++)if((count+=hist[i])>=Math.ceil(.95*n))return i
  throw Error('Empty area')
}
function difference(a,b,w,rect){
  const {x1,x2,y1,y2}=rect
  const count=(x2-x1)*(y2-y1),hist=new Uint32Array(256)
  let equal=0,maximum=0,absY=0,bias=0,near=0,absolute=0,rb=0,green=0
  for(let y=y1;y<y2;y++)for(let x=x1;x<x2;x++){
    const k=3*(y*w+x)
    const r=a[k]-b[k],g=a[k+1]-b[k+1],bl=a[k+2]-b[k+2]
    const delta=r*weights[0]+g*weights[1]+bl*weights[2]
    const d=Math.max(Math.abs(r),Math.abs(g),Math.abs(bl))
    hist[d]++
    if(!d)equal++
    if(d<=1)near++
    maximum=Math.max(d,maximum)
    absolute+=Math.abs(r)+Math.abs(g)+Math.abs(bl)
    rb+=r-bl;green+=g-.5*(r+bl)
    absY+=Math.abs(delta);bias+=delta
  }
  return {count,equal,withinOne:near,maxChannelError:maximum,p95MaxChannelError:percentile(hist,count),
    meanAbsRGB:round(absolute/(count*3)),meanAbsY:round(absY/count),biasY:round(bias/count),
    biasRedMinusBlue:round(rb/count),biasGreen:round(green/count)}
}
// A fresh no-adjustment export can reveal a file-conversion difference.
// Signed changes use each route's own input. Keep absolute output differences
// alongside them. Recompression and nonlinear operations need not commute.
function changes(source,neutral,reference,proof,w,{x1,x2,y1,y2}){
  const sums=['0-63','64-191','192-255'].map(inputY=>({inputY,n:0,studio:0,device:0,
    absError:0,absRGB:0,oppositeAtLeastTwo:0}))
  const luma=(r,g,b)=>2126*r+7152*g+722*b
  for(let y=y1;y<y2;y++)for(let x=x1;x<x2;x++){
    const k=3*(y*w+x)
    const v=luma(source[k],source[k+1],source[k+2])
    const m=sums[v<640000?0:v<1920000?1:2]
    const dr=proof[k]-source[k],dg=proof[k+1]-source[k+1],db=proof[k+2]-source[k+2]
    const ar=reference[k]-neutral[k],ag=reference[k+1]-neutral[k+1],ab=reference[k+2]-neutral[k+2]
    const fromTool=luma(dr,dg,db),fromPhone=luma(ar,ag,ab)
    m.n++
    m.studio+=fromTool
    m.device+=fromPhone
    m.absError+=Math.abs(fromTool-fromPhone)
    m.absRGB+=Math.abs(dr-ar)+Math.abs(dg-ag)+Math.abs(db-ab)
    if(Math.abs(fromTool)>=20000&&Math.abs(fromPhone)>=20000&&fromTool*fromPhone<0)m.oppositeAtLeastTwo++
  }
  return sums.map(({inputY,n,studio,device,absError,absRGB,oppositeAtLeastTwo})=>({
    inputY,n,studioDeltaY:n?round(studio/(n*10000)):null,deviceDeltaY:n?round(device/(n*10000)):null,
    meanAbsChangeDifferenceY:n?round(absError/(n*10000)):null,
    meanAbsChangeDifferenceRGB:n?round(absRGB/(3*n)):null,oppositeAtLeastTwo}))
}
function compare(input,reference,proof,regions,neutral=null){
  const {data,info,icc,profile}=input
  const {width:w,height:h}=info
  assert.equal(profile,'srgb')
  for(const q of [reference,proof,...(neutral?[neutral]:[])]){
    assert.deepEqual([q.info.width,q.info.height,q.info.channels,q.profile],[w,h,3,profile],
      'Different dimensions or colour space. Do not resize or convert to force a match')
    assert.ok(Buffer.from(icc||[]).equals(q.icc||Buffer.alloc(0)),
      'Different or missing colour profiles. Compare colour-managed exports separately')
    assert.equal(q.data.length,w*h*3)
  }
  const defs=windows(regions,w,h)
  const meter=referenceWindows({data,info,weights},regions)
  const rows=[{role:'all',x1:0,x2:w,y1:0,y2:h},...defs]
  const deltas={}
  for(const r of rows){
    deltas[r.role]={originalToReference:difference(data,reference.data,w,r),
      candidateToReference:difference(proof.data,reference.data,w,r)}
    if(neutral)deltas[r.role].control={
      neutralExportMinusInput:difference(neutral.data,data,w,r),
      changesByInputY:changes(data,neutral.data,reference.data,proof.data,w,r)
    }
  }
  return {units:'8-bit display sRGB, signed bias = tested image minus reference',
    control:neutral?{basis:'Studio minus input vs device minus neutral export. Input Y code bins, floored.',
      neutralEqualsOriginal:neutral.data.equals(data),neutralEqualsReference:neutral.data.equals(reference.data)}:null,
    sameRGB:proof.data.equals(reference.data),size:[w,h],regions:meter.definition,
    original:meter.source,reference:meter.read(reference.data),candidate:meter.read(proof.data),deltas}
}

// A suggestion is not evidence from a device. Older forms were prefilled from
// suggestions, so their figures cannot be counted as individually read sliders.
function valuesReport(settings,suggestion){
  check(suggestion)
  const legacy=!Object.hasOwn(settings,'entryMethod')
  const method=legacy?'unknown':settings.entryMethod
  assert.ok(['manual','paste','mixed','unknown'].includes(method),'Unknown entry method')
  const actual=settings.actualPhoneValues
  assert.ok(actual&&typeof actual==='object'&&!Array.isArray(actual))
  assert.deepEqual(Object.keys(actual).sort(),[...names].sort(),'Keep all slider names. Use null for an unread value')
  // Numeric validation only. Never write this temporary stand-in into the report.
  check(Object.fromEntries(names.map(k=>[k,actual[k]===null?0:actual[k]])))
  const unread=names.filter(k=>legacy||actual[k]===null)
  const differences=names.filter(k=>!legacy&&actual[k]!==null&&suggestion[k]!==actual[k])
    .map(control=>({control,suggested:suggestion[control],actual:actual[control]}))
  const valuesEqual=differences.length?false:unread.length?null:true
  return {method,legacy,reported:names.length-unread.length,unread,differences,valuesEqual,
    manualAndAllValuesEqual:method==='manual'&&valuesEqual===true}
}

async function run([cmd,dir,base,...extra]){
  assert.ok(['init','measure'].includes(cmd)&&!extra.length&&/^[a-zA-Z0-9_-]{1,64}$/.test(base||''))
  const room=workroom(dir),{read,doc,write,locked}=room
  assert.equal(locked.profile,'srgb')
  const candidate=base+'.png',journal=candidate+'.steps.json',notes=base+'.phone.json'
  const form=base+'.match.json',output=base+'.match-report.json'
  const report=doc(journal),record=doc(notes)
  assert.equal(report.workflow,'phone-v1')
  assert.equal(report.phase,'global')
  assert.deepEqual(report.locked,locked)
  assert.equal(report.recipe,stamp(read(notes)))
  assert.equal(report.result,stamp(read(candidate)))
  assert.equal(report.source,locked.source)
  const bound={locked,journal:stamp(read(journal)),candidate:report.result}
  check(record.ios)
  if(cmd==='init'){
    write(form,JSON.stringify({...bound,reference:'',deviceAndOS:'',alignmentCheck:'',colourCheck:'',
      neutralExport:null,
      entryMethod:'unknown',actualPhoneValues:Object.fromEntries(names.map(key=>[key,null])),
      filter:'无',framing:'原幅',confirmed:false},null,2)+'\n')
    return form
  }
  const log=read(form),settings=JSON.parse(log)
  for(const k of Object.keys(bound))assert.deepEqual(settings[k],bound[k])
  assert.equal(settings.confirmed,true,'Confirm the actual values, same capture, same frame, SDR and export')
  for(const k of ['deviceAndOS','alignmentCheck','colourCheck'])line(settings[k])
  assert.equal(settings.filter,'无')
  assert.equal(settings.framing,'原幅')
  const reportedValues=valuesReport(settings,record.ios)
  assert.match(settings.reference,/^[a-zA-Z0-9_-]+\.(?:png|jpg|jpeg)$/i)
  assert.ok(settings.reference!==candidate)
  const plan=doc('photo-plan.json'),regions=doc('vision.json').trial.regions
  assert.deepEqual(plan.trial.regions,regions)
  const files=['original',settings.reference,candidate,form,journal,notes]
  const control=settings.neutralExport
  if(control!=null){
    assert.equal(control.confirmedZero,true,'Check that no edits or filter were applied to the control')
    line(control.exportCheck)
    assert.match(control.file,/^[a-zA-Z0-9_-]+\.(?:png|jpg|jpeg)$/i)
    assert.ok(!files.includes(control.file),'Use a separate unadjusted export')
    files.push(control.file)
  }
  const hashes=files.map(n=>stamp(read(n)))
  assert.equal(hashes[0],locked.source)
  assert.equal(hashes[2],report.result)
  assert.equal(hashes[3],stamp(log))
  assert.equal(hashes[4],bound.journal)
  assert.equal(hashes[5],report.recipe)
  const frames=[]
  for(const n of files.slice(0,3))frames.push(await prepare(read(n),locked.profile))
  const neutral=control?await prepare(read(control.file),locked.profile):null
  const measured=compare(...frames,regions,neutral)
  assert.deepEqual(measured.size,locked.pixels)
  assert.deepEqual(files.map(n=>stamp(read(n))),hashes)
  const out={purpose:'diagnostic, no approval',...bound,reference:hashes[1],formHash:hashes[3],
    neutralFileHash:control?hashes.at(-1):null,referenceDecl:settings,suggestion:record.ios,reportedValues,measurements:measured}
  write(output,JSON.stringify(out,null,2)+'\n')
  return output
}
module.exports={compare,difference,valuesReport,run}
if(require.main===module)run(process.argv.slice(2)).then(console.log).catch(e=>{console.error(e.message);process.exitCode=1})
