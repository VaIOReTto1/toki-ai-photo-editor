'use strict'
const test=require('node:test'),assert=require('node:assert/strict')
const {sheets,summary}=require('./pages.cjs')
const {render}=require('./display.cjs')
const {hash}=require('../blind/replay.cjs')
const pack=q=>Buffer.from(q.map(x=>JSON.stringify(x)+'\n').join(''))
test('whole-page verification checks text and order as well as every image',async()=>{
  const raw={width:11,height:13,channels:3}
  const row=[21,182].map((v,i)=>({raw,bytes:Buffer.alloc(429,v),title:'01 '+('AB'[i])}))
  const m=new Map(row.map(r=>['G001/'+hash(r.bytes),r]))
  const {audit}=await render([row])
  const q={team:'u01',step:'v1',ids:['G001'],...audit}
  const r=await sheets(m,'u',pack([q]))
  assert.equal(r.pages,1);assert.equal(r.tiles,2)
  await assert.rejects(sheets(m,'u',pack([{...q,ids:['G002']}])),/Missing pixels/)
  const wrong=structuredClone(q)
  wrong.proof[0][0].title='02 A'
  await assert.rejects(sheets(m,'u',pack([wrong])),/Page or tile/)
  const swapped=structuredClone(q)
  swapped.proof[0].reverse()
  await assert.rejects(sheets(m,'u',pack([swapped])),/Page or tile/)
})
test('the receipt uses presentation order as well as stored file order',()=>{
  for(const [kind,steps]of [['authors',['g1','p1','g2','p2','g3','p3','g4','p4','h1','h2','h3','h4']],
                          ['local',['l1','s1','l2','s2']],['u',['v1','v2','v3','v4']]]){
    const pages=steps.map((step,i)=>({team:kind+'01',step,sha:hash(Buffer.from([i])),proof:[[]]}))
    const expected=hash(Buffer.from(pages.map(q=>[q.team,q.step,q.sha].join('\t')+'\n').join('')))
    const a=summary(kind,pack(pages)),b=summary(kind,pack(pages.reverse()))
    assert.notEqual(a.manifest,b.manifest)
    assert.equal(a.orderedPages,expected);assert.equal(b.orderedPages,expected)
  }
})
