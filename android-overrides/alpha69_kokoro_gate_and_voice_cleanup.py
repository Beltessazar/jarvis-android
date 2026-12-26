from pathlib import Path
import re

root=Path("jarvis-android-native/app/src/main")
kt=root/"java/com/jarvis/android/KokoroOfflineTts.kt"
s=kt.read_text(encoding="utf-8")

# Transfer telemetry and retry state. Unknown Content-Length uses a live indeterminate bar.
if "transferState" not in s:
    s=s.replace('import android.content.Context', 'import android.content.Context\nimport org.json.JSONObject')
    s=s.replace('    private val preparing = AtomicBoolean(false)', '''    private val preparing = AtomicBoolean(false)
    @Volatile private var transferState = "idle"
    @Volatile private var transferPercent = -1
    @Volatile private var transferBytes = 0L
    @Volatile private var transferTotal = -1L
    @Volatile private var transferError = ""
    private fun emitState(value:String) {
        transferState=when { value=="extract"->"extract"; value=="ready"->"ready"; value.startsWith("download:")->"download"; value.startsWith("error:")->"error"; else->value }
        if(value.startsWith("download:")) transferPercent=value.substringAfter(":").toIntOrNull()?:-1
        if(value.startsWith("error:")) transferError=value.substringAfter("error:")
        if(value=="ready"){transferPercent=100;transferError=""}
        onState(value)
    }
    fun statusJson()=JSONObject().put("state",transferState).put("progress",transferPercent)
        .put("downloadedBytes",transferBytes).put("totalBytes",transferTotal)
        .put("error",transferError).put("ready",isReady())
    fun retry(){ if(isReady()||preparing.get())return; transferState="idle";transferPercent=-1;transferBytes=0L;transferTotal=-1L;transferError="";prepare() }''')
    s=s.replace('''    fun prepare() {
        if (engine != null || !preparing.compareAndSet(false, true)) return''','''    fun prepare() {
        if (engine != null || transferState=="error" || !preparing.compareAndSet(false, true)) return''')
    for old,new in [('onState("download:0")','emitState("download:0")'),('onState("extract")','emitState("extract")'),('onState("ready")','emitState("ready")'),('onState("error:" + (e.message ?: "Falha ao preparar o Kokoro"))','emitState("error:" + (e.message ?: "Falha ao preparar o Kokoro"))'),('onState("error:" + (e.message ?: "Falha ao reproduzir a voz Kokoro"))','emitState("error:" + (e.message ?: "Falha ao reproduzir a voz Kokoro"))')]:
        s=s.replace(old,new)
    s=s.replace('''            val total = connection.contentLengthLong
            connection.inputStream.use { input ->''','''            val total = connection.contentLengthLong.takeIf { it > 0L }
                ?: connection.getHeaderField("X-Linked-Size")?.toLongOrNull()
                ?: connection.getHeaderField("Content-Range")?.substringAfterLast("/")?.toLongOrNull()
                ?: -1L
            transferTotal=total
            transferBytes=0L
            connection.inputStream.use { input ->''')
    s=s.replace('''                        received += count
                        if (total > 0L) {''','''                        received += count
                        transferBytes=received
                        if (total > 0L) {''')
    s=s.replace('onState("download:$percent")','emitState("download:$percent")')
    s=s.replace('''                val model = findFile(modelDir, "model.onnx") ?: error("model.onnx não encontrado")
                val voices = findFile(modelDir, "voices.bin") ?: error("voices.bin não encontrado")
                val tokens = findFile(modelDir, "tokens.txt") ?: error("tokens.txt não encontrado")''','''                val model = findFile(modelDir, "model.onnx") ?: modelDir.walkTopDown().firstOrNull { it.isFile && it.name.endsWith(".onnx", true) } ?: error("Arquivo ONNX do Kokoro não encontrado")
                val voices = findFile(modelDir, "voices.bin") ?: error("voices.bin não encontrado")
                val tokens = findFile(modelDir, "tokens.txt") ?: error("tokens.txt não encontrado")''')
    s=s.replace('''        if (!hasModel()) error("O pacote Kokoro não contém os arquivos esperados.")''','''        val model=modelDir.walkTopDown().firstOrNull { it.isFile && it.name.endsWith(".onnx",true) && it.length()>=MODEL_BYTES_MIN }
        val voices=findFile(modelDir,"voices.bin")
        val tokens=findFile(modelDir,"tokens.txt")
        if(model==null || voices==null || tokens==null || voices.length()<=1000L || tokens.length()<=1000L) {
            val found=modelDir.walkTopDown().filter { it.isFile && (it.name.endsWith(".onnx",true) || it.name.equals("voices.bin",true) || it.name.equals("tokens.txt",true)) }.take(80).joinToString { it.name + ":" + it.length() }
            error("Arquivos essenciais do Kokoro ausentes ou inválidos. ONNX=" + (model?.length()?:0) + "; voices=" + (voices?.length()?:0) + "; tokens=" + (tokens?.length()?:0) + "; encontrados=" + found)
        }''')
    s=s.replace('if (file.isFile && file.name == name)','if (file.isFile && file.name.equals(name, ignoreCase = true))')
    s=s.replace('if (file.isDirectory && file.name == name)','if (file.isDirectory && file.name.equals(name, ignoreCase = true))')
    kt.write_text(s,encoding="utf-8")

