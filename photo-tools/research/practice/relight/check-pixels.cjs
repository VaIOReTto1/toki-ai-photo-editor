// Reuse the same independent pixel check, with a separate numbered, fixed-size ledger.
const fs=require('node:fs')
const path=require('node:path')
const assert=require('node:assert/strict')
const {check}=require('../blind/check-pixels.cjs')
function match(id){
  assert(/^R[0-9]{3}$/.test(id)&& +id.slice(1)>=1 && +id.slice(1)<=180,'Expected R001 to R180')
  const file=path.join(__dirname,'entries',String(Math.ceil(+id.slice(1)/18)).padStart(2,'0')+'.jsonl')
  const entries=fs.readFileSync(file,'utf8').trim().split('\n').map(JSON.parse).filter(r=>r.id===id)
  assert.deepEqual(entries.map(r=>r.mode),['B','V'])
  return entries
}
module.exports={match,check}
if(require.main===module){
  const rows=match(process.argv[2])
  const buf=fs.readFileSync(0)
  for(const r of rows)console.log(JSON.stringify(check(r,buf)))
}
