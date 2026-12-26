// From three sealed choices to anonymous pairs. No pixels or absolute paths in these tables.
'use strict'
const assert=require('node:assert/strict')
const {randomInt}=require('node:crypto')
function mix(a){
  for(let i=a.length-1;i>0;i--){const j=randomInt(i+1);[a[i],a[j]]=[a[j],a[i]]}
  return a
}
function trials(choices,look){
  const out=[],questions={base:[],final:[]}
  for(const stage of ['base','final']){
    const prefix=stage==='base'?'u':'f'
    for(const choice of choices){
      const {id,P}=choice, issued=new Map()
      const left=look(id,stage,P)
      for(const mode of ['H','D']){
        const alt=choice[mode]
        const right=look(id,stage,alt)
        for(const img of [left,right]){
          for(const k of ['pixels','tile'])assert.match(img[k],/^[a-f0-9]{64}$/)
        }
        const same=left.pixels===right.pixels, display=!same&&left.tile===right.tile
        if(same)assert.equal(left.tile,right.tile)
        let ticket=null
        if(!same&&!display){
          if(!issued.has(right.tile)){
            const key=prefix+String(questions[stage].length+1).padStart(4,'0')
            issued.set(right.tile,key)
            questions[stage].push({id,ticket:key,before:P,after:alt})
          }
          ticket=issued.get(right.tile)
        }
        out.push({stage,mode,id,cell:Math.floor((Number(id.slice(1))-1)/24)+1,
          initial:P,selected:alt,same,display,ticket})
      }
    }
  }
  return {out,questions}
}

// Re-number the visible 01-06 lines on the second sheet. Build a permutation by
// matching tickets to allowed slots, so there is no need to keep drawing a lucky shuffle.
function seat(group,previous,shuffle=mix){
  const n=group.length,slots=Array(n).fill(null)
  const places=group.map(r=>shuffle(Array.from({length:n},(_,i)=>i)
    .filter(i=>previous.get(r.ticket)!==i%6)))
  function fit(index,used){
    for(const j of places[index]){
      if(used.has(j))continue
      used.add(j)
      if(slots[j]===null||fit(slots[j],used)){slots[j]=index;return true}
    }
    return false
  }
  if(!group.every((_,i)=>fit(i,new Set())))return null
  return slots.map(i=>group[i])
}

function assign(questions,kind,shuffle=mix){
  const prefix=kind==='base'?'u':'f'
  assert.ok(['base','final'].includes(kind))
  if(!questions.length)return []
  const byId=new Map()
  for(const q of questions){
    if(!byId.has(q.id))byId.set(q.id,[])
    byId.get(q.id).push(q)
  }
  for(const group of byId.values())assert(group.length<=2)
  const n=Math.min(Math.max(3,Math.ceil(questions.length/42)),Math.max(2,Math.floor(questions.length/6)))
  const firstPositions=new Map(),teams=[]
  const count=questions.length
  const sides=shuffle(Array.from({length:count},(_,i)=>i%2))
  const beforeFirst=new Map(questions.map((q,j)=>[q.ticket,!!sides[j]]))
  for(const round of [1,2]){
    let allocation=null
    for(let retry=0;retry<100 && !allocation;retry++){
      const sets=Array.from({length:n},()=>[])
      for(const group of shuffle([...byId.values()])){
        const jars=shuffle(sets.slice()).sort((a,b)=>a.length-b.length)
        for(const [i,q]of shuffle(group.slice()).entries()){
          const order=beforeFirst.get(q.ticket)===(round===1)?q.before+q.after:q.after+q.before
          jars[i].push({id:q.id,ticket:q.ticket,order})
        }
      }
      const candidate=sets.map(list=>round===1?shuffle(list):seat(list,firstPositions,shuffle))
      if(candidate.every(Boolean))allocation=candidate
    }
    assert.ok(allocation,'Could not change all visible line numbers')
    for(const rows of allocation){
      if(!rows.length)continue
      assert(rows.length<=42&&new Set(rows.map(o=>o.id)).size===rows.length)
      if(round===1)rows.forEach((o,i)=>firstPositions.set(o.ticket,i%6))
      const team=prefix+String(teams.length+1).padStart(2,'0')
      teams.push({team,kind,round,rows})
    }
  }
  return teams
}
module.exports={trials,seat,assign}
