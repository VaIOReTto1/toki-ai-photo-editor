const $=id=>document.getElementById(id)
const svg=id=>'<svg><use href="#'+id+'"/></svg>'
for(let i=0;i<54;i++){
  const x=i<25?i*13:620+(i-25)*6
  const y=i<25?174+x*.31:256-(x-620)*.68
  $('trees').insertAdjacentHTML('beforeend','<use href="#cedar" transform="translate('+x+' '+(y+18*Math.sin(i*29))+') scale('+(1.15+.38*Math.cos(i*12.9))+')"/>')
}
const fmt=n=>n>=1048576?(n/1048576).toFixed(2)+' MiB':(n/1024).toFixed(1)+' KiB'
const make=(tag,parent,cls,txt)=>{
  const el=document.createElement(tag)
  if(cls)el.className=cls
  if(txt!=null)el.textContent=txt
  parent.append(el)
  return el
}
function link(parent,href,label){
  const a=make('a',parent)
  a.innerHTML=svg('down')+label
  a.href=href
  a.download=''
}
const photoNumber=m=>'#'+String(m.number).padStart(2,'0')
function caption(parent,m){
  const line=make('div',parent,'caption')
  make('span',line,'photo-number',photoNumber(m))
  make('b',line,'name',m.name).title=m.name
}
let output=false, photos=[],busy=false
const viewer=make('dialog',document.body,'viewer')
viewer.setAttribute('aria-label','照片对比')
const controls=make('div',viewer,'tools')
const viewerNumber=make('span',controls,'photo-number')
const originalBtn=make('button',controls,'','原图')
const resultBtn=make('button',controls,'','成片')
const zoomBtn=make('button',controls,'','放大')
const closeBtn=make('button',controls,'','关闭')
const stage=make('div',viewer,'stage')
let opened=null
function switchImage(index){
  if(!stage.querySelector('[data-side="'+index+'"]'))return
  stage.querySelectorAll('img').forEach(img=>img.style.visibility=Number(img.dataset.side)===index?'visible':'hidden')
  ;[originalBtn,resultBtn].forEach((btn,i)=>btn.setAttribute('aria-pressed',String(i===index)))
}
function populateViewer(pair){
  stage.replaceChildren()
  pair.querySelectorAll('.shot img').forEach(img=>stage.append(img.cloneNode()))
  originalBtn.hidden=!stage.querySelector('[data-side="0"]')
  resultBtn.hidden=!stage.querySelector('[data-side="1"]')
}
function enlarge(pair,index){
  opened=pair
  viewerNumber.textContent=pair.dataset.number
  viewer.setAttribute('aria-label',pair.dataset.number+' 照片对比')
  populateViewer(pair)
  switchImage(index)
  zoomBtn.textContent='放大'
  stage.classList.remove('zoomed')
  viewer.showModal()
  for(const btn of pair.querySelectorAll('.shot'))btn.expand?.()
}
originalBtn.onclick=()=>switchImage(0)
resultBtn.onclick=()=>switchImage(1)
closeBtn.onclick=()=>viewer.close()
zoomBtn.onclick=()=>{
  const large=stage.classList.toggle('zoomed')
  zoomBtn.textContent=large?'还原':'放大'
  stage.scrollLeft=(stage.scrollWidth-stage.clientWidth)/2
  stage.scrollTop=(stage.scrollHeight-stage.clientHeight)/2
}
viewer.onkeydown=e=>{
  if(e.key==='ArrowLeft')switchImage(0)
  if(e.key==='ArrowRight'&&!resultBtn.hidden)switchImage(1)
}
viewer.onclose=()=>{opened=null;stage.replaceChildren();reload()}
const activeURLs=new Set()
let pageLoads=new AbortController()
const loader=new IntersectionObserver(changes=>{
  for(const {target,isIntersecting} of changes){
    if(!isIntersecting||!target.isConnected)continue
    loader.unobserve(target)
    target.loadPhotos()
  }
},{rootMargin:'550px'})
function cleanupPairs(){
  if(viewer.open)viewer.close()
  pageLoads.abort()
  pageLoads=new AbortController()
  loader.takeRecords()
  loader.disconnect()
  activeURLs.forEach(url=>URL.revokeObjectURL(url))
  activeURLs.clear()
}
const appleMobile=/iPad|iPhone|iPod/i.test(navigator.userAgent)||
  (/Macintosh/i.test(navigator.userAgent)&&navigator.maxTouchPoints>1)
