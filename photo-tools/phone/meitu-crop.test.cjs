'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const path=require('node:path')
const fs=require('node:fs/promises')
const os=require('node:os')
const sharp=require('sharp')
const {cropDetails,run}=require('./meitu-direct.cjs')
const {placement,fit,render,deliver,LIMIT,EDGE}=require('./meitu-crop.cjs')

const meta={观察:'右侧边缘颜色太亮',取舍:'保留中间的材质',验收:'下方仍有余地',调整:[['高光',-7,'减少反光']]}
const crop={参考尺寸:[240,160],比例:[1,1],左:40,右:80,上:40,下:0,定位:'右边停在蓝块旁',保留:'留出下方空隙'}
const full={原幅:'左右都需要完整保留'}
const box=cropDetails(crop)
async function scratch(t){
  const dir=await fs.mkdtemp(path.join(os.tmpdir(),'toki-framing-'))
  t.after(()=>fs.rm(dir,{recursive:true,force:true}))
  return dir
}
function scene(x,y){
  const a=Math.floor(x/40),b=Math.floor(y/40)
  return [26+a*38,30+b*58,50+(b*2+a)%4*43]
}
async function grid(orientation=1){
  const raw={width:240,height:160,channels:3},pixels=Buffer.alloc(240*160*3)
  for(let y=0;y<160;y++)for(let x=0;x<240;x++)pixels.set(scene(x,y),(y*240+x)*3)
  return sharp(pixels,{raw}).withMetadata({orientation}).withExifMerge({IFD0:{Artist:'Synthetic Artist Test'}})
    .jpeg({quality:100,chromaSubsampling:'4:4:4'}).toBuffer()
}
function expected(orientation,x,y){
  // Map the requested *display* point into the sensor grid independently of Sharp.
  return scene(...[[x,y],[239-x,y],[239-x,159-y],[x,159-y],[y,x],[y,159-x],
    [239-y,159-x],[239-y,x]][orientation-1])
}
test('all eight EXIF orientations use the declared off-centre crop and remove source metadata',async()=>{
  for(let orientation=1;orientation<=8;orientation++){
    const bytes=await grid(orientation)
    assert(bytes.includes('Synthetic Artist Test'))
    const tall=orientation>=5
    const choice=cropDetails(tall?{...crop,参考尺寸:[160,240],左:0,右:40,上:40,下:80}:crop)
    const {jpeg,width,height,box}=await render(bytes,choice)
    assert.deepEqual([width,height],[120,120])
    assert.deepEqual(box,{left:tall?0:40,top:40,width:120,height:120})
    const m=await sharp(jpeg).metadata()
    assert(!m.exif&&!m.icc&&!m.orientation&&!jpeg.includes('Synthetic Artist Test'))
    const p=await sharp(jpeg).raw().toBuffer()
    for(const y of [20,60,100])for(const x of [20,60,100]){
      const wanted=expected(orientation,x+box.left,y+box.top)
      const i=(y*width+x)*3
      assert(wanted.every((v,j)=>Math.abs(v-p[i+j])<10),orientation+' '+x+' '+y)
    }
  }
})
test('normal and scaled plans preserve margins, not a generic centre crop',()=>{
  assert.deepEqual(placement(box,240,160),{left:40,top:40,width:120,height:120})
  assert.deepEqual(placement(box,1200,800),{left:200,top:200,width:600,height:600})
  const fromPhone=cropDetails({...crop,参考尺寸:[853,1280],比例:[4,5],左:25,右:28,上:90,下:190})
  const moved=placement(fromPhone,4000,6000)
  assert(Math.abs(moved.left-117)<=1&&Math.abs(moved.top-422)<=1)
  assert(Math.abs(moved.width*5-moved.height*4)<=2)
  const fullWidth=cropDetails({...crop,参考尺寸:[3000,4000],比例:[4,5],左:0,右:0,上:50,下:200})
  assert.deepEqual(placement(fullWidth,600,800),{left:0,top:10,width:600,height:750})
  assert.deepEqual(placement(cropDetails(full),217,301),{left:0,top:0,width:217,height:301})
  for(const dims of [[160,240],[241,162],[1,1],[240,0],[NaN,1]])assert.throws(()=>placement(box,...dims))
  for(const bad of [{原幅:''},{原幅:'保留',左:10},{原幅:1}])assert.throws(()=>cropDetails(bad))
})
test('strictly below a decimal megabyte even at the boundary, with independent retries',async()=>{
  const attempted=[]
  const b=await fit(async(edge,q)=>{
    attempted.push([edge,q])
    return Buffer.alloc(LIMIT+3-attempted.length)
  })
  assert.equal(b.length,999999)
  assert.equal(attempted.length,4)
  assert.equal(LIMIT,1e6)
  await assert.rejects(fit(async()=>Buffer.alloc(LIMIT)),/1 MB/)
})
test('a noisy square and an asymmetric frame meet the size limit without upscaling or stretching',async()=>{
  const raw={width:1580,height:1580,channels:3}
  const data=Buffer.alloc(raw.width*raw.height*3)
  let seed=819
  for(let i=0;i<data.length;i++){
    seed=(Math.imul(1664525,seed)+1013904223)>>>0
    data[i]=seed>>>24
  }
  const source=await sharp(data,{raw}).png({compressionLevel:0}).toBuffer()
  for(const plan of [full,{...crop,参考尺寸:[1580,1580],比例:[3,4],左:100,右:400,上:140}]) {
    const r=await render(source,cropDetails(plan))
    assert(r.jpeg.length>0&&r.jpeg.length<LIMIT)
    assert.equal(r.height<=EDGE,true)
    assert.equal(r.width,Math.round(r.height*(plan===full?1:3/4)))
    assert.equal((await sharp(r.jpeg).metadata()).format,'jpeg')
  }
  const small=await render(await grid(6),cropDetails(full))
  assert.deepEqual([small.width,small.height],[160,240])
})
test('one chat block, one private image, unchanged bytes for slider-only revisions and no overwrite',async t=>{
  const dir=await scratch(t),out=path.join(dir,'私有 图(1)'),src=path.join(dir,'source-name.jpg')
  const buffer=await grid()
  await fs.writeFile(src,buffer)
  const plan={...meta,裁剪:crop},edits={...plan,反馈:'反光仍然太亮',调整:[['高光',-14,'再收一点亮光']]}
  const before=run(['--text'],()=>JSON.stringify(plan))
  const inputs={a:JSON.stringify(plan),b:JSON.stringify(edits),'before.txt':before}
  const base=['--photo',src,out]
  const one=await run([...base,'a'],p=>inputs[p])
  const two=await run([...base,'--from','before.txt','b'],p=>inputs[p])
  const paths=[]
  for(const text of [one,two]){
    assert.equal(text.split('\x60\x60\x60').length,3)
    assert.equal(text.split('![构图参考]').length,2)
    assert.match(text,/手动裁剪用 1∶1/)
    assert.match(text,/原图裁剪，未调色/)
    assert(!text.includes('source-name.jpg'))
    const file=decodeURIComponent(text.match(/!\[构图参考\]\(([^)]+)\)$/u)[1])
    paths.push(file)
    assert.equal((await fs.stat(file)).mode&0o777,0o600)
    assert.equal((await fs.stat(path.dirname(file))).mode&0o777,0o700)
    assert((await fs.stat(file)).size<LIMIT)
    const block=text.split('\x60\x60\x60')[1]
    assert.equal(block,'text\n'+(text===one?before:before.replace('高光 -7','高光 -14'))+'\n')
  }
  assert.notEqual(paths[0],paths[1])
  assert.deepEqual(await fs.readFile(paths[0]),await fs.readFile(paths[1]))
  assert.deepEqual(await fs.readFile(src),buffer)
  const only=await run(base,()=>JSON.stringify({...plan,调整:[],保留原片:true}))
  assert(!only.includes('\x60\x60\x60')&&only.includes('原图裁剪，未调色'))
  const intact=await run(base,()=>JSON.stringify({...plan,裁剪:full}))
  assert.match(intact,/建议保留原构图。左右都需要完整保留。/)
  assert.match(intact,/原幅缩图，未调色/)
})
test('published example is directly usable from a same-frame preview, with one separate illustration',async t=>{
  const doc=await fs.readFile(path.join(__dirname,'构图参考.md'),'utf8')
  const sample=doc.match(/\x60{3}json\n([\s\S]+?)\n\x60{3}/u)[1]
  const plan=JSON.parse(sample)
  const frame=cropDetails(plan.裁剪)
  assert.deepEqual(placement(frame,3000,4000),{left:0,top:50,width:3000,height:3750})
  const dir=await scratch(t),file=path.join(dir,'example.png')
  await sharp({create:{width:600,height:800,channels:3,background:'#c1d9cc'}}).png().toFile(file)
  const result=await run(['--photo',file,dir,'-'],()=>sample)
  assert.match(result,/上裁约 1.3%，下裁约 5%/)
  assert.equal(result.split('\x60\x60\x60')[1],'text\n'+run(['--text'],()=>sample)+'\n')
  const jpeg=decodeURIComponent(result.match(/!\[构图参考\]\(([^)]+)\)$/u)[1])
  const m=await sharp(jpeg).metadata()
  assert.deepEqual([m.width,m.height],[600,750])
  assert((await fs.stat(jpeg)).size<LIMIT)
})
test('missing choices and invalid inputs produce no misleading attachment',async t=>{
  const dir=await scratch(t),src=path.join(dir,'sample.jpg'),out=path.join(dir,'output')
  await fs.writeFile(src,await grid(6))
  assert.throws(()=>run(['--photo',src,out],()=>JSON.stringify(meta)),/原幅/)
  assert.throws(()=>run(['--photo',src,'--text'],()=>JSON.stringify(meta)))
  await assert.rejects(deliver(src,out,box),/方向/)
  await assert.rejects(render(Buffer.from('not a photo'),box))
  await assert.rejects(fs.access(out))
})
