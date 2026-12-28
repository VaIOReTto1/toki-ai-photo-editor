'use strict'
// Test the existing proxy on colour samples from documented single-control examples.
// Spatial effects cannot be represented by an unordered strip of colours.
const assert=require('node:assert/strict')
const {preview,profiles}=require('../../../../phone/meitu-preview.cjs')
const {read}=require('./read.cjs')
const {coordinates}=require('./measure.cjs')
const manifest=require('./sources.json')
const round=n=>Math.round(n*10)/10
const names=Object.keys(profiles)
const omitted=new Set(['智能补光','对比度','锐化','暗角'])
function eligible(db){
  const rows=db.trials.filter(r=>r.kind==='direct'&&!omitted.has(r.control))
  return rows.map(r=>{
    const m=/^0 → ([+−]\d+)$/.exec(r.setting)
    assert(m,'Need two legible values: '+r.id)
    return {...r,value:Number(m[1].replace('−','-'))}
  })
}
function terms(buffer,i){
  const r=buffer[i],g=buffer[i+1],b=buffer[i+2]
  return [.2126*r+.7152*g+.0722*b,Math.max(r,g,b)-Math.min(r,g,b),r-b,g-(r+b)/2]
}
function diffs(a,b,absolute=false){
  assert(a.length>0&&a.length===b.length&&a.length%3===0)
  const columns=Array.from({length:4},()=>new Float64Array(a.length/3))
  for(let i=0;i<a.length;i+=3){
    const u=terms(a,i),v=terms(b,i)
    for(let j=0;j<columns.length;j++){
      const d=v[j]-u[j]
      columns[j][i/3]=absolute?Math.abs(d):d
    }
  }
  return columns.map(col=>round(col.sort()[col.length>>1]))
}
function compare(a,b,row,box,step){
  const [dx,dy]=row.shift
  const start=[],end=[]
  for(const [x,y] of coordinates(row,box,step)){
    const i=3*(y*a.w+x),j=3*((y+dy)*b.w+x+dx)
    for(let k=0;k<3;k++){
      start.push(a.data[i+k])
      end.push(b.data[j+k])
    }
  }
  const values={ [row.control]:row.value }
  const first=Buffer.from(start),last=Buffer.from(end)
  const raw={width:first.length/3,height:1,channels:3}
  assert(raw.width>=16)
  const observed=diffs(first,last)
  const models=Object.fromEntries(names.map(profile=>{
    const simulated=preview(first,raw,values,profile)
    return [profile,{change:diffs(first,simulated),error:diffs(last,simulated,true)}]
  }))
  const outside=observed.map((v,i)=>{
    const group=names.map(name=>models[name].change[i])
    return round(Math.max(0,v-Math.max(...group),Math.min(...group)-v))
  })
  return {n:raw.width,observed,models,outside}
}
async function run(folder,db=manifest){
  const results=[]
  for(const row of eligible(db)){
    const [a,b]=await Promise.all(row.files.map(async name=>{
      const f=await read(folder,name)
      assert.equal(f.sha256,db.files[name].sha256,'Illustration changed: '+name)
      assert.deepEqual([f.w,f.h],db.files[name].size)
      return f
    }))
    const grid=compare(a,b,row,row.box,4)
    const zones=Object.fromEntries(Object.entries(row.patches).map(([k,box])=>[k,compare(a,b,row,box,2)]))
    results.push({id:row.id,grid,zones})
  }
  return results
}
module.exports={diffs,compare,eligible,run}
if(require.main===module){
  const [folder,...rest]=process.argv.slice(2)
  assert(folder&&!rest.length,'Supply a local copy of the tutorial illustrations')
  run(folder).then(rows=>process.stdout.write('[\n'+rows.map(r=>'  '+JSON.stringify(r)).join(',\n')+'\n]\n'))
    .catch(e=>{console.error(e.message);process.exitCode=1})
}
