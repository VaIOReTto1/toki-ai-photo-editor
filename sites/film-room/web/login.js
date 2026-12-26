document.querySelector('form').onsubmit=async e=>{
 e.preventDefault()
 const pin=document.getElementById('pin'),btn=document.getElementById('enter'),warn=document.getElementById('warn')
 btn.disabled=true
 warn.textContent=''
 try{
   const r=await fetch('/api/login',{method:'POST',headers:{'X-Film':'1'},body:pin.value})
   pin.value=''
   if(r.ok)location.replace('/'+location.hash)
   else warn.textContent=r.status===429?'尝试次数过多，请在 30 分钟后重试。':r.status===401?'密码有误，请重新输入。':'暂时无法登录，请稍后重试。'
 }catch{warn.textContent='连接失败，请检查网络。'}
 finally{btn.disabled=false}
}
