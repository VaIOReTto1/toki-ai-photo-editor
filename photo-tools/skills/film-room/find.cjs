const rows=require('./catalog.json')
const search=require('./search.js')(rows)
const args=process.argv.slice(2)
const light=args[0]==='光影'?1:args[0]==='美图'&&args[1]==='光影'?2:0
if(light){
  require('../../research/practice/meitu/light-scenes/search.cjs').read(args.slice(light))
  return
}
const luoyang=args[0]==='洛阳'?1:args[0]==='美图'&&args[1]==='洛阳'?2:0
if(luoyang){
  require('../../research/practice/meitu/luoyang/search.cjs').read(args.slice(luoyang))
  return
}
if(args[0]==='美图'||(args[0]==='复盘'&&args.slice(1).some(x=>/^[mxl]\d{3}$/i.test(x.normalize('NFKC'))))){
  try {
    if(args[1]==='--对原片')require('./meitu-original.cjs').read(args.slice(2))
    else require('./meitu-cases.cjs').read(args.slice(1))
  }
  catch(e){console.error('美图复盘资料未通过检查。'+e.message);process.exitCode=1}
  return
}
if(args[0]==='复盘'){
  require('./cases.cjs').read(args.slice(1))
  return
}
if(!args.length){console.log('node find.cjs 美图 --对原片 逆光  或  node find.cjs 美图 亮窗  或  node find.cjs 雨天 站台  或  node find.cjs B05 a4507  或  node find.cjs 复盘 T033 --full');process.exit(0)}
const found=search(args.join(' '))
if(!found.length){console.log('无匹配。可改用光线、材质或编号。查研究题号请用 node find.cjs 复盘 T033。');process.exit(0)}
const specific=args.every(s=>/^[a-z]\d{2,4}$/i.test(s))
const first=found[0]
const show=r=>{
  console.log('\n'+r.id+' · '+r.group+'  '+r.title+'\n'+r.note)
  for(const [k,v] of r.parts)console.log(k+'　'+v)
  for(const [k,v] of r.links)console.log(k+'  '+v)
  if(r.refs.length)console.log('关联　'+r.refs.join('  '))
}
if(specific){found.forEach(show);process.exit(0)}
show(first)
console.log('\n查原例可运行 node find.cjs 加编号')
const related=first.refs.map(i=>rows.find(r=>r.id===i))
for(const r of [...new Set(related.concat(found.slice(1)))].slice(0,7))
  console.log(r.id+' · '+r.group+'  '+r.title)
