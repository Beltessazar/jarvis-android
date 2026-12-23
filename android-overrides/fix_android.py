from pathlib import Path
import re
p = Path('jarvis-android-native/app/src/main/java/com/jarvis/android/MainActivity.kt')
s = p.read_text()
s = s.replace('import android.speech.RecognizerIntent', 'import android.speech.RecognizerIntent\nimport android.speech.RecognitionListener\nimport android.speech.SpeechRecognizer\nimport android.os.Handler\nimport android.os.Looper')
s = s.replace('private var tts:TextToSpeech?=null', 'private var tts:TextToSpeech?=null\n private var speech:SpeechRecognizer?=null\n private var micActive=false\n private val handler=Handler(Looper.getMainLooper())')
s = s.replace('"microfone_iniciar"->{runOnUiThread{startVoice()};res(true,"Abrindo reconhecimento de voz.").toString()}', '"microfone_iniciar"->{runOnUiThread{startVoice()};res(true,"Microfone ativo.").toString()}\n    "voice_text"->answerVoice(a.optString(0)).toString()')
s = s.replace('"microfone_parar","microfone_mudo"->res(true,"Microfone pausado.").toString()', '"microfone_parar"->{runOnUiThread{micActive=false;handler.removeCallbacksAndMessages(null);try{speech?.cancel();speech?.destroy()}catch(_:Exception){};speech=null;web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste(0)",null)};res(true,"Microfone pausado.").toString()}\n    "microfone_mudo"->{val mute=a.optBoolean(0,true);runOnUiThread{if(mute){micActive=false;handler.removeCallbacksAndMessages(null);try{speech?.cancel();speech?.destroy()}catch(_:Exception){};speech=null}else startVoice()};JSONObject().put("ok",true).put("mudo",mute).put("mensagem",if(mute)"Microfone silenciado." else "Voltei a escutar.").toString()}\n    "concluir_configuracao"->{runOnUiThread{handler.postDelayed({startVoice()},900)};res(true,"Jarvis pronto. Escuta ativada.").toString()}')
start = s.index(' private fun startVoice(){')
end = s.index(' @Deprecated("Android compatibility callback")', start)
new = r''' private fun startVoice(){
  if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){ActivityCompat.requestPermissions(this,arrayOf(Manifest.permission.RECORD_AUDIO),41);return}
  if(!SpeechRecognizer.isRecognitionAvailable(this)){web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema','Reconhecimento de voz indisponível neste aparelho.')",null);return}
  try{speech?.destroy()}catch(_:Exception){}
  micActive=true
  val intent=Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply{putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);putExtra(RecognizerIntent.EXTRA_LANGUAGE,"pt-BR");putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS,true);putExtra(RecognizerIntent.EXTRA_MAX_RESULTS,1)}
  speech=SpeechRecognizer.createSpeechRecognizer(this).also{ recognizer ->
   recognizer.setRecognitionListener(object:RecognitionListener{
    override fun onReadyForSpeech(params:Bundle?){}
    override fun onBeginningOfSpeech(){}
    override fun onRmsChanged(rmsdB:Float){val level=((rmsdB+2f)/14f).coerceIn(0f,1f);runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste($level)",null)}}
    override fun onBufferReceived(buffer:ByteArray?){}
    override fun onEndOfSpeech(){runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste(0)",null)}}
    override fun onError(error:Int){runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste(0)",null);if(micActive)handler.postDelayed({try{speech?.startListening(intent)}catch(_:Exception){}},650)}}
    override fun onResults(results:Bundle?){val words=results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull();if(!words.isNullOrBlank())web.evaluateJavascript("window.jarvisAndroidVoiceResult && window.jarvisAndroidVoiceResult(${JSONObject.quote(words)})",null);runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste(0)",null);if(micActive)handler.postDelayed({try{speech?.startListening(intent)}catch(_:Exception){}},450)}}
    override fun onPartialResults(partialResults:Bundle?){}
    override fun onEvent(eventType:Int,params:Bundle?){}
   })
   recognizer.startListening(intent)
  }
 }
 private fun answerVoice(text:String):JSONObject{
  val clean=text.trim();if(clean.isBlank())return res(false,"Não recebi o que você disse.")
  val key=prefs.getString("gemini_key","")?:"";if(key.isBlank())return res(false,"Configure a chave do Gemini primeiro.")
  return try{
   val body=JSONObject().put("contents",JSONArray().put(JSONObject().put("role","user").put("parts",JSONArray().put(JSONObject().put("text",clean)))))
    .put("generationConfig",JSONObject().put("maxOutputTokens",400).put("temperature",0.7))
   val c=(URL("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key=$key").openConnection() as HttpURLConnection)
   c.requestMethod="POST";c.connectTimeout=20000;c.readTimeout=30000;c.doOutput=true;c.setRequestProperty("Content-Type","application/json")
   c.outputStream.use{it.write(body.toString().toByteArray(Charsets.UTF_8))}
   val code=c.responseCode;val stream=if(code in 200..299)c.inputStream else c.errorStream
   val raw=stream.bufferedReader().use{it.readText()};if(code !in 200..299)return res(false,"Gemini retornou HTTP $code.")
   val json=JSONObject(raw);val resposta=json.optJSONArray("candidates")?.optJSONObject(0)?.optJSONObject("content")?.optJSONArray("parts")?.optJSONObject(0)?.optString("text").orEmpty().trim()
   if(resposta.isBlank())return res(false,"O Gemini não retornou uma resposta.")
   runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.addLine('jarvis',${JSONObject.quote(resposta)})",null);speak(resposta)}
   JSONObject().put("ok",true).put("resposta",resposta)
  }catch(e:Exception){res(false,e.message?:"Falha ao conversar com o Gemini.")}
 }
'''
s = s[:start] + new + s[end:]
s = s.replace('override fun onDestroy(){web.destroy();tts?.shutdown();super.onDestroy()}', 'override fun onDestroy(){micActive=false;handler.removeCallbacksAndMessages(null);try{speech?.destroy()}catch(_:Exception){};web.destroy();tts?.shutdown();super.onDestroy()}')

