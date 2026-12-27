// Optional, local-only. Inspect all three versions AFTER all base choices are sealed.
// The tile labels follow the first sheet. This report cannot select or publish a photo.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const {createHash}=require('node:crypto')
const sharp=require('sharp')
const {active,child,globalOnly,receipt,checkCycle}=require('./compare.cjs')
const {windows,referenceWindows,movement}=require('./relations.cjs')
const {preview}=require('./regions.cjs')
const sha=b=>createHash('sha256').update(b).digest('hex')
const roles=['target','reference','protect']
const weights=[.2126,.7152,.0722]

function check(file) {
  const dir=fs.realpathSync(path.dirname(file)),base=path.basename(file)
  assert(/^compare-[0-9a-f]{12}\.png$/.test(base))
  const info=active(dir)
  const read=name=>fs.readFileSync(child(dir,name))
  const doc=name=>JSON.parse(read(name))
  const source=read(base+'.json'),manifest=JSON.parse(source)
  const {key,focus,purpose}=manifest
  assert(purpose==='prelocal' && focus && key.length===3,'Use the first base sheet')
  assert(fs.existsSync(path.join(dir,base+'.review.json')),'Finish both visual choices first')
  const first=doc(base+'.first.json'), bytes=read(base+'.review.json'), review=JSON.parse(bytes)
  assert(first.manifest===sha(source)&&review.purpose===purpose,'Check decision and comparison')
  for(const [k,v] of Object.entries(first))assert.deepEqual(v,review[k],'First response changed')
  assert.equal(sha(read(base)),manifest.sha)
  assert.equal(sha(read(base+'.focus.png')),focus.sha)
  const names=key.map(x=>x.name)
  assert(new Set(names).size===3 && names.includes('original'))
  assert.deepEqual(focus.order.slice().sort(),names.slice().sort())
  if(focus.rotation)assert(focus.rotation==='cyclic-v2'&&focus.allMoved)
  else assert.deepEqual(focus.order.filter(k=>k!=='original'),names.filter(k=>k!=='original').reverse())
  if(focus.allMoved)assert(focus.order.every((k,i)=>names[i]!==k))
  for(const card of key){
    assert.equal(sha(read(card.name)),card.hash,'Candidate changed')
    if(card.name==='original')assert.equal(card.hash,info.sha)
  }
  assert.deepEqual(globalOnly(dir,info,key),manifest.manual)
  function verifyChoice(record,order){
    assert(record?.firstLook?.trim(),'Missing visual observation')
    assert.deepEqual(record.leftToRight,order)
    const cards=order.map(n=>key.find(q=>q.name===n))
    const p=record.pick
    assert(['tie','reject'].includes(p)||Number.isInteger(p)&&p>=1&&p<=3)
    assert.deepEqual(record.selected,receipt(dir,cards,p))
    if(!record.selected)return null
    const c=cards[p-1]
    return cards.some(o=>o!==c&&o.view?.rgb===c.view?.rgb)?null:c.name
  }
  const a=verifyChoice(first,names),b=verifyChoice(review.second,focus.order)
  let unanimous=!!a&&a===b
  if(focus.cycle){
    checkCycle(key,focus,purpose)
    const second=doc(base+'.second.json')
    assert.equal(second.manifest,sha(source))
    assert.equal(second.first,sha(read(base+'.first.json')))
    assert.deepEqual(second.response,review.second,'Second response changed')
    assert.equal(focus.cycle.sha,sha(read(base+'.cycle.png')))
    const c=verifyChoice(review.third,focus.cycle.order)
    unanimous=unanimous&&a===c&&new Set(key.map(q=>q.view.rgb)).size===3
    assert.equal(review.agrees,unanimous)
  }else assert.equal(review.third,undefined,'Unplanned third response')
  assert.equal(review.baseChoice,unanimous?a:null,'Decision mismatch')
  const vision=doc('vision.json'),plan=doc('photo-plan.json')
  assert.equal(vision.photo.sha,info.sha)
  assert.equal(plan.source.sha,info.sha)
  assert.deepEqual(vision.trial.regions,plan.trial.regions,'Recheck the original window locations')
  return {dir,base,info,source:info.sha,manifest:sha(source),decision:sha(bytes),names,key,
    size:plan.source.pixels,regions:vision.trial.regions,manual:manifest.manual}
}

