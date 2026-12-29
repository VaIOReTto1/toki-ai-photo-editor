'use strict'
// Falsification tests for an offline response model, never predictions for the mobile app.
// The only images used are local, ungraded files with hashes from the existing research ledger.
const assert=require('node:assert/strict')
const fs=require('node:fs'), path=require('node:path')
const {keys,normalize}=require('../../../../phone/meitu.cjs')
const {preview,profiles}=require('../../../../phone/meitu-preview.cjs')
const no=['颗粒','色散','锐化','清晰度','暗角']
const levels=[10,30,60]
const couples=[
  ['亮度','曝光'],['亮度','暗部'],['光感','曝光'],['高光','暗部',-1,1],
  ['暗部','褪色'],['对比度','褪色'],['对比度','暗部',-1,1],['智能补光','亮度'],
  ['弱光','逆光'],['逆光','暗部'],['自然光','光感'],['氛围','饱和度'],['氛围','暗部'],
  ['亮度','饱和度'],['色温','色调分离-高光-黄色'],['色温','色调分离-阴影-蓝色',-1,1],
  ['色温','HSL-饱和度-蓝色',-1,1],['饱和度','HSL-饱和度-蓝色'],
  ['饱和度','HSL-饱和度-绿色',-1,1],['饱和度','HSL-明度-橙色',-1,1],
  ['HSL-色相-黄色','HSL-饱和度-黄色',-1,-1],
  ['HSL-饱和度-蓝色','HSL-明度-蓝色',1,-1],
  ['色调分离-阴影-蓝色','HSL-饱和度-蓝色'],
  ['高光','色温',-1,1],['色温','色调',1,1],
  ['对比度','氛围',-1,1],['亮度','对比度',1,-1],['对比度','高光',-1,-1],
  ['亮度','对比度',-1,1],['HSL-饱和度-红色','HSL-饱和度-橙色',1,-1],
  ['HSL-饱和度-蓝色','HSL-明度-蓝色'],['光感','暗部',-1,1],['弱光','暗部'],
  ['自然光','逆光'],['高光','亮度',-1,1],['氛围','曝光',-1,1],['暗部','色调分离-阴影-蓝色']
]
function signs(name) {
  assert(keys.includes(name)&&!no.includes(name))
  try {normalize({[name]:-1});return [-1,1]} catch(e){if(e instanceof RangeError)return [1];throw e}
}
const single=keys.filter(k=>!no.includes(k)).flatMap(k=>signs(k).map(s=>[k,s]))
const k=7,n=k*k,per=3*n
function sample(root){
  const {table,loadCache,lines,pad}=require('../stock.cjs')
  const rows=table(), inputs=Buffer.alloc(rows.length*per*3)
  const cells=new Map()
  const groups={全部:[]}
  assert.equal(new Set(rows.map(t=>t.pixels)).size,rows.length)
  assert.equal(new Set(rows.map(t=>t.grid)).size,rows.length)
  rows.forEach((r,index)=>{
    if(!cells.has(r.cell))cells.set(r.cell,lines('authors/'+pad(r.cell)))
    const rec=cells.get(r.cell).find(a=>a.id===r.id)
    const f=loadCache(root,r)
    const {height,width}=f.raw
    assert(rec&&rec.height===height&&rec.width===width&&rec.boxes.length===3)
    groups.全部.push(index)
    const bucket=(groups[r.pool]??=[])
    bucket.push(index)
    for(const [j,[x0,y0,x1,y1]] of rec.boxes.entries()){
      assert(x0>=0&&y0>=0&&x0<x1&&y0<y1&&x1<=100&&y1<=100)
      for(let y=0;y<k;y++)for(let x=0;x<k;x++){
        const ix=Math.floor(width*(x0+(x1-x0)*(x+.5)/k)/100)
        const iy=Math.floor(height*(y0+(y1-y0)*(y+.5)/k)/100)
        const p=3*(iy*width+ix), dest=3*(index*per+j*n+y*k+x)
        f.bytes.copy(inputs,dest,p,p+3)
      }
    }
  })
  return {rows,inputs,raw:{width:per,height:rows.length,channels:3},groups}
}
const round=z=>Math.round(z*100)/100+0
const quant=(a,p=.5)=>a.toSorted((a,b)=>a-b)[Math.floor((a.length-1)*p)]
function singles(o,b) {
  const out=[]
  for(let i=0;i<o.length;i+=per*3){
    const change=[]
    for(let j=0;j<3;j++){
      let diff=0,y=0,c=0
      const base=i+j*n*3
      for(let l=base;l<base+n*3;l+=3){
        const r=b[l]-o[l],g=b[l+1]-o[l+1],blue=b[l+2]-o[l+2]
        diff+=(Math.abs(r)+Math.abs(g)+Math.abs(blue))/3
        y+=.2126*r+.7152*g+.0722*blue
        c+=Math.max(b[l],b[l+1],b[l+2])-Math.min(b[l],b[l+1],b[l+2])
             -Math.max(o[l],o[l+1],o[l+2])+Math.min(o[l],o[l+1],o[l+2])
      }
      change.push([diff/n,y/n,c/n])
    }
    const [a,r,p]=change
    out.push([a[0],r[0],p[0],a[1],p[1],a[2],p[2]])
  }
  return out
}
function paired(o,a,b,ab){
  const rows=[]
  for(let i=0;i<o.length;i+=3*per){
    const v=[]
    for(let j=0;j<3;j++){
      let residual=0,dist=0,ma=0,mb=0,increment=0
      const base=i+3*n*j
      for(let t=base;t<base+3*n;t++) {
        residual+=Math.abs(ab[t]-a[t]-b[t]+o[t])
        dist+=Math.abs(ab[t]-o[t])
        ma+=Math.abs(a[t]-o[t])
        mb+=Math.abs(b[t]-o[t])
        increment+=Math.abs(ab[t]-a[t])
      }
      const d=3*n
      v.push([residual/d,dist/d,ma/d,mb/d,(increment-mb)/d])
    }
    const [x,r,y]=v
    rows.push([x[0],y[0],x[1],y[1],x[4],y[4],x[1]-Math.max(x[2],x[3]),r[1]])
  }
  return rows
}

