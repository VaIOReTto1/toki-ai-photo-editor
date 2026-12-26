// Confirm the physical placement of the three measurement windows before locking intent.
// A labelled locator and separate sRGB samples, never a proof or a deliverable.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const {createHash}=require('node:crypto')
const sharp=require('sharp')
const {windows}=require('./relations.cjs')
const {pairSizes}=require('./pair.cjs')
const sha=buf=>createHash('sha256').update(buf).digest('hex')
const ink=['#f6cc42','#50e0e7','#ff84c4']
const alpha='TRP'

async function preview(input,regions,size) {
  const photo=()=>sharp(input,{failOn:'warning'}).autoOrient().toColourspace('srgb')
  const [original,...previews]=await pairSizes(input)
  assert.deepEqual(original,size,'Check displayed size and orientation')
  const [width,height]=original
  const areas=windows(regions,width,height)
  assert(areas.every(a=>typeof a.label==='string' && a.label.trim()),'Name all three areas')
  assert.equal(new Set(areas.map(a=>a.label.trim())).size,3,'Use distinct names')
  assert.equal(new Set(areas.map(a=>a.rect.join(','))).size,3,'Use distinct coordinates')
  function check(boxes,w,h,view){
    for(const a of boxes){
      const dx=a.x2-a.x1,dy=a.y2-a.y1
      assert(dx>=2 && dy>=2,`${a.role} 在${view} ${w}×${h} 中仅 ${dx}×${dy} 像素，请扩大取样范围至宽高各至少 2 像素`)
    }
  }
  check(areas,width,height,'原图')
  for(const [w,h] of previews)check(windows(regions,w,h),w,h,'网页预览')
  const {data,info}=await photo().resize(1280,1280,{fit:'inside',withoutEnlargement:true})
    .png().toBuffer({resolveWithObject:true})
  const edge=24, W=info.width+2*edge,H=info.height+2*edge
  const paths=[],samples=[]
  for(const [n,a]of areas.entries()){
    // Refer to the integer pixel bounds used by the meter, not the nominal percentages.
    const x=edge+a.x1*info.width/width,y=edge+a.y1*info.height/height
    const w=(a.x2-a.x1)*info.width/width,h=(a.y2-a.y1)*info.height/height
    const rect='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="none" '
    paths.push(rect+'stroke="#111" stroke-width="3.5"/>',rect+'stroke="'+ink[n]+'" stroke-width="1.75"/>')
    const cy=y>=edge+20?y-10:y+h+10
    paths.push('<circle cx="'+x+'" cy="'+cy+'" r="9" fill="'+ink[n]+'"/>',
      '<text x="'+x+'" y="'+(cy+4.5)+'" text-anchor="middle" font-family="sans-serif" '+
      'font-size="13" fill="#0c1517" font-weight="bold">'+alpha[n]+'</text>')
    const tile=await photo().extract({left:a.x1,top:a.y1,width:a.x2-a.x1,height:a.y2-a.y1})
      .resize(300,300,{fit:'inside',kernel:'nearest'}).png().toBuffer()
    samples.push({file:alpha[n]+'.png',tile})
  }
  const svg='<svg width="'+W+'" height="'+H+'">'+paths.join('')+'</svg>'
  const map=await sharp({create:{width:W,height:H,channels:3,background:'#192221'}})
    .composite([{input:data,top:edge,left:edge},{input:Buffer.from(svg),top:0,left:0}]).png().toBuffer()
  return {map,samples,areas}
}

async function run(folder) {
  const root=fs.realpathSync(path.resolve(process.env.TOKI_ROLLS||path.join(__dirname,'..','.local','rolls')))
  const dir=fs.realpathSync(folder)
  assert.equal(path.dirname(path.dirname(dir)),root,'Choose a single photo directory')
  function read(name){
    const p=path.join(dir,name)
    assert(fs.lstatSync(p).isFile(),'Expected a regular file in the photo directory')
    return fs.readFileSync(p)
  }
  const info=JSON.parse(read('info.json'))
  const active=()=>assert(info.expires*1000>Date.now(),'Photo expired')
  active()
  const plan=JSON.parse(read('photo-plan.json'))
  const original=read('original')
  assert.equal(info.sha,sha(original))
  assert.equal(plan.source.sha,info.sha)
  const locked=fs.existsSync(path.join(dir,'vision.json'))
  if(locked) {
    const vision=JSON.parse(read('vision.json'))
    assert.equal(vision.photo.sha,info.sha)
    assert.deepEqual(vision.trial.regions,plan.trial.regions,'Locked locations have changed')
  }
  const {areas,map,samples}=await preview(original,plan.trial.regions,plan.source.pixels)
  active()
  const out=fs.mkdtempSync(path.join(dir,'regions-'))
  function save(filename,b){
    active()
    fs.writeFileSync(path.join(out,filename),b,{mode:0o600,flag:'wx'})
    return sha(b)
  }
  const marker=save('locations.png',map)
  const zones=samples.map(({file,tile},n)=>({...areas[n],file,sha:save(file,tile)}))
  const report={purpose:'diagnostic',locked,source:info.sha,size:plan.source.pixels,marker,zones}
  save('zones.json',JSON.stringify(report,null,2))
  return path.join(out,'zones.json')
}
module.exports={preview,run}
if(require.main===module)run(process.argv[2]).then(console.log)
 .catch(err=>{console.error(err.message);process.exitCode=1})
