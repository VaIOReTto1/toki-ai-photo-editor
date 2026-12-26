'use strict'
const test=require('node:test'),assert=require('node:assert/strict')
const {assign,seat,trials}=require('./design.cjs')
const {createHash}=require('node:crypto')
const sha=s=>createHash('sha256').update(s).digest('hex')
test('one vote per visible comparison, separately for each stage',()=>{
  const cases=[
    {id:'G001',P:'O',H:'A',D:'A'},
    {id:'G002',P:'B',H:'A',D:'O'},
    {id:'G003',P:'O',H:'O',D:'A'}
  ]
  const q=trials(cases,(id,stage,k)=>{
    const p=stage==='final'&&id==='G001'?'O':k
    const t=stage==='base'&&id==='G003'?'O':p
    return {pixels:sha(id+p),tile:sha('view'+id+t)}
  })
  assert.equal(q.out.length,12)
  assert.equal(q.questions.base.length,3)
  assert.equal(q.questions.final.length,3)
  assert.equal(q.out[0].ticket,q.out[1].ticket)
  assert.notEqual(q.out[2].ticket,q.out[3].ticket)
  assert.equal(q.out[5].display,true)
  for(const row of q.out)assert.equal(!row.ticket,row.same||row.display)
})
test('both voters see opposite sides and different visible positions, no duplicate source within session',()=>{
  for(const n of [60,97,367,599,1200]){
    const seq=Array.from({length:n},(_,i)=>({id:'G'+(1+Math.floor(i/2)),before:'A',
      after:i%2?'O':'B',ticket:String(i+1)}))
    const teams=assign(seq,'base')
    const first=new Map(),second=new Map()
    for(const {round,rows}of teams){
      assert.equal(new Set(rows.map(row=>row.id)).size,rows.length)
      assert.ok(rows.length<=42)
      for(const [i,row]of rows.entries()){
        if(round===1)first.set(row.ticket,{order:row.order,line:i%6})
        else second.set(row.ticket,{order:row.order,line:i%6})
      }
    }
    assert.equal(first.size,n);assert.equal(second.size,n)
    const pos=[...first.values()].filter(o=>o.order[0]==='A').length
    assert.ok(Math.abs(pos*2-n)<=1)
    for(const [ticket,a]of first){
      assert.equal(second.get(ticket).order,[...a.order].reverse().join(''))
      assert.notEqual(second.get(ticket).line,a.line)
    }
  }
})
test('visible-number collisions are detected',()=>{
  assert.deepEqual(assign([],'final'),[])
  assert.equal(seat([{ticket:'x'}],new Map([['x',0]])),null)
})
