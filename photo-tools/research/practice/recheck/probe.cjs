// Three manually located samples in the same coordinate system in all four versions.
// Note that the optional professional example is visible during this retrospective pass.
const assert = require('node:assert/strict')
const {referenceWindows} = require('../../../../sites/film-room/desk/relations.cjs')
const roles = ['target','reference','protect']
const fields = ['meanY','redMinusBlue','greenResidual','channelSpan','sourceBandGap','neighborStep','any255','any0']
function measure(width,height,points,images) {
  assert.equal(points.length,3)
  const boxes = Object.fromEntries(roles.map((role,i)=>{
    const {label,x,y} = points[i]
    assert(label && [x,y].every(v=>Number.isInteger(v) && v>=0 && v<=100))
    return [role,{label,rect:[Math.max(x-3,0),Math.max(y-3,0),Math.min(x+3,100),Math.min(y+3,100)].map(v=>v/100)}]
  }))
  const m = referenceWindows({data:images.O,info:{width,height},weights:[0.2126,0.7152,0.0722]},boxes)
  const versions = Object.fromEntries(['O','P','Q','C'].map(name=>{
    const read = name==='O'?m.source:m.read(images[name])
    return [name,roles.map(k=>Object.fromEntries(fields.map(field=>[field,read[k][field]])))]
  }))
  return {points:points.map((p,j)=>({...p,n:m.definition[j].count})),versions}
}
module.exports = {measure}