main=root/"java/com/jarvis/android/MainActivity.kt"
m=main.read_text(encoding="utf-8")
old='''    "kokoro_status"->{
     if(!kokoroOfflineTts.isReady())kokoroOfflineTts.prepare()
     if(!prefs.contains("kokoro_voice"))prefs.edit().putString("kokoro_voice","pm_alex").apply()
     JSONObject().put("ok",true)
      .put("ready",kokoroOfflineTts.isReady())
      .put("voice",prefs.getString("kokoro_voice","pm_alex")?:"pm_alex")
      .put("configured",prefs.getBoolean("kokoro_voice_configured",false))
      .put("setupDone",prefs.getBoolean("setup_done",false))
      .toString()
    }'''
new='''    "kokoro_status"->{
     if(!prefs.contains("kokoro_voice"))prefs.edit().putString("kokoro_voice","pm_alex").apply()
     if(!kokoroOfflineTts.isReady())kokoroOfflineTts.prepare()
     val status=kokoroOfflineTts.statusJson()
     status.put("ok",true).put("voice",prefs.getString("kokoro_voice","pm_alex")?:"pm_alex")
      .put("configured",prefs.getBoolean("kokoro_voice_configured",false))
      .put("setupDone",prefs.getBoolean("setup_done",false)).toString()
    }'''
if old in m:m=m.replace(old,new,1)
m=m.replace('"kokoro_download"->{kokoroOfflineTts.prepare();res(true,"Preparando o pacote de voz Kokoro.").toString()}','"kokoro_download"->{kokoroOfflineTts.retry();res(true,"Preparando o pacote de voz Kokoro.").toString()}')
main.write_text(m,encoding="utf-8")

