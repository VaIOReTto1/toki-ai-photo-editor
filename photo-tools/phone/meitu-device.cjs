// Offline, synthetic chart only. No camera roll, network, app control or photo workflow.
'use strict'
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const {createHash} = require('node:crypto')
const sharp = require('sharp')
const {keys, normalize, format} = require('./meitu.cjs')

const cases = {
  zero: {},
  shadow: {暗部:19},
  lift: {曝光:3, 高光:-27, 暗部:19, 智能补光:13},
  hsl: {'HSL-饱和度-红色':-21, 'HSL-色相-绿色':-17, 'HSL-明度-蓝色':19},
  split: {'色调分离-高光-黄色':17, '色调分离-阴影-蓝色':29}
}
const hash = b => createHash('sha256').update(b).digest('hex')
const round = n => Math.round(n*1000)/1000
const width = 896, height = 512, raw = {width,height,channels:3}
const offset = (x,y) => 3*(y*width+x)
const greys = [0,1,2,4,8,12,16,20,24,32,40,48,56,64,72,80,96,112,
  128,144,160,176,184,192,200,208,216,224,232,240,244,248,251,253,254,255]
const patches = greys.map(n=>({id:'N'+n,rgb:[n,n,n]}))
for (const [band,lo,hi] of [['D',12,100],['M',44,212],['L',156,244]]) {
  for (let i=0;i<12;i++) {
    const rgb = [0,4,8].map(s=>{
      const t = Math.abs((i-s+12)%12-6)
      return lo+(hi-lo)*Math.min(1,Math.max(0,(t-2)/2))
    })
    patches.push({id:band+'H'+i*30,rgb})
  }
}
// 35 asymmetric checkerboard marks at the border and inside the chart.
const marks = []
for (const [i,x] of [16,192,320,448,576,704,880].entries()) {
  for (const [j,y] of [16,128,256,384,496].entries()) {
    marks.push({x,y,sign:(5*i+3*j+i*j+2)%7<3 ? 1 : -1})
  }
}

function chart() {
  const bytes = Buffer.alloc(width*height*3,128)
  for (const [i,p] of patches.entries()) {
    const x = (i%12+1)*64, y = (Math.floor(i/12)+1)*64
    const colour = Buffer.from(p.rgb)
    for (let j=0;j<64;j++) bytes.fill(colour,offset(x,y+j),offset(x+64,y+j))
  }
  for (const {x,y,sign} of marks) {
    for (let j=-16;j<16;j++) for (let i=-16;i<16;i++) {
      const k = offset(x+i,y+j)
      bytes.fill(128+sign*((i<0)===(j<0) ? 96 : -96),k,k+3)
    }
  }
  return bytes
}

// Find the largest signed step across each crosshair, along both axes.
// No auto-rotation, registration, interpolation or resampling.
function alignment(bytes) {
  let weakest = Infinity
  for (const {x,y,sign} of marks) for (const stride of [3,3*width]) {
    const cross = stride===3 ? 3*width : 3
    function sample(d) {
      const k = offset(x,y)+stride*d
      let sum = 0
      for (let j=4;j<12;j++) for (let c=0;c<3;c++) {
        sum += bytes[k+j*cross+c]-bytes[k-(j+1)*cross+c]
      }
      return sign*sum/48
    }
    const jump = sample(0)-sample(-1)
    const contrast = sample(6)-sample(-7)
    assert(jump>=48 && jump>=.75*contrast,'色卡定位点不符或边缘太弱，不能确认原幅同向')
    for (let d=-5;d<=5;d++) if (d) {
      assert(jump>sample(d)-sample(d-1),'色卡定位点偏移')
    }
    weakest = Math.min(weakest,jump)
  }
  return {marks:marks.length,axesPerMark:2,weakestJump:round(weakest)}
}

// Compare the actual JPEG quantization tables before the first scan, without
// retaining EXIF, XMP or other potentially identifying metadata.
function quantization(bytes) {
  const tables = []
  for (let i=2;i<bytes.length;) {
    assert(bytes[i]===255,'JPEG 标记无效')
    while (bytes[i]===255) i++
    const marker = bytes[i++]
    if (marker===0xda) break
    const size = bytes.readUInt16BE(i)
    assert(size>=2 && i+size<=bytes.length,'JPEG 段长度无效')
    if (marker===0xdb) tables.push(bytes.subarray(i+2,i+size))
    i += size
  }
  assert(tables.length,'JPEG 缺少量化表')
  return hash(Buffer.concat(tables))
}

