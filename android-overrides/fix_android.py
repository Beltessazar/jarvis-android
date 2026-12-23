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
  micActive=true;processingVoice=false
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


# v7: make the voice turn lifecycle deterministic, and persist onboarding/profile/chat locally.
p = Path('jarvis-android-native/app/src/main/java/com/jarvis/android/MainActivity.kt')
k = p.read_text()
k = k.replace('import android.speech.SpeechRecognizer', 'import android.speech.SpeechRecognizer\nimport android.speech.tts.UtteranceProgressListener')
k = k.replace('private var micActive=false', 'private var micActive=false\n private var processingVoice=false\n private var voiceIntent:Intent?=null')
k = k.replace('override fun onReadyForSpeech(params:Bundle?){}', 'override fun onReadyForSpeech(params:Bundle?){web.evaluateJavascript("window.jarvis && window.jarvis.setState(\\\'listening\\\')",null)}')
k = k.replace('override fun onEndOfSpeech(){runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste(0)",null)}}', 'override fun onEndOfSpeech(){runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste(0);window.jarvis && window.jarvis.setState(\\\'thinking\\\')",null)}}')
old_error = 'override fun onError(error:Int){runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste(0)",null);if(micActive)handler.postDelayed({try{speech?.startListening(intent)}catch(_:Exception){}},650)}}'
new_error = 'override fun onError(error:Int){runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste(0)",null)};if(micActive&&!processingVoice)handler.postDelayed({listenAgain()},800)}'
k = k.replace(old_error, new_error)
old_results = 'override fun onResults(results:Bundle?){val words=results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull();if(!words.isNullOrBlank())web.evaluateJavascript("window.jarvisAndroidVoiceResult && window.jarvisAndroidVoiceResult(${JSONObject.quote(words)})",null);runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste(0)",null);if(micActive)handler.postDelayed({try{speech?.startListening(intent)}catch(_:Exception){}},450)}}'
new_results = 'override fun onResults(results:Bundle?){val words=results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull();runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste(0)",null)};if(!words.isNullOrBlank()&&micActive){processingVoice=true;runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setState(\\\'thinking\\\')",null)};web.evaluateJavascript("window.jarvisAndroidVoiceResult && window.jarvisAndroidVoiceResult(${JSONObject.quote(words)})",null)}else if(micActive)handler.postDelayed({listenAgain()},350)}'
k = k.replace(old_results, new_results)
k = k.replace('val intent=Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)', 'val intent=Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)')
k = k.replace('speech=SpeechRecognizer.createSpeechRecognizer(this).also{ recognizer ->', 'voiceIntent=intent\n  speech=SpeechRecognizer.createSpeechRecognizer(this).also{ recognizer ->')
# Add controlled restart helpers before answerVoice.
if 'private fun listenAgain()' not in k:
    k = k.replace(' private fun answerVoice(text:String):JSONObject{', ''' private fun listenAgain(){
  if(!micActive||processingVoice)return
  val recognizer=speech?:return
  val intent=voiceIntent?:return
  try{recognizer.startListening(intent)}catch(_:Exception){handler.postDelayed({listenAgain()},900)}
 }
 private fun resumeAfterTurn(){
  processingVoice=false
  runOnUiThread{if(micActive){web.evaluateJavascript("window.jarvis && window.jarvis.setState(\\\'listening\\\')",null);handler.postDelayed({listenAgain()},650)}else web.evaluateJavascript("window.jarvis && window.jarvis.setState(\\\'idle\\\')",null)}
 }
 private fun answerVoice(text:String):JSONObject{''')