function aggregate(data,members){
  const a=members.map(i=>data[i])
  const med=a[0].map((_,j)=>round(quant(a.map(t=>t[j]))))
  const summary=a[0].length===7
    ?[a.filter(r=>r[2]>r[0]+1).length,round(quant(a.map(t=>t[2]),.9))]
    :[round(quant(a.map(t=>t[1]),.9)),a.filter(r=>r[3]>r[2]+1).length,
      a.filter(r=>r[4]>1).length,a.filter(r=>r[4]<-1).length]
  return med.concat(summary)
}
function measure(root){
  const {inputs:o,raw,groups}=sample(root)
  const members=groups.全部
  const byPool=Object.keys(groups).slice(1)
  const counts=byPool.map(k=>[k,groups[k].length])
  const strengths={levels,profiles:Object.keys(profiles),pools:counts,conditions:[]}
  const joint={levels,profiles:Object.keys(profiles),pools:counts,conditions:[]}
  for(const [h,profile] of Object.keys(profiles).entries()){
    const saved=new Map()
    const pairTerms=new Set(couples.flatMap(([a,b,x=1,y=1])=>[a+x,b+y]))
    single.forEach(([key,sign],m)=>{
      if(h===0)strengths.conditions[m]={name:key,sign,all:[],mid:[]}
      const item=strengths.conditions[m]
      const list=[]
      for(const level of levels){
        const v=sign*level
        const out=preview(o,raw,{[key]:v},profile)
        if(pairTerms.has(key+sign))saved.set(key+v,out)
        const data=singles(o,out)
        list.push(aggregate(data,members))
        if(profile==='base'&&level===30)item.mid=byPool.map(k=>aggregate(data,groups[k]))
      }
      item.all.push(list)
    })
    couples.forEach(([a,b,x=1,y=1],m)=>{
      if(h===0)joint.conditions[m]={a,b,x,y,all:[],mid:[]}
      const item=joint.conditions[m]
      assert.notEqual(a,b)
      const grid=[]
      for(const v of levels)for(const z of levels){
        const i=x*v,j=y*z
        const A=saved.get(a+i),B=saved.get(b+j)
        assert(Buffer.isBuffer(A)&&Buffer.isBuffer(B))
        const AB=preview(o,raw,{[a]:i,[b]:j},profile)
        const data=paired(o,A,B,AB)
        grid.push(aggregate(data,members))
        if(profile==='base'&&v===30&&z===30)item.mid=byPool.map(k=>aggregate(data,groups[k]))
      }
      item.all.push(grid)
    })
  }
  return {strengths,joint}
}
module.exports={signs,single,levels,couples,no,singles,paired,aggregate,sample,measure}
if(require.main===module){
  const [root,mode]=process.argv.slice(2)
  assert(root&&['--check','--print'].includes(mode),'Usage: node sensitivity.cjs LICENSED_RESEARCH_ROOT --check|--print')
  const values=measure(root)
  if(mode==='--print')process.stdout.write(JSON.stringify(values)+'\n')
  else for(const [name,grid] of Object.entries(values)){
    assert.deepEqual(grid,JSON.parse(fs.readFileSync(path.join(__dirname,name+'.json'),'utf8')))
    console.log(name,grid.conditions.length,'rows match')
  }
}
