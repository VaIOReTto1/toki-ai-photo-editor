// No test assets required. Deterministic RGB pattern with smooth and textured areas.
const sharp=require('sharp')
const assert=require('node:assert/strict')
const mode=process.argv[2]
assert(['original','result','alternative','tiny','wrongsize'].includes(mode))
const width=mode==='wrongsize'?261:256, height=192
const pixels=Buffer.alloc(width*height*3)
const offset=mode==='result'?10:mode==='alternative'?-10:0
for (let y=0;y<height;y++) for(let x=0;x<width;x++){
  const n=(y*width+x)*3
  pixels[n]=24+Math.floor(x*.75)+offset
  pixels[n+1]=22+y+offset
  pixels[n+2]=40+(x*47+y*23)%139+offset
}
sharp(pixels,{raw:{width,height,channels:3}})
  .jpeg({quality:mode==='tiny'?10:93,chromaSubsampling:'4:4:4'})
  .toBuffer().then(bytes=>process.stdout.write(bytes))
