from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
main = root / "java/com/jarvis/android/MainActivity.kt"
k = main.read_text(encoding="utf-8")

# Gemini TTS is the primary speaker. If it fails (notably HTTP 429 quota),
# speak the same answer with Android TTS rather than ending the turn silently.
# The Android TTS utterance listener calls resumeAfterTurn() only when playback ends.
k = k.replace('''    web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema','A voz Gemini está temporariamente limitada. Não vou trocar para outra voz sem sua autorização.')",null)
    resumeAfterTurn()''', '''    web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema','A voz Gemini está temporariamente limitada. Vou usar temporariamente a voz reserva para não deixar você sem resposta falada.')",null)
    speak(text)''', 1)

# Restore fallback in the Gemini exception path. This is only used after the
# Gemini attempt fails; successful Gemini audio always remains the preferred voice.
k = re.sub(
    r'runOnUiThread\{\s*if\(quota\)\{([\s\S]*?)\}\s*else\{([\s\S]*?)\}\s*resumeAfterTurn\(\)\s*\}',
    lambda m: 'runOnUiThread{if(quota){'+m.group(1)+'}else{'+m.group(2)+'}speak(text)}',
    k, count=1
)
# If the exact Alpha 6.3 shape differs, target the end of the catch directly.
if 'speak(text)' not in k[k.find('private fun speakGemini'):k.find('private fun speak(s:String)')]:
    a=k.find('private fun speakGemini(text:String){')
    b=k.find('private fun speak(s:String){',a)
    if a<0 or b<0: raise SystemExit("Não encontrei speakGemini.")
    region=k[a:b]
    region=region.replace('resumeAfterTurn()','speak(text)')
    k=k[:a]+region+k[b:]

# Do not let Android TTS resume the microphone before its utterance finishes.
if 'engine.setOnUtteranceProgressListener' not in k[k.find('private fun speak(s:String)'):]:
    raise SystemExit("Listener de conclusão do TTS local não encontrado; abortando.")
main.write_text(k,encoding="utf-8")

# Fix the arrow: two click handlers were toggling it twice (capture + bubble).
# Remove the first handler from the original shell; the accessible capture handler
# remains responsible for both tap and drag.
p = Path("android-overrides/personalization.py")
s = p.read_text(encoding="utf-8")
s = re.sub(
    r"\s*toggle\.addEventListener\('click',\(\)=>\{const open=document\.body\.classList\.toggle\('jarvis-chat-open'\);toggle\.textContent=open\?'⌄':'\^';toggle\.setAttribute\('aria-label',open\?'Recolher conversa':'Abrir conversa'\)\}\);",
    "",
    s,
    count=1
)
# The open-state CSS must not rotate the already-downward chevron a second time.
s = re.sub(
    r"\s*body\.jarvis-chat-open #jarvis-chat-toggle\{\s*background:transparent!important;\s*box-shadow:none!important;\s*transform:translateX\(-50%\) rotate\(180deg\)!important;\s*\}",
    "",
    s,
    count=1
)
p.write_text(s,encoding="utf-8")

# Also patch the generated HTML defensively in case the previous shell was already injected.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
h = re.sub(
    r'\s*body\.jarvis-chat-open #jarvis-chat-toggle\{\s*background:transparent!important;\s*box-shadow:none!important;\s*transform:translateX\(-50%\) rotate\(180deg\)!important;\s*\}',
    '',
    h,
    count=2
)
if 'id="jarvis-alpha64-arrow-sync"' not in h:
    patch = r'''
<style id="jarvis-alpha64-arrow-sync">
@media(max-width:700px){
 #jarvis-chat-toggle{
  transform:translateX(-50%)!important;
  -webkit-transform:translateX(-50%)!important;
  touch-action:pan-y!important;
  cursor:pointer!important;
  pointer-events:auto!important;
 }
 body.jarvis-chat-open #jarvis-chat-toggle{
  transform:translateX(-50%)!important;
  -webkit-transform:translateX(-50%)!important;
 }
}
</style>
<script id="jarvis-alpha64-arrow-sync">
(function(){
 const body=document.body,button=document.getElementById("jarvis-chat-toggle");
 if(!button)return;
 const sync=()=>{
  const open=body.classList.contains("jarvis-chat-open");
  button.textContent=open?"⌄":"⌃";
  button.setAttribute("aria-expanded",String(open));
  button.setAttribute("aria-label",open?"Fechar conversa":"Abrir conversa");
 };
 sync();
 new MutationObserver(sync).observe(body,{attributes:true,attributeFilter:["class"]});
 button.addEventListener("keydown",e=>{
  if(e.key==="Enter"||e.key===" "){e.preventDefault();button.click();}
 });
})();
</script>
'''
    h=h.replace("</body>",patch+"\n</body>",1)
htmlp.write_text(h,encoding="utf-8")
