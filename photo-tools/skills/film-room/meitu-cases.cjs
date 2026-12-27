'use strict'
// The casebook is text only. Never load kit layouts, session directories or image caches.
const fs=require('node:fs')
const path=require('node:path')
const assert=require('node:assert/strict')
const {format,parse}=require('../../phone/meitu.cjs')
const normalize=t=>t.normalize('NFKC').toLowerCase().trim()
const dir=path.resolve(__dirname,'../../research/practice/meitu/cases')
const codes={'前者胜':'胜','后者胜':'负','两票分歧':'分歧','均平':'平','均弃':'弃','像素相同':'未变','显示相同':'未变'}
const comparisons={'新题':'复选结果与原片','同题':'复选结果与上轮初选','留出':'复选结果与对照复选','补测':'复选结果与上轮初选'}

function chapter(src){
 const records=[]
 const parts=src.split(/^## ([MX][0-9]{3})\s*$/gm)
 for(let i=1;i<parts.length;i+=2){
    const id=parts[i],text=parts[i+1].trim()
    const [title,intent,summary]=text.split('\n\n')
    const m=title.match(/^\*\*(新题|同题|留出|补测) · (人像|多场景|手机) · (.+?)\*\*　初选(.+?)，复选保留(.+?)。$/u)
    assert(m,id+' case heading')
    const [,wave,book,tag,initial,keep]=m
    const label=comparisons[wave]
    const decision=summary.split('。').find(x=>x.startsWith(label+'，'))
    const result=codes[decision?.slice(label.length+1)]
    assert(result,id+' result')
    const found=[...text.matchAll(/```text\n([^`]+?)\n```/g)]
    assert.equal(found.length,keep==='原片'?0:1)
    const paragraph=found[0]?.[1]||null
    if(paragraph)assert.equal(format(parse(paragraph)),paragraph)
    const searchable=text.split('<details>')[0]+'\n'+text.split('<details>')[1]?.split('</details>')[0]
    records.push({id,wave,book,tag,initial,keep,label,result,intent,summary,text,paragraph,
       query:normalize(searchable.replaceAll('\\',''))})
 }
 return records
}
// Post-result interpretations are kept outside the study cards and never enter the import text.
function attachReview(rows,notes,cautions){
 const titles={留:'暂留这一项',退:'先试回退',查:'对照开关',原:'复选留原片'}
 assert.equal(rows.length,notes.length)
 const valid=new Set(rows.map(z=>z.id))
 for(const k of Object.keys(cautions))assert(valid.has(k))
 return rows.map((z,j)=>{
    const n=notes[j],extra=cautions[z.id]||''
    assert.equal(z.id,n.id)
    assert(z.wave==='补测'&&Object.hasOwn(titles,n.step))
    assert.equal(n.step==='原',z.paragraph===null)
    assert(/^[一-鿿。、，]{29,169}。$/u.test(n.note))
    if(extra)assert(/^[一-鿿。、，]+。$/u.test(extra))
    let title=titles[n.step]
    if(n.step==='原'){
      assert.equal(n.field,null)
      assert.equal(n.value,null)
      assert(!extra)
    }else{
      assert(Number.isInteger(n.value)&&n.value!==0)
      const used=parse(z.paragraph)
      assert(Object.hasOwn(used,n.field)&&used[n.field]===n.value)
      title+=' · '+n.field+' '+(n.value>0?'+':'')+n.value
    }
    const post='**事后初看 · '+title+'**　'+n.note+(extra?'\n\n**模拟核对后**　'+extra:'')
    return {...z,post,query:z.query+'\n'+normalize(post),text:z.text+'\n\n'+post}
 })
}
function all(){
 const rows=[]
 for(const extra of [false,true])for(let n=1;n<=(extra?25:50);n++){
    const shelf=extra?path.join(dir,'../transfer/cases'):dir
    const file=path.join(shelf,String(n).padStart(2,'0')+'.md')
    assert(fs.lstatSync(file).isFile())
    const part=chapter(fs.readFileSync(file,'utf8'))
    assert.equal(part.length,!extra&&n<=25?24:12)
    assert(part.every(item=>(item.wave==='补测')===extra))
    rows.push(...part)
 }
 assert(rows.length===1200&&rows.every((q,i)=>q.id===(i<900?'M':'X')+String(1+i%900).padStart(3,'0')))
 const read=f=>{
   const source=path.join(dir,'../transfer',f)
   assert(fs.lstatSync(source).isFile())
   return fs.readFileSync(source,'utf8')
 }
 const notes=read('review.jsonl').trimEnd().split('\n').map(x=>JSON.parse(x))
 const cautions=JSON.parse(read('cautions.json'))
 assert.equal(Object.keys(cautions).length,31)
 return [...rows.slice(0,900),...attachReview(rows.slice(900),notes,cautions)]
}
function studyRows(data){
 const results={W:'胜',L:'负',T:'平',R:'弃',same:'未变',display:'未变',split:'分歧'}
 const books={portrait:'人像',scene:'多场景',mobile:'手机'}
 const pick={M:'第一稿',N:'第二稿',O:'原片'}
 const wave='显影',label='补充显影提示与上轮方法'
 assert.equal(data.rows.length,300)
 return data.rows.map((q,i)=>{
    const {id,category:tag}=q
    assert.equal(id,'L'+String(i+1).padStart(3,'0'))
    const book=books[q.group],result=results[q.main]
    const keep=pick[q.new.pick],paragraph=q.paste||null
    assert(book&&result&&keep&&results[q.original]&&results[q.prior])
    assert.equal(paragraph===null,keep==='原片')
    if(paragraph)assert.equal(format(parse(paragraph)),paragraph)
    const v=parse(paragraph||'亮度 0')
    assert.deepEqual(parse(q.new.used.join('\n')||'亮度 0'),v)
    const intent=q.new.intent
    const summary='新组最后留'+keep+'。新对旧为'+result+'，新对原片为'+results[q.original]+'，旧对原片为'+results[q.prior]+'。'
    const body=[id+' '+book+' · '+tag,summary]
    for(const [name,arm] of [['新组',q.new],['旧组',q.old]]){
       body.push(name+'意图　'+arm.intent,...arm.drafts.map(([s,t],j)=>'第'+(j+1)+'稿　'+s+'　'+t),
         ...arm.review,arm.decision)
    }
    assert.equal(q.learning.id,q.id)
    assert.equal(q.learning.body.length,6)
    const recap='逐图撤回　'+q.learning.title+'，差异'+q.learning.clarity+'。'
    body.push(...q.votes,...q.info,recap,...q.learning.body)
    if(q.zone)body.push(q.zone)
    if(q.review)body.push('复盘　'+q.review)
    const query=normalize([wave,'跨软件',label,...body].join('\n'))
    if(paragraph)body.push('研究用新稿，仅对应此图\n\x60\x60\x60text\n'+paragraph+'\n\x60\x60\x60')
    return {id,wave,book,tag,keep,label,result,intent,summary,text:body.join('\n\n'),paragraph,
        post:q.review||q.zone||q.learning.body[4],query}
 })
}
function latest(){
 const file=path.join(dir,'../lightroom/study.html')
 assert(fs.lstatSync(file).isFile())
 const html=fs.readFileSync(file,'utf8')
 const match=html.match(/<script id="study" type="application\/json">([^<>]+)<\/script>/)
 assert(match)
 return studyRows(JSON.parse(match[1]))
}
function combined(){
 const prior=all(),current=latest()
 return [...current,...prior]
}
function select(rows,words){
 const tokens=words.map(normalize).filter(Boolean)
 const ids=tokens.filter(z=>/^[mxl][0-9]{3}$/.test(z))
 const terms=tokens.filter(z=>!ids.includes(z))
 const hits=rows.filter(r=>(!ids.length||ids.includes(normalize(r.id)))&&terms.every(z=>r.query.includes(z)))
 if(ids.length)return hits.sort((a,b)=>ids.indexOf(normalize(a.id))-ids.indexOf(normalize(b.id)))
 // Alternate gains and counterexamples first, then inconclusive or identical versions.
 const groups=['胜','负','分歧','平','弃','未变'].map(z=>hits.filter(q=>q.result===z))
 const out=[]
 for(let i=0;i<Math.max(0,...groups.map(g=>g.length));i++)for(const group of groups)if(group[i])out.push(group[i])
 assert.equal(out.length,hits.length)
 return out
}
function read(args){
 const help='node find.cjs 美图 亮窗  或  node find.cjs 美图 L001 M039 --full'
 if(!args.length||args.includes('--help')){console.log(help);return}
 const full=args.includes('--full'),words=args.filter(a=>a!=='--full')
 if(!words.length||words.some(z=>z.startsWith('--')))throw Error(help)
 const hits=select(combined(),words)
 if(!hits.length){console.log('没有匹配记录。换一个画面中看得见的词，或用完整题号。');return}
 const top=hits.slice(0,full?2:8)
 console.log('找到 '+hits.length+' 张，列出 '+top.length+' 张。新题比原片，同题、补测各自比旧初选，留出比原美图流程，显影比上轮美图流程。均为离线缩图研究，不可直接套用。')
 for(const z of top){
   console.log('\n'+z.id+' · '+z.wave+' · '+z.book+' · '+z.tag+' · '+z.label+'　'+z.result)
   if(full)console.log(z.text)
   else console.log(z.intent+'\n'+z.summary+(z.post?'\n'+z.post.replaceAll('**',''):''))
 }
 if(!full)console.log('\n按题号加 --full 查两稿和逐轮评语。查不到相反结果时，不推定同类都会成功。')
}
module.exports={chapter,all,select,read,attachReview,studyRows,latest,combined}
