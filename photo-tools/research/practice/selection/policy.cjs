// Fixed comparison rule for public, non-commercial research only. Never a publication decision.
const assert=require('node:assert/strict')
const glyph=['O','A','B']
const slots=['X','Y','Z']
function name(vote) {
  assert(typeof vote.order==='string' && [...vote.order].sort().join('')==='ABO')
  assert([...slots,'T'].includes(vote.at))
  return vote.at==='T'?'T':vote.order[slots.indexOf(vote.at)]
}
function choose(initial,self,right,left,shown){
  assert(glyph.includes(initial))
  assert.deepEqual(Object.keys(shown).sort(),['A','B','O'])
  const seen=glyph.map(k=>shown[k])
  assert(seen.every(s=>/^[a-f0-9]{64}$/.test(s)))
  const h=name(self),x=name(right),y=name(left)
  assert([...right.order].every((c,i)=>left.order[i]!==c))
  const duplicate=new Set(seen).size!==3
  return {
    P:initial,
    H:duplicate||h==='T'?initial:h,
    D:duplicate||x==='T'||x!==y?initial:x,
    duplicate
  }
}
module.exports={name,choose}
