// Test the palette and curve separately before making any local edits.
// Read two global settings from JSON stdin. No private file or pixel I/O.
const {compile}=require('./proof.cjs')
const assert=require('node:assert/strict')
function cross(first,second) {
  const options=[first,second].map(o=>{
    compile(o)
    const {curve=[[0,0],[255,255]],chroma=1,balance=[0,0,0]}=o
    return {curve,chroma,balance}
  })
  const result=[]
  for(const [tone,colour] of [[0,0],[1,1],[0,1],[1,0]]){
    const {curve}=options[tone],{chroma,balance}=options[colour]
    const global=structuredClone({curve,chroma,balance})
    const known=result.find(v=>JSON.stringify(v.global)===JSON.stringify(global))
    const pair=''+tone+colour
    if(known)known.variants.push(pair)
    else result.push({variants:[pair],global})
  }
  return result
}
module.exports={cross}
if(require.main===module) {
  const values=JSON.parse(require('fs').readFileSync(0,'utf8'))
  assert(Array.isArray(values)&&values.length===2,'Pass two global objects')
  console.log(JSON.stringify(cross(...values),null,2))
}
