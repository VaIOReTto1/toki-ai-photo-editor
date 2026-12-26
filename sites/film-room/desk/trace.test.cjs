const test=require('node:test')
const assert=require('node:assert/strict')
const sharp=require('sharp')
const {impact,notes}=require('./trace.cjs')
const {render}=require('./proof.cjs')

test('impact measures changed pixels only, including hue-only changes and new extrema',()=>{
  const a=Buffer.from([100,111,9, 3,2,2, 243,244,249, 255,200,11])
  const b=Buffer.from([100,111,9, 5,0,2, 255,246,249, 255,200,11])
  const result=impact(a,b,{width:2,height:2},[.5,.5,0])
  assert.equal(result.percent,50)
  assert.equal(result.changed,2)
  assert.equal(result.lighter,1)
  assert.equal(result.newMaxPixels,1)
  assert.equal(result.newMinPixels,1)
  assert.equal(result.enteredNearWhite,1)
  assert.deepEqual(result.box,[0,0,1,1])
  assert.equal(impact(a,a,{width:2,height:2},[1,0,0]).box,null)
})
test('step purposes are explicit, even for a local-only trial',()=>{
  const base={global:{},reason:'Hold the light',layers:[{range:[0,40,85,110]}]}
  for(const layerNotes of [undefined,[],[' '],['a','b']])assert.throws(()=>notes({...base,layerNotes}))
  assert.deepEqual(notes({...base,layerNotes:['  test shadow  ']}),['Hold the light','test shadow'])
})
test('native trace replay matches a single render and records real overlap, neutral and inactive steps',async()=>{
  const a=Buffer.from([26,37,36, 176,191,179, 169,116,68, 100,73,56])
  const input=await sharp(a,{raw:{width:2,height:2,channels:3}}).png().toBuffer()
  const recipe={reason:'Leave reference neutrals',global:{},layers:[
    {curve:[[0,0],[150,164],[255,253]],range:[0,25,178,222]},
    {hue:[30,15,40],chroma:.65},
    {hue:[294,2,4],balance:[4,0,0]}
  ],layerNotes:['lift mids','hold warm surfaces','look for purple spill']}
  const normal=await render(input,recipe,null,'srgb')
  const {png,trace}=await render(input,recipe,null,'srgb',true)
  assert.deepEqual(png,normal.png)
  assert.equal(trace.steps.length,4)
  assert.equal(trace.steps[0].impact.changed,0)
  assert.equal(trace.steps[3].impact.changed,0)
  assert(trace.steps[2].renderStats.overlap>0)
  for(let i=0;i<4;i++){
    const partial=await render(input,{...recipe,layers:recipe.layers.slice(0,i)},null,'srgb')
    const pixels=await sharp(partial.png).raw().toBuffer()
    assert.equal(trace.steps[i].output,require('node:crypto').createHash('sha256').update(pixels).digest('hex'))
  }
})
