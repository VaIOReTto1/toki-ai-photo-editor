'use strict'
// Paired-screenshot study only. No image is generated, altered or sent anywhere.
const assert=require('node:assert/strict')
const {read,anchors,agreement,intersects}=require('./read.cjs')
const study=require('./sources.json')
const round=(x,d=1)=>Math.round(x*10**d)/10**d
const median=values=>values.sort((a,b)=>a-b)[values.length>>1]
function quantiles(points,key){
  const a=points.map(p=>p[key]).sort((a,b)=>a-b)
  return [.1,.5,.9].map(q=>round(a[Math.floor(q*a.length)]))
}
function medianOf(points,key){return round(median(points.map(p=>p[key])))}
function meanOf(points,key){return round(points.reduce((a,p)=>a+p[key],0)/points.length,2)}

function sample(f,x,y){
  const i=y*f.w+x
  const r=f.data[3*i],g=f.data[3*i+1],b=f.data[3*i+2],l=f.y[i]
  const detail=d=>(Math.abs(2*l-f.y[i-d]-f.y[i+d])+
                    Math.abs(2*l-f.y[i-d*f.w]-f.y[i+d*f.w]))/4
  return {l,span:Math.max(r,g,b)-Math.min(r,g,b),rb:r-b,gm:g-(r+b)/2,yb:(r+g)/2-b,
          fine:detail(1),wide:detail(6)}
}
function* coordinates(row,box,step){
  assert(Number.isInteger(step)&&step>0)
  const [x0,y0,w,h]=box
  const pad=7
  for(let y=y0+pad;y<y0+h-pad;y+=step)for(let x=x0+pad;x<x0+w-pad;x+=step){
    if(!intersects(x,y,row.omit))yield [x,y]
  }
}
function collect(a,b,row,box,step){
  const [x0,y0,w,h]=box,[dx,dy]=row.shift
  assert(x0>=0&&x0+w<=a.w&&y0>=0&&y0+h<=a.h)
  assert(x0+dx>=0&&x0+w+dx<=b.w&&y0+dy>=0&&y0+h+dy<=b.h)
  const points=[]
  for(const [x,y] of coordinates(row,box,step)){
    const u=sample(a,x,y),v=sample(b,x+dx,y+dy),j=(y+dy)*b.w+x+dx
    points.push({before:u.l,after:v.l,y:v.l-u.l,c0:u.span,c1:v.span,
      span:v.span-u.span,rb:v.rb-u.rb,gm:v.gm-u.gm,yb:v.yb-u.yb,
      fine0:u.fine,fine1:v.fine,wide0:u.wide,wide1:v.wide,
      left:b.y[j-1]-u.l,right:b.y[j+1]-u.l,top:b.y[j-b.w]-u.l,bottom:b.y[j+b.w]-u.l})
  }
  return points
}

function summarize(points,full=false){
  if(points.length<16)return {n:points.length}
  const deltas=['y','left','right','top','bottom'].map(k=>medianOf(points,k))
  const item={
    n:points.length,levels:['before','after','c0','c1'].map(k=>medianOf(points,k)),
    change:['y','span','rb','gm','yb'].map(k=>medianOf(points,k)),
    shiftY:[Math.min(...deltas),Math.max(...deltas)],
    detail:['fine0','fine1','wide0','wide1'].map(k=>meanOf(points,k))
  }
  if(full){
    item.y10_50_90=['before','after','y'].map(k=>quantiles(points,k))
    // Fixed source bins allow a dark patch to stay in the dark group after brightening.
    item.tones=[0,64,128,192].map(low=>{
      const q=points.filter(p=>p.before>=low&&p.before<low+64)
      return [q.length,...(q.length>=40?[medianOf(q,'y'),medianOf(q,'span')]:[])]
    })
  }
  return item
}

function measure(a,b,row){
  const [dx,dy]=row.shift
  const refs=anchors(a,row,4)
  assert(refs.length>=100,'Insufficient geometry for '+row.id)
  const match=agreement(refs,b,dx,dy)
  const shifted=Math.max(...[[3,0],[-3,0],[0,3],[0,-3]].map(([x,y])=>agreement(refs,b,dx+x,dy+y)))
  assert(match>=.85&&match>shifted,'Alignment failed for '+row.id)
  const grid=summarize(collect(a,b,row,row.box,4),true)
  const zones=Object.fromEntries(Object.entries(row.patches).map(([k,box])=>
    [k,summarize(collect(a,b,row,box,2))]))
  return {id:row.id,alignment:[round(match,4),round(shifted,4)],grid,zones}
}

async function measureAll(folder,db=study){
  const rows=[]
  for(const trial of db.trials){
    const frames=[]
    for(const name of trial.files){
      const f=await read(folder,name)
      assert.equal(f.sha256,db.files[name].sha256,'Illustration changed: '+name)
      assert.deepEqual([f.w,f.h],db.files[name].size)
      frames.push(f)
    }
    rows.push(measure(...frames,trial))
  }
  return rows
}

module.exports={collect,coordinates,summarize,measure,measureAll}
if(require.main===module){
  const [folder,...rest]=process.argv.slice(2)
  assert(folder&&!rest.length,'Specify a local folder containing the original tutorial illustrations')
  measureAll(folder).then(rows=>{
    process.stdout.write('[\n'+rows.map(r=>'  '+JSON.stringify(r)).join(',\n')+'\n]\n')
  }).catch(e=>{console.error(e.message);process.exitCode=1})
}
