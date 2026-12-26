from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/MainActivity.kt"
s = kt.read_text(encoding="utf-8")

# Queue assistant speech while Kokoro is downloading/initializing. Never silently
# route the first response to the retired Android/Gemini voice.
if "private var pendingKokoroText" not in s:
    anchor = " private fun speakGemini(text:String){"
    if anchor not in s:
        raise SystemExit("Não encontrei speakGemini para instalar a fila Kokoro.")
    helper = r''' @Volatile private var pendingKokoroText:String?=null
 private fun flushPendingKokoro(){
  val text=pendingKokoroText?:return
  pendingKokoroText=null
  kokoroOfflineTts.setVoice(prefs.getString("kokoro_voice","pm_alex")?:"pm_alex")
  kokoroOfflineTts.speak(text)
 }
'''
    s = s.replace(anchor, helper + anchor, 1)

old_state = 'if(state=="ready")prefs.edit().putBoolean("kokoro_ready",true).apply()'
new_state = '''if(state=="ready"){
      prefs.edit().putBoolean("kokoro_ready",true).apply()
      handler.post{flushPendingKokoro()}
     }
     if(state.startsWith("error:")){
      handler.post{
       pendingKokoroText=null
       web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema',"+JSONObject.quote(state.substringAfter("error:"))+")",null)
       resumeAfterTurn()
      }
     }'''
if old_state in s:
    s = s.replace(old_state, new_state, 1)
elif new_state not in s:
    raise SystemExit("Não encontrei o callback de estado do Kokoro.")

a = s.find(" private fun speakKokoro(text:String){")
b = s.find("\n private fun speakLocal(s:String){", a)
if a < 0 or b < 0:
    raise SystemExit("Não encontrei os limites de speakKokoro.")
replacement = r''' private fun speakKokoro(text:String){
  sherpaAsr?.setMuted(true)
  kokoroOfflineTts.setVoice(prefs.getString("kokoro_voice","pm_alex")?:"pm_alex")
  runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setState('speaking')",null)}
  if(kokoroOfflineTts.isReady()){
   kokoroOfflineTts.speak(text)
   return
  }
  // prepare() também inicia o download quando o pacote ainda não existe.
  pendingKokoroText=text
  kokoroOfflineTts.prepare()
 }
'''
s = s[:a] + replacement + s[b:]

# Status also exposes onboarding state and starts the one-time model download.
s = s.replace(
'''    "kokoro_status"->{
     if(kokoroOfflineTts.hasModel() && !kokoroOfflineTts.isReady())kokoroOfflineTts.prepare()
     JSONObject().put("ok",true).put("ready",kokoroOfflineTts.isReady()).put("voice",prefs.getString("kokoro_voice","pm_alex")?:"pm_alex").toString()
    }''',
'''    "kokoro_status"->{
     if(!kokoroOfflineTts.isReady())kokoroOfflineTts.prepare()
     if(!prefs.contains("kokoro_voice"))prefs.edit().putString("kokoro_voice","pm_alex").apply()
     JSONObject().put("ok",true)
      .put("ready",kokoroOfflineTts.isReady())
      .put("voice",prefs.getString("kokoro_voice","pm_alex")?:"pm_alex")
      .put("configured",prefs.getBoolean("kokoro_voice_configured",false))
      .put("setupDone",prefs.getBoolean("setup_done",false))
      .toString()
    }''', 1)

s = s.replace(
'''     else {prefs.edit().putString("kokoro_voice",voice).apply();res(true,"Voz salva.").toString()}''',
'''     else {prefs.edit().putString("kokoro_voice",voice).putBoolean("kokoro_voice_configured",true).apply();res(true,"Voz salva.").toString()}''', 1)

old_preview = '''    "kokoro_preview"->{
     val voice=a.optString(0,prefs.getString("kokoro_voice","pm_alex")?:"pm_alex")
     if(kokoroOfflineTts.setVoice(voice)){prefs.edit().putString("kokoro_voice",voice).apply();speakKokoro("Olá. Esta é a voz selecionada para o JARVIS. Como posso ajudar?");res(true,"Amostra Kokoro iniciada.").toString()}
     else res(false,"Voz Kokoro inválida.").toString()
    }'''
new_preview = '''    "kokoro_preview"->{
     val voice=a.optString(0,"pm_alex")
     if(!kokoroOfflineTts.setVoice(voice))res(false,"Voz Kokoro inválida.").toString()
     else if(!kokoroOfflineTts.isReady())res(false,"As vozes ainda estão sendo preparadas. Aguarde o download terminar.").toString()
     else {
      sherpaAsr?.setMuted(true)
      runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setState('speaking')",null)}
      kokoroOfflineTts.speak("Olá. Esta é a voz "+when(voice){"pm_alex"->"Alex";"pm_santa"->"Santa";else->"Dora"}+" do JARVIS. Como posso ajudar?")
      res(true,"Amostra Kokoro iniciada.").toString()
     }
    }'''
if old_preview in s:
    s = s.replace(old_preview, new_preview, 1)
elif new_preview not in s:
    raise SystemExit("Não encontrei o caso kokoro_preview.")

kt.write_text(s, encoding="utf-8")

# Replace the post-setup-only prompt with a required first-run voice choice.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")

