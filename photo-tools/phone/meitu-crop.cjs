'use strict'
// A framing reference for chat. Only source pixels enter this pipeline, never a slider recipe.
const fs=require('node:fs/promises')
const path=require('node:path')
const sharp=require('sharp')
const LIMIT=1_000_000
const EDGE=1280
const check=(ok,reason)=>{if(!ok)throw Error(reason)}

// Allow a plan made on a smaller rendering of the same oriented frame. Match
// its boundaries independently and spend any rounding error on a trimmed edge.
function placement(frame,w,h){
  check([w,h].every(n=>Number.isSafeInteger(n)&&n>0),'无法读取照片尺寸')
  if(frame.full)return {left:0,top:0,width:w,height:h}
  const {width:W,height:H,left:L,right:R,top:T,bottom:B,ratio:[a,b]}=frame
  check(Math.abs(w*H-h*W)<=Math.max(w,h,W,H)/2,'参考图和正向原图的宽高比不同，请确认方向和取景范围')
  const axis=(l,r,size,base)=>{
    const start=l*size/base, end=size-r*size/base
    return {size,start,end,pinnedStart:!l,pinnedEnd:!r,length:Math.round(end)-Math.round(start)}
  }
  const x=axis(L,R,w,W),y=axis(T,B,h,H)
  const at=(p,len)=>{
    if(len<1||len>p.size||(p.pinnedStart&&p.pinnedEnd&&len!==p.size))return null
    const start=p.pinnedStart?0:p.pinnedEnd?p.size-len:Math.round((p.start+p.end-len)/2)
    if(start<0||start+len>p.size)return null
    return {start,error:Math.abs(p.start-start)+Math.abs(p.end-(start+len))}
  }
  let best=null
  for(const [width,height] of [[x.length,y.length],[Math.round(y.length*a/b),y.length],[x.length,Math.round(x.length*b/a)]]){
    if(Math.abs(width*b-height*a)>Math.max(a,b)/2)continue
    const l=at(x,width),t=at(y,height)
    if(!l||!t||(width===w&&height===h))continue
    const error=l.error+t.error
    if(!best||error<best.error)best={error,box:{left:l.start,top:t.start,width,height}}
  }
  check(best&&best.error<=2+Math.max(w/W,h/H),'请按实际正向像素重新确认四边裁量')
  return best.box
}

async function fit(encode){
  for(const [edge,quality] of [[EDGE,86],[EDGE,76],[1080,75],[900,72],[720,68],[512,60]]){
    const encoded=await encode(edge,quality)
    if(encoded.length>0&&encoded.length<LIMIT)return encoded
  }
  throw Error('预览无法压缩到 1 MB 以下')
}

// Some Sharp builds can read HEIC dimensions but only decode AVIF. Pass the
// original bytes to a local HEVC decoder through stdin, without a source filename.
async function decodeHeic(input){
  const exec=require('node:util').promisify(require('node:child_process').execFile)
  const job=exec('magick',['heic:-[0]','-auto-orient','-depth','8','-define','png:compression-level=1','png:-'],
    {encoding:'buffer',maxBuffer:256*1024*1024,timeout:90000,windowsHide:true})
  job.child.stdin?.on('error',()=>{})
  job.child.stdin?.end(input)
  try{return (await job).stdout}
  catch(e){throw Error('本机 HEIC 解码失败，请检查 ImageMagick 和 HEVC 支持。'+(e.code||''))}
}

async function render(input,frame){
  check(Buffer.isBuffer(input)&&input.length&&frame,'缺少原图或构图决定')
  const source=sharp(input,{failOn:'warning'})
  const meta=await source.metadata()
  check(['jpeg','png','webp','heif','tiff'].includes(meta.format)&&(meta.pages??1)===1,'请使用可解码的单张原图')
  const {width,height}=meta.autoOrient
  const box=placement(frame,width,height)
  // Orient BEFORE extraction. Never fill the frame, pad, sharpen, stretch or upscale.
  // Decode once. All file-size retries start from the same uncompressed thumbnail.
  const shrink=s=>s.autoOrient().extract(box)
    .resize({width:EDGE,height:EDGE,fit:'inside',withoutEnlargement:true})
    .toColourspace('srgb').flatten({background:'#ffffff'}).removeAlpha()
    .raw().toBuffer({resolveWithObject:true})
  let thumb
  try{thumb=await shrink(source)}
  catch(e){
    if(meta.format!=='heif'||meta.compression!=='hevc')throw e
    const decoded=sharp(await decodeHeic(input),{failOn:'warning'})
    const oriented=(await decoded.metadata()).autoOrient
    check(oriented.width===width&&oriented.height===height,'HEIC 两种读取方式显示方向或比例不一致')
    thumb=await shrink(decoded)
  }
  const pixels={width:thumb.info.width,height:thumb.info.height,channels:thumb.info.channels}
  const jpeg=await fit((edge,quality)=>{
    const s=sharp(thumb.data,{raw:pixels})
    if(edge<Math.max(pixels.width,pixels.height))s.resize({width:edge,height:edge,fit:'inside',withoutEnlargement:true})
    return s.jpeg({quality,chromaSubsampling:'4:2:0',mozjpeg:true}).toBuffer()
  })
  const result=sharp(jpeg,{failOn:'warning'})
  const m=await result.metadata()
  check(m.format==='jpeg'&&!m.exif&&!m.xmp&&!m.iptc&&!m.icc&&!m.orientation&&!m.comments?.length,
    '预览应为不带原片附加信息的 JPEG')
  check(m.width<=box.width&&m.height<=box.height&&Math.max(m.width,m.height)<=EDGE&&
    Math.abs(m.width*box.height-m.height*box.width)<=Math.max(box.width,box.height),
    '缩图尺寸与构图不符')
  await result.raw().toBuffer()
  return {jpeg,box,width:m.width,height:m.height}
}

async function deliver(source,folder,frame){
  const {jpeg,box,width,height}=await render(await fs.readFile(source),frame)
  const root=path.resolve(folder)
  check(!/[\u0000-\u001f\u007f]/u.test(root),'请使用普通路径')
  await fs.mkdir(root,{recursive:true,mode:0o700})
  const dir=await fs.mkdtemp(path.join(root,'framing-'))
  const file=path.join(dir,'preview.jpg')
  try{
    await fs.writeFile(file,jpeg,{flag:'wx',mode:0o600})
    const checkBack=await fs.readFile(file)
    check(checkBack.length<LIMIT&&checkBack.equals(jpeg),'写出后预览校验失败')
    const link=file.split(path.sep).map(part=>encodeURIComponent(part).replace(/\(/g,'%28').replace(/\)/g,'%29')).join('/')
    return {file,link,bytes:checkBack.length,box,width,height}
  }catch(error){
    await fs.unlink(file).catch(()=>{})
    await fs.rmdir(dir).catch(()=>{})
    throw error
  }
}
module.exports={placement,fit,render,deliver,LIMIT,EDGE}
