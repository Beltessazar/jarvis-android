from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
main = root / "java/com/jarvis/android/MainActivity.kt"
k = main.read_text(encoding="utf-8")

# Route normal assistant replies through Gemini TTS by default. Android TTS is used
# only if the user explicitly selected an Android voice in settings.
m = re.search(r' private fun speak\(s:String\)\{[\s\S]*?\n \}', k)
if not m:
    raise SystemExit("Não encontrei a função speak(s:String).")
old = m.group(0)
# Preserve the previous Android TTS implementation as speakLocal, so the explicit
# Android voice selector remains functional.
local = old.replace("private fun speak(s:String)", "private fun speakLocal(s:String)", 1)
dispatch = r''' private fun speak(s:String){
  val selected=prefs.getString("tts_voice","")?:""
  if(selected.isNotBlank()){speakLocal(s);return}
  speakGemini(s)
 }'''
k = k[:m.start()] + local + "\n" + dispatch + k[m.end():]

# Gemini failures must not recursively call speak() (which now routes back to Gemini).
# Resume the conversation state and leave a clear notice instead.
a = k.find(" private fun speakGemini(text:String){")
b = k.find("\n private fun speakLocal(s:String){", a)
if a < 0 or b < 0:
    # The original local function may have been renamed above; its boundary should exist.
    raise SystemExit("Não encontrei os limites de speakGemini para remover o fallback recursivo.")
region = k[a:b]
region = region.replace("file.delete();speak(text);true", "file.delete();resumeAfterTurn();true")
region = region.replace("file.delete();speak(text)", "file.delete();resumeAfterTurn()")
region = region.replace("file.delete();speak(text)}", "file.delete();resumeAfterTurn()}")
# In the catch block, do not call the same Gemini dispatcher again.
region = region.replace("speak(text)", "resumeAfterTurn()")
k = k[:a] + region + k[b:]

# Guard against a MediaPlayer or network callback that never arrives.
if 'jarvisSpeechWatchdog' not in k:
    k = k.replace(' private fun speakGemini(text:String){', ''' private val jarvisSpeechWatchdog=Runnable{if(processingVoice){web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema','A reprodução de voz demorou demais e foi encerrada. Você pode falar novamente.')",null);resumeAfterTurn()}}
 private fun speakGemini(text:String){
  handler.removeCallbacks(jarvisSpeechWatchdog)
  handler.postDelayed(jarvisSpeechWatchdog,65000)
''',1)
    k = k.replace(' private fun resumeAfterTurn(){\n  processingVoice=false', ' private fun resumeAfterTurn(){\n  handler.removeCallbacks(jarvisSpeechWatchdog)\n  processingVoice=false',1)

# Ensure the voice recognizer does not restart while the assistant is processing/speaking.
k = k.replace('if(micActive)handler.postDelayed({listenAgain()},650)', 'if(micActive&&!processingVoice)handler.postDelayed({listenAgain()},650)')
k = k.replace('if(micActive)handler.postDelayed({listenAgain()},350)', 'if(micActive&&!processingVoice)handler.postDelayed({listenAgain()},350)')
main.write_text(k,encoding="utf-8")

# Remove the five unwanted visual choices from personalization controls.
pers = Path("android-overrides/personalization.py")
p = pers.read_text(encoding="utf-8")
for opt in [
    '<option value="cortex">Córtex ⌘</option>',
    '<option value="reator">Reator ◉</option>',
    '<option value="holograma">Holograma ◇</option>',
    '<option value="mapa">Mapa ⌖</option>',
    '<option value="aura">Aura ✧</option>',
]:
    p = p.replace(opt, "")
pers.write_text(p,encoding="utf-8")

# Also remove them from the visual chooser generated in the bundled HTML and from
# saved selections; if one was active, fall back to the retained Galáxia Neural.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
# Physically remove the retired visual renderers and their JarvisVisuais registrations.
visual_markers = {
    "cortex": 'Visual "Córtex Neural"',
    "reator": 'Visual "Reator de Plasma"',
    "holograma": 'Visual "Holograma"',
    "mapa": 'Visual "mapa"',
    "aura": 'Visual "aura"',
}
for visual_id, marker in visual_markers.items():
    pos = h.find(marker)
    if pos < 0:
        raise SystemExit(f"Não encontrei o código do visual {visual_id}.")
    start = h.rfind("<script", 0, pos)
    end = h.find("</script>", pos)
    if start < 0 or end < 0:
        raise SystemExit(f"Não consegui delimitar o renderer do visual {visual_id}.")
    h = h[:start] + h[end + len("</script>"):]
for opt in [
    '<option value="cortex">Córtex ⌘</option>',
    '<option value="reator">Reator ◉</option>',
    '<option value="holograma">Holograma ◇</option>',
    '<option value="mapa">Mapa ⌖</option>',
    '<option value="aura">Aura ✧</option>',
]:
    h = h.replace(opt, "")
if 'id="jarvis-alpha65-remove-visuals"' not in h:
    patch = r'''
<style id="jarvis-alpha65-remove-visuals">
.jarvis-visual-card[data-visual="cortex"],
.jarvis-visual-card[data-visual="reator"],
.jarvis-visual-card[data-visual="holograma"],
.jarvis-visual-card[data-visual="mapa"],
.jarvis-visual-card[data-visual="aura"]{display:none!important}
</style>
<script id="jarvis-alpha65-remove-visuals">
(function(){
 const removed=["cortex","reator","holograma","mapa","aura"];
 const names=["Córtex Neural","Reator de Plasma","Holograma","Mapa Mental","Aura"];
 function clean(){
  try{
   ["jp-symbol","visual-select","visualSelect"].forEach(id=>{
    const el=document.getElementById(id);if(!el)return;
    Array.from(el.options||[]).forEach(o=>{if(removed.includes((o.value||"").toLowerCase())||names.some(n=>(o.textContent||"").toLowerCase().includes(n.toLowerCase())))o.remove();});
   });
   document.querySelectorAll("button,article,[role=button],.visual-card,.card,.visual-item").forEach(el=>{
    if(el.closest("#jarvis-personalization")&&el.tagName!=="OPTION")return;
    const t=(el.innerText||el.textContent||"").trim().toLowerCase();
    if(names.some(n=>t.includes(n.toLowerCase()))){const card=el.closest(".visual-card,.visual-item,article")||el;card.remove();}
   });
   let p={};try{p=JSON.parse(localStorage.getItem("jarvis_profile_v1")||"{}")}catch(_){}
   if(removed.includes(String(p.visual||"").toLowerCase())){p.visual="galaxia";localStorage.setItem("jarvis_profile_v1",JSON.stringify(p));}
   if(window.JARVIS_CONFIG&&removed.includes(String(window.JARVIS_CONFIG.visual||"").toLowerCase()))window.JARVIS_CONFIG.visual="galaxia";
  }catch(_){}
 }
 clean();
 const mo=new MutationObserver(clean);if(document.body)mo.observe(document.body,{childList:true,subtree:true});
 window.addEventListener("load",clean);setTimeout(clean,250);setTimeout(clean,1200);
})();
</script>
'''
    h = h.replace("</body>",patch+"\n</body>",1)
htmlp.write_text(h,encoding="utf-8")
