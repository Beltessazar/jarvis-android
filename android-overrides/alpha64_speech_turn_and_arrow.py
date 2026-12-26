from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
main = root / "java/com/jarvis/android/MainActivity.kt"
k = main.read_text(encoding="utf-8")

# Replace the full Gemini TTS method with balanced control flow.
a = k.find(" private fun speakGemini(text:String){")
b = k.find("\n private fun speak(s:String){", a)
if a < 0 or b < 0:
    raise SystemExit("Não encontrei os limites da função speakGemini.")
method = r''' private fun speakGemini(text:String){
  val key=prefs.getString("gemini_key","")?:""
  val voice=prefs.getString("gemini_voice","Charon")?:"Charon"
  if(key.isBlank()){runOnUiThread{speak(text)};return}
  if(System.currentTimeMillis()<prefs.getLong("gemini_tts_retry_after",0L)){runOnUiThread{speak(text)};return}
  Thread{
   try{
    val body=JSONObject()
     .put("contents",JSONArray().put(JSONObject().put("role","user").put("parts",JSONArray().put(JSONObject().put("text",text)))))
     .put("generationConfig",JSONObject().put("responseModalities",JSONArray().put("AUDIO")).put("speechConfig",JSONObject().put("voiceConfig",JSONObject().put("prebuiltVoiceConfig",JSONObject().put("voiceName",voice)))))
    val connection=(URL("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-lite-tts:generateContent?key="+key).openConnection() as HttpURLConnection)
    connection.requestMethod="POST";connection.connectTimeout=20000;connection.readTimeout=60000;connection.doOutput=true
    connection.setRequestProperty("Content-Type","application/json")
    connection.outputStream.use{it.write(body.toString().toByteArray(Charsets.UTF_8))}
    val code=connection.responseCode
    val stream=if(code in 200..299)connection.inputStream else connection.errorStream
    val raw=stream.bufferedReader().use{it.readText()}
    connection.disconnect()
    if(code !in 200..299)throw Exception("Gemini TTS HTTP "+code+": "+raw.take(220))
    val parts=JSONObject(raw).optJSONArray("candidates")?.optJSONObject(0)?.optJSONObject("content")?.optJSONArray("parts")
    var audio=""
    if(parts!=null)for(i in 0 until parts.length()){
     val data=parts.optJSONObject(i)?.optJSONObject("inlineData")?.optString("data").orEmpty()
     if(data.isNotBlank()){audio=data;break}
    }
    if(audio.isBlank())throw Exception("Gemini TTS não retornou áudio.")
    val bytes=android.util.Base64.decode(audio,android.util.Base64.DEFAULT)
    if(bytes.size<44||String(bytes,0,4,Charsets.US_ASCII)!="RIFF"||String(bytes,8,4,Charsets.US_ASCII)!="WAVE")throw Exception("Áudio Gemini inválido.")
    val file=java.io.File(cacheDir,"jarvis-tts-"+System.currentTimeMillis()+".wav")
    file.writeBytes(bytes)
    runOnUiThread{
     var player:MediaPlayer?=null
     try{
      player=MediaPlayer()
      player?.setDataSource(file.absolutePath)
      player?.setOnCompletionListener{mp->try{mp.release()}catch(_:Exception){};file.delete();resumeAfterTurn()}
      player?.setOnErrorListener{mp,_,_->try{mp.release()}catch(_:Exception){};file.delete();speak(text);true}
      player?.setOnPreparedListener{mp->web.evaluateJavascript("window.jarvis && window.jarvis.setState('speaking')",null);mp.start()}
      player?.prepareAsync()
     }catch(e:Exception){try{player?.release()}catch(_:Exception){};file.delete();speak(text)}
    }
   }catch(e:Exception){
    val detail=e.message?:"Falha ao gerar voz Gemini."
    val quota=detail.contains("429")||detail.contains("quota",ignoreCase=true)||detail.contains("RESOURCE_EXHAUSTED",ignoreCase=true)
    if(quota)prefs.edit().putLong("gemini_tts_retry_after",System.currentTimeMillis()+15L*60L*1000L).apply()
    runOnUiThread{
     val notice=if(quota)"Limite temporário da voz Gemini. Usando voz reserva até a quota voltar." else "Falha na voz Gemini. Usando voz reserva: "+detail.take(140)
     web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema',"+JSONObject.quote(notice)+")",null)
     speak(text)
    }
   }
  }.start()
 }
'''
k = k[:a] + method + k[b:]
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
