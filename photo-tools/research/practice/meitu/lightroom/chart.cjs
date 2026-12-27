'use strict'
// Extract statistics from the synthetic chart only, never a personal photo.
// The adjustments under study came from Adobe's connector. No app emulation here.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {createHash}=require('node:crypto')
const {chart,frame,patches}=require('../../../../phone/meitu-device.cjs')
const specs=require('./chart-requests.json')
const digest=b=>createHash('sha256').update(b).digest('hex')
const chartPixels='14d32098c14b1899614e1d04031650e8c340f29eba778af2c411482bf659a70d'
const dir=name=>path.join(__dirname,name)
function readPatches(b){
 assert(Buffer.isBuffer(b)&&b.length===896*512*3)
 return patches.map((p,i)=>{
    const left=64*(1+i%12)+16,top=64*(1+Math.floor(i/12))+16
    const sum=[0,0,0],lo=[255,255,255],hi=[0,0,0]
    for(let y=top;y<top+32;y++)for(let x=left;x<left+32;x++)for(let k=0;k<3;k++){
       const v=b[3*(y*896+x)+k]
       sum[k]+=v; lo[k]=Math.min(lo[k],v); hi[k]=Math.max(hi[k],v)
    }
    return [sum,lo,hi]
 })
}
function check(records){
 assert.equal(digest(chart()),chartPixels)
 assert.deepEqual(Object.keys(records),['chart',...Object.keys(specs)])
 for(const [id,r]of Object.entries(records)){
   const {record:meta,rows}=r
   assert.equal(rows.length,72)
   assert.deepEqual([meta.width,meta.height,meta.encoding.format,meta.orientation??1],[896,512,'png',1])
   assert.equal(meta.encoding.iccSHA256,records.chart.record.encoding.iccSHA256)
   assert(meta.alignment.marks===35&&meta.alignment.weakestJump>=48)
   for(const d of [meta.rgbSHA256,meta.fileSHA256])assert.match(d,/^[a-f0-9]{64}$/)
   for(const [s,l,h]of rows){
      for(const a of [s,l,h])assert(a.length===3&&a.every(Number.isInteger))
      assert(s.every((v,i)=>l[i]>=0&&l[i]*1024<=v&&v<=h[i]*1024&&h[i]<=255))
   }
   if(id==='chart'||id==='unchanged'){
     assert.equal(meta.rgbSHA256,chartPixels)
     assert.deepEqual(rows,readPatches(chart()))
   }
 }
 return records
}
async function extract(folder){
 const out={}
 for(const id of ['chart',...Object.keys(specs)]){
   const p=path.join(folder,id+'.png'),st=fs.lstatSync(p)
   assert(st.isFile()&&st.size<6000000)
   const {rgb,record}=await frame(fs.readFileSync(p),'png',null)
   out[id]={record,rows:readPatches(rgb)}
 }
 return check(out)
}
function load(){
 const data=fs.readFileSync(dir('chart-data.json'))
 assert.equal(digest(data),'f904c324680bf6b4c1ada527ac0e7534331e072fc4f2942b4117c3dd517145ed')
 return check(JSON.parse(data))
}
function centers(records,id){
 return records[id].rows.map(([s])=>s.map(q=>q/1024))
}
module.exports={check,extract,readPatches,load,centers,specs,patches}
if(require.main===module)(async()=>{
 const data=load(),arg=process.argv[2]
 if(arg)assert.deepEqual(await extract(arg),data)
 console.log('Checked 11 Adobe connector runs and 72 original patches',arg?'from external PNG files':'from saved readings')
})().catch(e=>{console.error(e.message);process.exitCode=1})
