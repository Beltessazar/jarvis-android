from pathlib import Path
p = Path("jarvis-android-native/app/src/main/java/com/jarvis/android/MainActivity.kt")
s = p.read_text()
s = s.replace("import android.speech.RecognizerIntent", "import android.speech.RecognizerIntent\nimport android.speech.RecognitionListener\nimport android.speech.SpeechRecognizer")
s = s.replace("private var tts:TextToSpeech?=null", "private var tts:TextToSpeech?=null\n private var speech:SpeechRecognizer?=null")
s = s.replace('"microfone_parar","microfone_mudo"->res(true,"Microfone pausado.").toString()', '"microfone_parar","microfone_mudo"->{runOnUiThread{try{speech?.stopListening();speech?.destroy()}catch(_:Exception){};speech=null;web.evaluateJavascript(\"window.jarvis && window.jarvis.setMicTeste(0)\",null)};res(true,"Microfone pausado.").toString()}')
start = s.index(" private fun startVoice(){")
end = s.index(" @Deprecated(\"Android compatibility callback\")", start)
new = """ private fun startVoice(){
  if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){ActivityCompat.requestPermissions(this,arrayOf(Manifest.permission.RECORD_AUDIO),41);return}
  if(!SpeechRecognizer.isRecognitionAvailable(this)){web.evaluateJavascript(\"window.jarvis && window.jarvis.setMicTeste(0)\",null);return}
  try{speech?.destroy()}catch(_:Exception){}
  speech=SpeechRecognizer.createSpeechRecognizer(this).also{ recognizer ->
   recognizer.setRecognitionListener(object:RecognitionListener{
    override fun onReadyForSpeech(params:Bundle?){}
    override fun onBeginningOfSpeech(){}
    override fun onRmsChanged(rmsdB:Float){val level=((rmsdB+2f)/14f).coerceIn(0f,1f);runOnUiThread{web.evaluateJavascript(\"window.jarvis && window.jarvis.setMicTeste($level)\",null)}}
    override fun onBufferReceived(buffer:ByteArray?){}
    override fun onEndOfSpeech(){runOnUiThread{web.evaluateJavascript(\"window.jarvis && window.jarvis.setMicTeste(0)\",null)}}
    override fun onError(error:Int){runOnUiThread{web.evaluateJavascript(\"window.jarvis && window.jarvis.setMicTeste(0)\",null)}}
    override fun onResults(results:Bundle?){val words=results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull();if(words!=null)web.evaluateJavascript(\"window.jarvisAndroidVoiceResult && window.jarvisAndroidVoiceResult(${JSONObject.quote(words)})\",null);runOnUiThread{web.evaluateJavascript(\"window.jarvis && window.jarvis.setMicTeste(0)\",null)}}
    override fun onPartialResults(partialResults:Bundle?){}
    override fun onEvent(eventType:Int,params:Bundle?){}
   })
   val intent=Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply{putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);putExtra(RecognizerIntent.EXTRA_LANGUAGE,\"pt-BR\");putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS,true);putExtra(RecognizerIntent.EXTRA_MAX_RESULTS,1)}
   recognizer.startListening(intent)
  }
 }
"""
s = s[:start] + new + s[end:]
s = s.replace("override fun onDestroy(){web.destroy();tts?.shutdown();super.onDestroy()}", "override fun onDestroy(){try{speech?.destroy()}catch(_:Exception){};web.destroy();tts?.shutdown();super.onDestroy()}")
p.write_text(s)

h = Path("jarvis-android-native/app/src/main/assets/index.html")
html = h.read_text()
html = html.replace("#hud-completo .coluna{display:none!important}#rodape{display:none!important}", "#hud-completo .coluna{display:flex!important;min-width:0;max-height:32dvh;overflow:auto}#rodape{display:block!important;position:relative!important;grid-column:1/-1;min-height:72px}")
h.write_text(html)