k = k.replace('val clean=text.trim();if(clean.isBlank())return res(false,"Não recebi o que você disse.")', 'val clean=text.trim();if(clean.isBlank()){resumeAfterTurn();return res(false,"Não recebi o que você disse.")}')
k = k.replace('val key=prefs.getString("gemini_key","")?:"";if(key.isBlank())return res(false,"Configure a chave do Gemini primeiro.")', 'val key=prefs.getString("gemini_key","")?:"";if(key.isBlank()){resumeAfterTurn();return res(false,"Configure a chave do Gemini primeiro.")}')
k = k.replace('val raw=stream.bufferedReader().use{it.readText()};if(code !in 200..299)return res(false,"Gemini retornou HTTP $code.")', 'val raw=stream.bufferedReader().use{it.readText()};if(code !in 200..299){resumeAfterTurn();return res(false,"Gemini retornou HTTP $code: ${raw.take(220)}")}')
k = k.replace('if(resposta.isBlank())return res(false,"O Gemini não retornou uma resposta.")', 'if(resposta.isBlank()){resumeAfterTurn();return res(false,"O Gemini não retornou uma resposta.")}')
k = k.replace('}catch(e:Exception){res(false,e.message?:"Falha ao conversar com o Gemini.")}', '}catch(e:Exception){resumeAfterTurn();res(false,e.message?:"Falha ao conversar com o Gemini.")}')
# Use the TTS completion callback to resume listening only after Jarvis finishes speaking.
k = k.replace('private fun speak(s:String){tts?.speak(s,TextToSpeech.QUEUE_FLUSH,null,"jarvis-tts")}', '''private fun speak(s:String){
  val engine=tts
  if(engine==null){resumeAfterTurn();return}
  web.evaluateJavascript("window.jarvis && window.jarvis.setState(\\\'speaking\\\')",null)
  engine.setOnUtteranceProgressListener(object:UtteranceProgressListener(){
   override fun onStart(id:String?){}
   override fun onDone(id:String?){runOnUiThread{resumeAfterTurn()}}
   override fun onError(id:String?){runOnUiThread{resumeAfterTurn()}}
  })
  val result=engine.speak(s,TextToSpeech.QUEUE_FLUSH,null,"jarvis-tts")
  if(result==TextToSpeech.ERROR)handler.postDelayed({resumeAfterTurn()},500)
 }''')
# Persist user settings and onboarding completion in Android private preferences.
k = k.replace('"salvar_preferencias","aplicar_configuracao","concluir_configuracao","salvar_permissoes"->res(true,"Preferências salvas.").toString()', '''"salvar_preferencias"->{val v=a.optJSONObject(0)?:JSONObject();prefs.edit().putString("preferences",v.toString()).apply();res(true,"Preferências salvas neste aparelho.").toString()}
    "salvar_permissoes"->{val v=a.optJSONObject(0)?:JSONObject();prefs.edit().putString("permissions",v.toString()).apply();res(true,"Permissões salvas.").toString()}
    "aplicar_configuracao"->res(true,"Configuração aplicada.").toString()
    "concluir_configuracao"->{prefs.edit().putBoolean("setup_done",true).apply();runOnUiThread{handler.postDelayed({startVoice()},900)};res(true,"Configuração concluída.").toString()}''')
k = k.replace('val k=prefs.getString("gemini_key","")?:""\n  put("configurado",k.isNotBlank());put("tem_chave",k.isNotBlank())', 'val k=prefs.getString("gemini_key","")?:""\n  val saved=try{JSONObject(prefs.getString("preferences","{}")?:"{}")}catch(_:Exception){JSONObject()}\n  put("configurado",prefs.getBoolean("setup_done",k.isNotBlank()) && k.isNotBlank());put("tem_chave",k.isNotBlank())')
k = k.replace('put("voz","Charon");put("nome","");put("fone",false);put("idioma","pt-BR")', 'put("voz",saved.optString("voz","Charon"));put("nome",saved.optString("nome",""));put("fone",saved.optBoolean("fone",false));put("idioma",saved.optString("idioma","pt-BR"))')
k = k.replace('put("ambiente_barulhento",false);put("anti_eco",true);put("personalidade","mordomo")', 'put("ambiente_barulhento",saved.optBoolean("ambiente_barulhento",false));put("anti_eco",saved.optBoolean("anti_eco",true));put("personalidade",saved.optString("personalidade","mordomo"))')
k = k.replace('put("cores_painel","auto")', 'put("cores_painel",saved.optString("cores_painel","auto"))')
k = k.replace('put("visual",prefs.getString("visual","galaxia"))', 'put("visual",prefs.getString("visual","galaxia"))')
p.write_text(k)

