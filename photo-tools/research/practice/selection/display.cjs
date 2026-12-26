// Show a maximum of six questions on a neutral canvas. No images written by this module.
const assert=require('node:assert/strict')
const sharp=require('sharp')
const {hash}=require('../blind/replay.cjs')
const {createHash}=require('node:crypto')
sharp.concurrency(1)
function layout(lines,columns,solo) {
  const size=solo?330:268
  const span=solo?3:2
  const left=(i,j)=>i%span*((size+3)*columns+12)+j*(size+3)
  const top=i=>Math.floor(i/span)*(size+25)+20
  return {size,left,top,width:span*((size+3)*columns+12),height:Math.ceil(lines/span)*(size+25)}
}
function readTile(raw,width,x,y,w,h) {
  const d=createHash('sha256')
  for(let k=0;k<h;k++){
    const p=((y+k)*width+x)*3
    d.update(raw.subarray(p,p+w*3))
  }
  return d.digest('hex')
}
async function render(questions) {
  const surfaces=[],titles=[],proof=[]
  assert(questions.length>=1&&questions.length<=6)
  const columns=questions[0].length
  const {size,left,top,width,height}=layout(questions.length,columns,columns===1)
  for(const [i,cards]of questions.entries()){
    assert.equal(cards.length,columns)
    const items=[]
    for(const [j,{bytes,raw,title}]of cards.entries()){
      assert(!/[<>&]/.test(title))
      const x=left(i,j),y=top(i)
      const rgb=await sharp(bytes,{raw}).resize(size,size,{fit:'contain',background:'#282828'})
        .removeAlpha().raw().toBuffer()
      assert.equal(rgb.length,size*size*3)
      surfaces.push({input:rgb,raw:{width:size,height:size,channels:3},left:x,top:y})
      titles.push('<text x="'+(x+4)+'" y="'+(y-4)+'">'+title+'</text>')
      items.push({title,pixels:hash(bytes),tile:hash(rgb)})
    }
    proof.push(items)
  }
  const svg='<svg width="'+width+'" height="'+height+'"><g fill="#ffffff" font-family="DejaVu Sans" font-size="16">'+titles.join('')+'</g></svg>'
  surfaces.push({input:Buffer.from(svg),left:0,top:0})
  const png=await sharp({create:{width,height,channels:3,background:'#161616'}}).composite(surfaces).png({compressionLevel:2}).toBuffer()
  const back=await sharp(png).removeAlpha().raw().toBuffer()
  assert.equal(back.length,width*height*3)
  for(const [i,row]of proof.entries()){
    for(const [j,c]of row.entries()){
      assert.equal(readTile(back,width,left(i,j),top(i),size,size),c.tile)
    }
  }
  return {png,audit:{width,height,sha:hash(png),proof}}
}
module.exports={render,layout,readTile}
