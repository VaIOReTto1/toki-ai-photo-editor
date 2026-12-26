// Offline diagnostic only. Recompute a sealed proof in native RGB without touching
// any input, mask, preview, proof, choice or review. Write a new private folder.
const fs = require('node:fs')
const path = require('node:path')
const {createHash} = require('node:crypto')
const assert = require('node:assert/strict')
const sharp = require('sharp')
const {prepare, develop, weight} = require('./proof.cjs')
const {impact, notes, runtime} = require('./trace.cjs')
const sha = b => createHash('sha256').update(b).digest('hex')
const round = v => Math.round(v * 1000) / 1000

const {windows,referenceWindows,movement}=require('./relations.cjs')

// Native pixels count once even for hue-only changes. A cell of the smaller
// locator uses the largest channel difference so a very small mark stays visible.
// Do not infer coverage from the area of pink on the reduced locator.
function locate(frame, before, after, layer, regions, limit=1080) {
  const {data, info:{width,height}, weights} = frame
  assert(data.length===width*height*3 && before.length===data.length && after.length===data.length)
  const areas = windows(regions,width,height).map(area=>
    ({...area,changed:0,magnitude:0,peak:0}))
  const scale = Math.min(1,limit/Math.max(width,height))
  const w = Math.max(1,Math.round(width*scale)), h = Math.max(1,Math.round(height*scale))
  const diff = Buffer.alloc(w*h), gray = new Float64Array(w*h), counts = new Uint32Array(w*h)
  let total=0, xm=0, ym=0, changed=0, spatial=0, selected=0, peak=0
  for(let y=0,i=0; y<height; y++) {
    const row=Math.floor(y*h/height)*w
    for(let x=0; x<width; x++,i++) {
      const j=i*3, k=row+Math.floor(x*w/width)
      const red=data[j], green=data[j+1], blue=data[j+2]
      const light=red*weights[0]+green*weights[1]+blue*weights[2]
      if(!layer?.mask || layer.mask[i])spatial++
      if(!layer || weight(layer,red,green,blue,light,i)>0)selected++
      gray[k]+=light
      counts[k]++
      const m=Math.max(Math.abs(after[j]-before[j]),Math.abs(after[j+1]-before[j+1]),
                       Math.abs(after[j+2]-before[j+2]))
      if(!m)continue
      diff[k]=Math.max(diff[k],m)
      total+=m
      xm+=m*(x+.5)
      ym+=m*(y+.5)
      changed++
      peak=Math.max(peak,m)
      for(const a of areas) {
        if(x>=a.x1 && x<a.x2 && y>=a.y1 && y<a.y2) {
          a.changed++
          a.magnitude+=m
          a.peak=Math.max(a.peak,m)
        }
      }
    }
  }
  const raw=Buffer.alloc(w*h*3)
  for(let n=0; n<w*h; n++) {
    const alpha=Math.min(1,Math.sqrt(diff[n]/14))
    const g=(1-alpha)*.46*gray[n]/counts[n]
    raw[3*n]=Math.round(g+255*alpha)
    raw[3*n+1]=Math.round(g+64*alpha)
    raw[3*n+2]=Math.round(g+135*alpha)
  }
  const summary={spatial,selected,changed,peak,
    centerPercent:total?[round(xm*100/total/width),round(ym*100/total/height)]:null,
    areas:Object.fromEntries(areas.map(({role,label,rect,count,changed,magnitude,peak})=>[
      role,{label,rect,count,changed,peak,percent:round(100*changed/count),
            meanMaxChannelDelta:round(magnitude/count)}
    ]))}
  return {summary,raw,info:{width:w,height:h,channels:3}}
}

