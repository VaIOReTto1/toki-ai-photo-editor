'use strict'
const assert=require('node:assert/strict')
// Ranking is deliberately independent of brightness, parameter counts and confidence.
function consensus(initial,a,b,duplicate=false) {
  for(const v of [initial,a,b])assert(['O','M','N','T'].includes(v))
  assert(initial!=='T')
  return !duplicate&&a===b&&a!=='T'?a:initial
}
function contrasts(wave) {
  if(wave==='paired')return {'paired-SP':'SP','paired-QP':'QP','main-QM':'QM','main-QS':'QS'}
  assert.equal(wave,'new')
  return {'new-QO':'QO','main-QM':'QM','main-QS':'QS'}
}
function outcome(same,display,votes) {
  if(same||display){assert.equal(votes.length,0);return same?'same':'display'}
  assert.equal(votes.length,2)
  assert(votes.every(v=>['W','L','T','R'].includes(v)))
  return votes[0]===votes[1]?votes[0]:'split'
}
module.exports={consensus,contrasts,outcome}