const fullFiles=new WeakMap()
function photoFile(blob,file){
  const type={jpg:'image/jpeg',jpeg:'image/jpeg',png:'image/png',webp:'image/webp',avif:'image/avif'}[file.ext.toLowerCase()]
  if(!type||blob.size!==file.size)return null
  return new File([blob],file.name,{type})
}
function canShareImage(file){
  try{return !!(file&&navigator.share&&navigator.canShare?.({files:[file]}))}
  catch{return false}
}
const resultPath=(m,route)=>'/'+route+'/'+m.id
function addSaveAction(side,slot,m){
  const save=make('button',side,'save-camera','保存到相册')
  const hint=make('div',side,'save-hint','在系统菜单中选「存储图像」')
  hint.setAttribute('role','status')
  const unsupported='当前浏览器无法保存到相册，请用 Safari 打开后重试。'
  save.onclick=async()=>{
    const image=fullFiles.get(slot)
    if(!image&&navigator.share&&navigator.canShare){
      // A slow network request can consume iOS user activation. Share on a fresh tap.
      save.disabled=true
      save.textContent='正在准备成片…'
      try{
        const r=await fetch(resultPath(m,'photo'),{cache:'no-store'})
        if(!r.ok)throw Error()
        const file=photoFile(await r.blob(),m.result)
        if(!slot.isConnected)return
        if(!canShareImage(file)){hint.textContent=unsupported;return}
        fullFiles.set(slot,file)
        hint.textContent='已准备好，请再点一次保存。'
      }catch{hint.textContent='加载失败，请刷新后重试。'}
      finally{save.disabled=false;save.textContent='保存到相册'}
      return
    }
    if(!canShareImage(image)){hint.textContent=unsupported;return}
    try{
      await navigator.share({files:[image]})
      hint.textContent='在系统菜单中选「存储图像」'
    }catch(e){
      hint.textContent=e.name==='AbortError'?'在系统菜单中选「存储图像」':'未能打开系统分享菜单，请重试。'
    }
  }
}