old_prompt = r''' let prompted=false;
 const maybePrompt=()=>{
  if(document.body.classList.contains("jarvis-setup-complete")&&!prompted&&!localStorage.getItem("jarvis_kokoro_prompted")){
   prompted=true;localStorage.setItem("jarvis_kokoro_prompted","1");setTimeout(open,650);
  }
 };
 new MutationObserver(maybePrompt).observe(document.body,{attributes:true,attributeFilter:["class"]});
 window.addEventListener("load",maybePrompt);setTimeout(maybePrompt,1200);'''
new_prompt = r''' let prompted=false;
 const maybePrompt=()=>{
  const st=invoke("kokoro_status");
  if(st.setupDone&&!st.configured&&!prompted){
   prompted=true;
   setTimeout(open,500);
  }
 };
 const setupPoll=setInterval(()=>{
  maybePrompt();
  const st=invoke("kokoro_status");
  if(st.configured)clearInterval(setupPoll);
 },900);
 window.addEventListener("load",maybePrompt);
 setTimeout(maybePrompt,700);'''
if old_prompt in h:
    h = h.replace(old_prompt, new_prompt, 1)
elif "const setupPoll=setInterval" not in h:
    raise SystemExit("Não encontrei o acionador do seletor Kokoro.")

# Keep the selected voice synchronized and make first-run selection mandatory.
old_open = 'const open=()=>{modal.classList.add("open");const r=invoke("kokoro_status");if(r.ready){setStatus("Pacote instalado. As amostras já podem ser reproduzidas.");download.textContent="SALVAR VOZ ESCOLHIDA";fill.style.width="100%"}};'
new_open = '''const open=()=>{
  modal.classList.add("open");
  const r=invoke("kokoro_status");
  const chosen=r.voice||"pm_alex";
  const radio=modal.querySelector('input[name="kp-voice"][value="'+chosen+'"]');
  if(radio){radio.checked=true;modal.querySelectorAll(".kp-voice").forEach(el=>el.classList.toggle("selected",el.contains(radio)))}
  const later=document.getElementById("kp-later");
  if(later)later.style.display=r.configured?"":"none";
  const intro=modal.querySelector(".kp-sub");
  if(intro)intro.textContent="Escolha entre três vozes neurais em português brasileiro. O pacote de aproximadamente 329 MB é baixado uma única vez; depois, as respostas são faladas offline.";
  if(r.ready){setStatus("Vozes instaladas. Ouça as três amostras e confirme sua escolha.");download.textContent="CONTINUAR COM ESTA VOZ";fill.style.width="100%"}
  else {setStatus("Preparando as vozes Kokoro. O download começa automaticamente…");download.textContent="BAIXAR E CONTINUAR"}
 };'''
if old_open in h:
    h = h.replace(old_open, new_open, 1)
elif "Preparando as vozes Kokoro." not in h:
    raise SystemExit("Não encontrei a função open do seletor Kokoro.")

# A selection is persisted only by the confirmation button, not by sample playback.
h = h.replace('setStatus("Vozes instaladas e prontas. Toque em OUVIR para comparar.");download.disabled=false;download.textContent="SALVAR VOZ ESCOLHIDA";return',
              'setStatus("Vozes instaladas. Ouça as amostras e confirme sua escolha.");download.disabled=false;download.textContent="CONTINUAR COM ESTA VOZ";return', 1)

# Move the voice chooser into Settings instead of leaving a floating main-screen button.
integration = r'''
<style id="jarvis-kokoro-settings-css">
#jarvis-kokoro-open{display:none!important}
#jarvis-kokoro-settings-open{width:100%;min-height:46px;border:1px solid #3fcbb7;border-radius:10px;background:rgba(15,54,49,.34);color:#bff8ee;font:12px sans-serif;text-align:left;padding:10px 12px}
#jarvis-kokoro-picker .kp-voice button{flex:none}
</style>
<script id="jarvis-kokoro-onboarding-settings">
(function(){
 const $=id=>document.getElementById(id);
 const modal=$("jarvis-kokoro-picker");
 const oldVoice=$("jp-voice");
 if(oldVoice){
  if(oldVoice.previousElementSibling)oldVoice.previousElementSibling.style.display="none";
  oldVoice.style.display="none";
 }
 const addSettingsButton=()=>{
  const area=$("jarvis-settings-shortcuts")||document.querySelector("#config .config-corpo,.config-cartao .config-corpo");
  if(!area||$("jarvis-kokoro-settings-open"))return false;
  const b=document.createElement("button");
  b.id="jarvis-kokoro-settings-open";b.type="button";
  b.textContent="◉  Escolher voz do J.A.R.V.I.S. (Kokoro)";
  b.addEventListener("click",()=>{const opener=$("jarvis-kokoro-open");if(opener)opener.click();else if(modal)modal.classList.add("open")});
  area.appendChild(b);
  return true;
 };
 addSettingsButton();
 const mo=new MutationObserver(addSettingsButton);
 if(document.body)mo.observe(document.body,{childList:true,subtree:true});
 setTimeout(()=>mo.disconnect(),12000);
})();
</script>
'''
if 'id="jarvis-kokoro-onboarding-settings"' not in h:
    h = h.replace("</body>", integration + "\n</body>", 1)

htmlp.write_text(h, encoding="utf-8")
print("Alpha 6.7 Kokoro onboarding and settings patch applied.")
