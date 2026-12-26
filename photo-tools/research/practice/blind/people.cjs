// Retrospective samples. The outcomes were known when drawing the boxes.
const assert=require('node:assert/strict')
const {referenceWindows}=require('../../../../sites/film-room/desk/relations.cjs')
const {weights,replay,hash}=require('./replay.cjs')
const {selected}=require('./reference.cjs')
const {match}=require('./check-pixels.cjs')

function observe(guide,data,extra,lookup=match) {
  const {id,kind,points,note}=guide
  const rows=lookup(id)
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
    if(extra && extra.startsWith(r.mode+':')){
      const label=extra.slice(2)
      const opt=label==='L'?r.trial.attempt:r.options.find(v=>v.label===label)
      assert(opt,'Candidate not found')
      const trial=replay(data,{width,height},opt.recipe).pixels
      assert.equal(hash(trial),opt.pixels)
      versions[extra]=values(m.read(trial))
    }
  }
  if(extra)assert(Object.hasOwn(versions,extra),'Specify the original candidate label, e.g. U:B')
  return {id,kind,points:points.map((p,j)=>({...p,n:m.definition[j].count})),note,versions}
}
module.exports={observe}
if(require.main===module){
  const fs=require('node:fs')
  const file=require('node:path').join(__dirname,'people.jsonl')
  const entry=fs.readFileSync(file,'utf8').trim().split('\n').map(JSON.parse).find(q=>q.id===process.argv[2])
  assert(entry,'Expected an ID from the portrait subsample')
  const rgb=fs.readFileSync(0)
  assert.deepEqual(observe(entry,rgb),entry)
  console.log(entry.id,'Three positions checked at every retained stage')
  if(process.argv[3])console.log(JSON.stringify(observe(entry,rgb,process.argv[3])))
}
