// Audit previously rendered primary judging boards, without reconstructing or changing images.
const fs=require('node:fs')
const path=require('node:path')
const {createHash}=require('node:crypto')
const sharp=require('sharp')
const assert=require('node:assert/strict')
const hash=data=>createHash('sha256').update(data).digest('hex')
const samePairs=arr=>[[0,1],[0,2],[1,2]].filter(([a,b])=>arr[a]===arr[b]).map(([a,b])=>'OAB'[a]+'OAB'[b])
async function checkBoards(panels,open){
  const seen=new Map(), identity=new Map(),equal=[],collisions=[]
  const group=new Set()
  let count=0
  for(const frame of panels){
    const bytes=open(frame)
    assert.equal(hash(bytes),frame.sha)
    const {data,info}=await sharp(bytes).removeAlpha().raw().toBuffer({resolveWithObject:true})
    assert.deepEqual([info.width,info.height,info.channels],[1560,834,3])
    assert.equal(frame.images.length,6)
    for(const [n,entry]of frame.images.entries()){
      assert.equal(entry.n,6*(frame.page-1)+n+1)
      const slot={round:frame.round,session:frame.session,n:entry.n}
      const address=JSON.stringify(slot)
      assert(!group.has(address))
      group.add(address)
      assert.equal(entry.order.length,3)
      const display=entry.order.map((key,col)=>{
        const left=n%2*780+col*258,top=Math.floor(n/2)*278+19
        const dig=createHash('sha256')
        for(let j=0;j<256;j++){
          const p=((top+j)*info.width+left)*3
          dig.update(data.subarray(p,p+256*3))
        }
        const rgb=dig.digest('hex')
        if(seen.has(key))assert.equal(seen.get(key),rgb,'One source appears with different display pixels')
        seen.set(key,rgb)
        if(!identity.has(rgb))identity.set(rgb,new Set())
        identity.get(rgb).add(key)
        count++
        return rgb
      })
      const native=samePairs(entry.order),shown=samePairs(display)
      if(shown.length)equal.push({...slot,native,shown})
      if(shown.length>native.length)collisions.push(slot)
    }
  }
  assert([...seen.keys()].length>0)
  return {panels:panels.length,triples:group.size,tiles:count,distinctNative:seen.size,distinctRendered:identity.size,
    ambiguousRendered:[...identity.values()].filter(v=>v.size>1).length,equal,collisions}
}
module.exports={checkBoards}
if(require.main===module){
  const [, ,source,folder]=process.argv
  assert(['blind','relight'].includes(source)&&folder,'Expected blind or relight and a board folder')
  const panels=require('./'+source+'/entries/panels.json')
  const read=({round,session,page})=>fs.readFileSync(path.join(folder,[round,session,page].join('-')+'.png'))
  checkBoards(panels,read).then(result=>console.log(JSON.stringify(result,null,2)))
}