async function decode(data,[w,h]){
  const {data:pixels,info}=await sharp(data,{failOn:'warning'}).autoOrient().toColourspace('srgb')
    .removeAlpha().raw().toBuffer({resolveWithObject:true})
  assert.deepEqual([info.width,info.height,info.channels],[w,h,3],'Use matching upright dimensions')
  return {data:pixels,info:{width:w,height:h,channels:3},weights}
}

async function collect({regions,size,names},get){
  const frame=await decode(get('original'),size)
  const m=referenceWindows(frame,regions)
  const rects=windows(regions,...size),details=[],pieces=[]
  const width=320,height=235,stride=width+12,dy=height+34
  const W=stride*3,H=dy*3
  const words=[]
  for(const [col,name] of names.entries()) {
    const {data,info}=name==='original'?frame:await decode(get(name),size)
    const readings=name==='original'?m.source:m.read(data)
    const patches=[]
    for(const [row,r]of rects.entries()){
      const left=col*stride+6,top=row*dy+28,w=r.x2-r.x1,h=r.y2-r.y1
      const input=await sharp(data,{raw:info}).extract({left:r.x1,top:r.y1,width:w,height:h})
        .resize(width,height,{fit:'contain',kernel:'nearest',background:'#282828'})
        .png().toBuffer()
      words.push('<text x="'+left+'" y="'+(top-7)+'">'+'TRP'[row]+' / '+(col+1)+
        (name==='original'?'  O':'')+' / '+w+' x '+h+'</text>')
      pieces.push({input,left,top})
      patches.push(sha(input))
    }
    details.push({slot:col+1,name,patches,readings,change:movement(m.source,readings)})
  }
  const titles='<svg width="'+W+'" height="'+H+'"><g fill="white" font-family="sans-serif" font-size="16">'+words.join('')+'</g></svg>'
  pieces.push({input:Buffer.from(titles),left:0,top:0})
  const sheet=await sharp({create:{width:W,height:H,channels:3,background:'#171717'}})
    .composite(pieces).png().toBuffer()
  return {sheet,areas:m.definition,details}
}

function reportText({areas,details}){
  const n=v=>v===null?'—':v.toFixed(1)
  const lines=['对应首张试选图的 1、2、3 列。O 为原片。只帮助查证，不裁定优劣。',
    '先在 locations.png 核实框内实物，再看 patches.png 同一区域的三版。尺寸为取样的真实像素。',
    '明度为显示值。分隔为原片同一批较亮、较暗像素在当前稿的均值之差。原片无法区分时记 —。',
    '红蓝差可提示局部偏色。相邻明度差也会受噪声影响。两者都不能直接说明肤色或细节好坏。']
  for(const [i,k] of roles.entries()){
    const a=areas[i]
    lines.push('', 'TRP'[i]+'　'+a.label+' · '+a.count+' 像素')
    for(const d of details){
      const v=d.readings[k]
      lines.push(d.slot+(d.name==='original'?' O':'  ')+'  明度 '+n(v.meanY)+'  分隔 '+n(v.sourceBandGap)+
        '  红蓝差 '+n(v.redMinusBlue)+'  相邻明度差 '+n(v.neighborStep))
    }
  }
  lines.push('','回到全幅确认原来的问题有没有解决，另一稿的优势是否足以推翻初选。框选有误就不使用该处读数。')
  return lines.join('\n')+'\n'
}

async function run(file){
  const state=check(file)
  const {dir,base,regions,size,key}=state
  const get=name=>{
    const data=fs.readFileSync(child(dir,name))
    assert.equal(sha(data),key.find(c=>c.name===name).hash)
    return data
  }
  const {map}=await preview(get('original'),regions,size)
  const {sheet,areas,details}=await collect(state,get)
  assert.deepEqual(check(file),state,'Files or review changed during inspection')
  const out=fs.mkdtempSync(path.join(dir,'base-evidence-'))
  const write=(name,bytes)=>{
    active(dir)
    fs.writeFileSync(path.join(out,name),bytes,{mode:0o600,flag:'wx'})
    return sha(bytes)
  }
  const report={purpose:'diagnostic',sheet:base,source:state.source,decision:state.decision,
    manifest:state.manifest,external:state.manual,size,areas,details,
    map:write('locations.png',map),patches:write('patches.png',sheet)}
  report.text=write('review.txt',reportText(report))
  write('evidence.json',JSON.stringify(report,null,2))
  return path.join(out,'review.txt')
}
module.exports={check,collect,reportText,run}
if(require.main===module)run(process.argv[2]).then(console.log).catch(e=>{console.error(e.message);process.exitCode=1})