h = Path('jarvis-android-native/app/src/main/assets/index.html')
html = h.read_text(encoding='utf-8')
html = html.replace('"testar_chave","testar_som","voice_text"', '"testar_chave","testar_som","voice_text"')
# Bootstrap setup status, selected visual and profile from WebView's persistent local storage.
old_boot = 'window.JARVIS_CONFIG = {"visual":"galaxia","primeiraVez":true,"info":{},"config":{},"precisaConfigurar":true};'
new_boot = '''(function(){
 let saved={};try{saved=JSON.parse(localStorage.getItem("jarvis_profile_v1")||"{}")}catch(_){}
 const done=saved.done===true;
 const cfg=saved.config&&typeof saved.config==="object"?saved.config:{};
 window.JARVIS_CONFIG={visual:saved.visual||"galaxia",primeiraVez:!done,info:{},config:Object.assign({configurado:done,tem_chave:done},cfg),precisaConfigurar:!done};
})();'''
html = html.replace(old_boot, new_boot)
# Persist the onboarding profile only after the six steps have actually completed.
needle = '    CONFIG.precisaConfigurar = false;'
save_profile = '''    try {
      const profile = {done:true, visual:visualEscolhido || CONFIG.visual || "galaxia", config:{
        configurado:true, tem_chave:true, nome:prefs.nome, voz:prefs.voz, fone:prefs.fone,
        idioma:"pt-BR", personalidade:"mordomo", anti_eco:true, cores_painel:"auto"
      }};
      localStorage.setItem("jarvis_profile_v1", JSON.stringify(profile));
    } catch (_) {}
'''
html = html.replace(needle, save_profile + needle)
# Persist edits made later in Settings as well.
needle2 = '      Object.assign(cfgEstado, prefs);'
save_settings = '''      try {
        const profile = JSON.parse(localStorage.getItem("jarvis_profile_v1") || "{}");
        profile.done = true; profile.visual = visualEscolhido || CONFIG.visual || profile.visual || "galaxia";
        profile.config = Object.assign({}, profile.config || {}, cfgEstado, prefs, {configurado:true,tem_chave:true});
        localStorage.setItem("jarvis_profile_v1", JSON.stringify(profile));
      } catch (_) {}
'''
html = html.replace(needle2, needle2 + '\n' + save_settings)
# Persist the selected visual too.
needle3 = '  function salvarEscolha(id) {'
html = html.replace(needle3, needle3 + '''
    try {
      const profile = JSON.parse(localStorage.getItem("jarvis_profile_v1") || "{}");
      profile.visual = id;
      localStorage.setItem("jarvis_profile_v1", JSON.stringify(profile));
    } catch (_) {}
''')
# Restore and retain recent conversation across app restarts.
html = html.replace('  const conversa = [];          // {quem, texto}', '''  const conversa = (() => {
    try {
      const saved = JSON.parse(localStorage.getItem("jarvis_conversa_v1") || "[]");
      return Array.isArray(saved) ? saved.slice(-200) : [];
    } catch (_) { return []; }
  })(); // histórico local, limitado aos 200 registros mais recentes''')
html = html.replace('      while (conversa.length > 6) conversa.shift();\n      renderConversa();', '''      while (conversa.length > 200) conversa.shift();
      try { localStorage.setItem("jarvis_conversa_v1", JSON.stringify(conversa)); } catch (_) {}
      renderConversa();
      el.listaConversa.scrollTop = el.listaConversa.scrollHeight;''')
# Do not delete old messages merely because the drawer is closed or the viewport is short.
clip = '''    // Mostra so as falas que cabem inteiras no painel (tira as mais antigas).
    if (!el.hudCompleto.hidden) {
      const topo = ul.getBoundingClientRect().top - 1;
      while (ul.children.length > 1 && ul.firstElementChild.getBoundingClientRect().top < topo) {
        ul.firstElementChild.remove();
      }
    }'''
html = html.replace(clip, '')
# Restore scrollable transcript on mobile and desktop.
html = html.replace('#lista-conversa { min-height:100px; overflow-y:auto; }', '#lista-conversa { min-height:100px; max-height:100%; overflow-y:auto; overscroll-behavior:contain; flex:1 1 auto; }')
html = html.replace('#painel-conversa { min-height:170px !important; max-height:34dvh !important; }', '#painel-conversa { min-height:220px !important; max-height:62dvh !important; display:flex !important; flex-direction:column !important; }')
# Ensure restored messages are rendered on launch and the list opens at the newest item.
html = html.replace('  renderConversa();\n  renderAtividade();', '  renderConversa();\n  el.listaConversa.scrollTop = el.listaConversa.scrollHeight;\n  renderAtividade();')
h.write_text(html, encoding='utf-8')