async function frame(bytes, expectedFormat, icc) {
  const image = sharp(bytes,{ignoreIcc:true,limitInputPixels:width*height})
  const m = await image.metadata()
  assert(m.format===expectedFormat && m.width===width && m.height===height,
    '限原尺寸色卡，格式须与扩展名一致')
  assert(m.space==='srgb' && m.depth==='uchar' && m.channels===3 && !m.hasAlpha &&
    !m.isPalette && (m.pages??1)===1,'限单帧 8 位 RGB')
  assert((m.orientation??1)===1,'EXIF 方向须为 1 或缺省')
  for (const s of ['MPF\0','hdrgm:','hdrgainmap','hdr-gain-map','HDRGainMap','urn:iso:std:iso:ts:21496']) {
    assert(!bytes.includes(Buffer.from(s)),'不接受 HDR 或多画面')
  }
  if (m.format==='png') {
    for (let i=8;i+12<=bytes.length;i+=bytes.readUInt32BE(i)+12) {
      assert(!['acTL','cICP','mDCV','cLLI'].includes(bytes.toString('ascii',i+4,i+8)),
        '不接受动画或额外 HDR 色彩标记')
    }
  }
  const profile = m.icc ? hash(m.icc) : null
  assert(!profile || !icc || profile===icc,'ICC 与原色卡不同')
  const rgb = await image.raw().toBuffer()
  assert.equal(rgb.length,width*height*3)
  const encoding = {format:m.format,iccSHA256:profile,subsampling:m.chromaSubsampling??null,
    progressive:m.isProgressive,quantizationSHA256:m.format==='jpeg' ? quantization(bytes) : null}
  return {rgb,record:{fileSHA256:hash(bytes),rgbSHA256:hash(rgb),width,height,
    orientation:m.orientation??null,encoding,alignment:alignment(rgb)}}
}

function readbacks(values, text, before, after) {
  const sent = new Set(text.split('\n').map(row=>row.split(' ')[0]))
  for (const panel of [before,after]) {
    assert.deepEqual(Object.keys(panel).sort(),[...keys].sort(),'核对表须保留所有字段，未读填 null')
    normalize(Object.fromEntries(Object.entries(panel).filter(([,v])=>v!==null)))
  }
  const rows = keys.map(name=>{
    const from = before[name], actual = after[name], target = sent.has(name) ? values[name] : null
    let status = '未核实'
    if (actual!==null) {
      if (target===null) {
        if (from!==null) status = from===actual ? '未写入且未变' : '未写入却变化'
      } else if (actual===target) {
        status = from===actual ? '与原值相同' : '读数相符'
      } else status = from===actual ? '未生效' : '读数不符'
    }
    return {name,from,target,actual,status}
  })
  const requested = rows.filter(r=>r.target!==null)
  const mismatched = requested.filter(r=>r.actual!==null && r.target!==r.actual).length
  const unread = requested.filter(r=>r.actual===null).length
  return {sent:sent.size,unread,mismatched,allSentValuesMatch:mismatched ? false : unread ? null : true,
    unexpectedChanges:rows.filter(r=>r.status==='未写入却变化').map(r=>r.name),rows}
}

