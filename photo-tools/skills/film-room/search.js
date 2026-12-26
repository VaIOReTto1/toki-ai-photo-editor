// Shared by the local command line and the single-file guide.
function prepare(rows) {
  const norm=s=>s.normalize('NFKC').toLowerCase()
  const items=rows.map(r=>({r,head:norm(r.title+' '+r.keys),body:norm(r.note+' '+r.parts.flat().join(' '))}))
  const byId=new Map(rows.map(r=>[norm(r.id),r]))
  return function search(input,group=''){
    const query=norm(input).trim().split(/[\s,、。!?，]+/u).filter(Boolean)
    if(query.length && query.every(t=>/^[a-z]\d{2,4}$/.test(t))) {
      return [...new Set(query)].map(t=>byId.get(t)).filter(r=>r&&(!group||group===r.group))
    }
    const terms=new Set()
    for(const word of query){
      terms.add(word)
      if(/^[\u3400-\u9fff]{3,}$/.test(word)){
        for(let i=1;i<word.length;i++) terms.add(word.slice(i-1,i+1))
      }
    }
    // Rare material names should outrank a common setting such as 室内.
    const weights=new Map([...terms].map(t=>{
      const n=items.filter(x=>x.head.includes(t)).length
      return [t,(t.length>2?2:1)*(n?1+1/Math.sqrt(n):1)]
    }))
    const matches=[]
    for(const {r,head,body} of items){
      if(group&&r.group!==group)continue
      let score=0
      for(const t of terms){
        const weight=weights.get(t)
        if(t===norm(r.id))score+=1000
        else if(head.includes(t))score+=weight*6
        else if(body.includes(t))score+=weight
      }
      if(terms.size&&!score)continue
      if(terms.size)score*=({'判断卡':1.7,'实拍对照':1.25,'技能':1.18}[r.group]||1)
      matches.push({r,score})
    }
    return matches.sort((a,b)=>b.score-a.score).map(m=>m.r)
  }
}
if(typeof module!=='undefined')module.exports=prepare
