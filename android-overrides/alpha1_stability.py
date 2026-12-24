from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/MainActivity.kt"
k = kt.read_text(encoding="utf-8")
pattern = r" private fun speakGemini\(text:String\)\{[\s\S]*?\n \}\n private fun speak\(s:String\)\{"
replacement = r''' private fun speakGemini(text:String){
  val key=prefs.getString("gemini_key","")?:""
  val voice=prefs.getString("gemini_voice","Charon")?:"Charon"
  if(key.isBlank()){runOnUiThread{speak(text)};return}
  Thread({
   try{
    val content=JSONObject().put("type","text").put("text",text)
     .put("annotations",JSONArray().put(JSONObject().put("type","speech_metadata").put("style","Português brasileiro; voz de assistente pessoal educado, clara, natural e calma.")))
    val input=JSONObject().put("type","user_input").put("content",JSONArray().put(content))
    val body=JSONObject().put("model","gemini-3.8-flash-lite-tts")
     .put("input",JSONArray().put(input))
     .put("response_format",JSONObject().put("type","audio"))
     .put("generation_config",JSONObject().put("speech_config",JSONArray().put(JSONObject().put("voice",voice))))
    val c=(URL("https://generativelanguage.googleapis.com/v1beta/interactions").openConnection() as HttpURLConnection)
    c.requestMethod="POST";c.connectTimeout=20000;c.readTimeout=60000;c.doOutput=true
    c.setRequestProperty("Content-Type","application/json")
    c.setRequestProperty("x-goog-api-key",key)
    c.outputStream.use{it.write(body.toString().toByteArray(Charsets.UTF_8))}
    val code=c.responseCode
    val stream=if(code in 200..299)c.inputStream else c.errorStream
    val raw=stream.bufferedReader().use{it.readText()}
    if(code !in 200..299)throw Exception("Gemini TTS HTTP " + code + ": " + raw.take(180))
    val steps=JSONObject(raw).optJSONArray("steps")?:JSONArray()
    var audio=""
    for(i in 0 until steps.length()){
     val step=steps.optJSONObject(i)?:continue
     if(step.optString("type")!="model_output")continue
     val parts=step.optJSONArray("content")?:continue
     for(j in 0 until parts.length()){
      val part=parts.optJSONObject(j)?:continue
      if(part.optString("type")=="audio"){audio=part.optString("data");if(audio.isNotBlank())break}
     }
     if(audio.isNotBlank())break
    }
    if(audio.isBlank())throw Exception("Gemini não retornou áudio.")
    val wav=android.util.Base64.decode(audio,android.util.Base64.DEFAULT)
    if(wav.size<44 || String(wav,0,4,Charsets.US_ASCII)!="RIFF" || String(wav,8,4,Charsets.US_ASCII)!="WAVE")throw Exception("O áudio recebido não é um WAV válido.")
    val file=java.io.File(cacheDir,"jarvis-tts.wav")
    file.writeBytes(wav)
    runOnUiThread{
     var player:MediaPlayer?=null
     try{
      player=MediaPlayer()
      player?.setDataSource(file.absolutePath)
      player?.setOnCompletionListener{mp->try{mp.release()}catch(_:Exception){};file.delete();resumeAfterTurn()}
      player?.setOnErrorListener{mp,what,extra->try{mp.release()}catch(_:Exception){};file.delete();speak(text);true}
      player?.setOnPreparedListener{mp->web.evaluateJavascript("window.jarvis && window.jarvis.setState('speaking')",null);mp.start()}
      player?.prepareAsync()
     }catch(e:Exception){try{player?.release()}catch(_:Exception){};file.delete();speak(text)}
    }
   }catch(e:Exception){
    val message=(e.message?:"Falha ao gerar voz Gemini.").replace("'"," ").take(180)
    runOnUiThread{
     web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema',"+JSONObject.quote("Voz Gemini indisponível; usando voz local: "+message)+")",null)
     speak(text)
    }
   }
  },"jarvis-gemini-tts").start()
 }
 private fun speak(s:String){'''
k2,n=re.subn(pattern,replacement,k,count=1)
if n!=1: raise SystemExit("Não foi possível substituir speakGemini com segurança.")
k=k2
if "private var jarvisTurnPaused=false" not in k:
    k=k.replace("private var processingVoice=false","private var processingVoice=false\n private var jarvisTurnPaused=false")
k=k.replace("if(micActive){\n      processingVoice=true", "if(micActive&&!processingVoice){\n      processingVoice=true\n      jarvisTurnPaused=true\n      sherpaAsr?.setPaused(true)")
k=k.replace("processingVoice=false\n   runOnUiThread{", "processingVoice=false\n   jarvisTurnPaused=false\n   sherpaAsr?.setPaused(false)\n   runOnUiThread{")
kt.write_text(k,encoding="utf-8")

