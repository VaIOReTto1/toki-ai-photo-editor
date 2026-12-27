// An external editor for a single, manually planned proof. No fetching or publishing.
'use strict'
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),os=require('node:os')
const exec=require('node:util').promisify(require('node:child_process').execFile)
const sharp=require('sharp')
const desk=require('../../sites/film-room/desk/proof.cjs')
const {withStudio,stamp}=require('./studio.cjs')
const {toStudio}=require('./settings.cjs')
const {chart,inspect}=require('./probe.cjs')
const {windows,referenceWindows,movement}=require('../../sites/film-room/desk/relations.cjs')

// An isolated saturated red channel does not mean a white pixel. Count newly
// reached endpoints and departures separately, on the exact same coordinates.
function endpoints(a,b,width,rect){
  assert.equal(a.length,b.length)
  assert.ok(Number.isSafeInteger(width)&&width>0&&a.length%(width*3)===0)
  const height=a.length/(width*3)
  const {x1=0,x2=width,y1=0,y2=height}=rect||{}
  assert.ok([x1,y1,x2,y2].every(Number.isInteger)&&0<=x1&&x1<x2&&x2<=width&&0<=y1&&y1<y2&&y2<=height)
  const side=()=>({enteredRGB:[0,0,0],exitedRGB:[0,0,0],touchedPixels:0,newSolidPixels:0})
  const high=side(),low=side()
  for(let y=y1;y<y2;y++)for(let i=(y*width+x1)*3,end=(y*width+x2)*3;i<end;i+=3){
    let h=false,l=false
    for(let j=0;j<3;j++){
      const x=a[i+j],v=b[i+j]
      if(v===x)continue
      if(v===255){high.enteredRGB[j]++;h=true}
      if(v===0){low.enteredRGB[j]++;l=true}
      if(x===255)high.exitedRGB[j]++
      if(x===0)low.exitedRGB[j]++
    }
    if(h){
      high.touchedPixels++
      if(b[i]===255&&b[i+1]===255&&b[i+2]===255)high.newSolidPixels++
    }
    if(l){
      low.touchedPixels++
      if(b[i]===0&&b[i+1]===0&&b[i+2]===0)low.newSolidPixels++
    }
  }
  return {count:(x2-x1)*(y2-y1),high,low}
}

// Only existing, predeclared sample windows. No object detection or style score.
function readings(frame,pixels,regions){
  if(!regions||!Object.keys(regions).length)return {status:'no predefined windows'}
  assert.ok(['target','reference','protect'].every(k=>regions[k]?.rect),'Incomplete observation windows')
  const weights=frame.profile==='p3'?[.228975,.691739,.079286]:[.2126,.7152,.0722]
  const meter=referenceWindows({...frame,weights},regions)
  const after=meter.read(pixels)
  const {width,height}=frame.info
  const bounds=windows(regions,width,height)
  const limits=Object.fromEntries(bounds.map(r=>[r.role,endpoints(frame.data,pixels,width,r)]))
  return {profile:frame.profile,definition:meter.definition,before:meter.source,after,limits,
    change:movement(meter.source,after)}
}

function impact(a,b,mask) {
  assert.equal(a.length,b.length)
  if(mask)assert.equal(mask.length*3,a.length)
  let changed=0,protectedPixels=0,feather=0,max=0,newBlack=0,newWhite=0,absolute=0
  for(let j=0,i=0;j<a.length;j+=3,i++){
    let d=0
    for(let k=j;k<j+3;k++){
      const e=Math.abs(a[k]-b[k])
      d=Math.max(d,e)
      if(b[k]===0&&a[k]>0)newBlack++
      if(b[k]===255&&a[k]<255)newWhite++
      absolute+=e
    }
    if(mask && !mask[i]){protectedPixels++; assert.equal(d,0,'Colour leaked outside mask')}
    if(mask && mask[i]>0&&mask[i]<255)feather++
    max=Math.max(max,d)
    if(d)changed++
  }
  if(mask)assert.ok(protectedPixels>0,'A local edit needs an unchanged region')
  assert.ok(changed>0,'No change, retain the baseline')
  const limits=endpoints(a,b,a.length/3)
  const total=x=>x.enteredRGB.reduce((a,b)=>a+b,0)
  assert.equal(total(limits.low),newBlack)
  assert.equal(total(limits.high),newWhite)
  return {pixels:a.length/3,changed,protectedPixels,feather,max,meanAbs:absolute/a.length,limits,
    newBlackChannels:newBlack,newWhiteChannels:newWhite}
}

