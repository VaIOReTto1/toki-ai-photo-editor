'use strict'
// Optional read-only pixel examination of a saved candidate. No rendering,
// preference score, change to an existing file, or approval of a picture.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const {windows}=require('../../sites/film-room/desk/relations.cjs')
const {stamp}=require('./studio.cjs')
const {prepare}=require('./process.cjs')
const {workroom,localBasis}=require('./room.cjs')
const {line}=require('./settings.cjs')

const white=(a,i)=>a[3*i]===255&&a[3*i+1]===255&&a[3*i+2]===255
const same=(a,i,j)=>a[3*i]===a[3*j]&&a[3*i+1]===a[3*j+1]&&a[3*i+2]===a[3*j+2]
const average=(sum,n)=>n?Math.round(sum*1000/n)/1000:null
const xy=(i,w)=>[i%w,Math.floor(i/w)]
function checkFrame(data,w,h){
  assert.ok([w,h].every(x=>Number.isSafeInteger(x)&&x>0))
  assert.ok(data instanceof Uint8Array && data.length===w*h*3,'Expected full-resolution 8-bit RGB')
}
function core(a,w,h){
  checkFrame(a,w,h)
  const tag=new Uint8Array(w*h)
  // A square may straddle a window boundary. Identify the core on the full frame once.
  for(let y=1;y<h;y++)for(let i=y*w+1;i<(y+1)*w;i++){
    if(white(a,i)&&white(a,i-1)&&white(a,i-w)&&white(a,i-w-1))
      tag[i]=tag[i-1]=tag[i-w]=tag[i-w-1]=1
  }
  return tag
}
function meter(profile){
  assert.ok(profile==='srgb'||profile==='p3','Unknown display profile')
  const [r,g,b]=profile==='srgb'?[212600,715200,72200]:[228975,691739,79286]
  return (a,i)=>a[3*i]*r+a[3*i+1]*g+a[3*i+2]*b
}

// A directed edge starts inside an original white square. Both endpoints of the
// edge must be inside the requested window. Means use the very same touched edges.
function boundary(a,tag,b,c,w,rect,Y){
  const {x1,x2,y1,y2}=rect
  let sumB=0,sumC=0,max=0
  const r={core:0,whiteBefore:0,whiteAfter:0,eligible:0,affected:0,
    fixedCoreDarkerNeighbor:0,wider:0,narrower:0,equalGap:0,reversed:0,strongestOuterDrop:null}
  function pair(i,j){
    if(white(a,j))return
    const center=Y(b,i),outer=Y(b,j)
    const initial=center-outer
    if(initial<=0)return
    r.eligible++
    const dCenter=Y(c,i)-center,dOuter=Y(c,j)-outer
    if(!dCenter&&!dOuter)return
    r.affected++
    const delta=dCenter-dOuter
    if(!dCenter&&dOuter<0){
      r.fixedCoreDarkerNeighbor++
      if(-dOuter>max){
        max=-dOuter
        r.strongestOuterDrop={core:xy(i,w),neighbor:xy(j,w),drop:max/1e6}
      }
    }
    if(delta>0)r.wider++
    else if(delta<0)r.narrower++
    else r.equalGap++
    if(initial+delta<0)r.reversed++
    sumB+=initial/1e6
    sumC+=(initial+delta)/1e6
  }
  for(let y=y1;y<y2;y++)for(let x=x1,i=y*w+x1;x<x2;x++,i++)if(tag[i]){
    r.core++
    if(white(b,i))r.whiteBefore++
    if(white(c,i))r.whiteAfter++
    if(x>x1)pair(i,i-1)
    if(x+1<x2)pair(i,i+1)
    if(y>y1)pair(i,i-w)
    if(y+1<y2)pair(i,i+w)
  }
  return {...r,meanGapBefore:average(sumB,r.affected),meanGapAfter:average(sumC,r.affected)}
}

// Count actual RGB collisions. A one-code change can be simple rounding.
// Keep the brighter subset anchored to the input, even if it darkens later.
function adjacency(a,b,c,w,rect,Y){
  const {x1,x2,y1,y2}=rect
  const blank=()=>({pairs:0,distinctBefore:0,merged:0,mergedByOne:0,separated:0,
    strongestMerge:null,sumB:0,sumC:0})
  const all=blank(),bright=blank()
  function pair(q,i,j){
    q.pairs++
    const start=same(b,i,j),end=same(c,i,j)
    if(!start)q.distinctBefore++
    if(!start&&end){
      q.merged++
      const d=Math.max(Math.abs(b[i*3]-b[j*3]),Math.abs(b[i*3+1]-b[j*3+1]),Math.abs(b[i*3+2]-b[j*3+2]))
      if(d===1)q.mergedByOne++
      if(!q.strongestMerge||d>q.strongestMerge.maxChannelDifference)
        q.strongestMerge={first:xy(i,w),second:xy(j,w),maxChannelDifference:d}
    }else if(start&&!end)q.separated++
    q.sumB+=Math.abs(Y(b,i)-Y(b,j))/1e6
    q.sumC+=Math.abs(Y(c,i)-Y(c,j))/1e6
  }
  function add(i,j){
    pair(all,i,j)
    if(Y(a,i)>=192e6&&Y(a,j)>=192e6)pair(bright,i,j)
  }
  for(let y=y1;y<y2;y++)for(let x=x1,i=y*w+x1;x<x2;x++,i++){
    if(x+1<x2)add(i,i+1)
    if(y+1<y2)add(i,i+w)
  }
  function values({sumB,sumC,...q}){
    return {...q,meanStepBefore:average(sumB,q.pairs),meanStepAfter:average(sumC,q.pairs)}
  }
  return {all:values(all),bright:values(bright)}
}
function measure(input,base,trial,w,h,profile,regions={}){
  for(const a of [input,base,trial])checkFrame(a,w,h)
  const Y=meter(profile),tag=core(input,w,h)
  const onBase=base===input?null:core(base,w,h)
  const rects=[{role:'all',x1:0,x2:w,y1:0,y2:h},...(Object.keys(regions).length?windows(regions,w,h):[])]
  return Object.fromEntries(rects.map(({role,...q})=>[role,{
    window:[q.x1,q.y1,q.x2,q.y2],
    fromInput:boundary(input,tag,base,trial,w,q,Y),
    fromBase:onBase?boundary(base,onBase,base,trial,w,q,Y):null,
    adjacent:adjacency(input,base,trial,w,q,Y)
  }]))
}