htmlp=root/"assets/index.html"
h=htmlp.read_text(encoding="utf-8")
# Remove the previous inline UI script; recreate a single unified UI.
h=re.sub(r'<style id="jarvis-kokoro-inline-onboarding-v1">[\s\S]*?</script>','',h)
h=re.sub(r'<style id="jarvis-kokoro-alpha69-css">[\s\S]*?</script>','',h)
patch=r"""
<style id="jarvis-kokoro-alpha69-css">
#jarvis-kokoro-picker,#jarvis-kokoro-open,#jarvis-kokoro-settings-open{display:none!important}
#jarvis-kokoro-inline{margin:14px 0;padding:12px;border:1px solid rgba(75,210,190,.48);border-radius:12px;background:rgba(7,35,32,.48);color:#dffaf4}
#jarvis-kokoro-inline .ki-title{font:12px monospace;letter-spacing:.14em;color:#8cebdc;margin-bottom:6px}
#jarvis-kokoro-inline .ki-desc{font:12px sans-serif;line-height:1.45;color:#9bbeb7;margin-bottom:10px}
#jarvis-kokoro-inline .ki-voices{display:grid;grid-template-columns:1fr;gap:7px}
#jarvis-kokoro-inline .ki-voice,#jarvis-kokoro-settings-modal .ki-voice{display:flex;align-items:center;gap:9px;padding:9px;border:1px solid #244c46;border-radius:9px;background:#0a211f}
#jarvis-kokoro-inline .ki-voice.selected,#jarvis-kokoro-settings-modal .ki-voice.selected{border-color:#57d8c3;background:#10332e}
#jarvis-kokoro-inline input,#jarvis-kokoro-settings-modal input{accent-color:#4dd4be}
#jarvis-kokoro-inline .ki-name,#jarvis-kokoro-settings-modal .ki-name{font:12px monospace;color:#e0fff8}
#jarvis-kokoro-inline .ki-sub,#jarvis-kokoro-settings-modal .ki-sub{font:11px sans-serif;color:#8db7af;margin-top:2px}
#jarvis-kokoro-inline button,#jarvis-kokoro-settings-modal button{border:1px solid #2c7168;border-radius:8px;padding:8px 11px;background:#0b2925;color:#d6fff7;font:10px monospace}
#jarvis-kokoro-inline .ki-voice button,#jarvis-kokoro-settings-modal .ki-voice button{margin-left:auto}
#jarvis-kokoro-inline .ki-status,#jarvis-kokoro-settings-modal .ki-status{font:11px sans-serif;color:#a8d8ce;line-height:1.4;margin-top:9px;min-height:16px}
#jarvis-kokoro-inline .ki-progress,#jarvis-kokoro-settings-modal .ki-progress{height:6px;border-radius:8px;background:#173b36;overflow:hidden;margin-top:7px}
#jarvis-kokoro-inline .ki-progress i,#jarvis-kokoro-settings-modal .ki-progress i{display:block;width:0;height:100%;background:#53d8c1;transition:width .2s}
#jarvis-kokoro-inline .ki-progress.indeterminate i,#jarvis-kokoro-settings-modal .ki-progress.indeterminate i{width:35%;animation:ki-slide 1.2s infinite ease-in-out}
@keyframes ki-slide{0%{transform:translateX(-110%)}100%{transform:translateX(310%)}}
#jarvis-kokoro-inline .ki-note{font:11px sans-serif;color:#e9c987;margin-top:8px}
#jarvis-kokoro-settings-modal{position:fixed;inset:0;z-index:15000;display:none;align-items:center;justify-content:center;padding:14px;background:rgba(0,4,5,.88);backdrop-filter:blur(14px)}
#jarvis-kokoro-settings-modal.open{display:flex}
#jarvis-kokoro-settings-modal .ki-sheet{width:min(520px,100%);max-height:90dvh;overflow:auto;background:#071817;border:1px solid #3fcbb7;border-radius:16px;padding:18px;color:#e3f6f2}
#jarvis-kokoro-settings-modal h2{font:13px monospace;letter-spacing:.15em;color:#76e4d2;margin:0 0 8px}
#jarvis-kokoro-settings-modal .ki-desc{font:12px sans-serif;color:#91b8b1;line-height:1.5;margin-bottom:12px}
#jarvis-kokoro-settings-modal .ki-voices{display:grid;gap:8px}
#jarvis-kokoro-settings-modal .ki-actions{display:flex;gap:8px;margin-top:14px}
#jarvis-kokoro-settings-modal .ki-actions button:last-child{flex:1;background:#155247;border-color:#57d9c4}
#jarvis-kokoro-settings-open{display:block!important;width:100%;min-height:44px;margin-top:10px;text-align:left;padding:10px 12px!important;font:12px sans-serif!important}
#jarvis-personalization #jp-voice{display:none!important}
@media(min-width:560px){#jarvis-kokoro-inline .ki-voices{grid-template-columns:repeat(3,minmax(0,1fr))}}
</style>
<script id="jarvis-kokoro-alpha69">
(function(){
 const $=id=>document.getElementById(id);
 const voices=[{id:"pm_alex",name:"Alex",desc:"Masculina · padrão"},{id:"pm_santa",name:"Santa",desc:"Masculina · alternativa"},{id:"pf_dora",name:"Dora",desc:"Feminina"}];
 const invoke=(n,a=[])=>{try{return JSON.parse(AndroidJarvis.invoke(n,JSON.stringify(a))||"{}")}catch(e){return {ok:false,error:e.message}}};
 function hideOld(root){
  if(!root)return;
  const norm=e=>(e?.innerText||e?.textContent||"").replace(/\s+/g," ").trim();
  // Hide each retired Android/Gemini voice card independently, never its whole onboarding panel.
  ["Charon","Puck","Kore","Fenrir","Aoede","Leda","Orus","Zephyr"].forEach(name=>{
   const candidates=[...root.querySelectorAll("*")].filter(e=>{
    const t=norm(e);
    return t.includes(name)&&/Ouvir/i.test(t)&&e.querySelectorAll("*").length<18;
   }).sort((a,b)=>norm(a).length-norm(b).length);
   if(candidates[0]){candidates[0].style.setProperty("display","none","important");candidates[0].setAttribute("aria-hidden","true")}
  });
  // Hide the old catalogue heading and its standalone wrapper, not the form or visual selector.
  [...root.querySelectorAll("*")].filter(e=>{
   const t=norm(e);
   return /^Minha voz\s*[—-]/i.test(t)||t==="Minha voz"||t==="VOZ DISPONÍVEL NO APARELHO";
  }).forEach(e=>{e.style.setProperty("display","none","important");e.setAttribute("aria-hidden","true")});
  const sel=root.querySelector("#jp-voice");
  if(sel){sel.style.setProperty("display","none","important");let p=sel.parentElement;if(p&&!/Escolher visual/i.test(norm(p)))p.style.setProperty("display","none","important")}
 }
 function findSetup(){
  const all=[...document.querySelectorAll("body *")];
  const candidates=all.filter(e=>{
   const t=(e.innerText||e.textContent||"").replace(/\s+/g," ").trim();
   return t.includes("Como devo te chamar")&&t.includes("Escolher visual");
  }).sort((a,b)=>(a.innerText||a.textContent||"").length-(b.innerText||b.textContent||"").length);
  if(candidates.length)return candidates[0];
  const fallback=all.filter(e=>{
   const t=(e.innerText||e.textContent||"").replace(/\s+/g," ").trim();
   return t.includes("Como devo te chamar")&&t.includes("Avançar");
  }).sort((a,b)=>(a.innerText||a.textContent||"").length-(b.innerText||b.textContent||"").length);
  return fallback[0]||null;
 }
 function rows(){return '<div class="ki-voices">'+voices.map((v,i)=>'<label class="ki-voice '+(!i?'selected':'')+'"><input type="radio" name="jarvis-kokoro-voice" value="'+v.id+'" '+(!i?'checked':'')+'><span><div class="ki-name">'+v.name+'</div><div class="ki-sub">'+v.desc+'</div></span><button type="button" data-ki-preview="'+v.id+'">OUVIR</button></label>').join("")+'</div>'}
 function bind(scope,prefix){
  scope.querySelectorAll('input[name="jarvis-kokoro-voice"]').forEach(i=>i.addEventListener("change",()=>{scope.querySelectorAll(".ki-voice").forEach(x=>x.classList.toggle("selected",x.contains(i)));invoke("kokoro_select",[i.value])}));
  scope.querySelectorAll("[data-ki-preview]").forEach(b=>b.addEventListener("click",()=>{const st=invoke("kokoro_status");if(!st.ready){text(prefix,"Aguarde o download e a validação do Kokoro.");return}invoke("kokoro_select",[b.dataset.kiPreview]);invoke("kokoro_preview",[b.dataset.kiPreview]);text(prefix,"Reproduzindo amostra de "+voices.find(v=>v.id===b.dataset.kiPreview).name+"…")}));
  const retry=$(prefix+"-retry");if(retry)retry.addEventListener("click",()=>{invoke("kokoro_download");refresh()});
 }
 function text(prefix,t){const e=$(prefix+"-status");if(e)e.textContent=t}
 function mountInline(){
  const root=findSetup();if(!root)return;
  hideOld(root);
  let box=$("jarvis-kokoro-inline");
  if(!box){box=document.createElement("section");box.id="jarvis-kokoro-inline";const visual=[...root.querySelectorAll("*")].find(e=>(e.innerText||e.textContent||"").includes("Escolher visual")&&e.children.length<5);if(visual?.parentElement)visual.parentElement.insertBefore(box,visual);else root.appendChild(box)}
  if(!box.dataset.built){box.innerHTML='<div class="ki-title">MINHA VOZ · KOKORO OFFLINE</div><div class="ki-desc">Escolha uma das três vozes neurais em português brasileiro. O pacote de aproximadamente 329 MB é baixado uma única vez; depois, as respostas são faladas offline.</div>'+rows()+'<div class="ki-status" id="ki-status">Iniciando download…</div><div class="ki-progress" id="ki-progress"><i id="ki-fill"></i></div><div class="ki-note">Avançar ficará bloqueado até o download, extração e validação terminarem.</div><button id="ki-retry" type="button" style="display:none;margin-top:8px">TENTAR NOVAMENTE</button>';box.dataset.built="1";bind(box,"ki")}
 }
 function mountSettings(){
  if(!$("jarvis-kokoro-settings-modal")){
   const e=document.createElement("div");e.id="jarvis-kokoro-settings-modal";
   e.innerHTML='<div class="ki-sheet"><h2>VOZ DO J.A.R.V.I.S.</h2><div class="ki-desc">Alex, Santa e Dora são vozes neurais em português brasileiro. O pacote de aproximadamente 329 MB é baixado uma única vez e funciona offline depois da instalação.</div>'+rows()+'<div class="ki-status" id="kis-status">Consultando pacote…</div><div class="ki-progress" id="kis-progress"><i id="kis-fill"></i></div><button id="kis-retry" type="button" style="display:none;margin-top:8px">TENTAR NOVAMENTE</button><div class="ki-actions"><button id="kis-close">FECHAR</button><button id="kis-download">BAIXAR / ATUALIZAR</button></div></div>';
   document.body.appendChild(e);e.querySelector("#kis-close").onclick=()=>e.classList.remove("open");e.addEventListener("click",x=>{if(x.target===e)e.classList.remove("open")});e.querySelector("#kis-download").onclick=()=>{invoke("kokoro_download");refresh()};bind(e,"kis");
  }
  hideOld($("jarvis-personalization"));
  const area=$("jarvis-settings-shortcuts")||$("jarvis-personalization")?.querySelector(".sheet");
  if(area&&!$("jarvis-kokoro-settings-open")){const b=document.createElement("button");b.id="jarvis-kokoro-settings-open";b.type="button";b.textContent="◉ Voz do J.A.R.V.I.S. · Alex, Santa e Dora";b.onclick=()=>{$("jarvis-kokoro-settings-modal").classList.add("open");refresh()};area.appendChild(b)}
 }
 function update(prefix,st){
  const status=$(prefix+"-status"),fill=$(prefix+"-fill"),bar=$(prefix+"-progress"),retry=$(prefix+"-retry");if(!status)return;
  if(st.ready){status.textContent="Pacote instalado e validado. As três vozes estão prontas.";if(fill)fill.style.width="100%";if(bar)bar.classList.remove("indeterminate");if(retry)retry.style.display="none"}
  else if(st.state==="error"){status.textContent="Falha no Kokoro: "+(st.error||"erro desconhecido");if(retry)retry.style.display="inline-block";if(bar)bar.classList.remove("indeterminate")}
  else if(st.state==="extract"){status.textContent="Download concluído. Extraindo e validando os arquivos…";if(fill)fill.style.width="100%";if(bar)bar.classList.remove("indeterminate")}
  else if(st.state==="download"&&st.totalBytes>0){status.textContent="Baixando Kokoro: "+(st.progress||0)+"% · "+((st.downloadedBytes||0)/1048576).toFixed(1)+" MB";if(fill)fill.style.width=(st.progress||0)+"%";if(bar)bar.classList.remove("indeterminate")}
  else if(st.state==="download"){status.textContent="Baixando Kokoro: "+((st.downloadedBytes||0)/1048576).toFixed(1)+" MB recebidos";if(bar)bar.classList.add("indeterminate")}
  else{status.textContent="Conectando e preparando o download…";if(bar)bar.classList.add("indeterminate")}
  const id=prefix==="ki"?"jarvis-kokoro-inline":"jarvis-kokoro-settings-modal";const r=document.querySelector("#"+id+' input[value="'+(st.voice||"pm_alex")+'"]');if(r){r.checked=true;document.querySelectorAll("#"+id+" .ki-voice").forEach(x=>x.classList.toggle("selected",x.contains(r)))}
 }
 function refresh(){
  mountInline();mountSettings();
  const st=invoke("kokoro_status");update("ki",st);update("kis",st);
  // The download gate belongs ONLY to the voice-personalization step.
  const setup=findSetup();
  if(setup){
   const next=[...setup.querySelectorAll("button")].find(b=>(b.innerText||b.textContent||"").trim().toLowerCase()==="avançar");
   if(next){next.disabled=!st.ready;next.setAttribute("aria-disabled",String(!st.ready));next.style.opacity=st.ready?"1":".48"}
  }
  if(!st.ready&&st.state!=="error")invoke("kokoro_download");
 }
 document.addEventListener("click",e=>{
  const b=e.target.closest?.("button");
  if(!b||(b.innerText||b.textContent||"").trim().toLowerCase()!=="avançar")return;
  const setup=findSetup();
  if(!setup||!setup.contains(b))return; // Never block API-key or other onboarding steps.
  const st=invoke("kokoro_status");
  if(!st.ready){e.preventDefault();e.stopPropagation();e.stopImmediatePropagation();text("ki",st.state==="error"?"O download falhou. Toque em TENTAR NOVAMENTE.":"Aguarde o download, a extração e a validação das vozes.");return false}
 },true);
 document.addEventListener("submit",e=>{
  const setup=findSetup();
  if(!setup||!setup.contains(e.target))return;
  if(!invoke("kokoro_status").ready){e.preventDefault();e.stopImmediatePropagation();text("ki","Instale as vozes Kokoro antes de avançar.")}
 },true);
 window.addEventListener("load",refresh);const mo=new MutationObserver(()=>{mountInline();mountSettings()});mo.observe(document.documentElement,{childList:true,subtree:true});setInterval(refresh,1000);
})();
</script>
"""
h=h.replace("</body>",patch+"\n</body>",1)
htmlp.write_text(h,encoding="utf-8")
print("Alpha 6.9 Kokoro gate, progress telemetry, retry and legacy voice removal applied.")
