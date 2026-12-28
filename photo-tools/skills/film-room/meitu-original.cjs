'use strict'
// Only paired judgements of the selected edit vs its own source. No recipes.
const assert=require('node:assert/strict')
const {combined}=require('./meitu-cases.cjs')
const norm=s=>s.normalize('NFKC').toLowerCase().trim()
const names={胜:'调整胜',负:'原片胜',分歧:'两轮分歧',平:'均平',弃:'均弃',未变:'保留原片'}
const choices={'调整':'胜','原片':'负','难分':'平','均不留':'弃'}

function original(row){
  const {id,book,tag,wave,keep,summary,text,intent}=row
  if(wave==='同题'||wave==='补测')return null
  let result,notes=[]
  if(wave==='显影'){
    result=summary.match(/，新对原片为([^，]+)，旧对原片为/u)?.[1]
    const section=text.split('\n\n新稿对原片 · ')
    assert.equal(section.length,2,id)
    const [label,...votes]=section[1].split('\n\n旧稿对原片 · ')[0].split('\n\n')
    assert.equal(({两轮分歧:'分歧',均弃:'弃',均平:'平','原生像素相同，按约定计零分。':'未变'})[label]||label,result,id)
    notes=votes.map(s=>{
      const m=s.match(/^第([12])轮选(前者|后者|难分|均不留)，([低中高])把握，(.+)$/u)
      assert(m,id)
      const [,n,vote,confidence,why]=m
      return {n,choice:({前者:'调整',后者:'原片'})[vote]||vote,confidence,why}
    })
  }else{
    assert(['新题','留出'].includes(wave),id)
    const label=summary.split('。').filter(s=>s.startsWith('复选结果与原片，'))
    assert.equal(label.length,1,id)
    result=({'前者胜':'胜','后者胜':'负','两票分歧':'分歧','均平':'平','均弃':'弃','像素相同':'未变'})[label[0].split('，')[1]]
    if(keep!=='原片'){
      // Match the named pair in the layout, never the words "原片" or "对照" in a reviewer's prose.
      const rows=text.split('\n').map(s=>s.match(/^- 验收 ([jk]\d+) 第([12])轮（从左至右为([^、]+)、([^）]+)）选([^，]+)，把握([低中高])。(.+)$/u))
        .filter(m=>m&&m.slice(3,5).includes('原片')&&m.slice(3,5).includes(keep))
      assert.equal(rows.length,2,id)
      assert.equal(rows[0][1],rows[1][1],id)
      assert.equal(rows[0][3],rows[1][4],id)
      notes=rows.map(([,ticket,n,left,right,pick,confidence,why])=>({n,choice:pick===keep?'调整':pick,confidence,why}))
    }
  }
  assert(Object.hasOwn(names,result),id)
  assert.equal(keep==='原片',result==='未变',id)
  assert.equal(notes.length,keep==='原片'?0:2,id)
  if(notes.length){
    notes.forEach(({n,choice},i)=>{assert.equal(+n,i+1,id);assert(Object.hasOwn(choices,choice),id)})
    assert.equal(result,notes[0].choice===notes[1].choice?choices[notes[0].choice]:'分歧',id)
  }
  const subject=wave==='显影'?tag:''
  const query=norm([book,subject,intent,...notes.map(x=>x.why)].join('\n'))
  return {id,wave,book,subject,intent,result,notes,query}
}

function lookup(all,words){
  const tokens=[...new Set(words.map(norm).filter(Boolean))]
  if(!tokens.length||tokens.some(t=>t.startsWith('--')))throw Error('请给出画面词或题号，例如 node find.cjs 美图 --对原片 逆光')
  const ids=tokens.filter(t=>/^[mxl]\d{3}$/u.test(t)),terms=tokens.filter(t=>!ids.includes(t))
  const pool=all.filter(r=>!ids.length||ids.includes(norm(r.id)))
  const direct=pool.map(original).filter(Boolean)
  const available=new Set(direct.map(r=>norm(r.id)))
  const unavailable=ids.filter(id=>!available.has(id))
  const hits=direct.filter(x=>terms.every(t=>x.query.includes(t)))
  const bins=Object.keys(names).map(k=>hits.filter(r=>r.result===k))
  // Show counterexamples before adding more successes. Do not relax terms to manufacture a pair.
  const top=ids.length?hits.sort((a,b)=>ids.indexOf(norm(a.id))-ids.indexOf(norm(b.id))):
    bins.flatMap(x=>x.slice(0,1))
  return {hits,top,unavailable}
}

function report(all,words){
  const {top,hits,unavailable}=lookup(all,words)
  const out=['仅看入选稿与同一原片。离线缩图，各轮左右位置会交换。保留原片没有胜负。']
  if(unavailable.length)out.push('没有直接对原片的记录或题号不存在　'+unavailable.join('、').toUpperCase())
  if(!top.length)return out.concat('没有匹配。可换画面词，不将其他试稿当作原片。').join('\n')
  out.push('符合 '+hits.length+' 张，列出 '+top.length+' 张。'+
    (['胜','负'].every(k=>hits.some(r=>r.result===k))?'':'没有同时找到调整胜和原片胜的例子。'))
  for(const r of top){
    out.push('\n'+[r.id,r.book,r.subject,names[r.result]].filter(Boolean).join(' · '),r.intent)
    for(const {n,choice,confidence,why} of r.notes)out.push('第'+n+'轮　'+choice+'（把握'+confidence+'）　'+why)
  }
  return out.join('\n')
}
function read(words){console.log(report(combined(),words))}
module.exports={original,lookup,report,read}