async function prepare(input,profile,globalProof=true) {
  if(globalProof) assert.equal(profile,'srgb','Photo Studio bridge expects verified SDR sRGB')
  const {data,info,meta}=await desk.prepare(input,{global:{},layers:[]},null,profile)
  // Reject common gain-map and HDR markers even when a decoder sees an SDR first frame.
  for(const m of ['hdrgm:','hdr-gain-map','HDRGainMap','hdrgainmap','MPF\0','urn:iso:std:iso:ts:21496'])
    assert.ok(!input.includes(Buffer.from(m)),'Multi-picture/HDR path requires manual colour management')
  if(meta.format==='png') {
    let p=8
    while(p+12<=input.length) {
      const type=input.toString('ascii',p+4,p+8)
      assert.ok(!['cICP','mDCV','cLLI','acTL'].includes(type),'Unsupported colour or animation metadata')
      p+=input.readUInt32BE(p)+12
    }
  }
  return {data,info,icc:meta.icc,profile}
}

async function encode(pixels,original){
  const {info,icc,profile}=original
  const raw={width:info.width,height:info.height,channels:3}
  const png=desk.attach(await sharp(pixels,{raw}).png().toBuffer(),icc)
  const check=sharp(png,{ignoreIcc:true})
  const m=await check.metadata()
  assert.deepEqual([m.width,m.height,m.channels,m.depth],[raw.width,raw.height,3,'uchar'])
  assert.ok(Buffer.from(m.icc||[]).equals(icc||Buffer.alloc(0)))
  assert.ok((await check.raw().toBuffer()).equals(pixels),'Pixel round trip mismatch')
  return {png,output:{format:'PNG',depth:8,profile,colour:icc?stamp(icc):'untagged, sRGB assumed',
    dimensions:[raw.width,raw.height],proofBytes:png.length,upright:true,readback:true,rgb:stamp(pixels)}}
}

// Compare equal-position tones without edge filters or a vignette varying across the strip.
async function gate(session,controls){
  const {raw,w,h}=chart(), render=await session(raw,w,h)
  const omit=['detail.sharpness','detail.noise','effects.definition','effects.vignette']
  const selected=Object.fromEntries(Object.entries(controls).filter(([k])=>!omit.includes(k)))
  const {rgb}=await render(selected)
  const {grey,drop,reverse}=inspect(raw,rgb,w,h)
  const channels=[0,1,2].map(k=>{
    let peak=0,worst=0
    for(let x=0;x<256;x++){
      const v=rgb[3*(42*w+2*x)+k]
      worst=Math.max(worst,peak-v);peak=Math.max(peak,v)
    }
    return worst
  })
  const ranges=[0,1,2].map(k=>{
    const level=x=>rgb[3*(42*w+2*x)+k]
    let black=0,white=0
    while(black<256&&level(black)===0)black++
    while(white<256&&level(255-white)===255)white++
    return {span0to48:level(48)-level(0),span180to220:level(220)-level(180),
      span220to255:level(255)-level(220),leftBlackPlateau:black,rightWhitePlateau:white}
  })
  const measured={input:[16,48,96,128,180,220,245,255],green:grey,drop,reverse,channels,omit,ranges}
  // Allow one code value for rounding. No claim about pleasantness or Apple similarity.
  assert.ok(Math.max(...channels)<=1,'Tone reversal, change the draft. Probe '+JSON.stringify(measured))
  return measured
}

