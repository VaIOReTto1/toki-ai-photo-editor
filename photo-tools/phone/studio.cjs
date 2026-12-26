// Offline bridge to Photo Studio. The browser receives RGB bytes and verified ES modules only.
'use strict'
const fs = require('node:fs'), path = require('node:path')
const assert = require('node:assert/strict')
const { createHash } = require('node:crypto')
const lock = require('./studio.lock.json')
const stamp = b => createHash('sha256').update(b).digest('hex')
const root = path.join(__dirname, '.local', 'photostudio')

function verified(name, bytes) {
  assert.ok(Object.hasOwn(lock.files, name) && stamp(bytes) === lock.files[name],
    'Photo Studio source mismatch: '+name)
  return bytes.toString('utf8')
}
function sources() {
  const out = {}
  for (const name of Object.keys(lock.files)) {
    const text = verified(name, fs.readFileSync(path.join(root,name)))
    if (name.endsWith('.js')) out[name] = text
  }
  return out
}
async function install() {
  fs.mkdirSync(root,{recursive:true})
  for (const name of Object.keys(lock.files)) {
    const file = path.join(root,name)
    if (fs.existsSync(file)) {
      verified(name, fs.readFileSync(file))
      continue
    }
    const source = name==='LICENSE' ? name : 'docs/js/'+name
    const url = ['https://raw.githubusercontent.com', lock.repo, lock.commit, source].join('/')
    const response = await fetch(url,{redirect:'error',signal:AbortSignal.timeout(30000)})
    assert.ok(response.ok, name+' '+response.status)
    const b = Buffer.from(await response.arrayBuffer())
    verified(name,b)
    fs.writeFileSync(file,b,{flag:'wx'})
  }
  sources()
  console.log(lock.repo,lock.commit,'verified')
}

// Executed inside a fresh, network-disabled context. No file paths, UI, extensions or library.
async function boot({modules,version}) {
  const urls = {}
  for (const key of ['half','cmaps','shaders','settings','geometry','params','engine']) {
    const source = modules[key+'.js'].replace(/from '\.\/(\w+)\.js'/g, (_,dep) => {
      if (!urls[dep]) throw Error('Unknown dependency')
      return "from '"+urls[dep]+"'"
    })
    urls[key] = URL.createObjectURL(new Blob([source],{type:'text/javascript'}))
  }
  const { Engine } = await import(urls.engine)
  const { toHalf } = await import(urls.half)
  const { defaultSettings, APP_VERSION } = await import(urls.settings)
  const { buildUniforms } = await import(urls.params)
  if (version !== APP_VERSION) throw Error('Incorrect Photo Studio build')
  const engine = new Engine(new OffscreenCanvas(2,2)), gl = engine.gl
  if (!engine.floatRT) throw Error('Missing 16-bit intermediate buffers')
  const table = Uint16Array.from({length:256},(_,i)=>toHalf(i/255))
  let raw, pixels, w, h
  function check() {
    if (engine.lost || gl.isContextLost() || gl.getError() !== gl.NO_ERROR)
      throw Error('WebGL lost or invalid frame')
  }
  check()
  self.studio = {
    begin(width,height) {
      w=width; h=height
      if (w>engine.maxTex || h>engine.maxTex) throw Error('Exceeds texture size, no downscaling')
      pixels=null
      raw = new Uint16Array(w*h*3)
    },
    append(b64,offset) {
      const part = atob(b64)
      for(let i=0;i<part.length;i++) raw[offset+i]=table[part.charCodeAt(i)]
    },
    ready() {
      engine.setSource({w,h,data:raw})
      check()
    },
    render(changes) {
      const s=defaultSettings()
      for (const [field,value] of Object.entries(changes)) {
        const [group,control]=field.split('.')
        if (!Object.hasOwn(s,group) || !Object.hasOwn(s[group],control)) throw Error('Unknown slider')
        s[group][control]=value
      }
      const {u} = buildUniforms(s,{W:w,H:h,encoding:'srgb',kind:'raster'},{noMasks:true})
      const view={w,h,scale:1,offX:0,offY:0,outW:w,outH:h}
      const rgba=engine.renderToArray(u,view,false)
      check()
      pixels=new Uint8Array(w*h*3)
      for(let i=0,j=0;i<rgba.length;i+=4){
        if(rgba[i+3]!==255) throw Error('Invalid opaque pixel')
        pixels[j++]=rgba[i];pixels[j++]=rgba[i+1];pixels[j++]=rgba[i+2]
      }
      return Object.fromEntries(u.filter(([name])=>['uP0','uP1','uP2','uP3','uBrightness','uBlackPoint','uVig'].includes(name))
        .map(([name,,value])=>[name,value]))
    },
    chunk(offset, length) {
      const end=Math.min(pixels.length,offset+length)
      let s=''
      for (let i=offset;i<end;i+=16384) s+=String.fromCharCode(...pixels.subarray(i,Math.min(end,i+16384)))
      return btoa(s)
    }
  }
  return {version,maxTex:engine.maxTex,floatRT:engine.floatRT}
}

async function withStudio(action) {
  const src=sources(),{chromium}=require('playwright')
  const bin=process.env.STUDIO_CHROMIUM || (fs.existsSync('/usr/bin/chromium')?'/usr/bin/chromium':undefined)
  const browser=await chromium.launch({executablePath:bin,headless:true})
  try {
    const page=await browser.newPage({offline:true,serviceWorkers:'block',acceptDownloads:false})
    await page.route('**/*',r=>r.abort())
    const env=await page.evaluate(boot,{modules:src,version:lock.version})
    Object.assign(env,{chromium:browser.version(),source:lock.commit})
    const chunk=512*1024
    async function session(data,w,h) {
      assert.ok(Buffer.isBuffer(data) && Number.isInteger(w) && w>0 && Number.isInteger(h) && h>0 && data.length===w*h*3)
      await page.evaluate(([w,h])=>self.studio.begin(w,h),[w,h])
      for(let i=0;i<data.length;i+=chunk) {
        await page.evaluate(([b,j])=>self.studio.append(b,j),[data.subarray(i,i+chunk).toString('base64'),i])
      }
      await page.evaluate(()=>self.studio.ready())
      return async settings=>{
        const effective=await page.evaluate(s=>self.studio.render(s),settings)
        const rgb=Buffer.alloc(data.length)
        for(let i=0;i<rgb.length;i+=chunk) {
          const b=Buffer.from(await page.evaluate(([i,n])=>self.studio.chunk(i,n),[i,chunk]),'base64')
          assert.equal(b.length,Math.min(chunk,rgb.length-i))
          b.copy(rgb,i)
        }
        return {rgb,effective}
      }
    }
    return await action({session,env})
  } finally { await browser.close() }
}

module.exports={withStudio,stamp,lock,sources}
if (require.main===module) {
  if(process.argv[2]!=='install') throw Error('Use studio.cjs install')
  install().catch(e=>{console.error(e.message);process.exitCode=1})
}
