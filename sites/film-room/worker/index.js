const TTL=6*3600, LEGACY_TTL=24*3600, PART=8388608, enc=new TextEncoder(),now=()=>Math.floor(Date.now()/1000)
const group=()=>new Date(Date.now()+28800000).toISOString().slice(0,13).replace('T','.')
const hex=a=>Array.from(new Uint8Array(a),b=>b.toString(16).padStart(2,'0')).join('')
const hash=async b=>hex(await crypto.subtle.digest('SHA-256',b))
const valid=id=>/^[0-9a-f]{32}$/.test(id)
const headers={'Cache-Control':'private,no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex, nofollow','Content-Security-Policy':"default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; form-action 'self'"}
const reply=(x,s=200,h={})=>Response.json(x,{status:s,headers:{...headers,...h}})
const check=(v,msg='请求无效',code=400)=>{if(!v)throw reply({error:msg},code)}
const page=p=>new Response(pages[p],{headers:{...headers,'Content-Type':(p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'text/html')+'; charset=utf-8'}})
const cookie=(s,t=43200)=>({'Set-Cookie':'__Host-room='+s+'; Path=/; Max-Age='+t+'; HttpOnly; Secure; SameSite=Strict'})
async function login(req,env){
 const b=env.BUCKET, k='limits/fail', t=now()
 check(env.ROOM_CODE&&req.headers.get('content-length')<64,'无法验证',403)
 const pass=await req.text()
 for(let i=0;i<5;i++){
   const rec=await b.get(k), old=rec?await rec.json():[]
   const attempts=old.filter(n=>n>t-1800)
   check(attempts.length<5,'请稍后再试',429)
   const ok=await b.put(k,JSON.stringify([...attempts,t]),{onlyIf:rec?{etagMatches:rec.etag}:{etagDoesNotMatch:'*'}})
   if(!ok)continue
   check(await hash(enc.encode(pass))===await hash(enc.encode(env.ROOM_CODE)),'密码有误',401)
   await b.delete(k)
   const s=hex(crypto.getRandomValues(new Uint8Array(32)))
   await b.put('session/'+await hash(enc.encode(s)),String(t+43200))
   return reply({ok:true},200,cookie(s))
 }
 return reply({error:'稍后再试'},429)
}
// All old records share the original's 24h deadline, including unfinished edits.
// Shorten that deadline once, never relative to deployment or edit time.
async function readMeta(obj){
 const m=await obj.json()
 if(!m.ttl){
   m.expires-=LEGACY_TTL-TTL
   m.ttl=TTL
 }
 return m
}
async function get(b,id,partial=false,version=null){
 check(valid(id),'照片不存在',404)
 const obj=await b.get('meta/'+id)
 check(obj,'照片不存在',404)
 if(version)version.etagMatches=obj.etag
 const m=await readMeta(obj)
 check(m.expires>now()&&(partial||m.received),'照片已过期',404)
 return m
}
const save=(b,m,options={})=>b.put('meta/'+m.id,JSON.stringify({...m,ttl:TTL}),{...options,customMetadata:{expires:String(m.expires),ttl:String(TTL)}})
async function scan(b,prefix,callback){
 let cursor
 do{
   const list=await b.list({prefix,cursor,include:['customMetadata']})
   for(const item of list.objects)await callback(item)
   cursor=list.truncated?list.cursor:undefined
 }while(cursor)
}
async function purge(b){
 await scan(b,'meta/',async o=>{
  if(o.customMetadata?.ttl===String(TTL)&&+o.customMetadata.expires>now())return
  const rec=await b.get(o.key)
  if(!rec)return
  const m=await readMeta(rec)
  if(m.expires>now())return
  const keys=Array.from({length:Math.ceil(m.size/PART)},(_,i)=>'img/'+m.id+'/'+i)
  await b.delete([...keys,'prev/'+m.id,'proof/'+m.id,o.key])
 })
 await scan(b,'sequence/',async o=>{if(+o.uploaded<=Date.now()-TTL*1000)await b.delete(o.key)})
 await scan(b,'session/',async o=>{if(+o.uploaded<Date.now()-43200000)await b.delete(o.key)})
}
function deliveryName(m){
 const prefix='Film-V'+m.revision+'-'
 return m.parent&&m.name.startsWith(prefix)?'Film-'+m.name.slice(prefix.length):m.name
}
// Only the last allocated integer lives outside the original's existing metadata.
async function reserveNumbers(b,g,n=1){
 const key='sequence/'+g
 for(let i=0;i<10;i++){
   const old=await b.get(key)
   const last=old?Number(await old.text()):0
   const onlyIf=old?{etagMatches:old.etag}:{etagDoesNotMatch:'*'}
   if(await b.put(key,String(last+n),{onlyIf}))return last+1
 }
 throw reply({error:'编号繁忙，请重试'},503)
}
// Backfill photos uploaded before numbering, without overwriting edits or previews.
async function numberExisting(b,rows){
 const batches=new Map()
 for(const m of rows){
   if(m.number)continue
   if(!batches.has(m.group))batches.set(m.group,[])
   batches.get(m.group).push(m)
 }
 for(const [g,batch] of batches){
   batch.sort((a,b)=>a.received-b.received||b.id.localeCompare(a.id))
   let next=await reserveNumbers(b,g,batch.length)
   for(const m of batch){
     const number=next++
     for(let i=0;i<5;i++){
       const obj=await b.get('meta/'+m.id)
       if(!obj)break
       const current=await readMeta(obj)
       if(current.expires<=now())break
       if(current.number){m.number=current.number;break}
       if(await save(b,{...current,number},{onlyIf:{etagMatches:obj.etag}})){m.number=number;break}
     }
     check(m.number||m.expires<=now(),'请刷新照片列表',503)
   }
 }
}
async function photos(b){
 const rows=[],edits=new Map()
 const keys=[]
 await scan(b,'meta/',async o=>{if(!(Number(o.customMetadata?.expires)<=now()))keys.push(o.key)})
 for(let i=0;i<keys.length;i+=12){
  await Promise.all(keys.slice(i,i+12).map(async key=>{
   const obj=await b.get(key)
   if(!obj)return
   const m=await readMeta(obj)
   if(!m.received||m.staged||m.expires<=now())return
   if(m.parent)edits.set(m.id,m)
   else rows.push(m)
  }))
 }
 await numberExisting(b,rows)
 for(const m of rows){
   const first=edits.get(await editKey(m.id,1))
   m.result=edits.get(m.active)||first||null
   if(m.result){
     m.result.name=deliveryName(m.result)
     m.versions=[...edits.values()].filter(v=>v.parent===m.id)
       .sort((a,b)=>(b.revision||1)-(a.revision||1))
       .map(({name,ext,size,thumb,revision=1})=>({name,ext,size,thumb,revision}))
   }
   if(first&&m.result.id!==first.id)m.first=first.id
 }
 return rows.filter(m=>m.expires>now()).sort((a,b)=>b.group.localeCompare(a.group)||b.number-a.number)
}
async function editKey(parent,revision){
  return (await hash(enc.encode('result:'+parent+(revision===1?'':':v'+revision)))).slice(0,32)
}
async function start(req,b,reviewed=false){
 const {name,size,sha,group:g,parent,revision=1}=await req.json()
 check(Number.isSafeInteger(revision)&&revision>=1&&revision<=100)
 check(typeof name==='string'&&name.length<=220&&!/[\x00-\x1f\/\\]/.test(name)&&/\.(jpe?g|png|webp|heic|heif|tiff?|avif|dng|cr[23]|nef|arw|raf|rw2|orf|pef)$/i.test(name),'不支持的文件类型')
 check(Number.isSafeInteger(size)&&size>0&&size<=200*1024*1024&&/^[0-9a-f]{64}$/.test(sha))
 let src
 if(parent){
   check(reviewed,'成片请走五审交付流程',403)
   src=await get(b,parent)
   check(!src.parent&&size>=src.size*.8,'成片小于原图的 80%')
 }else{
   check(/^\d{4}-\d\d-\d\d\.\d\d$/.test(g)&&Math.abs(Date.parse(g.replace('.','T')+':00:00+08:00')-Date.now())<TTL*1000)
 }
 const id=parent?await editKey(parent,revision):(await hash(enc.encode('orig:'+g+':'+sha))).slice(0,32)
 const found=await b.get('meta/'+id)
 if(found){
  const old=await readMeta(found)
  if(old.expires>now()&&old.sha===sha)return reply({id,done:!!old.received,offset:old.offset,number:old.number})
  check(!old.received,'该照片已有成片')
 }
 const m={id,revision,group:src?src.group:g,parent:parent||null,name,size,sha,offset:0,ext:name.split('.').pop(),expires:src?src.expires:now()+TTL}
 if(reviewed)m.staged=true
 await save(b,m)
 return reply({id,offset:0})
}
async function chunk(req,b,id,off,digest,reviewed=false){
 const onlyIf={}
 const m=await get(b,id,true,onlyIf)
 check(!!m.parent===reviewed,'上传类型不匹配',403)
 if(m.received||off!==m.offset)return reply({done:!!m.received,offset:m.offset,number:m.number})
 const n=Math.min(PART,m.size-off)
 check(Number(req.headers.get('Content-Length'))===n&&off%PART===0)
 const buf=await req.arrayBuffer()
 check(buf.byteLength===n&&await hash(buf)===digest,'分块校验失败')
 check(m.expires>now(),'照片已过期',404)
 await b.put('img/'+id+'/'+off/PART,buf)
 m.offset+=n
 if(m.offset===m.size){
   m.received=now()
   if(!m.parent){
     m.number=await reserveNumbers(b,m.group)
     m.expires=m.received+TTL
   }
 }
 if(!await save(b,m,{onlyIf})){
   const current=await get(b,id,true)
   return reply({done:!!current.received,offset:current.offset,number:current.number})
 }
 return reply({done:!!m.received,offset:m.offset,number:m.number})
}
async function* contents(b,m){
 for(let i=0;i*PART<m.size;i++){
   const o=await b.get('img/'+m.id+'/'+i)
   if(!o)throw Error('missing image part')
   for await(const buf of o.body)yield buf
 }
}
function stream(gen,name,inlineType){
 const body=new ReadableStream({async pull(c){const r=await gen.next();if(r.done)c.close();else c.enqueue(r.value)},cancel:()=>gen.return()})
 if(inlineType)return new Response(body,{headers:{...headers,'Content-Type':inlineType,'Content-Disposition':'inline','Cross-Origin-Resource-Policy':'same-origin'}})
 return new Response(body,{headers:{...headers,'Content-Type':'application/octet-stream','Content-Disposition':"attachment; filename*=UTF-8''"+encodeURIComponent(name).replaceAll("'","%27")}})
}
const table=Array.from({length:256},(_,v)=>{for(let i=0;i<8;i++)v=(v>>>1)^((v&1)?0xedb88320:0);return v})
function packet(...parts){
 const bytes=[]
 for(let [n,k] of parts){while(k-->0){bytes.push(n&255);n>>>=8}}
 return new Uint8Array(bytes)
}
async function* archive(b,rows){
 let offset=0,central=[],count=0
 for(const m of rows){
  if(m.expires<=now())continue
  count++
  const name=enc.encode(String(m.number).padStart(2,'0')+'-'+m.name)
  const base=[[20,2],[0x808,2],[0,2],[0,2],[33,2]]
  const local=packet([0x04034b50,4],...base,[0,12],[name.length,2],[0,2])
  yield local;yield name
  let crc=-1
  for await(const block of contents(b,m)){
    for(let i=0;i<block.length;i++)crc=table[(crc^block[i])&255]^(crc>>>8)
    yield block
  }
  const values=[[~crc,4],[m.size,4],[m.size,4]]
  yield packet([0x08074b50,4],...values)
  central.push(packet([0x02014b50,4],[20,2],...base,...values,[name.length,2],[0,12],[offset,4]),name)
  offset+=30+name.length+m.size+16
 }
 let size=0
 for(const buf of central){yield buf;size+=buf.length}
 yield packet([0x06054b50,4],[0,4],[count,2],[count,2],[size,4],[offset,4],[0,2])
}
async function serve(req,env,ctx){
 const p=new URL(req.url).pathname,b=env.BUCKET,post=req.method==='POST'
 if(post)check(req.headers.get('X-Film')==='1'&&req.headers.get('Sec-Fetch-Site')!=='cross-site','请求无效',403)
 else check(req.method==='GET','请求无效',405)
 if(p==='/login.js'||p==='/style.css')return page(p)
 if(post&&p.startsWith('/api/work/'))return develop(req,env,p.slice(10))
 if(post&&p==='/api/cleanup'){await purge(b);await cleanJobs(env.DB);return reply({ok:true})}
 if(post&&p==='/api/login'){ctx.waitUntil(purge(b));return login(req,env)}
 const sid=req.headers.get('cookie')?.match(/(?:^|;\s*)__Host-room=([0-9a-f]{64})(?:;|$)/)?.[1]
 const key=sid?'session/'+await hash(enc.encode(sid)):null
 const session=key&&await b.get(key)
 if(!session||Number(await session.text())<=now())return p==='/'?page('/login.html'):reply({error:'请先登录'},401)
 if(p==='/')return page('/index.html')
 if(p==='/app.js')return page(p)
 const [,a,c,id,off,digest]=p.split('/')
 if(post){
   if(p==='/api/logout'){await b.delete(key);return reply({ok:true},200,cookie('',0))}
   if(p==='/api/start')return start(req,b)
   if(a==='api'&&c==='chunk'){
     const ack=await chunk(req,b,id,Number(off),digest)
     if(env.DB){
       const saved=await get(b,id,true)
       if(saved.received&&!saved.parent&&!saved.active&&!(await b.get('meta/'+await editKey(id,1))))await enqueue(env.DB,saved)
     }
     return ack
   }
   if(p==='/api/rework'&&env.DB){
     const input=await req.json()
     const src=await get(b,input.id)
     check(!src.parent&&src.sha===input.source)
     const old=await get(b,src.active||await editKey(src.id,1))
     check(!old.staged&&old.sha===input.current&&old.revision<100,'成片已更新',409)
     await enqueue(env.DB,src,old.revision+1)
     return reply({ok:true})
   }
   if(a==='api'&&c==='preview'){
     const onlyIf={},m=await get(b,id,false,onlyIf)
     check(!m.parent,'仅限原片预览',403)
     // Older tabs can still send an appended proof. Retain only the original thumbnail.
     const split=Number(req.headers.get('X-Preview-Length')||0)
     check(Number.isInteger(split)&&split>=0&&split<1048576)
     check(Number(req.headers.get('content-length'))<1048576+(split?524288:0))
     const body=await req.arrayBuffer(), data=split?body.slice(0,split):body
     check(data.byteLength<1048576&&new Uint8Array(data)[0]===255)
     check(m.expires>now(),'照片已过期',404)
     await b.put('prev/'+id,data)
     m.thumb=true
     check(await save(b,m,{onlyIf}),'请重试',409)
     return reply({ok:true})
   }
   return reply({},404)
 }
 if(p==='/api/progress'&&env.DB)return reply({jobs:await progress(env.DB)})
 if(p==='/api/list'){ctx.waitUntil(Promise.all([purge(b),cleanJobs(env.DB)]));return reply({photos:await gallery(env),group:group(),serverTime:Date.now()})}
 if(p==='/api/hour')return reply({group:group()})
 if(a==='zip'){
  const rows=(await photos(b)).filter(m=>m.group===c&&m.result).reverse().map(m=>({...m.result,number:m.number}))
  check(rows.length,'还没有成片',404)
  check(rows.reduce((n,m)=>n+m.size,0)<4000000000,'请单张下载',413)
  return stream(archive(b,rows),c+'-film.zip')
 }
 if(['thumb','source','after','download','photo'].includes(a)){
  let m=await get(b,c)
  check(!m.parent,'照片不存在',404)
  if(a==='after'||a==='download'||a==='photo'){
    const version=new URL(req.url).searchParams.get('version')
    if(version!==null)check(/^(?:[1-9]\d?|100)$/.test(version),'版本不存在',404)
    const key=version===null?(m.active||await editKey(m.id,1)):await editKey(m.id,Number(version))
    m=await get(b,key)
    check(!m.staged&&m.parent===c,'照片不存在',404)
  }
  if(a==='photo'){
   const mime={jpg:'image/jpeg',jpeg:'image/jpeg',png:'image/png',webp:'image/webp',avif:'image/avif'}[m.ext.toLowerCase()]
   check(mime,'请下载文件查看',415)
   return stream(contents(b,m),m.name,mime)
  }
  if(a==='source'||a==='download')return stream(contents(b,m),deliveryName(m))
  const obj=await b.get('prev/'+m.id)
  check(obj,'无缩略图',404)
  return new Response(obj.body,{headers:{...headers,'Content-Type':'image/jpeg'}})
 }
 return reply({},404)
}
export default {async fetch(req,env,ctx){
 try{return await serve(req,env,ctx)}
 catch(e){if(e instanceof Response)return e;return reply({error:'服务异常，请重试'},500)}
}}
