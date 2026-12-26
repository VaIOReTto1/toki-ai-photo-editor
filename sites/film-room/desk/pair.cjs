// Generate both gallery previews with the same scale, profile and encoding.
const fs=require('node:fs'),sharp=require('sharp'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict')
const sha=b=>crypto.createHash('sha256').update(b).digest('hex')
const levels=[[1600,94],[1440,91],[1200,89],[1024,86]].map(([side,q])=>({
 q,resize:{width:Math.round(side*.9),height:side,fit:'inside',withoutEnlargement:true}
}))
const scale=(file,resize)=>sharp(file).autoOrient().resize(resize).toColourspace('srgb')

// The result does not exist yet. Either JPEG may force a fallback. Ask the
// same decoder/resizer for actual dimensions, including JPEG shrink-on-load.
async function pairSizes(file){
 const {autoOrient:{width,height}}=await sharp(file).metadata()
 const sizes=[[width,height]]
 for(const {resize} of levels){
   if(width<=resize.width && height<=resize.height)continue
   const {info}=await scale(file,resize).raw().toBuffer({resolveWithObject:true})
   sizes.push([info.width,info.height])
 }
 return sizes
}
async function pair(dir,name,mode){
 assert(!mode || mode==='control')
 const prefix=mode?'neutral-':''
 dir=fs.realpathSync(dir)
 assert.equal(path.dirname(path.dirname(dir)), fs.realpathSync(process.env.TOKI_ROLLS || path.join(__dirname,'..','.local','rolls')))
 for(const file of ['original','info.json',name,prefix+'before.jpg',prefix+'after.jpg',prefix+'pair.json']){
   assert(path.basename(file)===file)
   const meta=fs.lstatSync(path.join(dir,file),{throwIfNoEntry:false})
   assert(!meta || (meta.isFile() && meta.nlink===1),'Expected a regular file')
 }
 assert(!['before.jpg','after.jpg','neutral-before.jpg','neutral-after.jpg'].includes(name),'Preview cannot serve as the reviewed file')
 const m=JSON.parse(fs.readFileSync(dir+'/info.json'))
 assert(m.expires*1000>Date.now() && (mode?/^[A-Za-z0-9_-]+(\.control)?\.(jpg|png)$/:/^[A-Za-z0-9_-]+\.(jpg|png)$/).test(name))
 const orig=fs.readFileSync(dir+'/original'),out=fs.readFileSync(dir+'/'+name)
 assert.equal(sha(orig),m.sha)
 for (const {resize,q} of levels) {
   const views=[]
   for(const file of [orig,out])views.push(await scale(file,resize).jpeg({quality:q,chromaSubsampling:'4:4:4',mozjpeg:true}).toBuffer({resolveWithObject:true}))
   if(views.some(v=>v.data.length>=1048576))continue
   assert(views[0].info.width===views[1].info.width&&views[0].info.height===views[1].info.height)
   const [a,b]=views.map(v=>v.data)
   assert(m.expires*1000>Date.now())
   const encoding={version:1,format:'jpeg',profile:'srgb',quality:q,subsampling:'4:4:4',mozjpeg:true,
       autoOrient:true,resize,
       size:[views[0].info.width,views[0].info.height],bytes:[a.length,b.length],
       sharp:sharp.versions.sharp,libvips:sharp.versions.vips}
   fs.writeFileSync(dir+'/'+prefix+'before.jpg',a,{mode:0o600});fs.writeFileSync(dir+'/'+prefix+'after.jpg',b,{mode:0o600})
   fs.writeFileSync(dir+'/'+prefix+'pair.json',JSON.stringify({source:sha(orig),result:sha(out),before:sha(a),after:sha(b),encoding}),{mode:0o600})
   console.log(m.number,views[0].info.width,views[0].info.height,q)
   return
 }
 throw Error('preview too large')
}
module.exports={pairSizes}
if(require.main===module){
 if(process.argv[2]==='--sizes')pairSizes(fs.readFileSync(0)).then(sizes=>console.log(JSON.stringify(sizes)))
 else pair(process.argv[2],process.argv[3],process.argv[4])
}
