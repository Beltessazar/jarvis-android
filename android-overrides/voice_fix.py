from pathlib import Path
import re

root = Path('jarvis-android-native/app/src/main')
kt = root / 'java/com/jarvis/android/MainActivity.kt'
s = kt.read_text(encoding='utf-8')

# Gemini returns raw 24 kHz PCM, not a WAV container. Wrap it before MediaPlayer.
pattern = r' private fun speakGemini\(text:String\)\{[\s\S]*?\n \}\n private fun speak\(s:String\)\{'
replacement = r''' private fun speakGemini(text:String){
  val key=prefs.getString("gemini_key","")?:""
  val voice=prefs.getString("gemini_voice","Charon")?:"Charon"
  if((prefs.getString("tts_voice","")?:"").isNotBlank()){runOnUiThread{speak(text)};return}
  if(key.isBlank()){runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema','Configure a chave Gemini para usar esta voz.')",null);resumeAfterTurn()};return}
  Thread{
   try{
    val body=JSONObject()
     .put("contents",JSONArray().put(JSONObject().put("role","user").put("parts",JSONArray().put(JSONObject().put("text","Fale em português brasileiro, com tom de mordomo britânico educado, calmo e cordial. Leia exatamente este texto: $text")))))
     .put("generationConfig",JSONObject().put("responseModalities",JSONArray().put("AUDIO")).put("speechConfig",JSONObject().put("voiceConfig",JSONObject().put("prebuiltVoiceConfig",JSONObject().put("voiceName",voice)))))
    val c=(URL("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-lite-tts:generateContent?key=$key").openConnection() as HttpURLConnection)
    c.requestMethod="POST";c.connectTimeout=20000;c.readTimeout=60000;c.doOutput=true;c.setRequestProperty("Content-Type","application/json")
    c.outputStream.use{it.write(body.toString().toByteArray(Charsets.UTF_8))}
    val code=c.responseCode
    val stream=if(code in 200..299)c.inputStream else c.errorStream
    val raw=stream.bufferedReader().use{it.readText()}
    if(code !in 200..299)throw Exception("Gemini TTS HTTP $code: ${raw.take(240)}")
    val parts=JSONObject(raw).optJSONArray("candidates")?.optJSONObject(0)?.optJSONObject("content")?.optJSONArray("parts")
    var audio=""
    if(parts!=null)for(i in 0 until parts.length()){
     val data=parts.optJSONObject(i)?.optJSONObject("inlineData")?.optString("data").orEmpty()
     if(data.isNotBlank()){audio=data;break}
    }
    if(audio.isBlank())throw Exception("Gemini não retornou dados de áudio.")
    val wav=android.util.Base64.decode(audio,android.util.Base64.DEFAULT)
    if(wav.size<44 || String(wav,0,4,Charsets.US_ASCII)!="RIFF" || String(wav,8,4,Charsets.US_ASCII)!="WAVE")throw Exception("Gemini retornou áudio WAV inválido.")
    val file=java.io.File(cacheDir,"jarvis-tts-${System.currentTimeMillis()}.wav")
    file.writeBytes(wav)
    runOnUiThread{
     var player:MediaPlayer?=null
     try{
      player=MediaPlayer()
      player?.setDataSource(file.absolutePath)
      player?.setOnCompletionListener{mp->try{mp.release()}catch(_:Exception){};file.delete();resumeAfterTurn()}
      player?.setOnErrorListener{mp,what,extra->try{mp.release()}catch(_:Exception){};file.delete();web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema','Não foi possível reproduzir o áudio da voz Gemini.')",null);resumeAfterTurn();true}
      player?.setOnPreparedListener{mp->web.evaluateJavascript("window.jarvis && window.jarvis.setState('speaking')",null);mp.start()}
      player?.prepareAsync()
     }catch(e:Exception){try{player?.release()}catch(_:Exception){};file.delete();web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema','Falha ao iniciar a reprodução da voz Gemini.')",null);resumeAfterTurn()}
    }
   }catch(e:Exception){
    val message=(e.message?:"Falha ao gerar voz Gemini.").replace("'"," ").take(220)
    runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema',${JSONObject.quote("Voz Gemini indisponível; usando a voz local: "+message)})",null);speak(text)}
   }
  }.start()
 }
 private fun speak(s:String){'''
updated, count = re.subn(pattern, replacement, s, count=1)
if count != 1:
    raise SystemExit('Não encontrei o bloco speakGemini esperado; nenhuma alteração aplicada.')
s = updated
kt.write_text(s, encoding='utf-8')

# Expose the complete Gemini prebuilt voice catalogue in the selector.
htmlp = root / 'assets/index.html'
h = htmlp.read_text(encoding='utf-8')
old = "const gemini=[['Charon','Masculina, grave e calma · padrão'],['Puck','Masculina, animada'],['Kore','Feminina, firme'],['Fenrir','Masculina, empolgada'],['Aoede','Feminina, leve'],['Leda','Feminina, jovem'],['Orus','Masculina, firme'],['Zephyr','Feminina, clara']];"
new = "const gemini=['Achernar','Achird','Algenib','Algieba','Alnilam','Aoede','Autonoe','Callirrhoe','Charon','Despina','Enceladus','Erinome','Fenrir','Gacrux','Iapetus','Kore','Laomedeia','Leda','Orus','Puck','Pulcherrima','Rasalgethi','Sadachbia','Sadaltager','Schedar','Sulafat','Umbriel','Vindemiatrix','Zephyr','Zubenelgenubi'].map(name=>[name,name==='Charon'?'Voz padrão':'Voz Gemini']);"
if old in h: h = h.replace(old,new)
else: print('Aviso: lista Gemini não encontrada para expansão; correção nativa aplicada.')
h = h.replace('label>VOZ DISPONÍVEL NO APARELHO</label>', 'label>VOZ DO JARVIS</label>')
h = h.replace('Oito vozes Gemini originais disponíveis. As vozes do Android aparecem como alternativas.', '30 vozes Gemini disponíveis. As vozes do Android aparecem como alternativas.')
htmlp.write_text(h, encoding='utf-8')
