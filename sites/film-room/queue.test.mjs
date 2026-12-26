import {DatabaseSync} from 'node:sqlite'
import assert from 'node:assert/strict'
import {randomBytes,createHash,generateKeyPairSync,sign} from 'node:crypto'
import {readFileSync} from 'node:fs'
// Substitute only an ephemeral verification key in this in-memory test module.
const {privateKey,publicKey}=generateKeyPairSync('ec',{namedCurve:'prime256v1'})
const publicData=publicKey.export({format:'jwk'})
const testPub=Buffer.concat([Buffer.of(4),Buffer.from(publicData.x,'base64url'),Buffer.from(publicData.y,'base64url')]).toString('base64')
const {offline}=await import('./bundle.mjs')
const Worker=await offline(testPub)
const db=new DatabaseSync(':memory:')
db.exec(readFileSync('drizzle/0000_development_queue.sql','utf8'))
db.exec(readFileSync('drizzle/0001_photo_vision.sql','utf8'))
const kv=new Map(), pending=[]
const env={ROOM_CODE:crypto.randomUUID(),DB:{
 prepare(sql){const st=db.prepare(sql)
 const prepared=(...args)=>({bind:prepared,run:()=>({meta:st.run(...args)}),first:()=>st.get(...args),all:()=>({results:st.all(...args)})})
 return prepared()}
},BUCKET:{
 get(key){const o=kv.get(key);return o?Object.assign(new Response(o.v),{etag:o.etag}):null},
 put(key,v,{onlyIf,customMetadata}={}){if(onlyIf?.etagMatches&&onlyIf.etagMatches!==kv.get(key)?.etag)return null
 if(onlyIf?.etagDoesNotMatch==='*'&&kv.has(key))return null
 const o={v,customMetadata,key,etag:crypto.randomUUID(),uploaded:new Date()};kv.set(key,o);return o},
 delete(keys){for(const k of [keys].flat())kv.delete(k)},
 list({prefix}){return {objects:[...kv.values()].filter(o=>o.key.startsWith(prefix))}}
}}
const hash=v=>createHash('sha256').update(v).digest('hex')
let cookie=''
function req(p,body=null,extra={},auth=true){
 if(body&&typeof body==='object'&&!Buffer.isBuffer(body))body=JSON.stringify(body)
 return Worker.fetch(new Request('https://example.com'+p,{method:body?'POST':'GET',body,headers:{'Content-Length':String(body?.length||0),'X-Film':'1',cookie:auth?cookie:'',...extra}}),env,{waitUntil(p){pending.push(p)}})
}
const json=async r=>{const x=await r;const v=await x.json();assert.equal(x.status,200,JSON.stringify(v));return v}
const progress=async()=> (await json(req('/api/progress'))).jobs
const list=async()=> (await json(req('/api/list'))).photos
const jobs=()=>db.prepare('select * from development_jobs').all()
cookie=(await req('/api/login',env.ROOM_CODE)).headers.get('set-cookie').split(';')[0]
const body=randomBytes(12345), group=(await json(req('/api/hour'))).group
const {id}=await json(req('/api/start',{name:'test.jpg',group,size:body.length,sha:hash(body)}))
assert.equal(jobs().length,0)
const part='/api/chunk/'+id+'/0/'+hash(body)
await json(req(part,body));await json(req(part,body))
assert.equal(jobs().length,1)
const ref=jobs()[0].request_ref, holder=hash(randomBytes(38))
function deskHeaders(op,data,extra={},stamp=Math.floor(Date.now()/1000),key=privateKey){
 const h={'X-Work-Ref':ref,'X-Work-Owner':holder,...extra}
 const raw=Buffer.isBuffer(data)||typeof data==='string'?data:JSON.stringify(data)
 const fields=['film-room-work-v1',op,String(stamp),...['Ref','Owner','Offset','Part','Sha'].map(k=>h['X-Work-'+k]||''),hash(raw)]
 const sig=sign('sha256',Buffer.from(fields.join('\n')),{key,dsaEncoding:'ieee-p1363'})
 return {...h,'X-Desk-Time':String(stamp),'X-Desk-Signature':sig.toString('hex')}
}
const work=(op,data='1',extra={})=>req('/api/work/'+op,data,deskHeaders(op,data,extra),false)
const oldDesk={'X-Work-Ref':ref,'X-Work-Owner':holder}
const otherKey=generateKeyPairSync('ec',{namedCurve:'prime256v1'}).privateKey
for(const header of [oldDesk,deskHeaders('claim','1',{},undefined,otherKey),
                     deskHeaders('claim','1',{},Math.floor(Date.now()/1000)-300),
                     deskHeaders('review','1'),deskHeaders('claim','2')]){
 assert.equal((await req('/api/work/claim','1',header)).status,403)
}
assert.equal(jobs()[0].claimed_until,0)
assert.equal((await work('claim','1',{'X-Work-Ref':'0'.repeat(64)})).status,404)
assert.equal((await work('original')).status,403)
assert.equal((await list())[0].phase,'queued')
assert.equal(JSON.stringify(await list()).includes(ref),false)
const thumb=Buffer.from([255,216,3])
await json(req('/api/preview/'+id,thumb))
await json(work('claim'))
assert.equal((await list())[0].phase,'planning')
assert.equal((await req('/api/progress',null,{},false)).status,401)
assert.deepEqual(await progress(),[{id,phase:'planning',revision:1}])
assert.equal((await work('claim','1',{'X-Work-Owner':'a'.repeat(64)})).status,409)
const vision=hash('intended atmosphere')
assert.equal((await work('review',{vision})).status,409)
await json(work('vision',{vision}))
assert.equal((await work('vision',{vision:hash('different')})).status,409)
assert.equal((await list())[0].phase,'editing')
assert.equal(hash(Buffer.from(await(await req('/thumb/'+id)).arrayBuffer())),hash(thumb))
assert.equal(hash(Buffer.from(await (await work('original')).arrayBuffer())),hash(body))
const edit=randomBytes(13331)
const output={name:'Film-01.png',sha:hash(edit),size:edit.length}
const review={source:hash(body),result:hash(edit),vision,rounds:Array.from({length:5},(_,i)=>({stage:i+1,note:hash('review '+i)}))}
const begin=(obj=review)=>work('begin',{...output,review:obj})
assert.equal((await begin()).status,409)
assert.equal((await req('/api/start',{...output,parent:id})).status,403)
const next=randomBytes(800)
const {id:id2}=await json(req('/api/start',{name:'next.jpg',group,size:next.length,sha:hash(next)}))
await json(req('/api/chunk/'+id2+'/0/'+hash(next),next))
const other={'X-Work-Ref':jobs().find(j=>j.photo_id===id2).request_ref,'X-Work-Owner':hash('other')}
const retry=()=>work('claim','1',other)
const row=async key=>(await list()).find(m=>m.id===key)
assert.equal((await retry()).status,409)
assert.equal((await work('claim','1',{...other,'X-Work-Owner':holder})).status,409)
await json(work('review',{vision}))
await json(work('claim'))
assert.equal((await row(id)).phase,'review')
assert.equal((await work('begin',output)).status,409)
for(const bad of [{rounds:review.rounds.slice(0,3)},{rounds:review.rounds.slice(0,4)},
 {result:hash('other')},{source:hash(next)},{vision:hash('unrelated')},
 {rounds:review.rounds.map(r=>({...r,note:hash('duplicate')}))},{rounds:review.rounds.toReversed()}]){
 assert.equal((await begin({...review,...bad})).status,409)
}
const {id:rid}=await json(begin())
assert.equal((await row(id)).result,null)
assert.equal((await req('/api/chunk/'+rid+'/0/'+hash(edit),edit)).status,403)
const headers={'X-Work-Offset':'0','X-Work-Part':hash(edit),'X-Work-Sha':hash(edit)}
assert.equal((await work('part',edit,headers)).status,409)
await json(work('before',thumb));await json(work('after',thumb))
await json(work('part',edit,headers))
assert.equal(hash(Buffer.from(await(await work('file')).arrayBuffer())),hash(edit))
assert.equal((await json(work('claim'))).delivered,hash(edit))
assert.equal((await retry()).status,409)
assert.equal((await row(id)).result,null)
for(const path of ['/download/'+id,'/after/'+id,'/source/'+rid,'/thumb/'+rid,'/zip/'+group]){
 assert.equal((await req(path)).status,404)
}
assert.equal((await work('finish',{sha:hash('bad')})).status,400)
// A valid lease, photo, and review still cannot release a staged result without the publisher.
assert.equal((await req('/api/work/finish',output,oldDesk)).status,403)
assert.equal((await req('/api/work/finish',output,deskHeaders('file',output))).status,403)
assert.equal((await row(id)).result,null)
await json(work('finish',output));assert.equal(jobs().length,1)
assert.equal((await work('file')).status,404)
assert.equal((await row(id)).result.sha,hash(edit))
assert.equal((await row(id2)).phase,'queued')
assert.deepEqual(await progress(),[{id:id2,phase:'queued',revision:1}])
assert.equal(hash(Buffer.from(await(await req('/download/'+id)).arrayBuffer())),hash(edit))
await json(retry())
await json(req('/api/rework',{id,source:hash(body),current:hash(edit)}))
const rework=jobs().find(r=>r.photo_id===id)
assert.equal(rework.revision,2)
const again=(op,data='1',extra={})=>work(op,data,{'X-Work-Ref':rework.request_ref,...extra})
assert.equal((await again('claim')).status,409)
db.exec('UPDATE development_jobs SET claimed_until=0')
const race=await Promise.all([again('claim'),retry()])
assert.deepEqual(race.map(r=>r.status).sort(),[200,409])
db.exec('UPDATE development_jobs SET claimed_until=0')
await json(again('claim'))
await json(again('vision',{vision}))
await json(again('review',{vision}))
const revised=randomBytes(13200),v=hash(revised)
await json(again('begin',{...output,sha:v,size:revised.length,review:{...review,result:v}}))
await json(again('after',thumb))
await json(again('part',revised,{...headers,'X-Work-Part':v,'X-Work-Sha':v}))
assert.equal((await row(id)).result.sha,hash(edit))
await json(again('finish',{sha:v}))
assert.equal((await row(id)).result.sha,v)
assert.equal((await row(id)).result.expires,(await row(id)).expires)
const expires=jobs()[0].expires
Date.now=()=>expires*1000
await json(req('/api/cleanup','1'))
assert.equal(jobs().length,0)
await Promise.all(pending)
const ui=readFileSync('web/app.js','utf8')
assert.match(ui,/逐张五审/)
assert.doesNotMatch(ui,/三轮|internalProof|在对话中告诉我/)
console.log('verified exclusive signed publishing, sequential leases, concurrent claims, pre-edit vision, five reviews, readback before release, next queued, rework, expiry')

const same=Function(ui.slice(ui.indexOf('function sameQueue('),ui.indexOf('async function pollRoom('))+';return sameQueue')()
const second={id:id2,phase:'queued'},first={id,phase:'review'}
assert(same([first,second],[second,first]))
assert(!same([first,second],[second]))
assert(!same([first,second],[{id,phase:'editing'},second]))
assert(same([{id,result:{}},second],[second]))
