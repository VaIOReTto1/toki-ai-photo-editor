'use strict'
// Review aids for a human editor. Never add or change a field in the single paste block.
// Evidence is historical, tied to an observed sign, sometimes also to earlier operations.
const {normalize,keys}=require('./meitu.cjs')
const evidence=require('./meitu-evidence.json')
function inspectEvidence(values){
  const q=normalize(values)
  return keys.filter(k=>q[k]).map(name=>{
    const value=q[name],sign=Math.sign(value)
    const [tier,...refs]=evidence[(sign>0?'+':'-')+name]
    return {name,value,sign,tier,refs}
  })
}
function check(q,name){
  if(!Object.hasOwn(q,name)||!q[name])throw new Error('需要已选择的非零项')
}
// Always start from the same input, keeping the other proposed fields fixed. Half is
// for an ablation check, not a recommendation, perceptual midpoint or device reading.
function intensityPlan(values,name){
  const q=normalize(values)
  check(q,name)
  const v=q[name],half=Math.sign(v)*Math.round(Math.abs(v)/2)
  return [...new Set([0,half,v])].map(level=>({...q,[name]:level}))
}
function pairPlan(values,a,b){
  const q=normalize(values)
  check(q,a);check(q,b)
  if(a===b)throw Error('请比较两个不同控件')
  return {neither:{...q,[a]:0,[b]:0},onlyA:{...q,[b]:0},onlyB:{...q,[a]:0},both:{...q}}
}
// A cross at two strengths can miss a reversal. Evaluate intermediate strengths on
// both axes as well, without inferring anything about device results or render order.
function strengthGrid(values,a,b){
  const {both}=pairPlan(values,a,b)
  const levels=k=>intensityPlan(both,k).map(q=>q[k])
  const x=levels(a),y=levels(b)
  return x.flatMap(u=>y.map(v=>({...both,[a]:u,[b]:v})))
}
function reviewEvidence(values){
  const cues=inspectEvidence(values)
  if(!cues.length)return []
  const result=['方向与力度复核　以下是编辑检查点，不表示已经实测。起点相同，其他项保持拟稿值。等数字和画面都稳定，回同一档复看。相邻刻度若不易判断，先核对较弱档是否已达到目标。']
  for(const {name,tier,refs} of cues){
    const range=intensityPlan(values,name).map(x=>x[name]>0?'+'+x[name]:String(x[name])).join(' / ')
    const limited=tier!=='同项截图或停留'
    const note=limited?'　此方向依据有限，先比较留零。':'　查前序操作与目标颜色，不能按旧刻度换算。'
    result.push(name+'　'+range+'　'+tier+(refs.length?'（'+refs[0]+'）':'')+note)
  }
  if(cues.length>1)result.push('优先查互相影响最大的两项。分别对照两项都关、只开甲、只开乙、同时开启。没有四种状态就记录先后变化，别声称叠加能放大或抵消。')
  return result
}
module.exports={inspectEvidence,intensityPlan,pairPlan,strengthGrid,reviewEvidence}
