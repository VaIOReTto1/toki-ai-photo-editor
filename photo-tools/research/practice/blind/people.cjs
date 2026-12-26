// Retrospective samples. The outcomes were known when drawing the boxes.
const assert=require('node:assert/strict')
const {referenceWindows}=require('../../../../sites/film-room/desk/relations.cjs')
const {weights,replay,hash}=require('./replay.cjs')
const {selected}=require('./reference.cjs')
const {match}=require('./check-pixels.cjs')

function observe(guide,data) {
  const {id,kind,points,note}=guide
  const rows=match(id)
  const {width,height}=rows[0]
  assert.equal(points.length,3)
  const roles=['target','reference','protect']
  const boxes=Object.fromEntries(roles.map((k,j)=>{
    const {label,x,y}=points[j]
    assert(label&&[x,y].every(t=>Number.isInteger(t)&&t>=2&&t<=98))
    return [k,{label,rect:[x-2,y-2,x+2,y+2].map(x=>x/100)}]
  }))
  const m=referenceWindows({info:{width,height},weights,data},boxes)
  const values=r=>roles.map(k=>[r[k].meanY,r[k].redMinusBlue,r[k].sourceBandGap,r[k].channelSpan,r[k].any255])
  const versions={O:values(m.source)}
  for(const r of rows){
    assert.equal(hash(data),r.source)
    const alt=selected(r)
    const v=replay(data,{width,height},alt.recipe).pixels
    assert.equal(hash(v),r.final.pixels)
    versions[r.mode]=values(m.read(v))
    if(r.final.from==='L'){
      const under=r.options.find(o=>o.label===r.trial.base)
      const g=replay(data,{width,height},under.recipe).pixels
      assert.equal(hash(g),under.pixels)
      versions[r.mode+'g']=values(m.read(g))
    }
  }
  return {id,kind,points:points.map((p,j)=>({...p,n:m.definition[j].count})),note,versions}
}
module.exports={observe}
if(require.main===module){
  const fs=require('node:fs')
  const file=require('node:path').join(__dirname,'people.jsonl')
  const entry=fs.readFileSync(file,'utf8').trim().split('\n').map(JSON.parse).find(q=>q.id===process.argv[2])
  assert(entry,'Expected an ID from the portrait subsample')
  assert.deepEqual(observe(entry,fs.readFileSync(0)),entry)
  console.log(entry.id,'Three positions checked at every retained stage')
}
