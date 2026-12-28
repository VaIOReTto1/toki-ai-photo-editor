'use strict'
// Post hoc sensitivity analysis. No inference of app algorithms or user preferences.
const assert=require('node:assert/strict')
const {read}=require('./read.cjs')
const {coordinates}=require('./measure.cjs')
const {linearByte}=require('../../../../phone/meitu-bands.cjs')
const manifest=require('./sources.json')

const two=x=>Math.round(100*x)/100
const median=a=>two(a.sort((a,b)=>a-b)[a.length>>1])

// See https://www.w3.org/TR/css-color-4/#color-conversion-code
// Compose sRGB D65 -> Bradford D50 -> white-normalized XYZ in one matrix.
const e=6/29
const f=t=>t>e**3?Math.cbrt(t):t/(3*e*e)+4/29
function lightChroma(data,index=0){
  const r=linearByte(data[index]),g=linearByte(data[index+1]),b=linearByte(data[index+2])
  const x=f(.45221165824248*r+.39941225394293*g+.14837608781459*b)
  const y=f(.22249317711057*r+.71688701309448*g+.06061980979495*b)
  const z=f(.01687534092139*r+.11765941425612*g+.86546524482249*b)
  // Report unadapted sRGB relative luminance as well, in points of reference white.
  return [116*y-16,Math.hypot(500*(x-y),200*(y-z)),100*(.2126*r+.7152*g+.0722*b)]
}

function labStats(a,b,t,box,step){
  const [dx,dy]=t.shift,light=[],chroma=[],relative=[]
  for(const [x,y] of coordinates(t,box,step)){
    const [l,c,v]=lightChroma(a.data,3*(x+a.w*y))
    const [ll,cc,vv]=lightChroma(b.data,3*(x+dx+b.w*(y+dy)))
    light.push(ll-l)
    chroma.push(cc-c)
    relative.push(vv-v)
  }
  assert(light.length>=16)
  return [light.length,median(light),median(chroma),median(relative)]
}

// Re-read the paper motif on all four offsets of the two-pixel grid.
function detailByOffset(a,b,t,box){
  const [dx,dy]=t.shift
  const sums=Array.from({length:4},()=>[0,0,0])
  function wide(frame,x,y){
    const p=x+frame.w*y
    const d=k=>Math.abs(2*frame.y[p]-frame.y[p-k]-frame.y[p+k])
    return (d(6)+d(6*frame.w))/4
  }
  for(const [x,y] of coordinates(t,box,1)){
    const group=sums[(y%2)*2+x%2]
    group[0]++
    group[1]+=wide(a,x,y)
    group[2]+=wide(b,x+dx,y+dy)
  }
  return sums.map(([n,u,v])=>{
    assert(n>=16)
    return [n,two(u/n),two(v/n)]
  })
}

async function review(folder){
  const rows=[]
  for(const trial of manifest.trials){
    const [a,b]=await Promise.all(trial.files.map(async name=>{
      const frame=await read(folder,name)
      assert.equal(frame.sha256,manifest.files[name].sha256)
      return frame
    }))
    const grid=labStats(a,b,trial,trial.box,4)
    const zones=Object.fromEntries(Object.entries(trial.patches).map(([name,box])=>
      [name,labStats(a,b,trial,box,2)]))
    const row={id:trial.id,grid,zones}
    if(['desk','nullDesk'].includes(trial.id)){
      row.paper=detailByOffset(a,b,trial,trial.patches['纸面花纹'])
    }
    rows.push(row)
  }
  return rows
}

module.exports={lightChroma,labStats,detailByOffset,review}

if(require.main===module){
  const [folder,...rest]=process.argv.slice(2)
  assert(folder&&!rest.length,'Specify a local copy of the tutorial illustrations')
  review(folder).then(rows=>process.stdout.write('[\n'+rows.map(row=>'  '+JSON.stringify(row)).join(',\n')+'\n]\n'))
    .catch(e=>{console.error(e.message);process.exitCode=1})
}
