const isHash=v=>typeof v==='string'&&/^[0-9a-f]{64}$/.test(v)
// Only the site owner reads the work references via the Sites control plane.
// Never include those references, the lease hash or a source URL in the gallery.
async function enqueue(db,source,revision=1) {
 if(!db||source.parent||!source.received||source.expires<=now())return
 await db.prepare('INSERT OR IGNORE INTO development_jobs (photo_id,request_ref,revision,expires) VALUES (?,?,?,?)')
 .bind(source.id,hex(crypto.getRandomValues(new Uint8Array(32))),revision,source.expires).run()
}
async function cleanJobs(db){
 if(db)await db.prepare('DELETE FROM development_jobs WHERE expires<=?').bind(now()).run()
}
// Lightweight progress checks avoid walking every photo in storage while waiting.
async function progress(db){
 const t=now()
 const {results}=await db.prepare('SELECT photo_id,claimed_until,phase,revision FROM development_jobs WHERE expires>?').bind(t).all()
 return results.map(j=>({id:j.photo_id,phase:j.claimed_until>t?j.phase:'queued',revision:j.revision}))
}
async function gallery(env){
 const rows=await photos(env.BUCKET)
 if(!env.DB)return rows
 const jobs=new Map((await progress(env.DB)).map(j=>[j.id,j]))
 for(const row of rows){
  const job=jobs.get(row.id)
  if(!job&&!row.result){await enqueue(env.DB,row);row.phase='queued'}
  else if(job&&job.revision>(row.result?.revision||0))row.phase=job.phase
 }
 return rows
}
async function develop(req,{BUCKET:b,DB:db},op) {
 req=await requireDesk(req,op)
 const ref=req.headers.get('X-Work-Ref'), holder=req.headers.get('X-Work-Owner')
 check(db&&/^[a-f0-9]{64}$/.test(ref)&&/^[a-f0-9]{64}$/.test(holder),'无效工单',403)
 const owner=await hash(enc.encode(holder))
 const job=await db.prepare('SELECT * FROM development_jobs WHERE request_ref=? AND expires>?').bind(ref,now()).first()
 check(job,'工单不可用',404)
 const id=job.photo_id, m=await get(b,id)
 check(!m.parent&&m.expires===job.expires,'原图不符',409)
 const rev=job.revision, rid=await editKey(id,rev)
 if(op==='claim'){
  const t=now(), until=Math.min(m.expires,t+1800)
  // One atomic lease for the whole room. Refreshing the current lease must
  // preserve the concept and review state across separate desk commands.
  const upd=await db.prepare(`UPDATE development_jobs SET
    phase=CASE WHEN owner_hash=? THEN phase ELSE 'planning' END,
    vision_sha=CASE WHEN owner_hash=? THEN vision_sha ELSE NULL END,
    owner_hash=?,claimed_until=?
    WHERE request_ref=? AND expires>? AND (claimed_until<=? OR owner_hash=?)
    AND NOT EXISTS (SELECT 1 FROM development_jobs AS busy
      WHERE busy.photo_id<>? AND busy.expires>? AND busy.claimed_until>?)`)
    .bind(owner,owner,owner,until,ref,t,t,owner,id,t,t).run()
  check(upd.meta.changes===1,'处理中',409)
  const obj=await b.get('meta/'+rid), current=obj&&await readMeta(obj)
  return reply({photo:{group:m.group,id:m.id,number:m.number,sha:m.sha,size:m.size,received:m.received,expires:m.expires,
   ext:m.ext.toLowerCase()},revision:rev,delivered:current?.received?current.sha:null})
 }
 check(job.owner_hash===owner&&job.claimed_until>now(),'需要领取工单',403)
 if(op==='original')return stream(contents(b,m),'source')
 if(op==='vision'||op==='review'){
  const {vision}=await req.json()
  check(isHash(vision),'请先记录成片构思',409)
  const sql=op==='vision'?
   "UPDATE development_jobs SET phase='editing',vision_sha=? WHERE request_ref=? AND owner_hash=? AND claimed_until>? AND (vision_sha IS NULL OR vision_sha=?)":
   "UPDATE development_jobs SET phase='review' WHERE request_ref=? AND owner_hash=? AND claimed_until>? AND vision_sha=?"
  const args=[ref,owner,now(),vision]
  if(op==='vision')args.unshift(vision)
  const ack=await db.prepare(sql).bind(...args).run()
  check(ack.meta.changes===1,'请核对本张修前构思',409)
  return reply({ok:true})
 }
 if(op==='begin'){
  const {name,size,sha,review}=await req.json()
  const rounds=review?.rounds
  check(job.phase==='review'&&isHash(job.vision_sha)&&review?.vision===job.vision_sha&&
   review.source===m.sha&&review.result===sha&&Array.isArray(rounds)&&rounds.length===5&&
   rounds.every((r,i)=>r?.stage===i+1&&isHash(r.note))&&new Set(rounds.map(r=>r.note)).size===5,
   '本张成片尚未完成五审',409)
  check(name==='Film-'+String(m.number).padStart(2,'0')+'.png'||name==='Film-'+String(m.number).padStart(2,'0')+'.jpg')
  check(!m.currentRevision||m.currentRevision<=rev,'成片已有更新',409)
  return start({json:async()=>({parent:id,name,size,sha,revision:rev})},b,true)
 }
 const edit=await get(b,rid,true)
 check(edit.parent===id&&edit.revision===rev,'成片不匹配',409)
 if(op==='before'||op==='after'){
  const target=op==='before'?m:edit
  check(+req.headers.get('content-length')<1048576)
  const data=await req.arrayBuffer()
  check(data.byteLength<1048576&&new Uint8Array(data)[0]===255)
  await b.put('prev/'+target.id,data)
  if(!target.thumb){
   const onlyIf={},fresh=await get(b,target.id,true,onlyIf)
   fresh.thumb=true
   check(await save(b,fresh,{onlyIf}),'请重试',409)
  }
  return reply({ok:true})
 }
 if(op==='part'){
  check(edit.thumb&&m.thumb&&req.headers.get('X-Work-Sha')===edit.sha,'缺少预览或版本不符',409)
  return chunk(req,b,rid,Number(req.headers.get('X-Work-Offset')),req.headers.get('X-Work-Part'),true)
 }
 check(edit.received&&rev>=(m.currentRevision||1),'成片未就绪',409)
 if(op==='file')return stream(contents(b,edit),edit.name)
 if(op==='view'||op==='reference'){
  const data=await b.get('prev/'+(op==='view'?rid:id))
  check(data,'预览未就绪',409)
  return new Response(data.body,{headers:{...headers,'Content-Type':'image/jpeg'}})
 }
 if(op==='finish'){
  check((await req.json()).sha===edit.sha&&edit.thumb&&m.thumb)
  // Keep staged bytes private until the desk has read back the file and both previews.
  check(job.claimed_until>now()&&m.expires>now(),'请重新领取',409)
  if(edit.staged){
   delete edit.staged
   await save(b,edit)
  }
  if(rev>1&&m.active!==rid){
   const onlyIf={},src=await get(b,id,false,onlyIf)
   check((src.currentRevision||1)<rev,'成片已有更新',409)
   src.active=rid
   src.currentRevision=rev
   check(await save(b,src,{onlyIf}),'请重试',409)
  }
  const ack=await db.prepare('DELETE FROM development_jobs WHERE request_ref=? AND owner_hash=?').bind(ref,owner).run()
  check(ack.meta.changes===1,'请重新核对工单',409)
  return reply({ok:true})
 }
 return reply({},404)
}
