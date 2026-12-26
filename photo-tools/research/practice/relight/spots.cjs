// Same five stage measurements as the first study. Coordinates chosen after the main votes.
const fs=require('node:fs')
const path=require('node:path')
const assert=require('node:assert/strict')
const {match}=require('./check-pixels.cjs')
const {observe}=require('../blind/people.cjs')
const read=()=>fs.readFileSync(path.join(__dirname,'spots.jsonl'),'utf8').trim().split('\n').map(JSON.parse)
const sample=(guide,data)=>observe(guide,data,null,match)
module.exports={sample}
if(require.main===module){
  const records=read()
  assert.equal(records.length,12)
  assert.equal(new Set(records.map(r=>r.id)).size,12)
  if(process.argv[2]){
    const row=records.find(r=>r.id===process.argv[2])
    assert(row,'Choose a record from spots.jsonl')
    const input=fs.readFileSync(0)
    assert.deepEqual(sample(row,input),row)
    console.log('Matched',row.id)
  }else{
    for(const {id,points,versions}of records){
      const entries=match(id)
      const {width:w,height:h}=entries[0]
      const expected=['O']
      for(const row of entries){
        expected.push(row.mode)
        if(row.final.from==='L')expected.push(row.mode+'g')
        if(row.final.from==='O')assert.deepEqual(versions[row.mode],versions.O)
      }
      assert.deepEqual(Object.keys(versions),expected)
      assert.equal(points.length,3)
      for(const p of points){
        assert(p.label && p.n>0)
        const size=(c,t)=>Math.ceil((c+2)/100*t)-Math.floor((c-2)/100*t)
        assert.equal(p.n,size(p.x,w)*size(p.y,h))
      }
      for(const data of Object.values(versions)){
        assert.equal(data.length,3)
        for(const [j,row] of data.entries()){
          assert.equal(row.length,5)
          const [luma,tint,gap,span,clipped]=row
          assert([luma,tint,span].every(v=>Number.isFinite(v)&&Math.abs(v)<=255))
          assert(luma>=0 && span>=0)
          // On a flat input the split into two tonal bands can be undefined.
          assert.equal(gap===null,versions.O[j][2]===null)
          assert(gap===null || (Number.isFinite(gap)&&Math.abs(gap)<=255))
          assert(Number.isInteger(clipped)&&clipped>=0&&clipped<=points[j].n)
        }
      }
    }
    console.log('Checked dimensions and stages for 36 retrospective positions')
  }
}