async function loadSide(m,edited,slot,full=false,fallback=false){
  const file=edited?m.result:m
  const ext=file.ext.toLowerCase()
  const type={jpg:'jpeg',jpeg:'jpeg',png:'png',avif:'avif',webp:'webp',heic:'heic',heif:'heif',tiff:'tiff',tif:'tiff'}[ext]
  const canPreview=file.thumb
  const small=!full&&canPreview&&!fallback
  const source=edited?resultPath(m,'download'):'/source/'+m.id
  const thumb=edited?resultPath(m,'after'):'/thumb/'+m.id
  const img=new Image()
  img.alt=(edited?'成片 · ':'原图 · ')+file.name
  let objectURL
  try{
    if(small)img.src=thumb
    else{
      if(!type)throw Error()
      const response=await fetch(source,{cache:'no-store',signal:pageLoads.signal})
      if(!response.ok)throw Error()
      const blob=await response.blob()
      if(!slot.isConnected)return
      if(edited&&appleMobile&&typeof File!=='undefined'){
        const image=photoFile(blob,file)
        if(image)fullFiles.set(slot,image)
      }
      objectURL=URL.createObjectURL(blob.slice(0,blob.size,'image/'+type))
      img.src=objectURL
    }
    await img.decode()
  }catch{
    if(objectURL)URL.revokeObjectURL(objectURL)
    if(!slot.isConnected)return
    if(small&&type)return loadSide(m,edited,slot,false,true)
    if(!full)slot.textContent='暂时无法预览'
    return
  }
  if(!slot.isConnected){if(objectURL)URL.revokeObjectURL(objectURL);return}
  if(objectURL)activeURLs.add(objectURL)
  const pair=slot.closest('.pair')
  if(!edited||!pair.style.getPropertyValue('--ratio'))pair.style.setProperty('--ratio',img.naturalWidth+'/'+img.naturalHeight)
  img.dataset.side=String(Number(edited))
  slot.replaceChildren(img)
  slot.disabled=false
  slot.onclick=()=>enlarge(pair,Number(edited))
  if(small&&type&&!fallback)slot.expand=()=>{
    slot.expand=null
    loadSide(m,edited,slot,true)
  }
  if(opened===pair){
    const selected=resultBtn.getAttribute('aria-pressed')==='true'?1:0
    const x=stage.scrollLeft,y=stage.scrollTop
    populateViewer(pair)
    switchImage(selected)
    stage.scrollTo(x,y)
    slot.expand?.()
  }
}
function workStatus(m){
  if(m.phase==='planning')return '正在构思'
  if(m.phase==='review')return '正在五审'
  if(m.phase==='editing')return '正在修图'
  if(m.phase==='queued')return '已排队，等待主对话处理'
  return m.result?'已完成':'待处理'
}
function comparison(grid,m){
  const block=make('article',grid,'compare')
  const head=make('div',block,'compare-head')
  caption(head,m)
  if(m.phase)make('small',head,'',workStatus(m))
  if(m.expires)make('small',head,'','到期 '+new Date((m.expires+28800)*1000).toISOString().slice(5,16).replace('T',' ')+' 北京时间')
  const pair=make('div',block,'pair')
  pair.dataset.number=photoNumber(m)
  const slots=[]
  for(const edited of [false,true]){
    const side=make('div',pair,'side')
    const file=edited?m.result:m
    const title=make('div',side,'side-title')
    const label=edited?(file?'成片':'尚未发布'):'原图'
    make('b',title,'',label)
    if(file)make('span',title,'',fmt(file.size))
    const slot=make('button',side,'shot',file?'载入中…':workStatus(m))
    slot.disabled=true
    slot.setAttribute('aria-label','放大查看'+photoNumber(m)+' '+label+' '+m.name)
    if(file){
      slots.push([m,edited,slot])
      if(edited){
        if(appleMobile)addSaveAction(side,slot,m)
        else link(side,resultPath(m,'download'),'下载成片')
      }
    }
  }
  pair.loadPhotos=()=>Promise.all(slots.map(args=>loadSide(...args)))
  loader.observe(pair)
}
const pageSize=10
let page=1
function pageOf(rows,requested){
  const sorted=[...rows].sort((a,b)=>b.group.localeCompare(a.group)||a.number-b.number)
  const pages=Math.max(1,Math.ceil(sorted.length/pageSize))
  const current=Math.max(1,Math.min(pages,requested))
  const start=(current-1)*pageSize
  return {current,pages,visible:sorted.slice(start,start+pageSize)}
}
function pager(box,pages){
  if(pages<=1)return
  const wrap=make('div',box,'pager')
  wrap.setAttribute('role','navigation')
  wrap.setAttribute('aria-label','照片翻页')
  function step(label,target){
    const b=make('button',wrap,'',label)
    b.disabled=target<1||target>pages
    b.onclick=()=>{location.hash=(output?'results':'upload')+'/'+target}
  }
  step('上一页',page-1)
  const select=make('select',wrap)
  select.setAttribute('aria-label','选择页码')
  for(let i=1;i<=pages;i++){
    const opt=make('option',select,'','第 '+i+' / '+pages+' 页')
    opt.value=String(i)
  }
  select.value=String(page)
  select.onchange=()=>{location.hash=(output?'results':'upload')+'/'+select.value}
  step('下一页',page+1)
}
function render(){
  const count=photos.filter(m=>m.result).length
  $('dot').hidden=output||!count
  $('total').textContent=output?count+' / '+photos.length+' 张已完成':photos.length+' 张'
  const box=$('records')
  cleanupPairs()
  box.replaceChildren()
  if(!photos.length){
    const el=make('div',box,'empty')
    el.innerHTML=svg('pic')
    make('b',el,'',output?'暂时没有成片':'还没有上传照片')
    make('p',el,'',output?'照片会在原对话中逐张审核，发布后在这里查看。':'上传成功后，照片会按日期和小时自动归档。')
    return
  }
  const {current,pages,visible}=pageOf(photos,page)
  if(current!==page){
    page=current
    history.replaceState(null,'','#'+(output?'results':'upload')+'/'+page)
  }
  pager(box,pages)
  const groups=new Map(),totals=new Map()
  for(const p of photos){
    if(!totals.has(p.group))totals.set(p.group,{size:0,count:0,ready:0})
    const t=totals.get(p.group)
    t.count++
    t.size+=p.size
    if(p.result)t.ready++
  }
  for(const p of visible){
    if(!groups.has(p.group))groups.set(p.group,[])
    groups.get(p.group).push(p)
  }
  for(const [g,items] of [...groups].sort(([a],[b])=>b.localeCompare(a))){
    const batch=make('section',box,'batch')
    const row=make('div',batch,'row')
    make('b',row,'',g.slice(0,10)+' · '+g.slice(-2)+':00')
    const t=totals.get(g)
    make('small',row,'','整批 '+(output?t.ready+'/'+t.count+' 已修':t.count+' 张 · '+fmt(t.size)))
    if(output&&t.ready)link(row,'/zip/'+g,'整批下载')
    const grid=make('div',batch,output?'pairs':'grid')
    for(const m of items){
      if(output){comparison(grid,m);continue}
      const f=m
      const el=make('div',grid,'photo'),frame=make('div',el,'frame')
      if(m.thumb){
        const img=make('img',frame)
        img.alt=f.name
        img.loading='lazy'
        img.src='/thumb/'+m.id
      }else frame.textContent=m.ext.toUpperCase()
      caption(el,m)
      if(m.phase)make('div',el,'size',workStatus(m))
      make('div',el,'size',fmt(f.size)+(f.dims?' · '+f.dims.join(' × '):''))
      if(m.expires)make('div',el,'size','到期 '+new Date((m.expires+28800)*1000).toISOString().slice(5,19).replace('T',' ')+' 北京时间')
    }
  }
  pager(box,pages)
}
async function api(url,body){
  const res=await fetch(url,body?{method:'POST',body,headers:{'X-Film':'1','Content-Type':'application/octet-stream'}}:{cache:'no-store'})
  if(res.status===401){location.reload();throw Error('请重新输入密码')}
  if(!res.headers.get('content-type')?.includes('application/json'))throw Error('连接异常，请刷新或重新登录')
  const data=await res.json()
  if(!res.ok){
    const err=Error(data.error||'服务器暂不可用')
    err.stop=res.status===400
    throw err
  }
  return data
}
let expiryTimer,clockOffset=0
function pruneExpired(){
 clearTimeout(expiryTimer)
 const now=Date.now()+clockOffset
 const valid=photos.filter(m=>m.expires*1000>now)
 if(valid.length!==photos.length){
   photos=valid
   render()
 }
 if(photos.length)expiryTimer=setTimeout(pruneExpired,Math.max(1,Math.min(...photos.map(m=>m.expires))*1000-now))
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden){pruneExpired();reload()}})
let requestId=0
async function reload(){
  const current=++requestId
  $('refresh').disabled=true
  try{
    const r=await api('/api/list')
    if(current!==requestId||viewer.open)return
    if(JSON.stringify(photos)!==JSON.stringify(r.photos)||!$('records').firstChild){
      photos=r.photos
      render()
    }
    clockOffset=(r.serverTime||Date.now())-Date.now()
    pruneExpired()
    $('notice').textContent=''
  }catch(e){if(current===requestId)$('notice').textContent='未能读取记录，请刷新重试'}
  finally{if(current===requestId)$('refresh').disabled=false}
}
async function tab(){
  const [view,num]=location.hash.split('/')
  output=view==='#results'
  page=/^[1-9]\d*$/.test(num)?Number(num):1
  $('in').classList.toggle('active',!output)
  $('out').classList.toggle('active',output)
  $('mark').textContent='FILM ROOM   /   0'+(output?'2':'1')
  document.querySelector('h1').textContent=output?'获取成片':'上传原图'
  $('lead').textContent=output?'左侧原图，右侧成片。逐张五审，通过一张就发布一张。':'上传后自动排队，请在原对话中通知我。由我逐张修图、五审并发布。'
  $('choose').innerHTML=output?svg('cycle')+'刷新成片':svg('up')+'选择照片'
  $('hint').textContent=output?'可单张保存，也可以按批次打包下载。':'或拖放至此 · JPG、HEIC、PNG、RAW 等 · 单张 ≤ 200 MiB'
  document.querySelector('h2').textContent=output?'成片记录':'上传记录'
  $('queue').hidden=output||!$('queue').firstChild
  render()
  if(num&&photos.length){$('bar').scrollIntoView({block:'start'});return}
  await reload()
  if(num&&!photos.length)return
  if(num&&!viewer.open&&location.hash===view+'/'+num)$('bar').scrollIntoView({block:'start'})
}
$('in').onclick=()=>location.hash='upload'
$('out').onclick=()=>location.hash='results'
window.onhashchange=tab
$('refresh').onclick=reload
$('choose').onclick=()=>output?reload():$('files').click()
$('files').onchange=e=>{upload([...e.target.files]);e.target.value=''}
window.addEventListener('dragover',e=>{e.preventDefault();if(!output)$('hero').classList.add('over')})
window.addEventListener('dragleave',()=> $('hero').classList.remove('over'))
window.addEventListener('drop',e=>{
  e.preventDefault()
  $('hero').classList.remove('over')
  if(!output)upload([...e.dataTransfer.files])
})
window.addEventListener('beforeunload',e=>{if(busy){e.preventDefault();e.returnValue=true}})
async function post(url,body,label){
  for(let i=0;;i++){
    try{return await api(url,body)}
    catch(e){
      if(e.stop||i>=3)throw e
      label.textContent='连接重试 '+(i+1)+'/3'
      await new Promise(r=>setTimeout(r,900*2**i))
    }
  }
}
async function sha(file){
  if(!crypto.subtle)throw Error('请用 HTTPS 打开')
  const hash=await crypto.subtle.digest('SHA-256',await file.arrayBuffer())
  return Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('')
}
// Keep the whole-file hash and photo decoding from multiplying peak memory on mobile.
function serial(){
  let tail=Promise.resolve()
  return task=>{
    const result=tail.then(task)
    tail=result.catch(()=>{})
    return result
  }
}
const prepare=serial()
const lanes=3
async function upload(files,retryGroup){
  if(!files.length||busy)return
  busy=true
  $('choose').disabled=true
  const box=$('queue')
  box.hidden=output
  box.replaceChildren()
  const title=make('b',box,'queue-title','正在准备，请保持页面打开')
  title.setAttribute('aria-live','polite')
  const jobs=files.map(file=>{
    const row=make('div',box,'progress')
    const name=make('span',row,'',file.name)
    name.title=file.name
    const bar=make('progress',row)
    bar.max=file.size||1
    bar.value=0
    bar.setAttribute('aria-label',file.name)
    const label=make('em',row,'','排队中')
    return {file,name,bar,label}
  })
  let group=retryGroup, next=0,active=0,saved=0,failed=0
  const byHash=new Map()
  function status(){
    title.textContent='已保存 '+saved+' / '+jobs.length+' 张 · '+active+' 张处理中'+(failed?' · '+failed+' 张失败':'')+' · 请保持页面打开'
  }
  async function transfer({file,bar,label},hash){
    let state=await post('/api/start',JSON.stringify({group,name:file.name,size:file.size,sha:hash}),label)
    const uid=state.id,dup=!!state.done
    while(!state.done){
      const off=state.offset,end=Math.min(file.size,off+8388608)
      if(off>=file.size)throw Error('校验未完成，请重试')
      bar.value=off
      label.textContent='上传 '+Math.floor(off/file.size*100)+'%'
      const piece=file.slice(off,end)
      state=await post('/api/chunk/'+uid+'/'+off+'/'+await sha(piece),piece,label)
      if(!state.done&&state.offset<=off)throw Error('上传中断，请重试')
    }
    bar.value=file.size
    if(!dup){
      label.textContent='分析光线'
      await prepare(()=>preview(file,uid))
    }
    return {number:state.number,dup}
  }
  async function lane(){
    while(next<jobs.length){
      const job=jobs[next++]
      const {file,name,bar,label}=job
      active++
      status()
      try{
        if(!file.size||file.size>200*1024**2)throw Error('请选择 200 MiB 以内的照片')
        label.textContent='读取中'
        const hash=await prepare(()=>sha(file))
        const shared=byHash.has(hash)
        if(!shared)byHash.set(hash,transfer(job,hash))
        else label.textContent='核对重复项'
        const result=await byHash.get(hash)
        if(result.number)name.textContent=photoNumber(result)+' · '+file.name
        bar.value=file.size
        label.textContent=shared||result.dup?'同批已存在':'已校验'
        job.saved=true
        saved++
      }catch(e){
        failed++
        label.className='error'
        label.textContent=e.message
      }finally{
        active--
        status()
      }
    }
  }
  try{
    group=group||(await api('/api/hour')).group
    await Promise.all(Array.from({length:Math.min(lanes,jobs.length)},lane))
    title.textContent=group+' 时 · '+saved+' / '+jobs.length+' 张已保存'+(failed?' · '+failed+' 张失败':'，新照片已排队，请在原对话中通知我。')
  }catch(e){
    title.textContent='连接失败，请稍后重试'
  }finally{
    busy=false
    $('choose').disabled=false
    const retry=jobs.filter(job=>!job.saved).map(job=>job.file)
    if(retry.length)make('button',box,'error','重试未成功的照片').onclick=()=>upload(retry,group)
    await reload()
  }
}
$('logout').onclick=async()=>{await api('/api/logout','1');location.replace('/')}
window.onpageshow=e=>{if(e.persisted)location.reload()}
async function preview(file,uid){
 try{
  const img=await createImageBitmap(file,{resizeWidth:1024,resizeQuality:"high"})
  const c=document.createElement('canvas')
  const scale=Math.min(1,1400/img.height)
  c.width=Math.max(1,Math.round(img.width*scale));c.height=Math.max(1,Math.round(img.height*scale))
  c.getContext('2d').drawImage(img,0,0,c.width,c.height)
  img.close()
  let thumb=await new Promise(r=>c.toBlob(r,'image/jpeg',.93))
  if(thumb?.size>=1048576)thumb=await new Promise(r=>c.toBlob(r,'image/jpeg',.81))
  if(!thumb||thumb.size>=1048576)return
  await api('/api/preview/'+uid,thumb)
 }catch{}
}
tab()
// Check lightweight queue state while waiting. Keep an open comparison intact.
function sameQueue(rows,jobs){
 const pending=new Map(rows.filter(m=>m.phase).map(m=>[m.id,m.phase]))
 return pending.size===jobs.length&&jobs.every(j=>pending.get(j.id)===j.phase)
}
async function pollRoom(){
 try{
  if(document.hidden||viewer.open||$('refresh').disabled)return
  if(!photos.some(m=>m.phase))return await reload()
  const {jobs}=await api('/api/progress')
  if(!sameQueue(photos,jobs))await reload()
 }catch{await reload()}
 finally{setTimeout(pollRoom,photos.some(m=>m.phase)?5000:30000)}
}
setTimeout(pollRoom,5000)
