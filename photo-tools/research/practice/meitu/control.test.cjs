'use strict'
const assert=require('node:assert/strict')
const test=require('node:test')
const {combine,layout,reserveTests}=require('./control.cjs')
function choice(name,S,Q){
 const mark=k=>({pixels:k+'-p',tile:k+'-t'})
 const key={O:mark('o'),M:mark(name+'-m'),N:mark(name+'-n')}
 key.S=key[S];key.Q=key[Q]
 return {id:'example',wave:'reserve',cell:26,group:'scene',S,Q,key}
}
test('all arm selections resolve to the intended anonymous trial tiles',()=>{
 for(const s of 'OMN')for(const q of 'OMN')for(const u of 'OMN')for(const b of 'OMN'){
    const a=choice('x',s,q),v=choice('y',u,b),r=combine(a,v)
    assert.equal(layout(r,'S'),s);assert.equal(layout(r,'Q'),q)
    for(const t of Object.values(reserveTests('reserve')))for(const x of t){
       assert.deepEqual(r.key[layout(r,x)],r.key[x])
       assert.deepEqual(r.key[x],x==='B'?v.key[b]:x==='U'?v.key[u]:a.key[x])
    }
    assert.equal(r.key.B.pixels===r.key.Q.pixels,q==='O'&&b==='O')
 }
})
test('mismatched frames and populations are rejected',()=>{
 const a=choice('x','O','O'),v=choice('y','M','M')
 assert.throws(()=>combine(a,{...v,id:'wrong'}))
 assert.throws(()=>reserveTests('paired'))
 v.key.O.pixels='wrong'
 assert.throws(()=>combine(a,v))
})