# Resume listening on later app launches when onboarding has already saved a Gemini key.
s = s.replace(
    'webViewClient=WebViewClient();addJavascriptInterface',
    'webViewClient=object:WebViewClient(){override fun onPageFinished(view:WebView?,url:String?){super.onPageFinished(view,url);if((prefs.getString("gemini_key","")?:"").isNotBlank())handler.postDelayed({startVoice()},1100)}};addJavascriptInterface'
)

p.write_text(s)

h = Path('jarvis-android-native/app/src/main/assets/index.html')
html = h.read_text()
html = html.replace('"testar_chave","testar_som"', '"testar_chave","testar_som","voice_text"')
marker = 'window.pywebview={api};'
callback = '''window.pywebview={api};
 window.jarvisAndroidVoiceResult=async function(transcript){
  const text=String(transcript||'').trim();if(!text)return;
  if(window.jarvis&&typeof window.jarvis.addLine==='function')window.jarvis.addLine('voce',text);
  const result=await api('voice_text',text);
  if(!result||result.ok!==true){if(window.jarvis&&typeof window.jarvis.addLine==='function')window.jarvis.addLine('sistema',(result&&result.mensagem)||'Não consegui responder agora.');}
 };'''
if marker in html and 'window.jarvisAndroidVoiceResult=async function' not in html:
    html = html.replace(marker, callback)
html = html.replace('#hud-completo .coluna{display:none!important}#rodape{display:none!important}', '#hud-completo .coluna{display:flex!important;min-width:0;max-height:32dvh;overflow:auto}#rodape{display:block!important;position:relative!important;grid-column:1/-1;min-height:72px}')
html = html.replace('window.addEventListener("resize", redimensionar);', 'window.addEventListener("resize", redimensionar);\n  if (window.visualViewport) window.visualViewport.addEventListener("resize", redimensionar);')
h.write_text(html)