// Summarise the chosen file's actual stages. Adding up individual layer-off
// comparisons would count overlaps twice, so read the two real endpoints.
function stageTable(report) {
  const {source,definition,final}=report.relations
  const base=report.rows[0].added.relations.after
  const globalChange=movement(source,base),localChange=movement(base,final)
  const fmt=v=>v===null?'—':String(v)
  const out=['本稿 '+report.output,'已保留局部层数 '+(report.rows.length-1),
    '以原片为基准。全局变化 = 底稿 − 原片，局部净变化 = 成稿 − 底稿。',
    '只量本稿。未选稿请单独查它自己的记录。数值为原色域编码或计数，不能直接换成曝光档。',
    '位置\t指标\t原片\t全局底稿\t全局变化\t局部净变化\t成稿']
  const labels={meanY:'平均亮度',p10:'P10',p90:'P90',sourceBandGap:'原定亮暗组差',
    redMinusBlue:'红减蓝',greenResidual:'绿减红蓝均值',channelSpan:'通道跨度',any255:'触顶像素数',any0:'触底像素数'}
  function add(role,field,read){
    const cells=[source,base,globalChange,localChange,final].map(obj=>fmt(read(obj)[field]))
    out.push([role,labels[field],...cells].join('\t'))
  }
  const letters={target:'T',reference:'R',protect:'P'}
  for(const {role,label,count}of definition){
    out.push(letters[role]+' '+JSON.stringify(label)+' · '+count+' 像素')
    for(const field of Object.keys(labels))add(letters[role],field,obj=>obj[role])
  }
  out.push('框间差按前者减后者计算。— 表示原片亮暗组无法分开。')
  for(const pair of Object.keys(source.gaps)){
    const name=pair.split('-').map(k=>letters[k]).join('−')
    for(const field of ['meanY','redMinusBlue'])add(name,field,obj=>obj.gaps[pair])
  }
  return out.join('\n')+'\n'
}

