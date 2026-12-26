// No preset. Native 8-bit display RGB, one source, no resizing or spatial filters.
// The operator chooses the curve, colour adjustments and optional masks per photograph.
const fs = require('node:fs'), path = require('node:path')
const assert = require('node:assert/strict'), {createHash} = require('node:crypto')
const {crc32,deflateSync} = require('node:zlib')
const sharp = require('sharp')
const sha = b => createHash('sha256').update(b).digest('hex')
const valid = (v,min,max) => Number.isFinite(v) && v>=min && v<=max

function compile(opt,local=false) {
  const keys = ['curve','chroma','balance',...(local?['mask','mix','range','hue']:[])]
  for(const k of Object.keys(opt)) assert(keys.includes(k),'Unknown parameter '+k)
  const {curve=[[0,0],[255,255]],chroma=1,balance=[0,0,0]}=opt
  assert(valid(chroma,0,3) && balance.length===3 && balance.every(x=>valid(x,-255,255)))
  assert(curve.length>=2 && curve[0][0]===0 && curve.at(-1)[0]===255)
  const compressed=[]
  for (let i=0;i<curve.length;i++) {
    const [x,y]=curve[i]
    assert(curve[i].length===2 && valid(x,0,255) && valid(y,0,255))
    if(i) {
      const [u,v]=curve[i-1]
      assert(x>u && y>=v,'Curve must be monotonic')
      if ((y-v)/(x-u)<.75) compressed.push([u,x])
    }
  }
  const lut=new Float32Array(4081)
  for(let i=0,j=1;i<=4080;i++){
    const x=i/16
    while(x>curve[j][0])j++
    const [u,v]=curve[j-1],[r,t]=curve[j]
    lut[i]=v+(t-v)*(x-u)/(r-u)-x
  }
  return {lut,chroma,balance,compressed}
}

// Smooth shoulders for an input-luminance interval [off, full, full, off].
function gate(x,[a,b,c,d]){
  const t=x<b?(x-a)/(b-a):x>c?(d-x)/(d-c):1
  return t<=0?0:t>=1?1:t*t*(3-2*t)
}

function weight(layer,r,g,b,y,i) {
  let w=layer.mix
  if(layer.mask)w*=layer.mask[i]/255
  if(layer.range)w*=gate(y,layer.range)
  if(layer.hue && w) {
    const [center,inner,outer]=layer.hue
    const hi=Math.max(r,g,b), span=hi-Math.min(r,g,b)
    if(!span)return 0
    const h=60*(hi===r?(g-b)/span:hi===g?(b-r)/span+2:(r-g)/span+4)
    const dist=Math.abs((h-center+540)%360-180)
    w*=gate(dist,[-1,0,inner,outer])*gate(span,[0,20,255,256])
  }
  return w
}

function develop(data,global,layers,weights) {
  const out=Buffer.alloc(data.length)
  const stats={overlap:0,gamut:0,below:0,above:0,compressed:[global,...layers].map(l=>l.compressed)}
  // Each local describes a complete alternative to the global rendition.
  // Intersections use a weighted mean, limited by the strongest mask.
  for(let i=0,j=0;j<data.length;i++,j+=3){
    const r=data[j],g=data[j+1],b=data[j+2]
    const y=r*weights[0]+g*weights[1]+b*weights[2]
    const q=Math.round(y*16)
    let max=0,sum=0,delta=0,s=0,dr=0,dg=0,db=0
    for(const layer of layers){
      const w=weight(layer,r,g,b,y,i)
      if(!w) continue
      if(sum && sum===max) stats.overlap++
      sum+=w
      max=Math.max(max,w)
      delta+=w*layer.lut[q];s+=w*layer.chroma
      dr+=w*layer.balance[0];dg+=w*layer.balance[1];db+=w*layer.balance[2]
    }
    const k=sum?max/sum:0, f=1-max
    const mid=y+global.lut[q]*f+delta*k
    s=s*k+global.chroma*f
    dr=dr*k+global.balance[0]*f+(r-y)*s
    dg=dg*k+global.balance[1]*f+(g-y)*s
    db=db*k+global.balance[2]*f+(b-y)*s
    const shift=dr*weights[0]+dg*weights[1]+db*weights[2]
    const light=Math.max(0,Math.min(255,mid+shift))
    dr-=shift;dg-=shift;db-=shift
    const lo=Math.min(dr,dg,db),hi=Math.max(dr,dg,db)
    if(mid+shift+lo<-.001)stats.below++
    if(mid+shift+hi>255.001)stats.above++
    const gain=Math.min(1,lo<0?-light/lo:1,hi>0?(255-light)/hi:1)
    if(gain<.99999)stats.gamut++
    out[j]=Math.round(light+gain*dr)
    out[j+1]=Math.round(light+gain*dg)
    out[j+2]=Math.round(light+gain*db)
  }
  return {out,stats}
}

// Re-embed the original ICC without applying an sRGB transform to native P3 values.
function attach(png,icc) {
  if(!icc)return png
  const content=Buffer.concat([Buffer.from('iCCPprofile\0\0','ascii'),deflateSync(icc)])
  const chunk=Buffer.alloc(content.length+8)
  chunk.writeUInt32BE(content.length-4)
  content.copy(chunk,4)
  chunk.writeUInt32BE(crc32(content),chunk.length-4)
  return Buffer.concat([png.subarray(0,33),chunk,png.subarray(33)])
}

