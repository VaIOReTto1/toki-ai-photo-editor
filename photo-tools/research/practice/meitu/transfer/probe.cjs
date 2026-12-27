'use strict'
// Descriptive only. The 300 written field choices were frozen after the outcome
// and before any of these one-field diagnostics. Never reissue a recipe or vote.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {lines,file,pad,table,loadCache,getVersion}=require('./stock.cjs')
const {hash}=require('../../blind/replay.cjs')
const {meter,small}=require('../evidence.cjs')
const {windows}=require('../../../../../sites/film-room/desk/relations.cjs')
const {fromCode}=require('../../../../phone/meitu.cjs')
const {preview}=require('../../../../phone/meitu-preview.cjs')
const planned='86a7517c1d78e4b8028307028656bb82222fcd5ea566addb2b6ca6f3e75f50e7'
const modes=['mild','base','strong']

function areas(probe,raw){
 const regions=Object.fromEntries(probe.definition.map(r=>[r.role,r]))
 return windows(regions,raw.width,raw.height)
}
// Sum, not mean. The denominators stay in the original measure records.
function distance(a,b,width,box){
 let moved=0,amount=0
 for(let y=box.y1;y<box.y2;y++){
    for(let x=box.x1;x<box.x2;x++){
       const j=3*(y*width+x)
       const peak=Math.max(Math.abs(a[j]-b[j]),Math.abs(a[j+1]-b[j+1]),Math.abs(a[j+2]-b[j+2]))
       if(peak)moved++
       amount+=peak
    }
 }
 return [moved,amount]
}
// The original boxes need not include the coloured object named in a note.
function whole(a,b){
 assert(a.length===b.length&&a.length%3===0)
 let moved=0,amount=0,maximum=0,three=0
 for(let j=0;j<a.length;j+=3){
    const d=Math.max(Math.abs(a[j]-b[j]),Math.abs(a[j+1]-b[j+1]),Math.abs(a[j+2]-b[j+2]))
    moved+=+(d!==0)
    amount+=d
    maximum=Math.max(maximum,d)
    three+=+(d>=3)
 }
 return [moved,amount,maximum,three]
}
function plan(){
 assert.equal(hash(Buffer.from(file('review.jsonl'))),planned)
 const notes=lines('review'),choices=new Map(lines('decisions/c').map(r=>[r.id,r.Q]))
 const inputs=table()
 assert.deepEqual(notes.map(r=>r.id),inputs.map(r=>r.id))
 const records=folder=>new Map(Array.from({length:25},(_,i)=>lines(folder+'/'+pad(i+1))).flat().map(r=>[r.id,r]))
 const authors=records('authors'),data=records('measure')
 const tasks=[]
 for(const [i,row] of inputs.entries()){
   const {id}=row,author=authors.get(id),key=choices.get(id),ev=data.get(id)
   const {field,value,step}=notes[i]
   assert.equal(author.options.O.pixels,row.pixels)
   assert.equal(key==='O',step==='原')
   if(key==='O'){
     assert(field===null&&value===null)
     continue
   }
   assert(['M','N'].includes(key)&&['留','查','退'].includes(step))
   const params=fromCode(author.options[key].code)
   assert(Number.isInteger(value)&&value!==0&&Object.hasOwn(params,field)&&params[field]===value)
   tasks.push({row,author,key,ev,field,value,params})
 }
 assert.equal(tasks.length,286)
 return tasks
}
function compute(root,t){
 const {row,author,key,ev,field,value,params}=t
 const src=loadCache(root,row),probe=meter(src,author.boxes),boxes=areas(probe,src.raw)
 assert.deepEqual(ev.source,small(probe.source))
 assert.deepEqual(boxes.map(z=>z.count),ev.n)
 const off={...params,[field]:0}
 const out={id:row.id,key,field,value}
 for(const p of modes){
   const full=getVersion(src,row,author,key,p).bytes
   assert.equal(hash(full),ev[key][p].pixels)
   assert.deepEqual(small(probe.read(full)),ev[key][p].areas)
   const cut=preview(src.bytes,src.raw,off,p)
   out[p]={without:hash(cut),areas:small(probe.read(cut)),
     shifts:boxes.map(b=>distance(full,cut,src.raw.width,b)),whole:whole(full,cut)}
 }
 return out
}
function inspect(t,r){
 const {row,key,field,value,ev}=t
 assert.deepEqual(Object.keys(r),['id','key','field','value',...modes])
 assert.deepEqual([r.id,r.key,r.field,r.value],[row.id,key,field,value])
 for(const p of modes){
   const {without,areas,shifts,whole}=r[p]
   assert.deepEqual(Object.keys(r[p]),['without','areas','shifts','whole'])
   assert(whole.length===4&&whole.every(Number.isSafeInteger))
   const [changed,total,maximum,three]=whole
   assert(0<=three&&three<=changed&&changed<=ev[key][p].all.n)
   assert(maximum>=0&&maximum<=255&&maximum<=total)
   assert.equal(three>0,maximum>=3)
   assert.equal(changed===0,without===ev[key][p].pixels)
   assert(total>=changed+2*three&&total<=Math.min(maximum,2)*(changed-three)+maximum*three)
   assert.match(without,/^[a-f0-9]{64}$/)
   assert.equal(areas.length,3)
   assert.equal(shifts.length,3)
   for(const [i,n] of ev.n.entries()){
      const a=areas[i],b=ev[key][p].areas[i],v=shifts[i]
      assert(a.length===8&&a.every((x,j)=>Number.isFinite(x)||(j===1&&x===null&&b[j]===null)))
      assert(v.length===2&&v.every(Number.isSafeInteger))
      const [count,sum]=v
      assert(0<=count&&count<=n&&sum>=count&&sum<=255*count)
      assert(count<=changed&&sum<=total&&sum<=maximum*count)
      if(count===0)assert.deepEqual(a,b)
      if(without===ev[key][p].pixels)assert.equal(count,0)
      // Luminance uses nonnegative weights summing to one.
      assert(Math.abs(a[0]-b[0])<=sum/n+0.00101)
      for(const j of [6,7])assert(Number.isInteger(a[j])&&a[j]>=0&&a[j]<=n&&Math.abs(a[j]-b[j])<=count)
   }
 }
}
function run(root,record=false){
 const tasks=plan()
 const blob=root?tasks.map(t=>compute(root,t)):lines('probe')
 assert.equal(blob.length,tasks.length)
 for(const [i,t]of tasks.entries())inspect(t,blob[i])
 const txt=blob.map(z=>JSON.stringify(z)).join('\n')+'\n'
 const target=path.join(__dirname,'probe.jsonl')
 if(record&&root&&!fs.existsSync(target))fs.writeFileSync(target,txt,{flag:'wx'})
 assert.equal(fs.readFileSync(target,'utf8'),txt)
 console.log('Matched',blob.length,'single-field checks in',modes.length,'profiles,',hash(Buffer.from(txt)),root?'recomputed from locked inputs':'recorded numbers')
}
module.exports={distance,whole,inspect,plan}
if(require.main===module){
 const [root,flag,...rest]=process.argv.slice(2)
 assert(!rest.length&&(!flag||flag==='--record')&&root!=='--record')
 run(root,flag==='--record')
}