async function inspect([folder,base,...extra]) {
  assert(!extra.length && folder && base && /^[a-zA-Z0-9_-]+$/.test(base),
    'Usage: node desk/inspect.cjs PHOTO_DIR PROOF_NAME')
  const dir=fs.realpathSync(folder)
  const root=fs.realpathSync(path.resolve(process.env.TOKI_ROLLS || path.join(__dirname,'..','.local','rolls')))
  assert(path.dirname(path.dirname(dir))===root,'Choose a single photo folder')
  const read=n=>{
    assert(path.basename(n)===n && fs.lstatSync(path.join(dir,n)).isFile(), 'Expected a local file')
    return fs.readFileSync(path.join(dir,n))
  }
  const meta=JSON.parse(read('info.json'))
  const active=()=>assert(meta.expires*1000>Date.now(),'Photo expired')
  active()
  const name=base+'.png', proofBytes=read(name+'.proof.json')
  const proof=JSON.parse(proofBytes), trace=proof.trace, recipe=proof.recipe
  const original=read('original'), visionBytes=read('vision.json'), vision=JSON.parse(visionBytes)
  const plan=JSON.parse(read('photo-plan.json'))
  const direction=fs.existsSync(path.join(dir,'directions.json'))?sha(read('directions.json')):null
  assert(!proof.control && trace.version===1 && proof.output===sha(read(name)) &&
    trace.output.file===proof.output && trace.output.readback===true,'Output or proof changed')
  assert(sha(original)===meta.sha && meta.sha===proof.source && meta.sha===trace.input.file &&
    meta.sha===vision.photo.sha && plan.source.sha===meta.sha && recipe.source===meta.sha &&
    proof.vision===sha(visionBytes) && proof.vision===recipe.vision &&
    proof.direction===direction && recipe.direction===direction,'Source or vision changed')
  assert.deepEqual(JSON.parse(read(base+'.recipe.json')),recipe,'Recipe changed')
  assert.deepEqual(plan.trial,vision.trial,'Original regions changed')
  const reasons=notes(recipe), masks={}
  const frame=await prepare(original,recipe,n=>{
    const b=read(n)
    masks[n]=sha(b)
    return b
  },plan.source.profile)
  assert.deepEqual(masks,proof.masks,'Mask files changed')
  const {data,info,global,layers,weights}=frame
  assert.deepEqual(trace.input.size,[info.width,info.height])
  assert.deepEqual(trace.weights,weights)
  assert(trace.input.pixels===sha(data) && trace.steps.length===layers.length+1)
  const full=develop(data,global,layers,weights).out
  assert(sha(full)===trace.output.pixels && full.equals(
    await sharp(read(name),{ignoreIcc:true}).raw().toBuffer()),'Final pixels changed')
  const meter=referenceWindows(frame,vision.trial.regions)
  const readings=new WeakMap([[data,meter.source]])
  function reading(bytes) {
    if(!readings.has(bytes))readings.set(bytes,meter.read(bytes))
    return readings.get(bytes)
  }
  const rows=[]
  let previous=data, out
  const save=async (before,after,layer,stem,expected)=>{
    active()
    const map=locate(frame,before,after,layer,vision.trial.regions)
    const actual=impact(before,after,info,weights)
    assert(actual.changed===map.summary.changed)
    if(expected)assert.deepEqual(actual,expected,'Mismatch in recorded step impact')
    const png=await sharp(map.raw,{raw:map.info}).png().toBuffer()
    const file=stem+'.png'
    active()
    if(!out)out=fs.mkdtempSync(path.join(dir,'inspection-'+base+'-'))
    fs.writeFileSync(path.join(out,file),png,{mode:0o600,flag:'wx'})
    const start=reading(before),end=reading(after)
    return {...map.summary,impact:actual,map:file,sha256:sha(png),
      relations:{before:start,after:end,change:movement(start,end)}}
  }
  for(let i=0;i<=layers.length;i++) {
    active()
    const layer=layers[i-1], s=trace.steps[i]
    const current=i===layers.length?full:develop(data,global,layers.slice(0,i),weights).out
    const stem=String(i+1).padStart(2,'0')
    assert(s.n===i+1 && s.task===(i?'local':'global') && s.reason===reasons[i] &&
      sha(previous)===s.input && sha(current)===s.output,'Step does not replay')
    assert.deepEqual(s.values,i?recipe.layers[i-1]:recipe.global)
    if(layer?.mask)assert(sha(layer.mask)===s.maskPixels)
    const added=await save(previous,current,layer,stem+'-added',s.impact)
    const entry={step:s.n,reason:s.reason,added}
    if(i) {
      // A later, overlapping mask can change the net contribution of an earlier step.
      // Report what changes in the FINAL version when this single layer is disabled.
      entry.final=i===layers.length?added:await save(
        develop(data,global,layers.filter((_,j)=>j!==i-1),weights).out,
        full,layer,stem+'-final')
      const v=entry.final
      entry.checks=[
        !v.selected && 'empty-selection',
        v.selected>0 && !v.changed && 'no-final-difference',
        v.changed && !v.areas.target.changed && 'target-unchanged',
        v.areas.protect.changed && 'inspect-protected-region'
      ].filter(Boolean)
    }
    rows.push(entry)
    previous=current
  }
  const report={version:1,source:meta.sha,output:proof.output,proof:sha(proofBytes),
    relations:{version:1,engine:sha(fs.readFileSync(require.resolve('./relations.cjs'))),
      definition:meter.definition,source:meter.source,final:reading(full),
      change:movement(meter.source,reading(full))},
    size:trace.input.size,runtime,inspector:sha(fs.readFileSync(__filename)),rows}
  const file=path.join(out,'inspection.json')
  const table=stageTable(report)
  report.stages={file:'stages.txt',sha256:sha(table)}
  active()
  fs.writeFileSync(path.join(out,report.stages.file),table,{mode:0o600,flag:'wx'})
  active()
  fs.writeFileSync(file,JSON.stringify(report,null,2),{mode:0o600,flag:'wx'})
  return file
}

module.exports={locate,inspect,stageTable}
if(require.main===module)inspect(process.argv.slice(2)).then(console.log)
  .catch(e=>{console.error(e.message);process.exitCode=1})
