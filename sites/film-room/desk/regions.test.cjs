const assert=require('node:assert/strict')
const sharp=require('sharp')
const {preview}=require('./regions.cjs')
const {pairSizes}=require('./pair.cjs')
const {test}=require('node:test')

test('the displayed top is the left edge of a stored frame tagged EXIF 6',async()=>{
  const width=60,height=40,data=Buffer.alloc(width*height*3)
  for(let y=0;y<height;y++)for(let x=0;x<width;x++)data[3*(y*width+x)+Math.floor(x/20)]=255
  const input=await sharp(data,{raw:{width,height,channels:3}}).withMetadata({orientation:6}).png().toBuffer()
  const regions={
    target:{label:'top',rect:[0,0,1,.30]},
    reference:{label:'middle',rect:[0,.4,1,.6]},
    protect:{label:'bottom',rect:[0,.7,1,1]}
  }
  const r=await preview(input,regions,[height,width])
  assert.deepEqual(r.samples.map(t=>t.file),['T.png','R.png','P.png'])
  assert.deepEqual(r.areas.map(a=>a.count),[40*18,40*12,40*18])
  for(const [i,t]of r.samples.entries()){
    const {data,info}=await sharp(t.tile).raw().toBuffer({resolveWithObject:true})
    assert.equal(info.channels,3)
    for(let k=0;k<data.length;k++)assert(Math.abs(data[k]-(k%3===i?255:0))<=1)
  }
  const meta=await sharp(r.map).metadata()
  assert.equal(meta.orientation,undefined)
  assert.equal(meta.width,height+48)
  assert.equal(meta.height,width+48)
  await assert.rejects(preview(input,regions,[width,height]),/size/)
  await assert.rejects(preview(input,{...regions,protect:regions.target},[height,width]),/distinct/)
  await assert.rejects(preview(input,{...regions,protect:{label:'p',rect:[0,.5,1,2]}},[height,width]))
})

test('preflight matches encoded gallery dimensions for rotated, mirrored and odd JPEGs',async()=>{
  for(const orientation of [1,2,3,4,5,6,7,8]){
    const image=await sharp({create:{width:4501,height:131,channels:3,background:'#495c42'}})
      .withMetadata({orientation}).jpeg().toBuffer()
    const expected=[orientation>=5?[131,4501]:[4501,131]]
    for(const [width,height] of [[1440,1600],[1296,1440],[1080,1200],[922,1024]]){
      const {info}=await sharp(image).autoOrient().resize({width,height,fit:'inside',withoutEnlargement:true})
        .toColourspace('srgb').jpeg().toBuffer({resolveWithObject:true})
      expected.push([info.width,info.height])
    }
    assert.deepEqual(await pairSizes(image),expected)
  }
  const tiny=await sharp({create:{width:21,height:15,channels:3,background:'#eee'}}).png().toBuffer()
  assert.deepEqual(await pairSizes(tiny),[[21,15]])
})