const channels = [0,1,2,3]
const vector = (b,k) => [b[k],b[k+1],b[k+2],.2126*b[k]+.7152*b[k+1]+.0722*b[k+2]]
const delta = (a,b) => channels.map(c=>round(a[c]-b[c]))
function patch(i, {original,control,device,proxy}) {
  const x = (i%12+1)*64+16, y = (Math.floor(i/12)+1)*64+16
  const ref = vector(original.rgb,offset(x,y))
  const frames = proxy ? [control,device,proxy] : [control,device]
  const means = frames.map(()=>[0,0,0,0])
  const baselineMax = [0,0,0,0], low = Array(4).fill(Infinity), high = Array(4).fill(-Infinity)
  const endpoints = frames.map(()=>({black:0,white:0,at0:[0,0,0],at255:[0,0,0]}))
  for (let j=0;j<32;j++) for (let t=0;t<32;t++) {
    const k = offset(x+t,y+j)
    const samples = frames.map(f=>vector(f.rgb,k))
    for (let n=0;n<frames.length;n++) {
      const v = samples[n], e = endpoints[n]
      for (const c of channels) means[n][c]+=v[c]/1024
      for (let c=0;c<3;c++) {
        if (v[c]===0) e.at0[c]++
        if (v[c]===255) e.at255[c]++
      }
      if (v[0]===0 && v[1]===0 && v[2]===0) e.black++
      if (v[0]===255 && v[1]===255 && v[2]===255) e.white++
    }
    for (const c of channels) {
      const d = samples[1][c]-samples[0][c]
      baselineMax[c] = Math.max(baselineMax[c],Math.abs(samples[0][c]-ref[c]))
      low[c] = Math.min(low[c],d)
      high[c] = Math.max(high[c],d)
    }
  }
  const [a,b,p] = means, change = delta(b,a)
  // Descriptive warning band, not a confidence interval or a codec error bound.
  const band = channels.map(c=>round(1+baselineMax[c]+Math.max(high[c]-change[c],change[c]-low[c])))
  return {id:patches[i].id,topLeft:[x,y],input:ref.map(round),
    control:a.map(round),device:b.map(round),baselineBias:delta(a,ref),baselineMax:baselineMax.map(round),
    change,total:delta(b,ref),band,direction:change.map((v,c)=>Math.abs(v)<=band[c] ? 0 : Math.sign(v)),
    proxy:p ? {mean:p.map(round),change:delta(p,ref),endGap:delta(p,b),
      changeGap:delta(delta(p,ref),change)} : null,
    endpoints:{control:endpoints[0],device:endpoints[1],proxy:endpoints[2]??null}}
}

function neutralSteps(rows) {
  return Object.fromEntries(['control','device',...(rows[0].proxy ? ['proxy'] : [])].map(role=>{
    const values = rows.slice(0,greys.length).map(r=>role==='proxy' ? r.proxy.mean : r[role])
    const steps = values.slice(1).map((v,i)=>({from:greys[i],to:greys[i+1],step:delta(v,values[i])}))
    return [role,{shadowSpan:delta(values[greys.indexOf(64)],values[0]),
      highlightSpan:delta(values.at(-1),values[greys.indexOf(192)]),
      smallOrReversed:steps.filter(s=>s.step.some(x=>x<=1))}]
  }))
}

const encode = b => sharp(b,{raw}).withIccProfile('srgb').png().toBuffer()
async function setup(id, model, original) {
  const values = normalize(cases[id]), text = format(values)
  let proxy = null
  if (model!==null) {
    assert(['mild','base','strong'].includes(model),'代理档位无效')
    const {preview} = require('./meitu-preview.cjs')
    proxy = await encode(preview(original.rgb,raw,values,model))
  }
  const bound = {protocol:'meitu-card-v1',id,model,sourceSHA256:original.record.fileSHA256,
    textSHA256:hash(text),proxySHA256:proxy ? hash(proxy) : null,
    modelSHA256:proxy ? hash(fs.readFileSync(require.resolve('./meitu-preview.cjs'))) : null}
  return {bound,text,values,proxy}
}

const blanks = () => Object.fromEntries(keys.map(k=>[k,null]))
const confirmations = ['independentUneditedControl','oneFullPasteFromOriginal',
  'sameExportSettings','uncroppedNoOtherEdits']
function form(bound) {
  return {bound,origin:null,appVersion:null,system:null,language:null,extension:'jpg',
    confirmed:Object.fromEntries(confirmations.map(k=>[k,false])),before:blanks(),after:blanks()}
}
function validate(record, bound) {
  assert.deepEqual(Object.keys(record).sort(),Object.keys(form(bound)).sort(),'核对表字段不符')
  assert.deepEqual(record.bound,bound,'原图、参数或代理指纹已改变')
  assert(['png','jpg','jpeg'].includes(record.extension),'仅接受 png、jpg、jpeg')
  assert(['synthetic','device-declared'].includes(record.origin),'未声明来源，不能当作实机核对')
  if (record.origin==='synthetic') {
    assert.deepEqual([record.appVersion,record.system,record.language],[null,null,null])
    assert.deepEqual(record.confirmed,form(bound).confirmed)
  } else {
    assert.deepEqual(record.confirmed,Object.fromEntries(confirmations.map(k=>[k,true])),
      '需确认独立无调整导出、原图一次完整粘贴、同导出设置及原幅无其他处理')
    assert.match(record.appVersion,/^[0-9][0-9.]{0,31}$/)
    assert.match(record.system,/^(iOS|iPadOS|Android|HarmonyOS) [0-9][0-9.]{0,31}$/)
    assert.match(record.language,/^[a-z]{2,3}(-[A-Za-z0-9]{2,8}){0,3}$/)
  }
}

