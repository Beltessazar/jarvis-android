from pathlib import Path

root = Path("jarvis-android-native/app/src/main")
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")

# Alpha 1.1: remove an accidental literal "\\n" text node and reliably finish onboarding.
patch = r"""
<style id="jarvis-alpha11-fixes">
#jarvis-alpha11-finish{display:none!important}
</style>
<script id="jarvis-alpha11-fixes">
(function(){
  function cleanLiteralNewline(){
    try{
      const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
      const remove=[];let n;
      while((n=walker.nextNode())) if((n.nodeValue||"").trim()==="\\\\n") remove.push(n);
      remove.forEach(n=>n.parentNode&&n.parentNode.removeChild(n));
    }catch(_){}
  }
  function finishSetup(){
    try{
      const profile=JSON.parse(localStorage.getItem("jarvis_profile_v1")||"{}");
      profile.done=true;
      profile.config=Object.assign({},profile.config||{},{configurado:true,tem_chave:true});
      localStorage.setItem("jarvis_profile_v1",JSON.stringify(profile));
    }catch(_){}
    try{
      if(window.JARVIS_CONFIG){
        window.JARVIS_CONFIG.precisaConfigurar=false;
        window.JARVIS_CONFIG.primeiraVez=false;
        window.JARVIS_CONFIG.config=Object.assign({},window.JARVIS_CONFIG.config||{},{configurado:true,tem_chave:true});
      }
    }catch(_){}
    try{
      if(window.AndroidJarvis&&window.AndroidJarvis.invoke)
        window.AndroidJarvis.invoke("concluir_configuracao","[]");
    }catch(_){}
    const selectors=[".assist-overlay",".assistente",".assist-cartao",".wizard-config",".onboarding",".configuracao-inicial","#assistente","#assistente-inicial","#configuracao-inicial"];
    selectors.forEach(sel=>document.querySelectorAll(sel).forEach(el=>{
      if(el.querySelector&&el.querySelector("button")) {
        el.style.setProperty("display","none","important");
        el.style.setProperty("visibility","hidden","important");
        el.setAttribute("aria-hidden","true");
      }
    }));
    document.body.classList.remove("configurando","jarvis-intro-active","jarvis-setup-pending");
    try{if(window.jarvis&&window.jarvis.setState)window.jarvis.setState("listening")}catch(_){}
    cleanLiteralNewline();
  }
  document.addEventListener("click",function(e){
    const b=e.target&&e.target.closest?e.target.closest("button,[role=button]"):null;
    if(!b)return;
    const t=(b.innerText||b.textContent||"").replace(/\\s+/g," ").trim().toLowerCase();
    if(t.includes("começar a usar")||t.includes("comecar a usar")){
      setTimeout(finishSetup,80);
      setTimeout(finishSetup,350);
      setTimeout(finishSetup,900);
    }
  },true);
  cleanLiteralNewline();
  const observer=new MutationObserver(cleanLiteralNewline);
  if(document.body)observer.observe(document.body,{childList:true,subtree:true});
})();
</script>
"""
if 'id="jarvis-alpha11-fixes"' not in h:
    h = h.replace("</body>", patch + "\n</body>")
htmlp.write_text(h, encoding="utf-8")
