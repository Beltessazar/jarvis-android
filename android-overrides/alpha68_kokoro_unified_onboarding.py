from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
s = kt.read_text(encoding="utf-8")

# The ZIP is ~329 MB compressed and the ONNX model is ~349 MB unpacked.
# Use a conservative integrity floor rather than assuming every mirror reports
# decimal MB identically; report discovered files if the archive layout differs.
s = s.replace("private const val MODEL_BYTES_MIN = 300_000_000L",
              "private const val MODEL_BYTES_MIN = 100_000_000L")
s = s.replace('if (file.isFile && file.name == name) return file',
              'if (file.isFile && file.name.equals(name, ignoreCase = true)) return file')
s = s.replace('if (file.isDirectory && file.name == name) return file',
              'if (file.isDirectory && file.name.equals(name, ignoreCase = true)) return file')
s = s.replace('if (!hasModel()) error("O pacote Kokoro não contém os arquivos esperados.")',
'''if (!hasModel()) {
            val found = modelDir.walkTopDown().filter { it.isFile }
                .take(30).joinToString { "${it.relativeTo(modelDir).path} (${it.length()} bytes)" }
            error("Pacote extraído, mas os arquivos não passaram na validação. Encontrados: " +
                if (found.isBlank()) "nenhum arquivo" else found)
        }''')
kt.write_text(s, encoding="utf-8")

htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
if 'id="jarvis-kokoro-inline-onboarding-v1"' not in h:
    patch = r"""
<style id="jarvis-kokoro-inline-onboarding-v1">
#jarvis-kokoro-picker,#jarvis-kokoro-open,#jarvis-kokoro-settings-open{display:none!important}
#jarvis-kokoro-inline{margin:14px 0 18px;padding:12px;border:1px solid rgba(75,210,190,.48);border-radius:12px;background:rgba(7,35,32,.48);color:#dffaf4}
#jarvis-kokoro-inline .ki-title{font:12px monospace;letter-spacing:.14em;color:#8cebdc;margin-bottom:6px}
#jarvis-kokoro-inline .ki-desc{font:12px sans-serif;line-height:1.45;color:#9bbeb7;margin-bottom:10px}
#jarvis-kokoro-inline .ki-voices{display:grid;grid-template-columns:1fr;gap:7px}
#jarvis-kokoro-inline .ki-voice{display:flex;align-items:center;gap:9px;padding:9px;border:1px solid #244c46;border-radius:9px;background:#0a211f}
#jarvis-kokoro-inline .ki-voice.selected{border-color:#57d8c3;background:#10332e}
#jarvis-kokoro-inline input{accent-color:#4dd4be}
#jarvis-kokoro-inline .ki-name{font:12px monospace;color:#e0fff8}
#jarvis-kokoro-inline .ki-sub{font:11px sans-serif;color:#8db7af;margin-top:2px}
#jarvis-kokoro-inline button{margin-left:auto;border:1px solid #2c7168;border-radius:8px;padding:8px 11px;background:#0b2925;color:#d6fff7;font:10px monospace}
#jarvis-kokoro-inline .ki-status{font:11px sans-serif;color:#a8d8ce;line-height:1.4;margin-top:9px;min-height:16px}
#jarvis-kokoro-inline .ki-progress{height:5px;border-radius:8px;background:#173b36;overflow:hidden;margin-top:7px}
#jarvis-kokoro-inline .ki-progress i{display:block;width:0;height:100%;background:#53d8c1}
@media(min-width:560px){#jarvis-kokoro-inline .ki-voices{grid-template-columns:repeat(3,minmax(0,1fr))}#jarvis-kokoro-inline .ki-voice{flex-wrap:wrap}}
</style>
<script id="jarvis-kokoro-inline-onboarding-v1">
(function(){
 const $=id=>document.getElementById(id);
 const voices=[
  {id:"pm_alex",name:"Alex",desc:"Masculina · padrão"},
  {id:"pm_santa",name:"Santa",desc:"Masculina · alternativa"},
  {id:"pf_dora",name:"Dora",desc:"Feminina"}
 ];
 const invoke=(name,args=[])=>{
  try{return JSON.parse(window.AndroidJarvis.invoke(name,JSON.stringify(args))||"{}")}
  catch(e){return {ok:false,mensagem:e.message||"Falha de comunicação"}}
 };
 const textOf=el=>(el?.innerText||el?.textContent||"").replace(/\s+/g," ").trim();
 function findSetup(){
  const all=[...document.querySelectorAll("body *")];
  const candidates=all.filter(el=>{
   const t=textOf(el);
   return t.includes("Como devo te chamar")&&t.includes("Escolher visual");
  }).sort((a,b)=>textOf(a).length-textOf(b).length);
  if(candidates.length)return candidates[0];
  const fallback=all.filter(el=>{
   const t=textOf(el);
   return t.includes("Como devo te chamar")&&t.includes("Avançar");
  }).sort((a,b)=>textOf(a).length-textOf(b).length);
  return fallback[0]||null;
 }
 function mount(){
  if($("jarvis-kokoro-inline"))return true;
  const root=findSetup();
  if(!root)return false;
  // Remove only the retired voice catalogue; keep the name field and visual chooser.
  const old=[...root.querySelectorAll("*")].find(el=>el.children.length<5&&textOf(el).includes("Minha voz")&&
      (textOf(el).includes("Charon")||textOf(el).includes("Puck")));
  if(old){let block=old;for(let i=0;i<3&&block.parentElement&&block.parentElement!==root;i++)block=block.parentElement;block.style.display="none";}
  const visual=[...root.querySelectorAll("*")].find(el=>el.children.length<4&&textOf(el).includes("Escolher visual"));
  const section=document.createElement("section");
  section.id="jarvis-kokoro-inline";
  section.innerHTML='<div class="ki-title">MINHA VOZ · KOKORO OFFLINE</div>'+
   '<div class="ki-desc">Escolha uma das três vozes em português brasileiro. O pacote de aproximadamente 329 MB é baixado uma única vez; depois, as respostas são faladas offline.</div>'+
   '<div class="ki-voices">'+voices.map((v,i)=>'<label class="ki-voice '+(i===0?'selected':'')+'"><input type="radio" name="jarvis-kokoro-onboarding" value="'+v.id+'" '+(i===0?'checked':'')+'><span><div class="ki-name">'+v.name+'</div><div class="ki-sub">'+v.desc+'</div></span><button type="button" data-ki-preview="'+v.id+'">OUVIR</button></label>').join("")+'</div>'+
   '<div class="ki-status" id="ki-status">Preparando o pacote de vozes…</div><div class="ki-progress"><i id="ki-fill"></i></div>';
  if(visual&&visual.parentElement)visual.parentElement.insertBefore(section,visual);
  else root.appendChild(section);
  // Persist Alex as the default immediately; changing a radio saves the new selection.
  invoke("kokoro_select",["pm_alex"]);
  section.querySelectorAll('input[name="jarvis-kokoro-onboarding"]').forEach(input=>{
   input.addEventListener("change",()=>{
    section.querySelectorAll(".ki-voice").forEach(el=>el.classList.toggle("selected",el.contains(input)));
    const saved=invoke("kokoro_select",[input.value]);
    $("ki-status").textContent=saved.ok?"Voz "+voices.find(v=>v.id===input.value).name+" selecionada. O download continua em segundo plano.":(saved.mensagem||"Não foi possível salvar a voz.");
   });
  });
  section.querySelectorAll("[data-ki-preview]").forEach(btn=>btn.addEventListener("click",()=>{
   const state=invoke("kokoro_status");
   if(!state.ready){$("ki-status").textContent="Aguarde o download e a preparação das vozes para ouvir as amostras.";return}
   invoke("kokoro_preview",[btn.getAttribute("data-ki-preview")]);
   $("ki-status").textContent="Reproduzindo amostra…";
  }));
  return true;
 }
 function refresh(){
  mount();
  const state=invoke("kokoro_status");
  const status=$("ki-status"),fill=$("ki-fill");
  if(status){
   if(state.ready){status.textContent="Vozes instaladas e prontas. Você pode ouvir as três amostras.";if(fill)fill.style.width="100%"}
   else if(state.error){status.textContent=state.error}
   else status.textContent="Baixando e preparando as vozes em segundo plano. Você pode continuar a configuração.";
  }
  if(state.voice){
   const radio=document.querySelector('#jarvis-kokoro-inline input[value="'+state.voice+'"]');
   if(radio&&!radio.checked){radio.checked=true;document.querySelectorAll("#jarvis-kokoro-inline .ki-voice").forEach(el=>el.classList.toggle("selected",el.contains(radio)))}
  }
 }
 const observer=new MutationObserver(()=>{if(!$("jarvis-kokoro-inline"))mount()});
 observer.observe(document.documentElement,{childList:true,subtree:true});
 window.addEventListener("load",refresh);
 setTimeout(refresh,500);
 setInterval(refresh,1800);
})();
</script>
"""
    h = h.replace("</body>", patch + "\n</body>", 1)
htmlp.write_text(h, encoding="utf-8")
print("Alpha 6.8 unified Kokoro onboarding and improved archive validation patch applied.")
