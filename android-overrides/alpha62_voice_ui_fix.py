from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
main = root / "java/com/jarvis/android/MainActivity.kt"
k = main.read_text(encoding="utf-8")

# Gemini TTS quota errors must never break the voice turn. After HTTP 429,
# temporarily bypass cloud TTS and use Android's already configured local TTS.
a = k.find(" private fun speakGemini(text:String){")
b = k.find("\n private fun speak(s:String){", a)
if a < 0 or b < 0:
    raise SystemExit("Não localizei speakGemini/speak em MainActivity.kt.")
region = k[a:b]

cooldown = '''  if(System.currentTimeMillis() < prefs.getLong("gemini_tts_retry_after",0L)){\n   runOnUiThread{speak(text)}\n   return\n  }\n'''
if 'gemini_tts_retry_after' not in region:
    marker = '  val voice=prefs.getString("gemini_voice","Charon")?:"Charon"\n'
    if marker not in region:
        raise SystemExit("Não localizei a seleção de voz Gemini.")
    region = region.replace(marker, marker + cooldown, 1)

catch_pattern = r'}catch\(e:Exception\)\{\s*val message=.*?\n\s*\}'
catch_replacement = r'''}catch(e:Exception){
    val detail=e.message?: "Falha ao gerar voz Gemini."
    val quota=detail.contains("429") || detail.contains("quota",ignoreCase=true) || detail.contains("RESOURCE_EXHAUSTED",ignoreCase=true)
    if(quota) prefs.edit().putLong("gemini_tts_retry_after",System.currentTimeMillis()+15L*60L*1000L).apply()
    runOnUiThread{
     if(quota){
      if(!prefs.getBoolean("gemini_tts_quota_notice",false)){
       prefs.edit().putBoolean("gemini_tts_quota_notice",true).apply()
       web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema','A cota temporária da voz Gemini foi atingida. O Jarvis continuará falando pela voz do aparelho.')",null)
      }
     }else{
      web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema','Voz Gemini indisponível no momento. Usando a voz do aparelho.')",null)
     }
     speak(text)
    }
   }'''
region2, n = re.subn(catch_pattern, catch_replacement, region, count=1, flags=re.S)
if n != 1:
    raise SystemExit("Não consegui substituir o tratamento de erro final do Gemini TTS.")
region = region2
k = k[:a] + region + k[b:]
main.write_text(k, encoding="utf-8")

# Remove the visible literal backslash-n artifact from the WebView text tree,
# including nodes inserted after page load by delayed scripts/components.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
if 'id="jarvis-alpha62-clean-text-artifacts"' not in h:
    patch = r'''
<style id="jarvis-alpha62-clean-text-artifacts">
#jarvis-newline-artifact { display:none!important; }
</style>
<script id="jarvis-alpha62-clean-text-artifacts">
(function(){
  const clean=()=>{
    try{
      const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
      const remove=[];let node;
      while((node=walker.nextNode())){
        const value=(node.nodeValue||"").replace(/\u00a0/g," ").trim();
        if(value==="\\n" || value==="\\\\n" || value==="\n" || value==="\r\n") remove.push(node);
      }
      remove.forEach(node=>{if(node.parentNode)node.parentNode.removeChild(node);});
    }catch(_){}
  };
  const start=()=>{
    clean();
    const observer=new MutationObserver(()=>clean());
    if(document.body)observer.observe(document.body,{childList:true,subtree:true,characterData:true});
    window.addEventListener("pageshow",clean);
    window.addEventListener("load",clean);
    setTimeout(clean,100);setTimeout(clean,600);setTimeout(clean,1800);
  };
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start,{once:true});else start();
})();
</script>
'''
    h = h.replace("</body>", patch + "\n</body>", 1)