# Feed the persisted recent dialogue back to Gemini so the saved transcript is usable context.
k = p.read_text()
k = k.replace('"voice_text"->answerVoice(a.optString(0)).toString()', '"voice_text"->answerVoice(a.optString(0),a.optString(1)).toString()')
k = k.replace('private fun answerVoice(text:String):JSONObject{', 'private fun answerVoice(text:String,historyRaw:String=""):JSONObject{')
old_body = '''   val body=JSONObject().put("contents",JSONArray().put(JSONObject().put("role","user").put("parts",JSONArray().put(JSONObject().put("text",clean)))))
    .put("generationConfig",JSONObject().put("maxOutputTokens",400).put("temperature",0.7))'''
new_body = '''   val contents=JSONArray()
   try {
    val history=JSONArray(historyRaw)
    for(i in 0 until history.length()){
     val item=history.optJSONObject(i)?:continue
     val who=item.optString("quem")
     if(who!="voce"&&who!="jarvis")continue
     val previous=item.optString("texto").trim()
     if(previous.isNotBlank())contents.put(JSONObject().put("role",if(who=="jarvis")"model" else "user").put("parts",JSONArray().put(JSONObject().put("text",previous))))
    }
   }catch(_:Exception){}
   contents.put(JSONObject().put("role","user").put("parts",JSONArray().put(JSONObject().put("text",clean))))
   val body=JSONObject().put("contents",contents)
    .put("generationConfig",JSONObject().put("maxOutputTokens",400).put("temperature",0.7))'''
k = k.replace(old_body,new_body)
p.write_text(k)

h = Path('jarvis-android-native/app/src/main/assets/index.html')
html = h.read_text(encoding='utf-8')
html = html.replace("  const result=await api('voice_text',text);", """  let history='[]';
  try { const saved=JSON.parse(localStorage.getItem('jarvis_conversa_v1')||'[]'); history=JSON.stringify(Array.isArray(saved)?saved.slice(-13,-1):[]); } catch(_){}
  const result=await window.pywebview.api.voice_text(text,history);""")
h.write_text(html,encoding='utf-8')


# Upgrade path: older v6 installs already have a key in native preferences; do not show onboarding again.
k = p.read_text()
k = k.replace('"permissoes_estado"->JSONObject().put("permissoes",JSONObject()).put("niveis",JSONArray()).put("chaves",JSONArray()).put("sempre_bloqueado",JSONArray()).toString()', '"permissoes_estado"->permissionsState().toString()')
k = k.replace('put("permissoes",JSONObject())', 'put("permissoes",try{JSONObject(prefs.getString("permissions","{}")?:"{}")}catch(_:Exception){JSONObject()})')
if 'private fun permissionsState()' not in k:
    k = k.replace(' private fun state()=JSONObject().apply{', ''' private fun permissionsState()=JSONObject().apply{
  val saved=try{JSONObject(prefs.getString("permissions","{}")?:"{}")}catch(_:Exception){JSONObject()}
  put("permissoes",saved);put("niveis",JSONArray());put("chaves",JSONArray());put("sempre_bloqueado",JSONArray())
 }
 private fun state()=JSONObject().apply{''')
p.write_text(k)

h = Path('jarvis-android-native/app/src/main/assets/index.html')
html = h.read_text(encoding='utf-8')
old_boot2 = '''(function(){
 let saved={};try{saved=JSON.parse(localStorage.getItem("jarvis_profile_v1")||"{}")}catch(_){}
 const done=saved.done===true;
 const cfg=saved.config&&typeof saved.config==="object"?saved.config:{};
 window.JARVIS_CONFIG={visual:saved.visual||"galaxia",primeiraVez:!done,info:{},config:Object.assign({configurado:done,tem_chave:done},cfg),precisaConfigurar:!done};
})();'''
new_boot2 = '''(function(){
 let saved={},native={};
 try{saved=JSON.parse(localStorage.getItem("jarvis_profile_v1")||"{}")}catch(_){}
 try{if(window.AndroidJarvis)native=JSON.parse(window.AndroidJarvis.invoke("estado_config","[]")||"{}")}catch(_){}
 const done=saved.done===true||native.configurado===true||native.tem_chave===true;
 const cfg=saved.config&&typeof saved.config==="object"?saved.config:{};
 window.JARVIS_CONFIG={visual:saved.visual||native.visual||"galaxia",primeiraVez:!done,info:{},config:Object.assign({},native,{configurado:done,tem_chave:done},cfg),precisaConfigurar:!done};
})();'''
html = html.replace(old_boot2,new_boot2)
h.write_text(html,encoding='utf-8')


