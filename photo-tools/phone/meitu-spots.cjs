'use strict'
// Optional, read-only evidence for a single photo. Do not align, resize, render or select edits.
const fs=require('node:fs')
const {prepare,endpoints}=require('./process.cjs')
const bands=require('./meitu-bands.cjs')
const {referenceWindows,windows,movement}=require('../../sites/film-room/desk/relations.cjs')
const roles=['target','reference','protect']
const titles=['想改善','参照','保护']
function check(ok,message){if(!ok)throw Error(message)}

function regionsFor(regions,w,h){
  check(regions&&Object.getPrototypeOf(regions)===Object.prototype&&Object.keys(regions).length===3,'请提供三处画面区域')
  for(const [i,k] of roles.entries()){
    const block=regions[k],s=block?.label
    check(block&&Object.keys(block).length===2&&typeof s==='string'&&s.trim()===s&&s.length>0&&!/[\x00-\x1f\x7f-\x9f\u2028\u2029]/u.test(s),'请写明'+titles[i]+'处实物')
    check(Array.isArray(block.rect)&&block.rect.length===4,'每处写左上右下四个相对坐标')
  }
  const areas=windows(regions,w,h)
  check(new Set(areas.map(a=>a.label)).size===3,'请分别命名三处实物')
  check(new Set(areas.map(a=>[a.x1,a.y1,a.x2,a.y2].join('/'))).size===3,'取样范围落在了同一组像素上')
  return areas
}

function measure(src,regions,back=null){
  const {info:{width:w,height:h},profile,data}=src
  check(['srgb','p3'].includes(profile),'仅接受已核实色域的普通 SDR 图')
  const bounds=regionsFor(regions,w,h)
  if(back){
    check(back.profile===profile&&Buffer.from(back.icc||[]).equals(src.icc||Buffer.alloc(0)),'色域或 ICC 不同，保留目测')
    check(back.info.width===w&&back.info.height===h,'正向尺寸不同，不能比较同一位置')
  }
  const weights=profile==='p3'?[.228975,.691739,.079286]:[.2126,.7152,.0722]
  const meter=referenceWindows({...src,weights},regions)
  const after=back?meter.read(back.data):null
  const limits=back?Object.fromEntries(bounds.map(a=>[a.role,endpoints(data,back.data,w,a)])):null
  const colour=bands.examine(data,back?.data,w,bounds,weights)
  return {width:w,height:h,profile,tagged:!!src.icc?.length,definition:meter.definition,colour,
    source:meter.source,after,change:back?movement(meter.source,after):null,limits}
}

function report(m){
  const out=['只读取样　'+m.width+' × '+m.height+'　'+m.profile+(m.tagged?'（有 ICC）':'（无 ICC，色域由调用者指定）'),
    '区域 Y 为编码 RGB 的加权均值（Y′），括号内为第 10、50 和 90 百分位。色差方向用红减蓝和绿减红蓝平均值表示。数值不是曝光档数或美图滑杆。']
  out.push(m.after?'原片 → 回图。已由调用者确认同帧对齐，读数可能包含导出与压缩差异。':'只有原片，没有预测导入结果。')
  const yn=r=>r.meanY+' ('+[r.p10,r.p50,r.p90].join('/')+')，红蓝 '+r.redMinusBlue+'，绿偏 '+r.greenResidual
  for(const [i,{role,label,count}] of m.definition.entries()){
    out.push(titles[i]+'　'+label+'　'+count+' 像素　'+yn(m.source[role])+(m.after?' → '+yn(m.after[role]):''))
    if(!m.after)continue
    const high=m.limits[role].high,low=m.limits[role].low
    out.push('原有暗亮两组的均值差　'+[m.source[role],m.after[role]].map(r=>r.sourceBandGap??'无法分组').join(' → ')+
      '　新增纯白／纯黑像素　'+high.newSolidPixels+' / '+low.newSolidPixels+
      '　分别新到 255 的 R/G/B　'+high.enteredRGB.join('/'))
  }
  const keyNames=Object.fromEntries(m.definition.map(x=>[x.role,x.label]))
  for(const [pair,before] of Object.entries(m.source.gaps)){
    out.push(pair.split('-').map(k=>keyNames[k]).join(' 减 ')+'　Y 差 '+before.meanY+(m.after?' → '+m.after.gaps[pair].meanY:''))
  }
  out.push(...bands.notes({...m.colour,definition:m.definition}))
  return out.join('\n')
}
async function run(args,read=f=>fs.readFileSync(f)){
  const usage='node meitu-spots.cjs srgb|p3 区域.json 原片.jpg [--aligned 同帧回图.jpg]'
  if(args.length===1&&args[0]==='--help')return usage
  const [profile,areas,source,flag,back]=args
  check(['srgb','p3'].includes(profile)&&areas&&source&&(args.length===3||args.length===5&&flag==='--aligned'&&back),usage)
  const regions=JSON.parse(read(areas).toString('utf8'))
  const get=async file=>{
    const frame=await prepare(read(file),profile,false)
    check(profile!=='p3'||frame.icc?.length,'P3 图需要经核实的 ICC')
    return frame
  }
  return report(measure(await get(source),regions,back?await get(back):null))
}
module.exports={measure,report,run}
if(require.main===module)run(process.argv.slice(2)).then(s=>console.log(s)).catch(err=>{
  console.error('未作取样。'+err.message)
  process.exitCode=1
})