async function prepare(input,recipe,masks,profile){
  const src=sharp(input,{ignoreIcc:true,failOn:'warning'})
  const meta=await src.metadata()
  assert(['jpeg','png'].includes(meta.format) && meta.depth==='uchar' && meta.channels===3 &&
         meta.space==='srgb' && !meta.hasAlpha && (meta.pages||1)===1,'Requires opaque single-frame 8-bit RGB')
  assert(profile==='srgb'||profile==='p3','Check ICC or use a colour-managed external editor')
  const {data,info}=await src.autoOrient().raw().toBuffer({resolveWithObject:true})
  const global=compile(recipe.global)
  const layers=[]
  for(const z of recipe.layers){
    const {mask,mix=1,range,hue}=z
    assert((mask||range||hue) && valid(mix,0,1),'Specify where to adjust')
    if(range)assert(range.length===4 && range.every(v=>valid(v,-1,256)) &&
       range[0]<range[1] && range[1]<=range[2] && range[2]<range[3])
    if(hue)assert(hue.length===3 && valid(hue[0],0,360) && valid(hue[1],0,180) && valid(hue[2],0,180) && hue[2]>hue[1])
    const layer={...compile(z,true),mix,range,hue}
    if(mask){
      const m=sharp(masks(mask))
      const md=await m.metadata()
      assert(md.format==='png' && md.channels===1 && md.depth==='uchar' && (md.orientation||1)===1 &&
             md.width===info.width && md.height===info.height,'Check full-size grayscale mask')
      layer.mask=await m.greyscale().raw().toBuffer()
    }
    layers.push(layer)
  }
  const weights=profile==='p3'?[.228975,.691739,.079286]:[.2126,.7152,.0722]
  return {data,info,global,layers,weights,meta}
}

async function render(input,recipe,masks,profile,log=false){
  const {data,info,global,layers,weights,meta}=await prepare(input,recipe,masks,profile)
  const {out,stats,trace}=log?
    require('./trace.cjs').record({data,info,global,layers,recipe,weights,develop,meta,profile,source:input}):
    develop(data,global,layers,weights)
  const png=attach(await sharp(out,{raw:info}).png().toBuffer(),meta.icc)
  const readback=sharp(png,{ignoreIcc:true})
  assert((await readback.raw().toBuffer()).equals(out),'PNG round-trip mismatch')
  assert(Buffer.from((await readback.metadata()).icc||[]).equals(Buffer.from(meta.icc||[])),'ICC mismatch')
  if(trace)Object.assign(trace.output,{file:sha(png),bytes:png.length,readback:true})
  return {png,stats,identical:data.equals(out),trace}
}

async function main([dir,base,op]){
  dir=fs.realpathSync(dir)
  assert(path.dirname(path.dirname(dir))===fs.realpathSync(path.resolve(process.env.TOKI_ROLLS || path.join(__dirname,'..','.local','rolls'))))
  assert(/^[a-zA-Z0-9_-]+$/.test(base) && !['original','before','after','info','vision','photo-plan','pair'].includes(base))
  const read=n=>{
    assert(path.basename(n)===n && fs.lstatSync(path.join(dir,n)).isFile())
    return fs.readFileSync(path.join(dir,n))
  }
  const m=JSON.parse(read('info.json')), vision=read('vision.json')
  const active=()=>assert(m.expires*1000>Date.now(),'Photo expired')
  active()
  const write=(name,b)=>{active();fs.writeFileSync(path.join(dir,name),b,{mode:0o600,flag:'wx'})}
  const spec={source:m.sha,vision:sha(vision),
    direction:fs.existsSync(path.join(dir,'directions.json'))?sha(read('directions.json')):null}
  const plan=JSON.parse(read('photo-plan.json'))
  assert(plan.source.sha===m.sha && JSON.parse(vision).photo.sha===m.sha)
  const file=base+'.recipe.json'
  if(op==='init'){
    write(file,JSON.stringify({...spec,reason:'',global:{},layers:[],layerNotes:[]},null,2))
    return
  }
  assert(!op || op==='control')
  const recipe=op?{...spec,reason:'Neutral round-trip control',global:{},layers:[],layerNotes:[]}:JSON.parse(read(file))
  for(const key of Object.keys(recipe))
    assert([...Object.keys(spec),'reason','global','layers','layerNotes'].includes(key),'Unknown field '+key)
  require('./trace.cjs').notes(recipe)
  assert(recipe.source===spec.source && recipe.vision===spec.vision && recipe.direction===spec.direction &&
    (op||recipe.reason?.trim()),'Check source, current direction and reason for proof')
  const input=read('original')
  assert(sha(input)===m.sha)
  const used={}
  const result=await render(input,recipe,n=>{
    assert(n.endsWith('.png'))
    const buf=read(n);used[n]=sha(buf);return buf
  },plan.source.profile,true)
  assert(op?result.identical:!result.identical,'No effective change or failed neutral control')
  const name=op?base+'.control.png':base+'.png'
  write(name,result.png)
  const summary={...spec,recipe,masks:used,stats:result.stats,output:sha(result.png),control:!!op,
    trace:result.trace,recordedAt:new Date().toISOString()}
  write(name+'.proof.json',JSON.stringify(summary,null,2))
  console.log(name,result.stats)
}
module.exports={compile,develop,render,attach,main,prepare,weight}
if(require.main===module)main(process.argv.slice(2)).catch(e=>{console.error(e.message);process.exitCode=1})