# v9: watchdog for speech synthesis so the thinking state cannot get stuck.
k = p.read_text()
k = k.replace('private var voiceIntent:Intent?=null', 'private var voiceIntent:Intent?=null\n private var voiceWatchdog:Runnable?=null')
k = k.replace('  engine.setOnUtteranceProgressListener(object:UtteranceProgressListener(){\n   override fun onStart(id:String?){}\n   override fun onDone(id:String?){runOnUiThread{resumeAfterTurn()}}\n   override fun onError(id:String?){runOnUiThread{resumeAfterTurn()}}\n  })', '''  voiceWatchdog?.let{handler.removeCallbacks(it)}
  val watchdog=Runnable{if(processingVoice)resumeAfterTurn()}
  voiceWatchdog=watchdog
  handler.postDelayed(watchdog,22000)
  engine.setOnUtteranceProgressListener(object:UtteranceProgressListener(){
   override fun onStart(id:String?){runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setState('speaking')",null)}}
   override fun onDone(id:String?){runOnUiThread{voiceWatchdog?.let{handler.removeCallbacks(it)};resumeAfterTurn()}}
   override fun onError(id:String?){runOnUiThread{voiceWatchdog?.let{handler.removeCallbacks(it)};resumeAfterTurn()}}
  })''')
k = k.replace('  processingVoice=false\n  runOnUiThread{if(micActive)', '  processingVoice=false\n  voiceWatchdog?.let{handler.removeCallbacks(it)}\n  runOnUiThread{if(micActive)')
p.write_text(k)

h = Path('jarvis-android-native/app/src/main/assets/index.html')
html = h.read_text(encoding='utf-8')
html = html.replace('  const result=await api(\'voice_text\',text,history);\n  if(!result||result.ok!==true){if(window.jarvis&&typeof window.jarvis.addLine===\'function\')window.jarvis.addLine(\'sistema\',(result&&result.mensagem)||\'Não consegui responder agora.\');}', '''  try {
   const result=await api('voice_text',text,history);
   if(!result||result.ok!==true){if(window.jarvis&&typeof window.jarvis.addLine==='function')window.jarvis.addLine('sistema',(result&&result.mensagem)||'Não consegui responder agora.');}
  } catch(e) {
   if(window.jarvis&&typeof window.jarvis.addLine==='function')window.jarvis.addLine('sistema','Falha ao processar sua fala: '+String(e));
   /* ciclo de voz finalizado pelo Android */
  }''')
h.write_text(html,encoding='utf-8')


# vNext.3: suspend continuous recognition whenever the Activity leaves the foreground.
p = Path('jarvis-android-native/app/src/main/java/com/jarvis/android/MainActivity.kt')
k = p.read_text(encoding='utf-8')
if 'private var micShouldResume=false' not in k:
    k = k.replace('private var micActive=false', 'private var micActive=false\n private var micShouldResume=false')
old_destroy = 'override fun onDestroy(){micActive=false;handler.removeCallbacksAndMessages(null);try{speech?.destroy()}catch(_:Exception){};web.destroy();tts?.shutdown();super.onDestroy()}'
new_lifecycle = '''override fun onPause(){
  if(micActive){
   micShouldResume=true
   micActive=false
   handler.removeCallbacksAndMessages(null)
   try{speech?.cancel();speech?.destroy()}catch(_:Exception){}
   speech=null
   web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste(0);window.jarvis && window.jarvis.setState('idle')",null)
  }
  super.onPause()
 }
 override fun onResume(){
  super.onResume()
  if(micShouldResume){
   micShouldResume=false
   handler.postDelayed({if(!isFinishing)startVoice()},700)
  }
 }
 ''' + old_destroy
if old_destroy in k and 'override fun onPause(){' not in k:
    k = k.replace(old_destroy,new_lifecycle)
p.write_text(k,encoding='utf-8')
