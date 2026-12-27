'use strict'
// Learning notes after all blind choices and reference measurements.
// Reconstruct only a documented complete draft and its already recorded single-group withdrawal.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const {table,loadCache,getVersion,lines,pad,file}=require('./stock.cjs')
const {render}=require('../../selection/display.cjs')
const {preview}=require('../../../../phone/meitu-preview.cjs')
const {fromCode}=require('../../../../phone/meitu.cjs')
const {hash}=require('../../blind/replay.cjs')
const refs={portrait:'人像专家 C',scene:'FiveK 专家 C',mobile:'手机设备 0'}
const names={light:'基础明暗',assist:'辅助光',colour:'全局颜色',hsl:'单色 HSL',split:'分离色调',finish:'细节和边缘'}
const each=[1,2,3],rounds=['a','b'],panels=Array.from({length:25},(_,i)=>1+i)
const text=z=>Object.entries(z).map(([k,v])=>k+(v>0?'+':'')+v).join('、')
function open(){
   assert.equal(JSON.parse(file('results.json')).primary.QB.n,300)
   assert.equal(JSON.parse(file('receipt.json')).checks.length,50)
   assert.equal(lines('comparisons/k').length,1800)
   assert.equal(JSON.parse(file('post.json')).sets.portrait.n>=0,true)
   assert(fs.existsSync(path.join(__dirname,'regions.json'))&&fs.existsSync(path.join(__dirname,'hsl.json')))
}
function group(cell,page){
   assert(panels.includes(cell)&&each.includes(page))
   const rows=table().filter(q=>q.cell===cell).slice((page-1)*4,page*4)
   assert.equal(rows.length,4)
   const read=k=>lines(k+'/'+pad(cell))
   const [drafts,steps,selected,measured]=[read('authors'),read('steps'),lines('decisions/d'),read('reference')]
   return rows.map(q=>{
      const select=r=>r.find(z=>z.id===q.id)
      const a=select(drafts),pick=select(selected).Q,ref=select(measured)
      const key=pick==='O'?'M':pick
      const log=steps.find(z=>z.id===q.id&&z.key===key)
      const aligned=ref.status==='pass'
      const source=aligned?refs[q.group]:'未通过对位，右格重复原片'
      assert.equal(log.source,q.pixels)
      assert.equal(a.options[key].pixels,log.pixels)
      assert.equal(ref.source,q.pixels)
      return {q,a,ref,pick,key,log,aligned,source}
   })
}
function expected(item,phase,index){
   const {q,log,ref,key,aligned,pick}=item
   assert(rounds.includes(phase))
   const sig=aligned?ref.reference.pixels:q.pixels
   const label=tag=>q.id+' '+tag
   const base=[label((pick==='O'?'Trial ':'Full ')+key),log.pixels]
   const end=[label(aligned?'Reference':'O (no ref)'),sig]
   if(phase==='a')return [[label('Original'),q.pixels],base,end]
   assert(Number.isInteger(index)&&index>=1&&index<=log.logs.length)
   const t=log.logs[index-1]
   return [base,[label('Without '+t.group),t.without],end]
}
function explain(t){
   return names[t.group]+'（'+text(t.settings)+'）'
}
function action(phase,entry,item,prior=null){
   assert(rounds.includes(phase)&&entry.length===4)
   const [id,kind,first,second]=entry.map(t=>t.trim())
   assert.equal(id,item.q.id)
   for(const [i,v]of [first,second].entries()){
      assert(v.length>=16&&v.length<=175&&/[\u3400-\u9fff]/u.test(v)&&!/[\u0000-\u001f<>|]/.test(v)&&
        !/(https?[:]|www\.|data[:]|[@])/i.test(v),'检查 '+id+' 第'+(i+3)+'栏，需要16到175字的具体中文说明')
   }
   if(phase==='a'){
      const n=Number(kind)
      assert(Number.isInteger(n)&&n>=1&&n<=item.log.logs.length,'请从本图的可选操作组中选一个编号')
      return {id,n,seen:first,expect:second}
   }
   assert.equal(id,prior?.id)
   assert(['清楚','有限','难辨'].includes(kind),'请写清楚、有限或难辨')
   const t=item.log.logs[prior.n-1]
   if(t.without===item.log.pixels)assert.equal(kind,'难辨','画面完全相同，请记难辨')
   return {id,clarity:kind,observed:first,check:second}
}
function compose(item,a,b){
   const {q,log,source,aligned,pick,key}=item
   assert.deepEqual(action('a',[a.id,String(a.n),a.seen,a.expect],item),a)
   assert.deepEqual(action('b',[b.id,b.clarity,b.observed,b.check],item,a),b)
   const t=log.logs[a.n-1]
   return {...a,...b,full:log.pixels,without:t.without,pick,key,aligned,source,group:t.group,
     operation:explain(t),changed:t.marginal.change,total:t.marginal.n,delta:-t.marginal.shift||0}
}
function validate(rows,stage,board,first=null){
   assert.equal(board.width,1650)
   assert.equal(board.height,586)
   assert.match(board.sha,/^[0-9a-f]{64}$/)
   assert.equal(board.proof.length,4)
   for(const [i,row]of rows.entries()){
      const expect=expected(row,stage,first?.[i].n)
      const cells=board.proof[i]
      assert.deepEqual(cells.map(c=>[c.title,c.pixels]),expect)
      for(const c of cells)assert.match(c.tile,/^[0-9a-f]{64}$/)
   }
}
async function draw(root,cell,page,phase,first=null){
   open()
   const rows=group(cell,page)
   const notes=[]
   const cards=rows.map((item,i)=>{
      const {q,a,key,pick,log,source,ref,aligned}=item
      const src=loadCache(root,q)
      const several=aligned?loadCache(root,q,true):src
      const full=getVersion(src,q,a,key)
      const x=first?.[i],expects=expected(item,phase,x?.n)
      let surface
      if(phase==='a'){
         surface=[src,full,several]
         notes.push([q.id,pick==='O'?'已留原片。中格仅展示未选的第一稿':'中格是新组采用的完整方案',source,
           a.intent,...log.logs.map((t,k)=>(k+1)+' '+explain(t))])
      }else{
         assert.equal(x.id,q.id)
         const t=log.logs[x.n-1]
         const settings={...fromCode(a.options[key].code)}
         for(const [k,v]of Object.entries(t.settings)){
            assert.equal(settings[k],v)
            settings[k]=0
         }
         const stripped={raw:src.raw,bytes:preview(src.bytes,src.raw,settings,'base')}
         assert.equal(hash(stripped.bytes),t.without)
         surface=[full,stripped,several]
         notes.push([q.id,'中格单独撤回'+explain(t),source,x.seen,x.expect])
      }
      return surface.map(({raw,bytes},j)=>{
         assert.equal(hash(bytes),expects[j][1])
         return {raw,bytes,title:expects[j][0]}
      })
   })
   const {png,audit}=await render(cards)
   validate(rows,phase,audit,first)
   if(phase==='b')for(const [i,c]of audit.proof.entries()){
     if(c[0].tile===c[1].tile)notes[i].push('这两个展示格完全相同，记录难辨')
   }
   return {notes,png,audit}
}
function analyze(){
   open()
   const database=lines('insights'),sheets=lines('insight-displays')
   const noteCount={};const seen=new Set(),texts=new Set()
   assert.equal(database.length,300)
   assert.equal(sheets.length,150)
   let idx=0,n=0
   for(const cell of panels)for(const page of each){
      const rows=group(cell,page)
      const first=[]
      for(const item of rows){
         const z=database[idx++]
         const {id,n,seen:obs,expect,clarity,observed,check}=z
         const a={id,n,seen:obs,expect},b={id,clarity,observed,check}
         assert(!seen.has(id));seen.add(id)
         for(const s of [obs,expect,observed,check])texts.add(s)
         first.push(a)
         assert.deepEqual(compose(item,a,b),z)
         noteCount[z.group]=1+(noteCount[z.group]||0)
      }
      const [p,t]=sheets.slice(n,n+2)
      for(const k of rounds){
        const {phase,board,team,number}=sheets[n++]
        assert.equal(number,page)
        assert.equal(team,'u'+pad(cell))
        assert.equal(k,phase)
        validate(rows,k,board,first)
      }
      for(let i=0;i<4;i++){
         const one=p.board.proof[i],two=t.board.proof[i]
         assert.deepEqual(one[1],two[0])
         assert.deepEqual(one[2],two[2])
         if(two[0].tile===two[1].tile)assert.equal(database[idx-4+i].clarity,'难辨')
      }
   }
   assert.equal(seen.size,300)
   return {rows:seen.size,boards:n,groups:noteCount,repeatedPhrases:1200-texts.size}
}
async function replay(root){
   const result=analyze()
   const sheets=lines('insight-displays'),db=lines('insights')
   for(const [i,{team,number,phase,board}]of sheets.entries()){
      const start=Math.floor(i/2)*4
      const first=phase==='b'?db.slice(start,start+4):null
      const v=await draw(root,+team.slice(1),number,phase,first)
      assert.deepEqual(v.audit,board)
   }
   return result
}
module.exports={panels,each,rounds,group,action,draw,validate,compose,analyze,replay}
if(require.main===module)(async()=>{
   const args=process.argv.slice(2)
   assert(args.length<=1)
   console.log('Post-lock visual checks',args.length?await replay(args[0]):analyze())
})().catch(err=>{console.error(err);process.exitCode=1})
