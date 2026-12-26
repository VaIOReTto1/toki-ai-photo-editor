import {offline} from './bundle.mjs'
const Worker=await offline()
import assert from 'node:assert/strict'
import {randomBytes,createHash} from 'node:crypto'
const objects=new Map()
const env={ROOM_CODE:crypto.randomUUID(),BUCKET:{
 async get(k){let ob=objects.get(k);return ob?Object.assign(new Response(ob.v),{etag:ob.etag}):null},
 async put(k,v,o={}){
  if(o.onlyIf?.etagMatches&&objects.get(k)?.etag!==o.onlyIf.etagMatches)return null
  if(o.onlyIf?.etagDoesNotMatch==='*'&&objects.has(k))return null
  let ob={key:k,v,etag:crypto.randomUUID(),customMetadata:o.customMetadata,uploaded:new Date(Date.now())};objects.set(k,ob);return ob},
 async delete(k){for(let s of [k].flat())objects.delete(s)},
 async list({prefix}){return {objects:[...objects.values()].filter(x=>x.key.startsWith(prefix))}}
}}
const pending=[]
let cookie=''
const request=(p,body)=>Worker.fetch(new Request('https://example.com'+p,{method:body?'POST':'GET',body,headers:{'X-Film':'1',cookie,'Content-Length':String(body?.length||0)}}),env,{waitUntil(p){pending.push(p)}})
for(const p of ['/api/list','/zip/z','/source/x','/thumb/x','/download/x','/after/x','/app.js','/photo/x'])assert.equal((await request(p)).status,401)
assert.equal((await request('/api/login','invalid')).status,401)
const r=await request('/api/login',env.ROOM_CODE)
assert.equal(r.status,200)
cookie=r.headers.get('set-cookie').split(';')[0]
const bytes=randomBytes(8912896)
const sha=b=>createHash('sha256').update(b).digest('hex')
// Older published records are read-only fixtures. New edits use the scoped
// five-review path exercised with SQLite in queue.test.mjs.
function legacyEdit(parent,revision,name,buffer,complete=true){
 const source=JSON.parse(objects.get('meta/'+parent).v)
 const id=sha('result:'+parent+(revision===1?'':':v'+revision)).slice(0,32)
 const {group,expires,ttl}=source
 const data={id,revision,parent,group,expires,ttl,name,ext:'jpg',size:buffer.length,sha:sha(buffer),offset:0}
 if(complete){
  data.offset=buffer.length
  data.received=Math.floor(Date.now()/1000)
  for(let pos=0;pos<buffer.length;pos+=8388608)
   env.BUCKET.put('img/'+id+'/'+pos/8388608,buffer.subarray(pos,pos+8388608))
  if(revision>1){
   source.currentRevision=revision
   source.active=id
   objects.get('meta/'+parent).v=JSON.stringify(source)
  }
 }
 env.BUCKET.put('meta/'+id,JSON.stringify(data),{customMetadata:{expires:String(expires),ttl:String(ttl)}})
 return data
}
const {group}=await (await request('/api/hour')).json()
const {id:parent}=await (await request('/api/start',JSON.stringify({group,name:'原图.jpg',sha:sha(bytes),size:bytes.length}))).json()
assert(parent)
for(let i=0;i<bytes.length;i+=8388608){
 const buf=bytes.subarray(i,i+8388608)
 assert.equal((await request('/api/chunk/'+parent+'/'+i+'/'+sha(buf),buf)).status,200)
}
{
 const {id}=legacyEdit(parent,1,'成片.jpg',bytes)
   assert(bytes.equals(Buffer.from(await (await request('/download/'+parent)).arrayBuffer())))
   const inline=await request('/photo/'+parent)
   assert.equal(inline.headers.get('Content-Type'),'image/jpeg')
   assert.equal(inline.headers.get('Content-Disposition'),'inline')
   assert(bytes.equals(Buffer.from(await inline.arrayBuffer())))
   const z=await request('/zip/'+group)
   const archive=Buffer.from(await z.arrayBuffer())
   assert.equal(archive.readUInt32LE(0),0x04034b50)
   assert(archive.includes(bytes))
   assert.equal((await (await request('/api/list')).json()).photos[0].result.id,id)
}
const v2=randomBytes(bytes.length)
const edit=legacyEdit(parent,2,'v2.jpg',v2,false)
assert(bytes.equals(Buffer.from(await (await request('/download/'+parent)).arrayBuffer())))
legacyEdit(parent,2,'v2.jpg',v2)
const entry=(await (await request('/api/list')).json()).photos[0]
assert.equal(entry.result.id,edit.id)
assert.equal(entry.expires,entry.result.expires)
assert(entry.first)
assert(v2.equals(Buffer.from(await (await request('/photo/'+parent)).arrayBuffer())))
assert(bytes.equals(Buffer.from(await (await request('/download/'+parent+'?version=1')).arrayBuffer())))
const v3=randomBytes(7864320)
const edit3=legacyEdit(parent,3,'Film-V3-photo.jpg',v3)
const newest=(await (await request('/api/list')).json()).photos[0]
assert.deepEqual(newest.versions.map(v=>v.revision),[3,2,1])
assert.equal(newest.result.id,edit3.id)
assert.equal(newest.number,1)
assert.equal(entry.number,newest.number)
const initialZip=Buffer.from(await (await request('/zip/'+newest.group)).arrayBuffer())
assert(initialZip.includes('01-Film-photo.jpg'))
// Simulate an upload completed before numbering was introduced.
const oldRecord=objects.get('meta/'+parent)
const oldData=JSON.parse(oldRecord.v)
delete oldData.number
oldRecord.v=JSON.stringify(oldData)
objects.delete('sequence/'+newest.group)
assert.equal((await (await request('/api/list')).json()).photos[0].number,1)
assert.equal(JSON.parse(objects.get('meta/'+parent).v).number,1)
assert.equal(newest.result.name,'Film-photo.jpg')
assert.match((await request('/download/'+parent)).headers.get('content-disposition'),/Film-photo\.jpg$/)
const app=await (await request('/app.js')).text()
assert.doesNotMatch(app,/切换成片|当前所选版本|成片 V|\?version=|m\.versions/)
assert.match(app,/const label=edited\?\(file\?'成片':'尚未发布'\):'原图'/)
assert.equal(newest.expires,newest.result.expires)
for(const endpoint of ['download','photo']){
 for(const [suffix,file] of [['',v3],['?version=3',v3],['?version=2',v2],['?version=1',bytes]]){
  assert(file.equals(Buffer.from(await (await request('/'+endpoint+'/'+parent+suffix)).arrayBuffer())))
 }
 assert.equal((await request('/'+endpoint+'/'+parent+'?version=4')).status,404)
}
await Promise.all(pending)
assert.equal(newest.expires-newest.received,21600)
assert.match(await (await request('/')).text(),/6 小时/)
assert.equal((await request('/api/preview/'+parent,Buffer.from([255,12]))).status,200)
const deadline=newest.expires*1000
Date.now=()=>deadline-1
assert.equal((await request('/thumb/'+parent)).status,200)
assert.equal((await request('/download/'+parent)).status,200)
const partial=legacyEdit(parent,4,'pending.jpg',bytes,false)
assert.equal(JSON.parse(objects.get('meta/'+partial.id).v).expires,newest.expires)
// Both native six-hour records and legacy records, including edits with their own received time.
for(const ob of objects.values()){
 if(!ob.key.startsWith('meta/')||ob.key==='meta/'+edit.id)continue
 const m=JSON.parse(ob.v)
 delete m.ttl
 m.expires+=18*3600
 if(m.parent&&m.received)m.received+=1000
 ob.customMetadata={expires:String(m.expires)}
 ob.v=JSON.stringify(m)
}
const current=(await (await request('/api/list')).json()).photos[0]
assert.equal(current.expires,newest.expires)
assert.equal(current.result.expires,newest.expires)
await Promise.all(pending)
assert.equal((await request('/thumb/'+parent)).status,200)
Date.now=()=>deadline
for(const path of ['source/','thumb/','after/','photo/','download/'])assert.equal((await request('/'+path+parent)).status,404)
assert.equal((await request('/source/'+edit.id)).status,404)
assert.equal((await request('/zip/'+current.group)).status,404)
assert.equal((await request('/api/cleanup','1')).status,200)
assert.equal((await (await request('/api/list')).json()).photos.length,0)
await Promise.all(pending)
assert(![...objects.keys()].some(k=>/^(img|prev|meta)\//.test(k)))
// Same name, parallel uploads, duplicate retry, a missing first photo and a fresh batch.
const nextGroup=(await (await request('/api/hour')).json()).group
const uploadTiny=async (data,g=nextGroup,original)=>{
 const buf=Buffer.from(data)
 const init=await (await request('/api/start',JSON.stringify({name:'same.jpg',group:g,parent:original,sha:sha(buf),size:buf.length}))).json()
 assert(init.id)
 if(init.done)return init
 const saved=await (await request('/api/chunk/'+init.id+'/0/'+sha(buf),buf)).json()
 assert(saved.done)
 return {...init,...saved}
}
const one=await uploadTiny('first')
assert.equal(one.number,1)
assert.equal((await uploadTiny('first')).number,1)
Date.now=()=>deadline+2000
const others=await Promise.all(['second','third'].map(data=>uploadTiny(data)))
assert.deepEqual(others.map(x=>x.number).sort(),[2,3])
const third=others.find(x=>x.number===3)
legacyEdit(third.id,1,'same.jpg',Buffer.from('edited'))
const zip=Buffer.from(await (await request('/zip/'+nextGroup)).arrayBuffer())
assert(zip.includes('03-same.jpg'))
Date.now=()=>deadline+21600000
cookie=(await request('/api/login',env.ROOM_CODE)).headers.get('set-cookie').split(';')[0]
const left=(await (await request('/api/list')).json()).photos
assert.deepEqual(left.map(m=>m.number),[3,2])
assert.equal(left[0].id,third.id)
assert.equal((await uploadTiny('new',(await (await request('/api/hour')).json()).group)).number,1)
await Promise.all(pending)
assert.equal((await request('/api/logout','1')).status,200)
assert.equal((await request('/api/list')).status,401)
console.log('checks passed: six-hour boundary, legacy, partial uploads, versions and stable photo numbering')

// Exercise the shipped upload queue against the Worker, with real hashes and
// deliberately overlapping, out-of-order chunk requests.
{
 const {readFile}=await import('node:fs/promises')
 const ui=await readFile('./web/app.js','utf8')
 cookie=(await request('/api/login',env.ROOM_CODE)).headers.get('set-cookie').split(';')[0]
 const current=(await (await request('/api/hour')).json()).group
 const box={children:[],replaceChildren(){this.children=[]}}
 const make=(tag,parent,cls,textContent)=>{
   const child={tag,cls,textContent,children:[],setAttribute(){}}
   parent.children.push(child)
   return child
 }
 const calls=[],seen=new Set()
 let peak=0,issue=true,hours=0,decoded=0,decPeak=0
 const delay=t=>new Promise(r=>setTimeout(r,t))
 async function api(url,body){
   if(url==='/api/hour')hours++
   if(url==='/api/start')calls.push(JSON.parse(body).name)
   if(url.startsWith('/api/chunk/')){
     const id=url.split('/')[3]
     assert(!seen.has(id))
     seen.add(id)
     peak=Math.max(peak,seen.size)
     try{
       await delay(90)
       const buf=Buffer.from(await body.arrayBuffer())
       if(issue&&buf[0]===3&&url.split('/')[4]==='8388608'){
         const e=new Error('test failure')
         e.stop=true
         throw e
       }
       body=buf
     }finally{seen.delete(id)}
   }
   const r=await request(url,body)
   assert.equal(r.status,200)
   return r.json()
 }
 const upload=Function('api','make','$','preview','reload',
   "let busy=false,output=false;const photoNumber=m=>'#'+m.number;"+
   ui.slice(ui.indexOf('async function post('),ui.indexOf("$('logout').onclick"))+";return upload"
 )(api,make,x=>x==='queue'?box:{},async()=>{decoded++;decPeak=Math.max(decPeak,decoded);await delay(25);decoded--},async()=>{})
 const pics=[1,2,3,4,1].map(i=>new File([Buffer.alloc(8388608+801,i)],'upload-'+i+'.jpg'))
 await upload(pics)
 assert.equal(peak,3)
 assert.equal(decPeak,1)
 assert.equal(calls.length,4)
 assert.equal(box.children.at(-1).tag,'button')
 assert.equal(box.children[1].children[0].textContent,box.children[5].children[0].textContent)
 issue=false
 await box.children.at(-1).onclick()
 assert.equal(hours,1)
 assert.equal(calls.length,5)
 assert.equal(calls.at(-1),'upload-3.jpg')
 assert.match(box.children[0].textContent,/1 \/ 1 张已保存/)
 const rows=(await (await request('/api/list')).json()).photos.filter(r=>r.group===current&&r.name.startsWith('upload-'))
 assert.equal(rows.length,4)
 assert.equal(new Set(rows.map(r=>r.number)).size,4)
 for(const r of rows)assert.equal(sha(Buffer.from(await (await request('/source/'+r.id)).arrayBuffer())),r.sha)
 await Promise.all(pending)
 console.log('checked 3 simultaneous transfers, serial decode, duplicate selection, isolated failure, retry, numbers and file hashes')
}

// Render the actual record list with a minimal DOM. Only the active page
// should create preview elements or register image pairs with the observer.
{
 const {readFile}=await import('node:fs/promises')
 const ui=await readFile('web/app.js','utf8')
 const element=()=>({children:[],setAttribute(){},replaceChildren(){this.children=[]}})
 const make=(tag,parent,cls,textContent)=>{
   const el={...element(),tag,cls,textContent}
   parent.children.push(el)
   return el
 }
 const box=element(),location={},history={replaceState(a,b,path){location.hash=path}}
 const run=Function('make','box','history','location',`
 const $=()=>box,cleanupPairs=()=>{},svg=()=>'',fmt=String,caption=()=>{}
 const comparison=(parent,m)=>make('article',parent,'pair',m.id)
 const link=(parent,path)=>make('a',parent,'zip',path)
 `+ui.slice(ui.indexOf('const pageSize='),ui.indexOf('async function api('))+`
 let photos,output
 return (rows,num,mode)=>{photos=rows;page=num;output=mode;render();return page}
 `)(make,box,history,location)
 const rows=Array.from({length:27},(_,i)=>({group:i<7?'2026-12-23.19':'2026-12-23.16',number:i<7?i+1:i-6,id:String(i),thumb:true,result:{},size:50})).reverse()
 function flat(el){return [el,...el.children.flatMap(flat)]}
 const matches=k=>flat(box).filter(o=>o.cls===k||o.tag===k)
 for(const mode of [true,false]){
   const ids=[]
   for(let n=1;n<=3;n++){
     assert.equal(run(rows,n,mode),n)
     const items=matches(mode?'pair':'img')
     assert.equal(items.length,n===3?7:10)
     ids.push(...items.map(el=>mode?el.textContent:el.src.split('/').pop()))
     const bars=matches('pager')
     assert.equal(bars.length,2)
     assert.equal(bars[0].children[0].disabled,n===1)
     assert.equal(bars[1].children[2].disabled,n===3)
     if(n===1&&mode){
       assert.equal(matches('zip').length,2)
       assert(matches('small').some(el=>el.textContent.includes('20/20')))
       bars[0].children[2].onclick()
       assert.equal(location.hash,'results/2')
     }
   }
   assert.deepEqual(ids,Array.from({length:27},(_,i)=>String(i)))
   assert.equal(run(rows.slice(7),3,mode),2)
   assert.equal(matches(mode?'pair':'img').length,10)
   assert.equal(run(rows.slice(0,10),2,mode),1)
   assert.equal(matches('pager').length,0)
   run([],1,mode)
   assert.equal(matches('empty').length,1)
 }
 console.log('pagination checks passed: both views, 10/10/7, two groups, downloads, empty and expired pages')
}
