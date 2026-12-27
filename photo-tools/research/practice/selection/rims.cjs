'use strict'
// Post hoc diagnostic only, measuring already frozen attempts. Never used in selection.
// Detect source pixels belonging to an all-white 2x2 square. Follow that same
// boundary on the chosen base and its real local trial, without changing either.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {hash,replay}=require('../blind/replay.cjs')
const file=n=>path.join(__dirname,n+'.jsonl')
const rows=n=>fs.readFileSync(file(n),'utf8').trim().split('\n').map(s=>JSON.parse(s))
const white=(b,i)=>b[3*i]===255&&b[3*i+1]===255&&b[3*i+2]===255
const y=(b,i)=>2126*b[3*i]+7152*b[3*i+1]+722*b[3*i+2]
function rim(input,base,trial,w,h){
  for(const a of [input,base,trial])assert.equal(a.length,w*h*3)
  const marked=new Uint8Array(w*h)
  for(let j=1;j<h;j++)for(let i=j*w+1;i<(j+1)*w;i++){
    if(white(input,i)&&white(input,i-1)&&white(input,i-w)&&white(input,i-w-1)){
      marked[i]=marked[i-1]=marked[i-w]=marked[i-w-1]=1
    }
  }
  const r={core:0,whiteOnBase:0,edges:0,affected:0,staysWhite:0,fixedCoreDarkerNeighbor:0,
    larger:0,smaller:0,equal:0,before:0,after:0}
  for(let i=0;i<marked.length;i++)if(marked[i]){
    r.core++
    if(white(base,i))r.whiteOnBase++
    function pair(j){
      if(white(input,j))return
      const b=y(base,i)-y(base,j)
      if(b<=0)return
      r.edges++
      const center=y(trial,i)-y(base,i),next=y(trial,j)-y(base,j)
      if(!center&&!next)return
      r.affected++
      if(white(base,i)&&white(trial,i))r.staysWhite++
      if(!center&&next<0)r.fixedCoreDarkerNeighbor++
      const d=center-next
      r.before+=b
      r.after+=b+d
      if(d>0)r.larger++
      else if(d<0)r.smaller++
      else r.equal++
    }
    if(i%w)pair(i-1)
    if(i%w<w-1)pair(i+1)
    if(i>=w)pair(i-w)
    if(i<(h-1)*w)pair(i+w)
  }
  return r
}

function facts(read){
  const local=rows('local'),records=[]
  const author=new Map()
  for(let k=1;k<=25;k++)for(const o of rows('authors/'+String(k).padStart(2,'0')))author.set(o.id,o)
  for(const q of local){
    if(!q.attempt)continue
    const {id,base,pick,attempt}=q
    const {width,height,source,options}=author.get(id)
    const data=read(id),raw={width,height,channels:3}
    assert.equal(hash(data),source)
    const before=replay(data,raw,options[base].recipe).pixels
    const after=replay(data,raw,attempt.recipe).pixels
    assert.equal(hash(before),options[base].pixels)
    assert.equal(hash(after),attempt.pixels)
    const t=rim(data,before,after,width,height)
    records.push({id,base,pick,...t})
  }
  return records
}
function checkText(){
  const tried=rows('local').filter(q=>q.attempt),report=rows('rims')
  const sizes=new Map()
  for(let k=1;k<=25;k++)for(const o of rows('authors/'+String(k).padStart(2,'0')))sizes.set(o.id,o.width*o.height)
  assert.equal(report.length,tried.length)
  for(const [i,r] of report.entries()){
    const q=tried[i]
    for(const k of ['id','base','pick'])assert.equal(r[k],q[k])
    for(const [k,v] of Object.entries(r))if(!['id','base','pick'].includes(k))assert(Number.isSafeInteger(v))
    assert.ok(0<=r.whiteOnBase&&r.whiteOnBase<=r.core&&r.core<=sizes.get(q.id))
    assert.ok(0<=r.affected&&r.affected<=r.edges&&r.edges<=4*r.core)
    assert.ok(0<=r.staysWhite&&r.staysWhite<=r.affected)
    assert.ok(0<=r.fixedCoreDarkerNeighbor&&r.fixedCoreDarkerNeighbor<=r.larger)
    assert.ok(Math.min(r.larger,r.smaller,r.equal)>=0)
    assert.equal(r.larger+r.smaller+r.equal,r.affected)
    assert.ok(r.before>=r.affected&&Math.max(r.before,Math.abs(r.after))<=2550000*r.affected)
    if(!r.smaller)assert.ok(r.after>=r.before+r.larger)
    if(!r.larger)assert.ok(r.before>=r.after+r.smaller)
    if(!q.changes.changed)assert.equal(r.affected,0)
  }
  return report
}
module.exports={rim,facts,checkText}
if(require.main===module){
  const saved=checkText()
  assert(process.argv.length<=3)
  if(process.argv[2]){
    const dir=fs.realpathSync(process.argv[2])
    assert.deepEqual(facts(id=>{
      const f=path.join(dir,id+'.rgb')
      const stat=fs.lstatSync(f)
      assert(stat.isFile()&&stat.size<=147456)
      return fs.readFileSync(f)
    }),saved)
  }
  console.log('Rim observations verified from',process.argv[2]?'the supplied arrays':'text','for',saved.length,'local attempts')
}