async function globalProof(frame,recipe,runner=withStudio,regions) {
  assert.equal(frame.profile,'srgb')
  const {controls,ios}=toStudio(recipe)
  const {info,data}=frame
  return runner(async({session,env})=>{
    const check=await gate(session,controls)
    const render=await session(data,info.width,info.height)
    const neutral=await render({})
    assert.ok(data.equals(neutral.rgb),'Neutral proof changed bytes')
    const {rgb,effective}=await render(controls)
    const stats=impact(data,rgb)
    const {png,output}=await encode(rgb,frame)
    return {png,output,tool:'Photo Studio',toolVersion:env.version,
      values:{engine:env,iPhoneSuggestionOnly:ios,studioInput:recipe.studio,units:'exposure in EV, positive vignette input darkens',
        translation:recipe.translation,controls,effective,check,neutralExact:true,stats,
        observations:readings(frame,rgb,regions)}}
  })
}

function vipsBin(){
  if(process.env.TOKI_VIPS)return process.env.TOKI_VIPS
  const bundled=path.resolve(__dirname,'../bin/vips')
  return fs.existsSync(bundled)?bundled:'vips'
}

async function localProof(frame,mask,options,scratch=os.tmpdir(),regions) {
  const {info,data,profile}=frame
  const grey=sharp(mask,{failOn:'warning',ignoreIcc:true})
  const m=await grey.metadata()
  assert.ok(m.format==='png'&&m.channels===1&&!m.hasAlpha&&!m.icc&&m.depth==='uchar'&&
    m.width===info.width&&m.height===info.height&&(m.orientation||1)===1&&(m.pages||1)===1,
    'Use an upright untagged single-channel mask at the full photo dimensions')
  const weight=await grey.extractChannel(0).raw().toBuffer()
  assert.ok(weight.includes(0)&&weight.some(v=>v>0),'Mask must contain both protected and editable pixels')
  // The candidate is calculated in the original colour space. vips performs the
  // actual soft selection. Only image pixels without metadata are passed to the CLI, never EXIF.
  const {out,stats}=desk.develop(data,desk.compile(options),[],
    profile==='p3'?[.228975,.691739,.079286]:[.2126,.7152,.0722])
  const dir=fs.mkdtempSync(path.join(scratch,'.toki-vips-'))
  try{
    const file=name=>path.join(dir,name+'.png')
    const raw={width:info.width,height:info.height,channels:3}
    for(const [name,b] of [['base',data],['adjust',out]])await sharp(b,{raw}).png().toFile(file(name))
    await sharp(weight,{raw:{...raw,channels:1}}).toColourspace('b-w').png().toFile(file('mask'))
    const bin=vipsBin()
    const version=(await exec(bin,['--version'],{encoding:'utf8',timeout:15000})).stdout.trim()
    assert.match(version,/^vips-\d/)
    await exec(bin,['ifthenelse',file('mask'),file('adjust'),file('base'),file('result'),'--blend'],{timeout:180000})
    const pixels=await sharp(file('result'),{ignoreIcc:true}).raw().toBuffer()
    const report=impact(data,pixels,weight)
    let blendError=0
    for(let i=0;i<pixels.length;i++){
      const w=weight[Math.floor(i/3)]/255
      const d=Math.abs(Math.round(w*out[i]+(1-w)*data[i])-pixels[i])
      blendError=Math.max(d,blendError)
      assert.ok(d<=(w>0&&w<1?1:0),'Unexpected mask blending')
    }
    const {png,output}=await encode(pixels,frame)
    return {png,output,tool:'libvips + Toki',toolVersion:version,
      values:{method:'vips ifthenelse mask adjustment base --blend',mask:stamp(mask),options,
        mixSpace:'native display RGB, original ICC retained',unmaskedTrialStats:stats,report,blendError,
        observations:readings(frame,pixels,regions)}}
  }finally{fs.rmSync(dir,{recursive:true,force:true})}
}
module.exports={endpoints,gate,prepare,encode,globalProof,localProof,impact,vipsBin}
