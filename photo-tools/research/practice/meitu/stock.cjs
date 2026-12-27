'use strict'
// Research only. No GUI, URL or camera roll. Inputs must match the previously locked study frame.
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict')
const {hash,replay}=require('../blind/replay.cjs')
const {fromCode,format,parse}=require('../../../phone/meitu.cjs')
const {preview}=require('../../../phone/meitu-preview.cjs')
const file=n=>fs.readFileSync(path.join(__dirname,n),'utf8')
const lines=n=>file(n+'.jsonl').trim().split('\n').map(x=>JSON.parse(x))
const pad=n=>String(n).padStart(2,'0')
function table(){
  const text=file('inputs.tsv')
  assert.equal(hash(Buffer.from(text)),'4e5c202368e03b21ac1c7d3b17370141db02bf60b4a5c517eab02132067b295e')
  const [header,...rows]=text.trim().split('\n').map(x=>x.split('\t'))
  return rows.map(a=>Object.fromEntries(header.map((k,i)=>[k,k==='cell'?+a[i]:a[i]])))
}
function name(row,ref=false){
  const id=row.sid
  if(row.group==='portrait'){
    assert(/^\d+_\d+$/.test(id))
    return 'scale/xmp/cache/'+(ref?'targetc':'source')+'/'+id+'.npy'
  }
  if(row.group==='mobile'){
    assert(/^(train|test|val)\/img_\d+$/.test(id))
    const [mode,base]=id.split('/')
    return 'scale/s24/cache/'+mode+'/'+(ref?'srgb_images_style_0':'srgb_images')+'/'+base+'.npy'
  }
  assert.equal(row.group,'scene')
  assert(/^a[0-9]{4}$/.test(id))
  return 'pairs/study/'+(ref?'expertC':'zeroed_as_shot')+'/'+id+'.npy'
}
function loadCache(root,row,ref=false){
  const p=path.join(root,name(row,ref)),st=fs.lstatSync(p)
  assert(st.isFile()&&st.size<4*1024*1024)
  const b=fs.readFileSync(p)
  assert.equal(b.subarray(1,6).toString(),'NUMPY')
  const len=b[6]===1?10+b.readUInt16LE(8):12+b.readUInt32LE(8)
  const s=b.toString('ascii',0,len)
  const [,h,w]=s.match(/'shape':\s*\((\d+),\s*(\d+),\s*3\s*\)/)||[]
  assert(s.includes("'fortran_order': False")&&s.includes('|u1')&&h&&w)
  const bytes=b.subarray(len)
  assert.equal(bytes.length,h*w*3)
  if(!ref)assert.equal(hash(bytes),row.pixels)
  return {bytes,raw:{width:+w,height:+h,channels:3}}
}
let old
function baseline(row){
  assert.equal(row.wave,'paired')
  old??=new Map(lines('../selection/choices').map(r=>[r.id,r.P]))
  const sel=old.get(row.previous)
  assert(['O','A','B'].includes(sel))
  const items=lines('../selection/authors/'+pad(row.cell))
  const history=items.find(r=>r.id===row.previous)
  assert.equal(history.source,row.pixels)
  return {sel,pixels:history.options[sel].pixels,tile:history.tiles[sel],recipe:history.options[sel].recipe}
}
function getVersion(src,row,author,key,profile='base'){
  const {bytes,raw}=src
  assert.equal(hash(bytes),row.pixels)
  assert.equal(row.id,author.id)
  assert.equal(author.width,raw.width)
  assert.equal(author.height,raw.height)
  if(key==='P'){
    const prior=baseline(row)
    const data=replay(bytes,raw,prior.recipe)
    assert.equal(hash(data.pixels),prior.pixels)
    return {raw,bytes:data.pixels}
  }
  assert(['O','M','N'].includes(key))
  const obj=author.options[key],values=fromCode(obj.code)
  assert.deepEqual(parse(format(values)),values)
  const out=preview(bytes,raw,values,profile)
  if(profile==='base')assert.equal(hash(out),obj.pixels)
  if(key==='O')assert(out.equals(bytes))
  return {raw,bytes:out}
}
module.exports={file,lines,pad,table,name,loadCache,baseline,getVersion}
