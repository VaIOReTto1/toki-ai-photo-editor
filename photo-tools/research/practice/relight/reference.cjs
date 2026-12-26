// Retrospective measurements only. One style per source, not a training target.
const assert=require('node:assert/strict')
const {hash,replay}=require('../blind/replay.cjs')
const {selected,compare,luminanceCorrelation}=require('../blind/reference.cjs')
const {match}=require('./check-pixels.cjs')

function analyse(id,source,reference) {
  const rows=match(id)
  const {width,height}=rows[0]
  assert.equal(source.length,3*width*height)
  assert.equal(source.length,reference.length)
  const versions={O:source}
  for(const entry of rows){
    assert.equal(entry.source,hash(source))
    const z=replay(source,{width,height},selected(entry).recipe).pixels
    assert.equal(hash(z),entry.final.pixels)
    versions[entry.mode]=z
  }
  const measure=(from,to)=>compare(from,to,width,height)
  const dict=(codes,from)=>Object.fromEntries(codes.map(code=>[code,measure(from,versions[code])]))
  return {id,target:hash(reference),correlation:luminanceCorrelation(source,reference,width,height),
    against:dict(['O','B','V'],reference),movement:dict(['B','V'],source),between:measure(versions.B,versions.V)}
}
module.exports={analyse}

if(require.main===module){
  const fs=require('node:fs')
  const [id,original,reference]=process.argv.slice(2)
  assert(id&&original&&reference,'Expected the ID and two tightly packed RGB files')
  console.log(JSON.stringify(analyse(id,fs.readFileSync(original),fs.readFileSync(reference))))
}