// Reopen the journal, the source and the exact baseline. A declared Apple file
// only supports evidence from the supplied file onwards.
async function run([dir,name,...extra]){
  assert.ok(!extra.length&&/^[a-zA-Z0-9_-]{1,64}$/.test(name||''))
  const room=workroom(dir),{locked,read,write}=room
  const output=name+'.edges.json',files=new Map()
  assert.ok(!fs.existsSync(room.file(output)),'A saved diagnostic already exists')
  function get(key,expected){
    const bytes=read(key),digest=stamp(bytes)
    if(expected!=null)assert.equal(digest,expected,'Changed file '+key)
    if(files.has(key))assert.equal(digest,files.get(key),'Changed file '+key)
    files.set(key,digest)
    return bytes
  }
  function log(key,expected){
    assert.match(key,/^[a-zA-Z0-9_-]{1,64}\.png$/)
    const record=JSON.parse(get(key+'.steps.json',expected))
    assert.ok(record.workflow==='phone-v1'&&['global','local'].includes(record.phase))
    assert.deepEqual(record.locked,locked)
    assert.equal(record.source,locked.source)
    const recipe=JSON.parse(get(key.slice(0,-4)+'.phone.json',record.recipe))
    for(const k of Object.keys(locked))assert.deepEqual(recipe[k],locked[k])
    const last=record.steps.at(-1)
    assert.equal(last.action,'export')
    assert.equal(last.parameters.readback,true)
    assert.equal(last.parameters.profile,locked.profile)
    assert.deepEqual(last.parameters.dimensions,locked.pixels)
    return {key,record,recipe,rgb:last.parameters.rgb}
  }
  const candidate=log(name+'.png')
  const {record,recipe}=candidate
  const regions=JSON.parse(get('vision.json',locked.vision)).trial.regions
  assert.deepEqual(regions,JSON.parse(get('photo-plan.json')).trial.regions)
  const {profile,pixels:[w,h]}=locked
  const input=await prepare(get('original',locked.source),profile,false)
  assert.deepEqual([input.info.width,input.info.height],[w,h])
  async function decode(q){
    const raw=await prepare(get(q.key,q.record.result),profile,false)
    assert.deepEqual([raw.info.width,raw.info.height],[w,h])
    assert.ok(Buffer.from(input.icc||[]).equals(raw.icc||Buffer.alloc(0)),'Profile changed')
    assert.equal(stamp(raw.data),q.rgb,'RGB does not match the export log')
    return raw.data
  }
  const result=await decode(candidate)
  const stages={}
  let origin='input'
  const inspect=(a,b)=>measure(input.data,a,b,w,h,profile,regions)
  const verifyGlobal=({record,recipe})=>{
    assert.equal(profile,'srgb')
    assert.equal(record.phase,'global')
    assert.deepEqual(record.steps.map(s=>s.action),['global','export'])
    assert.deepEqual(record.steps[0].parameters.studioInput,recipe.studio)
    assert.deepEqual(record.steps[0].parameters.iPhoneSuggestionOnly,recipe.ios)
  }
  if(record.phase==='global'){
    verifyGlobal(candidate)
    stages.global=inspect(input.data,result)
  }else{
    const b=recipe.basis
    function verifyBase(){
      const current=localBasis(room,b.kind,b.sheet)
      if(b.kind==='apple')current.confirmation=line(b.confirmation)
      assert.deepEqual(current,b,'The chosen base has changed')
    }
    verifyBase()
    const step=record.steps.at(-2)
    assert.equal(step.action,'local')
    const p=step.parameters
    assert.deepEqual(p.basis,b)
    assert.deepEqual(p.options,recipe.options)
    assert.equal(p.maskFile,recipe.mask)
    assert.match(p.maskFile,/^[a-zA-Z0-9_-]+\.png$/)
    get(p.maskFile,p.mask)
    let before=input.data
    if(b.base!=='original'){
      const parent=log(b.base,b.journal)
      verifyGlobal(parent)
      assert.equal(b.baseHash,parent.record.result)
      assert.deepEqual(parent.record.steps.slice(0,-1),record.steps.slice(0,-2))
      before=await decode(parent)
      stages.global=inspect(input.data,before)
    }else{
      assert.equal(record.steps.length,2)
      if(b.kind==='apple')origin='declared Apple export'
    }
    stages.local=inspect(before,result)
    verifyBase()
  }
  for(const [key,hash]of files)assert.equal(stamp(read(key)),hash,'Changed file '+key)
  const response={version:1,purpose:'diagnostic only',origin,locked,files:Object.fromEntries(files),
    units:'encoded RGB 8-bit. XY upright zero-based. Window ends exclusive. Bright pairs both input Y >= 192.',
    stages}
  write(output,JSON.stringify(response,null,2)+'\n')
  return output
}
module.exports={core,measure,run}
if(require.main===module)run(process.argv.slice(2)).then(console.log).catch(e=>{console.error(e.message);process.exitCode=1})