async function run([cmd,dir,arg,...other]) {
  assert(dir && !other.length && (cmd==='init' || (cmd==='measure' && Object.hasOwn(cases,arg))),
    '用法见 美图实机核对.md')
  const file = name => path.join(dir,name)
  const write = (name,data) => fs.writeFileSync(file(name),data,{flag:'wx',mode:0o600})
  const read = name => {
    const s = fs.lstatSync(file(name))
    assert(s.isFile() && s.nlink===1 && s.size<8*1024*1024,'只读独立的小型普通文件')
    return fs.readFileSync(file(name))
  }
  const pixels = chart(), png = await encode(pixels)
  const original = await frame(png,'png')
  assert(original.rgb.equals(pixels) && original.record.encoding.iccSHA256,'原色卡 RGB 或 ICC 异常')
  if (cmd==='init') {
    const plans = []
    for (const id of Object.keys(cases)) plans.push(await setup(id,arg??null,original))
    fs.mkdirSync(dir,{mode:0o700})
    write('chart.png',png)
    for (const {bound,text,proxy} of plans) {
      write(bound.id+'.txt',text)
      write(bound.id+'.readback.json',JSON.stringify(form(bound),null,2)+'\n')
      if (proxy) write(bound.id+'.proxy.png',proxy)
    }
    return '已生成合成色卡、独立参数组和空白记录。没有实机结果。'
  }
  assert(fs.lstatSync(dir).isDirectory() && read('chart.png').equals(png),'原色卡文件已改变')
  const id = arg, log = read(id+'.readback.json'), record = JSON.parse(log)
  const {bound,text,values,proxy} = await setup(id,record.bound?.model,original)
  validate(record,bound)
  assert(read(id+'.txt').equals(Buffer.from(text)),'粘贴原文与参数组不符')
  const panel = readbacks(values,text,record.before,record.after)
  const ext = record.extension, fmt = ext==='png' ? 'png' : 'jpeg'
  const icc = original.record.encoding.iccSHA256
  const control = await frame(read('control.'+ext),fmt,icc)
  const device = await frame(read(id+'.device.'+ext),fmt,icc)
  assert.deepEqual(control.record.encoding,device.record.encoding,'无调整与已调导出的编码或 ICC 不一致')
  const frames = {original,control,device}
  if (proxy) {
    const local = read(id+'.proxy.png')
    assert(local.equals(proxy),'本地代理文件已改变')
    frames.proxy = await frame(local,'png',icc)
  }
  const rows = patches.map((_,i)=>patch(i,frames))
  const report = {bound,origin:record.origin,deviceAuthenticated:false,
    scope:record.origin==='synthetic' ? '合成流程自检，无实机证据' : '仅据所填设备记录，来源未经独立验证',
    appVersion:record.appVersion,system:record.system,language:record.language,confirmed:record.confirmed,
    formSHA256:hash(log),text,panel,sharp:sharp.versions.sharp,
    files:Object.fromEntries(Object.entries(frames).map(([k,v])=>[k,v.record])),
    colour:control.record.encoding.iccSHA256 ? '相同 sRGB ICC' : '两份导出均无 ICC，仅列码值，色彩解释未核实',
    sameControlAndDeviceRGB:control.rgb.equals(device.rgb),units:'R G B Y′，8 位码值，中心 32×32',
    maxControlDrift:channels.map(c=>Math.max(...rows.map(r=>r.baselineMax[c]))),
    neutral:neutralSteps(rows),patches:rows}
  const output = id+'.report.json'
  write(output,JSON.stringify(report)+'\n')
  return output
}
module.exports = {run,readbacks,chart,frame,patches}
if (require.main===module) run(process.argv.slice(2)).then(console.log)
  .catch(e=>{ console.error(e.message); process.exitCode=1 })
