'use strict'
// Recheck local tutorial screenshots, without writing files.
const assert=require('node:assert/strict')
const {measureAll}=require('../../sliders/measure.cjs')
const {read}=require('../../sliders/read.cjs')
const db=require('./autumn-data.json')

async function verify(folder) {
  assert(folder,'Usage: node check-autumn.cjs FOLDER_WITH_LISTED_FILES')
  const summary=await measureAll(folder,db)
  assert.deepEqual(summary,require('./autumn-stats.json'))
  const full=[]
  for (const row of db.trials){
    assert.deepEqual(row.omit,[])
    assert.deepEqual(row.shift,[0,0])
    const [a,b]=await Promise.all(row.files.map(name=>read(folder,name)))
    const [left,top,w,h]=row.box
    let changed=0,max_abs=0
    for(let y=top;y<top+h;y++)for(let x=left;x<left+w;x++){
      let peak=0
      for(let c=0;c<3;c++)peak=Math.max(peak,Math.abs(a.data[3*(y*a.w+x)+c]-b.data[3*(y*b.w+x)+c]))
      if(peak>0)changed++
      max_abs=Math.max(max_abs,peak)
    }
    full.push({id:row.id,files:row.files,box:row.box,n:w*h,changed,max_abs})
  }
  assert.deepEqual(full,require('./autumn-full.json'))
  return full.map(({id,changed})=>[id,changed])
}
module.exports={verify}
if(require.main===module)verify(process.argv[2]).then(console.log).catch(error=>{console.error(error);process.exitCode=1})
