// Only the verification key is included in the site's server bundle.
// The ordinary room login and the queue's lease do not authorize desk operations.
let verificationKey
async function requireDesk(req,op){
 const deny='仅限主对话处理照片'
 const sig=req.headers.get('X-Desk-Signature')||''
 const stamp=req.headers.get('X-Desk-Time')||''
 check(/^[a-f0-9]{128}$/.test(sig)&&/^\d{10}$/.test(stamp)&&Math.abs(now()-Number(stamp))<=180,deny,403)
 const limit=op==='part'?PART:(op==='before'||op==='after'?1048576:16384)
 const length=Number(req.headers.get('Content-Length'))
 check(Number.isSafeInteger(length)&&length>0&&length<=limit,'工单大小无效',400)
 const fields=['film-room-work-v1',op,stamp]
 for(const name of ['Ref','Owner','Offset','Part','Sha'])fields.push(req.headers.get('X-Work-'+name)||'')
 const bytes=await req.arrayBuffer()
 check(bytes.byteLength===length,'工单大小不符',400)
 fields.push(await hash(bytes))
 verificationKey??=crypto.subtle.importKey('raw',Uint8Array.from(atob(deskPublic),s=>s.charCodeAt(0)),
     {name:'ECDSA',namedCurve:'P-256'},false,['verify'])
 const signature=Uint8Array.from(sig.match(/../g),s=>parseInt(s,16))
 check(await crypto.subtle.verify({name:'ECDSA',hash:'SHA-256'},await verificationKey,signature,
                                 enc.encode(fields.join('\n'))),deny,403)
 return {headers:req.headers,json:async()=>JSON.parse(new TextDecoder().decode(bytes)),arrayBuffer:async()=>bytes}
}
