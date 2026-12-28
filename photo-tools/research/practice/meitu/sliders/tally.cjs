'use strict'
const assert=require('node:assert/strict')
const {order}=require('./blind.cjs')
const {trials}=require('./sources.json')
const votes=require('./votes.json')

function directions(signs,flipped){
  assert.match(signs,/^[+0-]{3}$/)
  return !flipped?signs:[...signs].map(v=>v==='+'?'-':v==='-'?'+':'0').join('')
}
function compareSign(a,b){
  if(a===b)return a==='0'?'bothUnclear':'sameNonzero'
  return a==='0'||b==='0'?'oneUnclear':'opposite'
}
function score(data=votes){
  const candidates=new Set(['亮度','曝光','对比度','高光','暗部','光感','氛围','智能补光','色温','色调',
    '饱和度','褪色','HSL','色调分离','锐化','清晰度','颗粒','色散','暗角','多项难分','看不清'])
  const lookup=Object.fromEntries(['A','B','C'].map(name=>{
    const list=order(name)
    assert.equal(list.length,data[name].length)
    const byId=list.map(({id,code,flipped},i)=>{
      const row=data[name][i]
      assert.equal(row[0],code)
      assert.equal(row.length,name==='C'?4:3)
      assert(row.at(-1).length)
      if(name!=='C')return [id,directions(row[1],flipped)]
      assert(candidates.has(row[1])&&(row[2]==='无'||candidates.has(row[2])))
      return [id,{first:row[1],other:row[2]}]
    })
    return [name,new Map(byId)]
  }))
  const rows=trials.map(t=>{
    const a=lookup.A.get(t.id),b=lookup.B.get(t.id),guess=lookup.C.get(t.id)
    const key=t.control.split('-')[0]
    const outcome=t.kind!=='direct'?null:guess.first===key?'first':guess.other===key?'secondaryOnly':'neither'
    return {id:t.id,kind:t.kind,a,b,...guess,outcome}
  })
  function axis(group){
    return [0,1,2].map(i=>{
      const counts={sameNonzero:0,bothUnclear:0,oneUnclear:0,opposite:0}
      for(const r of group)counts[compareSign(r.a[i],r.b[i])]++
      return counts
    })
  }
  const only=rows.filter(r=>r.kind==='direct')
  const agreement={all:axis(rows),direct:axis(only)}
  const counts={first:0,secondaryOnly:0,neither:0}
  for(const r of only)counts[r.outcome]++
  return {agreement,counts,rows}
}
module.exports={directions,compareSign,score}
if(require.main===module)process.stdout.write(JSON.stringify(score(),null,2)+'\n')
