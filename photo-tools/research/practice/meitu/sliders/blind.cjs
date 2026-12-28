'use strict'
// Internal contact sheets for order-balanced review of public tutorial screenshots.
// Only reads files declared in sources.json. Never include sheet images in the repository.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const sharp=require('sharp')
const db=require('./sources.json')
const {read,intersects}=require('./read.cjs')

function order(code,study=db){
  assert(['A','B','C'].includes(code))
  const rows=study.trials.map(r=>r.id)
  let seed={A:31063,B:42061,C:77833}[code]
  const next=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
  for(let j=rows.length-1;j>0;j--){
    const i=Math.floor(next()*(j+1))
    ;[rows[i],rows[j]]=[rows[j],rows[i]]
  }
  const flips=code==='B'?new Map(order('A',study).map(row=>[row.id,!row.flipped])):null
  return rows.map((id,i)=>({id,flipped:flips?flips.get(id):next()<.5,
     page:1+Math.floor(i/3),row:1+i%3,code:code+String(i+1).padStart(2,'0')}))
}

async function panel(dir,trial,view){
  const name=trial.files[view],f=await read(dir,name)
  assert.equal(f.sha256,db.files[name].sha256)
  const [x0,y0,width,height]=trial.box,[dx,dy]=view?trial.shift:[0,0]
  const patch=Buffer.alloc(width*height*3,104)
  for(let y=0;y<height;y++)for(let x=0;x<width;x++){
    const xx=x+x0,yy=y+y0
    if(intersects(xx,yy,trial.omit))continue
    const j=((yy+dy)*f.w+xx+dx)*3,i=(y*width+x)*3
    patch[i]=f.data[j];patch[i+1]=f.data[j+1];patch[i+2]=f.data[j+2]
  }
  return sharp(patch,{raw:{width,height,channels:3}}).resize({
      width:354,height:266,fit:'contain',background:'#464646',kernel:'lanczos3'
  }).png().toBuffer()
}
async function sheets(dir,out){
  fs.mkdirSync(out,{mode:0o700})
  const runs=['A','B','C'].map(code=>order(code))
  const images=new Map()
  for(const trial of db.trials)images.set(trial.id,[await panel(dir,trial,0),await panel(dir,trial,1)])
  for(const group of runs){
    const destination=path.join(out,group[0].code[0])
    fs.mkdirSync(destination,{mode:0o700})
    for(let i=0;i<group.length;i+=3){
      const cells=[]
      for(const row of group.slice(i,i+3)){
        for(let side=0;side<2;side++){
          cells.push({input:images.get(row.id)[row.flipped?1-side:side],top:(row.row-1)*282,left:side*365})
        }
      }
      await sharp({create:{width:719,height:830,channels:3,background:'#1f1f1f'}})
        .composite(cells).png().toFile(path.join(destination,group[i].page+'.png'))
    }
  }
}

module.exports={order,sheets}
if(require.main===module){
  const [dir,out,...rest]=process.argv.slice(2)
  assert(dir&&out&&!rest.length,'Specify the illustration folder and a new working folder')
  sheets(dir,out).catch(e=>{console.error(e.message);process.exitCode=1})
}