# A dedicated conversation handle: tap toggles the drawer; dragging upward opens
# and dragging downward closes it. Arrow points up when closed and down when open.
if 'id="jarvis-alpha62-chat-handle"' not in h:
    patch = r'''
<style id="jarvis-alpha62-chat-handle-css">
#jarvis-alpha62-chat-handle{
  display:none;position:fixed;z-index:65;left:50%;transform:translateX(-50%);
  width:54px;height:34px;border:1px solid rgba(54,177,163,.5);
  border-radius:18px;background:rgba(4,23,22,.94);color:#45c5b5;
  box-shadow:0 4px 18px rgba(0,0,0,.32);font:24px/1 sans-serif;
  align-items:center;justify-content:center;padding:0;touch-action:none;
  -webkit-tap-highlight-color:transparent;
}
@media(max-width:700px){
 body[data-hud="true"]:not(.configurando) #jarvis-alpha62-chat-handle{display:flex}
}
body.configurando #jarvis-alpha62-chat-handle{display:none!important}
</style>
<button id="jarvis-alpha62-chat-handle" type="button" aria-label="Abrir conversa" aria-expanded="false">⌃</button>
<script id="jarvis-alpha62-chat-handle">
(function(){
 const body=document.body,handle=document.getElementById("jarvis-alpha62-chat-handle");
 if(!handle)return;
 let startY=0,startX=0,dragged=false;
 const open=()=>body.dataset.mobileDrawer==="left";
 function sync(){
  const expanded=open();
  handle.textContent=expanded?"⌄":"⌃";
  handle.setAttribute("aria-expanded",String(expanded));
  handle.setAttribute("aria-label",expanded?"Fechar conversa":"Abrir conversa");
  if(expanded){
   const panel=document.getElementById("col-esq");
   const rect=panel?panel.getBoundingClientRect():null;
   handle.style.top=Math.max(58,(rect?rect.top:window.innerHeight*.35)-18)+"px";
   handle.style.bottom="auto";
  }else{
   handle.style.top="auto";
   handle.style.bottom="calc(70px + env(safe-area-inset-bottom))";
  }
 }
 function setOpen(value){
  const bar=document.getElementById("mobile-hud-bar");
  const button=bar&&bar.querySelector('[data-mobile-panel="left"]');
  if(value){
   if(body.dataset.hud!=="true")body.dataset.hud="true";
   body.dataset.mobileDrawer="left";
   if(button)button.setAttribute("aria-pressed","true");
  }else{
   if(body.dataset.mobileDrawer)body.removeAttribute("data-mobile-drawer");
   if(button)button.setAttribute("aria-pressed","false");
  }
  sync();
 }
 handle.addEventListener("click",()=>{
  if(dragged){dragged=false;return;}
  setOpen(!open());
 });
 handle.addEventListener("pointerdown",e=>{
  startY=e.clientY;startX=e.clientX;dragged=false;
  try{handle.setPointerCapture(e.pointerId)}catch(_){}
 });
 handle.addEventListener("pointerup",e=>{
  const dy=e.clientY-startY,dx=e.clientX-startX;
  if(Math.abs(dy)>22&&Math.abs(dy)>Math.abs(dx)){
   dragged=true;setOpen(dy<0);
   setTimeout(()=>{dragged=false},260);
  }
 });
 handle.addEventListener("pointercancel",()=>{dragged=false;});
 const panel=document.getElementById("col-esq");
 if(panel){
  panel.addEventListener("touchstart",e=>{
   const t=e.touches&&e.touches[0];if(!t)return;
   const r=panel.getBoundingClientRect();
   if(t.clientY-r.top<42){startY=t.clientY;startX=t.clientX;dragged=false;}
   else startY=0;
  },{passive:true});
  panel.addEventListener("touchend",e=>{
   if(!startY)return;
   const t=e.changedTouches&&e.changedTouches[0];if(!t)return;
   const dy=t.clientY-startY,dx=t.clientX-startX;
   if(Math.abs(dy)>35&&Math.abs(dy)>Math.abs(dx)){setOpen(dy<0);dragged=true;setTimeout(()=>{dragged=false},260);}
   startY=0;
  },{passive:true});
 }
 const observer=new MutationObserver(sync);
 observer.observe(body,{attributes:true,attributeFilter:["data-mobile-drawer","data-hud","class"]});
 window.addEventListener("resize",sync);
 if(window.visualViewport)window.visualViewport.addEventListener("resize",sync);
 if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",sync,{once:true});else sync();
})();
</script>
'''
    h = h.replace("</body>", patch + "\n</body>", 1)

htmlp.write_text(h, encoding="utf-8")