asr=root/"java/com/jarvis/android/SherpaOfflineAsr.kt"
a=asr.read_text(encoding="utf-8")
if "private val pausedForTurn" not in a:
    a=a.replace("private val decoding = AtomicBoolean(false)", "private val decoding = AtomicBoolean(false)\n    private val pausedForTurn = AtomicBoolean(false)\n    fun setPaused(value: Boolean) { pausedForTurn.set(value) }")
a=a.replace("val n = try { rec.read(chunk, 0, chunk.size) } catch (_: Exception) { -1 }\n                if (n <= 0) continue", "val n = try { rec.read(chunk, 0, chunk.size) } catch (_: Exception) { -1 }\n                if (n <= 0) continue\n                if (pausedForTurn.get()) { utterance.clear(); speechStarted=false; silenceSamples=0; voicedSamples=0; continue }")
a=a.replace("numThreads = 2, debug = false", "numThreads = 1, debug = false")
a=a.replace("Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND)", "Process.setThreadPriority(Process.THREAD_PRIORITY_LOWEST)")
if "lastReportedState" not in a:
    a=a.replace("@Volatile private var lastLevelAt = 0L", "@Volatile private var lastLevelAt = 0L\n    @Volatile private var lastReportedState = \"\"\n    private fun reportState(value:String) { if (lastReportedState != value) { lastReportedState=value; onState(value) } }")
    a=a.replace('onState("Preparando reconhecimento offline…")','reportState("Preparando reconhecimento offline…")')
    a=a.replace('onState("Escuta offline ativa · Sherpa / Whisper")','reportState("Escuta offline ativa · Sherpa / Whisper")')
    a=a.replace('onState("Processando fala localmente…")','reportState("Processando fala localmente…")')
    a=a.replace('onState("Escuta pausada")','reportState("Escuta pausada")')
asr.write_text(a,encoding="utf-8")

htmlp=root/"assets/index.html"
h=htmlp.read_text(encoding="utf-8")
patch=r"""
<style id="jarvis-alpha1-setup-fix">
body.jarvis-alpha1-ready #assistente,body.jarvis-alpha1-ready #assistente-inicial,
body.jarvis-alpha1-ready .assist-overlay,body.jarvis-alpha1-ready .assistente,
body.jarvis-alpha1-ready .assist-cartao {display:none!important;visibility:hidden!important;opacity:0!important;pointer-events:none!important}
</style>
<script id="jarvis-alpha1-setup-fix">
(function(){
 function finish(){
  try{const p=JSON.parse(localStorage.getItem("jarvis_profile_v1")||"{}");p.done=true;p.config=Object.assign({},p.config||{},{configurado:true,tem_chave:true});localStorage.setItem("jarvis_profile_v1",JSON.stringify(p));localStorage.setItem("jarvis_setup_done_v1","1");}catch(_){}
  if(window.JARVIS_CONFIG){window.JARVIS_CONFIG.precisaConfigurar=false;window.JARVIS_CONFIG.primeiraVez=false;window.JARVIS_CONFIG.config=Object.assign({},window.JARVIS_CONFIG.config||{},{configurado:true,tem_chave:true});}
  document.body.classList.add("jarvis-alpha1-ready");document.body.classList.remove("configurando","jarvis-intro-active","jarvis-setup-pending");
  ["assistente","assistente-inicial","escolha"].forEach(id=>{const e=document.getElementById(id);if(e){e.hidden=true;e.style.setProperty("display","none","important");}});
  const card=document.querySelector(".assist-cartao");if(card){let node=card;for(let i=0;i<7&&node&&node!==document.body;i++){const cs=getComputedStyle(node);if(cs.position==="fixed"||node.id==="assistente"||node.classList.contains("assistente")||node.classList.contains("assist-overlay")){node.hidden=true;node.style.setProperty("display","none","important");break;}node=node.parentElement;}card.hidden=true;card.style.setProperty("display","none","important");}
  try{if(window.jarvis&&window.jarvis.setState)window.jarvis.setState("listening");}catch(_){}
 }
 document.addEventListener("click",function(e){const b=e.target&&e.target.closest?e.target.closest("button,[role=button]"):null;if(!b)return;const t=(b.innerText||b.textContent||"").replace(/\s+/g," ").trim().toLowerCase();if(t.includes("começar a usar")||t.includes("comecar a usar")){setTimeout(finish,0);setTimeout(finish,180);setTimeout(finish,500);}},true);
 if(localStorage.getItem("jarvis_setup_done_v1")==="1"){if(window.JARVIS_CONFIG){window.JARVIS_CONFIG.precisaConfigurar=false;window.JARVIS_CONFIG.primeiraVez=false;}document.body.classList.add("jarvis-alpha1-ready");}
})();
</script>
"""
if 'id="jarvis-alpha1-setup-fix"' not in h:
    h=h.replace("</body>",patch+"\n</body>")
htmlp.write_text(h,encoding="utf-8")
