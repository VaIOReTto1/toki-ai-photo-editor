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

test('synthetic ballots cover all 81 selections, two kinds of duplicate and both reuse directions',()=>{
 const {checkCrosswalk}=require('./audit.cjs')
 const tally={observations:0,same:0,display:0,reuse:0,reverse:0}
 for(const example of [0,1,2]){
   for(const s of 'OMN')for(const q of 'OMN')for(const u of 'OMN')for(const b of 'OMN'){
     const a=choice('x',s,q),v=choice('y',u,b)
     if(example===1)Object.assign(v.key.M,a.key.M)
     if(example===2)v.key.N.tile=a.key.M.tile
     const r=combine(a,v),roster=new Map([[r.id,r]]),tickets=new Map(),obs=[]
     for(const [test,pair] of Object.entries(reserveTests('reserve'))){
       const [x,y]=[...pair].map(c=>r.key[c])
       const same=x.pixels===y.pixels,display=!same&&x.tile===y.tile
       const z={id:r.id,test,pair,cell:r.cell,same,display,ticket:null,votes:[],result:same?'same':'display'}
       tally.observations++
       if(same||display)tally[z.result]++
       else{
         // Synthetic objects only. No input imagery, reviewer logs or score files.
         z.ticket=[x.tile,y.tile].sort().join('/')
         z.result=x.tile<y.tile?'W':'L'
         z.votes=[z.result,z.result]
         if(tickets.has(z.ticket)){
           tally.reuse++
           if(tickets.get(z.ticket)[0].tiles[0]===y.tile)tally.reverse++
         }else{
           const first=[x.tile,y.tile]
           const ballot=tiles=>({tiles,id:r.id,vote:{at:tiles[0]<tiles[1]?'A':'B'}})
           tickets.set(z.ticket,[ballot(first),ballot(first.slice().reverse())])
         }
       }
       obs.push(z)
     }
     const check=()=>checkCrosswalk(roster,roster,tickets,obs,reserveTests)
     assert.equal(check().rows,6)
     const active=obs.find(z=>z.ticket)
     if(active){
       active.votes[1]=active.result==='W'?'L':'W'
       active.result='split'
       assert.throws(check)
     }
   }
 }
 assert.deepEqual(tally,{observations:1458,same:396,display:18,reuse:354,reverse:94})
})
