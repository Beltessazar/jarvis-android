from pathlib import Path
import xml.etree.ElementTree as ET
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/MainActivity.kt"
s = kt.read_text(encoding="utf-8")

# Native voice selection, preview, and launcher activity-alias switching.
s = s.replace('import android.content.pm.PackageManager', 'import android.content.pm.PackageManager\nimport android.content.ComponentName\nimport android.speech.tts.Voice')
s = s.replace('override fun onInit(status:Int){if(status==TextToSpeech.SUCCESS)tts?.language=Locale("pt","BR")}', '''override fun onInit(status:Int){if(status==TextToSpeech.SUCCESS){tts?.language=Locale("pt","BR");applyPersonalVoice()}}''')
s = s.replace('"estado_config"->state().toString()', '''"personalization_state"->personalizationState().toString()
    "personalization_save"->savePersonalization(a.optJSONObject(0)?:JSONObject()).toString()
    "personalization_preview"->{val androidVoice=prefs.getString("tts_voice","")?:"";if(androidVoice.isNotBlank())runOnUiThread{speak("Olá. Esta é a voz selecionada para o Jarvis. Como posso ajudar?")}else speakGemini("Olá. Esta é a voz selecionada para o Jarvis. Como posso ajudar?");res(true,"Prévia de voz iniciada.").toString()}
    "estado_config"->state().toString()''')
# Include user's saved voice in the existing configuration state.
s = s.replace('put("voz","Charon");put("nome","");put("fone",false);put("idioma","pt-BR")', 'put("voz",prefs.getString("tts_voice","")?:"");put("nome","");put("fone",false);put("idioma","pt-BR")')
# Insert helper methods before state().
if "private fun personalizationState()" not in s:
    s = s.replace(' private fun state()=JSONObject().apply{', ''' private fun personalizationState()=JSONObject().apply{
  val voices=JSONArray()
  val available=try{tts?.voices?.filter{it.locale.language=="pt"}?.sortedWith(compareBy<Voice>{it.locale.country!="BR"}.thenBy{it.name})?:emptyList()}catch(_:Exception){emptyList()}
  available.forEach{v->voices.put(JSONObject().put("name",v.name).put("label",v.locale.getDisplayName(Locale("pt","BR"))+" · "+v.name.substringAfterLast("-")).put("quality",v.quality).put("network",v.isNetworkConnectionRequired))}
  val androidVoice=prefs.getString("tts_voice","")?:""
  val selected=if(androidVoice.isNotBlank())"android:"+androidVoice else (prefs.getString("gemini_voice","Charon")?:"Charon")
  put("voices",voices);put("voice",selected)
  put("rate",prefs.getFloat("tts_rate",1.0f).toDouble());put("pitch",prefs.getFloat("tts_pitch",1.0f).toDouble())
  put("icon",prefs.getString("launcher_icon","galaxia_cyan_gradient")?:"galaxia_cyan_gradient")
 }
 private fun applyPersonalVoice(){
  val engine=tts?:return
  val name=prefs.getString("tts_voice","")?:""
  try{if(name.isNotBlank()){val v=engine.voices?.firstOrNull{it.name==name};if(v!=null)engine.voice=v else engine.language=Locale("pt","BR")}else engine.language=Locale("pt","BR")}catch(_:Exception){engine.language=Locale("pt","BR")}
  engine.setSpeechRate(prefs.getFloat("tts_rate",1.0f));engine.setPitch(prefs.getFloat("tts_pitch",1.0f))
 }
 private fun savePersonalization(v:JSONObject):JSONObject{
  val icon=v.optString("icon","galaxia_cyan_gradient")
  val allowed=Regex("^(galaxia|globo|cortex|reator|holograma|mapa|esfera|aura|cerebro|rostos)_(cyan|blue|violet|green|amber|red)_(solid|gradient|halo)$")
  if(!allowed.matches(icon))return res(false,"Combinação de ícone inválida.")
  val requestedVoice=v.optString("voice","")
  val androidVoice=requestedVoice.startsWith("android:")
  val selectedGemini=if(androidVoice)(prefs.getString("gemini_voice","Charon")?:"Charon") else if(requestedVoice.isNotBlank())requestedVoice else v.optString("gemini_voice",v.optString("geminiVoice",prefs.getString("gemini_voice","Charon")?:"Charon"))
  val selectedAndroid=if(androidVoice)requestedVoice.removePrefix("android:") else v.optString("tts_voice",v.optString("android_voice",""))
  val rate=v.optDouble("rate",1.0).coerceIn(0.75,1.35).toFloat()
  val pitch=v.optDouble("pitch",1.0).coerceIn(0.75,1.35).toFloat()
  prefs.edit().putString("launcher_icon",icon).putString("gemini_voice",selectedGemini).putString("tts_voice",selectedAndroid).putFloat("tts_rate",rate).putFloat("tts_pitch",pitch).apply()
  applyPersonalVoice()
  try{
   val pm=packageManager
   val names=listOf("galaxia","globo","cortex","reator","holograma","mapa","esfera","aura","cerebro","rostos")
   val colors=listOf("cyan","blue","violet","green","amber","red")
   val styles=listOf("solid","gradient","halo")
   for(n in names)for(c in colors)for(st in styles){
    val id="$packageName.Launcher_${n}_${c}_${st}"
    pm.setComponentEnabledSetting(ComponentName(this,id),if("${n}_${c}_${st}"==icon)PackageManager.COMPONENT_ENABLED_STATE_ENABLED else PackageManager.COMPONENT_ENABLED_STATE_DISABLED,PackageManager.DONT_KILL_APP)
   }
  }catch(e:Exception){return res(false,"Preferências de voz salvas, mas não foi possível atualizar o ícone: ${e.message}")}
  return res(true,"Ícone e voz atualizados. O launcher pode levar alguns segundos para atualizar o ícone.")
 }
 private fun state()=JSONObject().apply{''')
# Ensure every utterance uses the selected voice and speech parameters.
s = s.replace('private fun speak(s:String){tts?.speak(s,TextToSpeech.QUEUE_FLUSH,null,"jarvis-tts")}', 'private fun speak(s:String){applyPersonalVoice();tts?.speak(s,TextToSpeech.QUEUE_FLUSH,null,"jarvis-tts")}')
kt.write_text(s, encoding="utf-8")

# Create adaptive launcher icon resources: 10 symbols x 6 palettes x 3 background styles.
res = root / "res"
(res / "drawable").mkdir(parents=True, exist_ok=True)
(res / "mipmap-anydpi-v26").mkdir(parents=True, exist_ok=True)
colors = {"cyan":"#56D6C5","blue":"#65A9FF","violet":"#B59BFF","green":"#75D69A","amber":"#FFC36B","red":"#FF8585"}
symbols = {
 "galaxia":"M54 10 L61 39 L91 39 L67 57 L76 86 L54 68 L31 86 L40 57 L16 39 L46 39 Z",
 "globo":"M54 12 A42 42 0 1 0 54 96 A42 42 0 1 0 54 12 M12 54 H96 M54 12 C30 32 30 76 54 96 M54 12 C78 32 78 76 54 96",
 "cortex":"M25 32 C10 18 30 7 43 20 C56 5 77 16 68 31 C88 28 91 50 75 57 C84 76 62 88 51 73 C35 91 15 73 29 58 C10 53 12 37 25 32 Z",
 "reator":"M54 10 A44 44 0 1 0 54 98 A44 44 0 1 0 54 10 M54 25 A29 29 0 1 0 54 83 A29 29 0 1 0 54 25 M54 43 A11 11 0 1 0 54 65 A11 11 0 1 0 54 43",
 "holograma":"M54 9 L94 54 L54 99 L14 54 Z M54 25 L78 54 L54 83 L30 54 Z",
 "mapa":"M54 96 C42 78 22 58 22 39 A32 32 0 1 1 86 39 C86 58 66 78 54 96 Z M54 27 A12 12 0 1 0 54 51 A12 12 0 1 0 54 27",
 "esfera":"M54 12 A42 42 0 1 0 54 96 A42 42 0 1 0 54 12 M18 34 C40 48 68 48 90 34 M18 74 C40 60 68 60 90 74",
 "aura":"M54 9 V29 M54 79 V99 M9 54 H29 M79 54 H99 M22 22 L36 36 M72 72 L86 86 M86 22 L72 36 M36 72 L22 86 M54 37 A17 17 0 1 0 54 71 A17 17 0 1 0 54 37",
 "cerebro":"M54 18 C35 4 18 22 27 39 C8 51 22 78 41 72 C47 94 66 88 67 72 C90 78 101 51 81 39 C90 22 72 4 54 18 Z M54 19 V83 M30 39 C43 39 43 51 43 58 M78 39 C65 39 65 51 65 58",
 "rostos":"M25 34 A14 14 0 1 0 25 62 A14 14 0 1 0 25 34 M83 34 A14 14 0 1 0 83 62 A14 14 0 1 0 83 34 M8 89 C10 69 39 69 42 89 M66 89 C69 69 98 69 100 89"
}
styles = ["solid","gradient","halo"]
for sym,path in symbols.items():
    for color,hexv in colors.items():
        fg = f'''<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">
 <path android:fillColor="#00000000" android:strokeColor="{hexv}" android:strokeWidth="4" android:strokeLineCap="round" android:strokeLineJoin="round" android:pathData="{path}"/>
</vector>'''
        (res/"drawable"/f"ic_{sym}_{color}.xml").write_text(fg,encoding="utf-8")
for color,hexv in colors.items():
    dark = "#061312"
    for style in styles:
        if style=="solid":
            bg=f'<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle"><solid android:color="{dark}"/></shape>'
        elif style=="gradient":
            bg=f'<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle"><gradient android:angle="315" android:startColor="{dark}" android:centerColor="#173B38" android:endColor="{hexv}"/></shape>'
        else:
            bg=f'<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle"><gradient android:type="radial" android:gradientRadius="90" android:centerX="50%" android:centerY="45%" android:startColor="{hexv}" android:centerColor="#102B29" android:endColor="#020808"/></shape>'
        (res/"drawable"/f"bg_{color}_{style}.xml").write_text(bg,encoding="utf-8")
        # Keep the adaptive icon background resource names unique.
        adaptive=f'''<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
 <background android:drawable="@drawable/bg_{color}_{style}"/>
 <foreground android:drawable="@drawable/ic_galaxia_{color}"/>
 <monochrome android:drawable="@drawable/ic_galaxia_{color}"/>
</adaptive-icon>'''
        # Foreground varies per symbol; generated below for each combination.
        for sym in symbols:
            adaptive=f'''<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
 <background android:drawable="@drawable/bg_{color}_{style}"/>
 <foreground android:drawable="@drawable/ic_{sym}_{color}"/>
 <monochrome android:drawable="@drawable/ic_{sym}_{color}"/>
</adaptive-icon>'''
            (res/"mipmap-anydpi-v26"/f"ic_{sym}_{color}_{style}.xml").write_text(adaptive,encoding="utf-8")

# Replace the single launcher intent-filter with 180 selectable aliases.
manifest = root / "AndroidManifest.xml"
m = manifest.read_text(encoding="utf-8")
m = re.sub(r'<activity android:name="\.MainActivity" android:exported="true" android:screenOrientation="portrait">\s*<intent-filter>.*?</intent-filter>\s*</activity>',
           '<activity android:name=".MainActivity" android:exported="true" android:screenOrientation="portrait"/>', m, flags=re.S)
aliases=[]
for sym in symbols:
    for color in colors:
        for style in styles:
            key=f"{sym}_{color}_{style}"
            enabled="true" if key=="galaxia_cyan_gradient" else "false"
            aliases.append(f'''<activity-alias android:name=".Launcher_{key}" android:targetActivity=".MainActivity" android:enabled="{enabled}" android:exported="true" android:icon="@mipmap/ic_{key}" android:label="J.A.R.V.I.S."><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity-alias>''')
# aliases refer to generated resources.
m=m.replace('</application>',"\n" + "\n".join(aliases) + "\n</application>")
manifest.write_text(m,encoding="utf-8")

# Add a compact personalization screen with live voice preview and launcher icon controls.
htmlp = root / "assets/index.html"
h=htmlp.read_text(encoding="utf-8")
if 'id="jarvis-personalization"' not in h:
    inject = r"""
<style id="jarvis-personalization-css">
#jarvis-personalize-btn{border:1px solid var(--linha);background:rgba(8,25,24,.78);color:var(--primaria);border-radius:9px;padding:8px 10px;font:10px monospace;letter-spacing:.08em}
#jarvis-personalization{position:fixed;inset:0;z-index:10050;background:rgba(0,5,5,.82);backdrop-filter:blur(16px);display:none;align-items:center;justify-content:center;padding:16px}
#jarvis-personalization.open{display:flex}
#jarvis-personalization .sheet{width:min(560px,100%);max-height:88dvh;overflow:auto;background:rgba(4,18,18,.97);border:1px solid var(--primaria);border-radius:16px;padding:18px;color:#d5e9e5;box-shadow:0 20px 70px #000}
#jarvis-personalization h2{font:13px monospace;letter-spacing:.2em;color:var(--primaria);margin:4px 0 14px}
#jarvis-personalization label{display:block;font:10px monospace;letter-spacing:.12em;color:#8fb7b0;margin:12px 0 6px}
#jarvis-personalization select,#jarvis-personalization input{width:100%;background:#071817;color:#d8f4ef;border:1px solid #24534e;border-radius:8px;padding:10px;font:13px sans-serif}
#jarvis-personalization .grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
#jarvis-personalization .actions{display:flex;gap:8px;margin-top:16px}
#jarvis-personalization button{background:#0a2522;color:#c9eee7;border:1px solid #28645c;border-radius:8px;padding:10px 12px}
#jarvis-personalization .actions button:last-child{background:#12483f;border-color:var(--primaria);flex:1}
#jarvis-personalization .hint{font:11px sans-serif;color:#82a49e;line-height:1.5;margin-top:8px}
@media(max-width:700px){#jarvis-personalization .sheet{padding:14px;max-height:92dvh}}
</style>
<div id="jarvis-personalization" role="dialog" aria-modal="true" aria-label="Personalização do Jarvis">
 <div class="sheet">
  <h2>PERSONALIZAÇÃO DO JARVIS</h2>
  <div class="grid">
   <div><label>SÍMBOLO DO ÍCONE</label><select id="jp-symbol"><option value="galaxia">Galáxia ✦</option><option value="globo">Globo ◎</option><option value="cortex">Córtex ⌘</option><option value="reator">Reator ◉</option><option value="holograma">Holograma ◇</option><option value="mapa">Mapa ⌖</option><option value="esfera">Esfera ◌</option><option value="aura">Aura ✧</option><option value="cerebro">Cérebro Ψ</option><option value="rostos">Rostos ◈</option></select></div>
   <div><label>PALETA DE CORES</label><select id="jp-color"><option value="cyan">Ciano</option><option value="blue">Azul</option><option value="violet">Violeta</option><option value="green">Verde</option><option value="amber">Âmbar</option><option value="red">Vermelho</option></select></div>
  </div>
  <label>ESTILO DO FUNDO</label><select id="jp-bg"><option value="solid">Sólido escuro</option><option value="gradient">Degradê tecnológico</option><option value="halo">Halo luminoso</option></select>
  <h2 style="margin-top:22px">VOZ</h2>
  <label>VOZ DISPONÍVEL NO APARELHO</label><select id="jp-voice"><option value="">Padrão do Android (Português)</option></select>
  <div class="grid">
   <div><label>VELOCIDADE <span id="jp-rate-label">1.00×</span></label><input id="jp-rate" type="range" min="0.75" max="1.35" step="0.05" value="1"></div>
   <div><label>TONALIDADE <span id="jp-pitch-label">1.00×</span></label><input id="jp-pitch" type="range" min="0.75" max="1.35" step="0.05" value="1"></div>
  </div>
  <p class="hint">As vozes exibidas dependem do mecanismo de fala instalado no Android. Se uma voz não aparecer, instale ou baixe vozes adicionais nas configurações de conversão de texto em voz do aparelho.</p>
  <div class="actions"><button id="jp-preview">Ouvir prévia</button><button id="jp-close">Fechar</button><button id="jp-save">Salvar personalização</button></div>
  <p class="hint" id="jp-status" aria-live="polite"></p>
 </div>
</div>
<script id="jarvis-personalization-js">
(function(){
 const $=id=>document.getElementById(id);
 const modal=$('jarvis-personalization');
 const symbols=['galaxia','globo','cortex','reator','holograma','mapa','esfera','aura','cerebro','rostos'];
 const colors=['cyan','blue','violet','green','amber','red'];
 const styles=['solid','gradient','halo'];
 function native(method,args=[]){try{return JSON.parse(AndroidJarvis.invoke(method,JSON.stringify(args))||'{}')}catch(e){return {ok:false,mensagem:String(e)}}}
 function setStatus(t){$('jp-status').textContent=t||''}
 function load(){
  const d=native('personalization_state');
  const key=d.icon||'galaxia_cyan_gradient',p=key.split('_');
  $('jp-symbol').value=symbols.includes(p[0])?p[0]:'galaxia';
  $('jp-color').value=colors.includes(p[1])?p[1]:'cyan';
  $('jp-bg').value=styles.includes(p[2])?p[2]:'gradient';
  $('jp-rate').value=d.rate||1;$('jp-pitch').value=d.pitch||1;
  $('jp-rate-label').textContent=Number($('jp-rate').value).toFixed(2)+'×';
  $('jp-pitch-label').textContent=Number($('jp-pitch').value).toFixed(2)+'×';
  const sel=$('jp-voice');sel.innerHTML='<option value="">Padrão do Android (Português)</option>';
  (d.voices||[]).forEach(v=>{const o=document.createElement('option');o.value=v.name;o.textContent=v.label+(v.network?' · requer rede':'');sel.appendChild(o)});
  sel.value=d.voice||'';
  setStatus((d.voices||[]).length?'Vozes em português encontradas: '+d.voices.length:'Nenhuma voz portuguesa adicional listada; o padrão do Android continuará disponível.');
 }
 function open(){load();modal.classList.add('open')}
 function close(){modal.classList.remove('open')}
 const btn=document.createElement('button');btn.id='jarvis-personalize-btn';btn.type='button';btn.textContent='✧ PERSONALIZAR';btn.addEventListener('click',open);
 const top=document.getElementById('topo');if(top)top.appendChild(btn);
 $('jp-close').addEventListener('click',close);
 modal.addEventListener('click',e=>{if(e.target===modal)close()});
 $('jp-rate').addEventListener('input',()=>{$('jp-rate-label').textContent=Number($('jp-rate').value).toFixed(2)+'×'});
 $('jp-pitch').addEventListener('input',()=>{$('jp-pitch-label').textContent=Number($('jp-pitch').value).toFixed(2)+'×'});
 $('jp-preview').addEventListener('click',()=>{const d=native('personalization_save',[{icon:$('jp-symbol').value+'_'+$('jp-color').value+'_'+$('jp-bg').value,voice:$('jp-voice').value,rate:Number($('jp-rate').value),pitch:Number($('jp-pitch').value)}]);if(d.ok){native('personalization_preview');setStatus('Reproduzindo prévia...')}else setStatus(d.mensagem||'Não foi possível reproduzir a prévia.')});
 $('jp-save').addEventListener('click',()=>{const d=native('personalization_save',[{icon:$('jp-symbol').value+'_'+$('jp-color').value+'_'+$('jp-bg').value,voice:$('jp-voice').value,rate:Number($('jp-rate').value),pitch:Number($('jp-pitch').value)}]);setStatus(d.mensagem|| (d.ok?'Salvo.':'Falha ao salvar.'));if(d.ok)setTimeout(close,1800)});
})();
</script>
"""
    h=h.replace("</body>",inject+"\n</body>")
htmlp.write_text(h,encoding="utf-8")


# Use the eight original Gemini voices for both previews and spoken answers.
# These are Gemini TTS voices, not Android system voices.
s = kt.read_text(encoding="utf-8")
s = s.replace('import android.webkit.*', 'import android.webkit.*\nimport android.media.MediaPlayer')
s = s.replace('prefs.getString("tts_voice","")?:""', 'prefs.getString("gemini_voice","Charon")?:"Charon"')
s = s.replace('val voice=v.optString("voice","")', 'val voice=v.optString("voice","Charon")\n  val validVoices=setOf("Achernar","Achird","Algenib","Algieba","Alnilam","Aoede","Autonoe","Callirrhoe","Charon","Despina","Enceladus","Erinome","Fenrir","Gacrux","Iapetus","Kore","Laomedeia","Leda","Orus","Puck","Pulcherrima","Rasalgethi","Sadachbia","Sadaltager","Schedar","Sulafat","Umbriel","Vindemiatrix","Zephyr","Zubenelgenubi")\n  if(!validVoices.contains(voice))return res(false,"Voz Gemini inválida.")')
s = s.replace('.putString("tts_voice",voice)', '.putString("gemini_voice",voice)')
s = s.replace('runOnUiThread{speak("Olá. Esta é a voz selecionada para o Jarvis. Como posso ajudar?")}', 'runOnUiThread{speakGemini("Olá. Esta é a voz selecionada para o Jarvis. Como posso ajudar?")}')
# Route generated answers through Gemini TTS; Android TTS remains a graceful fallback.
s = s.replace('speak(resposta)', 'speakGemini(resposta)')
if "private fun speakGemini(text:String)" not in s:
    s = s.replace(' private fun speak(s:String){', ''' private fun speakGemini(text:String){
  val key=prefs.getString("gemini_key","")?:""
  val voice=prefs.getString("gemini_voice","Charon")?:"Charon"
  if(key.isBlank()){runOnUiThread{ speak(text) };return}
  Thread{
   var player:MediaPlayer?=null
   try{
    val body=JSONObject()
     .put("contents",JSONArray().put(JSONObject().put("role","user").put("parts",JSONArray().put(JSONObject().put("text","Fale em português brasileiro, com tom de mordomo britânico educado, calmo e cordial. Leia exatamente este texto: $text")))))
     .put("generationConfig",JSONObject().put("responseModalities",JSONArray().put("AUDIO")))
     .put("speechConfig",JSONObject().put("voiceConfig",JSONObject().put("voice",voice)))
    val c=(URL("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateContent?key=$key").openConnection() as HttpURLConnection)
    c.requestMethod="POST";c.connectTimeout=20000;c.readTimeout=45000;c.doOutput=true;c.setRequestProperty("Content-Type","application/json")
    c.outputStream.use{it.write(body.toString().toByteArray(Charsets.UTF_8))}
    val code=c.responseCode
    val stream=if(code in 200..299)c.inputStream else c.errorStream
    val raw=stream.bufferedReader().use{it.readText()}
    if(code !in 200..299)throw Exception("Gemini TTS HTTP $code")
    val audio=JSONObject(raw).optJSONArray("candidates")?.optJSONObject(0)?.optJSONObject("content")?.optJSONArray("parts")?.optJSONObject(0)?.optJSONObject("inlineData")?.optString("data").orEmpty()
    if(audio.isBlank())throw Exception("Gemini TTS não retornou áudio")
    val bytes=android.util.Base64.decode(audio,android.util.Base64.DEFAULT)
    val file=java.io.File(cacheDir,"jarvis-tts.wav")
    file.writeBytes(bytes)
    runOnUiThread{
     try{
      player=MediaPlayer()
      player?.setDataSource(file.absolutePath)
      player?.setOnCompletionListener{mp->try{mp.release()}catch(_:Exception){};resumeAfterTurn()}
      player?.setOnErrorListener{mp,_,_->try{mp.release()}catch(_:Exception){};speak(text);true}
      player?.prepareAsync()
      player?.setOnPreparedListener{mp->web.evaluateJavascript("window.jarvis && window.jarvis.setState('speaking')",null);mp.start()}
     }catch(e:Exception){try{player?.release()}catch(_:Exception){};speak(text)}
    }
   }catch(e:Exception){runOnUiThread{speak(text)}}
  }.start()
 }
 private fun speak(s:String){''')
kt.write_text(s, encoding="utf-8")

# Replace the Android-native-only voice list with the eight bundled Gemini voice choices.
h = htmlp.read_text(encoding="utf-8")
h = h.replace('const sel=$("jp-voice");', 'const sel=$("jp-voice");')
h = h.replace("const sel=$('jp-voice');sel.innerHTML='<option value=\"\">Padrão do Android (Português)</option>';", """const sel=$('jp-voice');sel.innerHTML='';
  const gemini=[['Charon','Masculina, grave e calma · padrão'],['Puck','Masculina, animada'],['Kore','Feminina, firme'],['Fenrir','Masculina, empolgada'],['Aoede','Feminina, leve'],['Leda','Feminina, jovem'],['Orus','Masculina, firme'],['Zephyr','Feminina, clara']];
  const og=document.createElement('optgroup');og.label='VOZES ORIGINAIS GEMINI';
  gemini.forEach(v=>{const o=document.createElement('option');o.value=v[0];o.textContent=v[0]+' — '+v[1];og.appendChild(o)});sel.appendChild(og);
  const nativeGroup=document.createElement('optgroup');nativeGroup.label='VOZES DO ANDROID (ALTERNATIVAS)';""")
h = h.replace("(d.voices||[]).forEach(v=>{const o=document.createElement('option');o.value=v.name;o.textContent=v.label+(v.network?' · requer rede':'');sel.appendChild(o)});\n  sel.value=d.voice||'';", "(d.voices||[]).forEach(v=>{const o=document.createElement('option');o.value='android:'+v.name;o.textContent=v.label+(v.network?' · requer rede':'');nativeGroup.appendChild(o)});sel.appendChild(nativeGroup);\n  sel.value=d.voice||'Charon';")
h = h.replace("setStatus((d.voices||[]).length?'Vozes em português encontradas: '+d.voices.length:'Nenhuma voz portuguesa adicional listada; o padrão do Android continuará disponível.');", "setStatus('Oito vozes Gemini originais disponíveis. As vozes do Android aparecem como alternativas.');")
h = h.replace("native('personalization_preview');setStatus('Reproduzindo prévia...')", "native('personalization_preview');setStatus('Gerando prévia com a voz Gemini escolhida...')")
htmlp.write_text(h,encoding="utf-8")


# Allow Android-installed Portuguese voices as optional alternatives while keeping Gemini voices first.
s = kt.read_text(encoding="utf-8")
s = s.replace('put("voice",prefs.getString("gemini_voice","Charon")?:"Charon")', 'put("voice",if((prefs.getString("tts_voice","")?:"").isNotBlank())"android:"+prefs.getString("tts_voice","") else (prefs.getString("gemini_voice","Charon")?:"Charon"))')
s = s.replace('val validVoices=setOf("Charon","Puck","Kore","Fenrir","Aoede","Leda","Orus","Zephyr")\n  if(!validVoices.contains(voice))return res(false,"Voz Gemini inválida.")', 'val validVoices=setOf("Charon","Puck","Kore","Fenrir","Aoede","Leda","Orus","Zephyr")\n  val androidVoice=voice.startsWith("android:")\n  if(!androidVoice&&!validVoices.contains(voice))return res(false,"Voz inválida.")\n  val selectedGemini=if(androidVoice)"Charon" else voice\n  val selectedAndroid=if(androidVoice)voice.removePrefix("android:") else ""')
s = s.replace('.putString("gemini_voice",voice)', '.putString("gemini_voice",selectedGemini).putString("tts_voice",selectedAndroid)')
s = s.replace('  val voice=prefs.getString("gemini_voice","Charon")?:"Charon"\n  if(key.isBlank())', '  val voice=prefs.getString("gemini_voice","Charon")?:"Charon"\n  if((prefs.getString("tts_voice","")?:"").isNotBlank()){runOnUiThread{speak(text)};return}\n  if(key.isBlank())')
kt.write_text(s, encoding="utf-8")


# vNext mobile shell: centered status, settings-only visual controls, floating mic and chat drawer.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
if 'id="jarvis-mobile-shell-vnext"' not in h:
    shell = r"""
<style id="jarvis-mobile-shell-vnext">
@media(max-width:700px){
  #topo{height:54px!important;padding:0 14px!important;justify-content:space-between!important}
  #topo #marca{font-size:11px;letter-spacing:.42em}
  #topo #nome-visual,#topo .separador,#topo #pilula,#topo #aviso-tela,#topo #btn-tela,#topo #btn-trocar{display:none!important}
  #topo #btn-config{display:flex!important;margin-left:auto!important;width:42px!important;height:42px!important;border-radius:50%!important;align-items:center;justify-content:center;background:rgba(5,24,23,.68)!important;border:1px solid var(--linha)!important}
  #cena{inset:54px 0 0!important}
  #hud-completo,#hud-minimo{display:none!important}
  #hud-simples{display:block!important}
  #letreiro{bottom:calc(50% + 72px)!important;left:0!important;right:0!important}
  #letreiro .grande{font-size:22px!important;letter-spacing:.38em!important}
  #simples-status{top:calc(50% + 62px)!important;bottom:auto!important;left:12px!important;right:12px!important;text-align:center!important;font-size:12px!important;letter-spacing:.2em!important;z-index:4}
  #simples-legenda{display:none!important}
  #btn-mudo{position:fixed!important;z-index:80!important;right:clamp(28px,10vw,58px)!important;bottom:calc(env(safe-area-inset-bottom,0px) + 104px)!important;width:72px!important;height:72px!important;border-radius:50%!important;display:flex!important;align-items:center!important;justify-content:center!important;background:rgba(12,75,68,.78)!important;border:2px solid var(--primaria)!important;box-shadow:0 0 24px rgba(47,181,168,.22),inset 0 0 18px rgba(47,181,168,.12)!important}
  #btn-mudo svg{width:29px!important;height:29px!important}
  #btn-mudo[aria-pressed="true"]{background:rgba(85,30,30,.82)!important;border-color:var(--erro)!important}
  #jarvis-chat-toggle{position:fixed;z-index:91;bottom:calc(env(safe-area-inset-bottom,0px) + 16px);left:50%;transform:translateX(-50%);width:58px;height:34px;border:1px solid rgba(90,190,175,.36);border-radius:18px;background:rgba(8,28,27,.30);backdrop-filter:blur(14px);color:var(--primaria);font:22px/1 monospace;display:flex;align-items:center;justify-content:center}
  #jarvis-chat-drawer{position:fixed;z-index:90;left:10px;right:10px;bottom:calc(env(safe-area-inset-bottom,0px) + 58px);height:min(42dvh,340px);display:none;flex-direction:column;padding:12px 14px 8px;border:1px solid rgba(80,170,158,.25);border-radius:18px;background:rgba(5,20,20,.32);backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);box-shadow:0 12px 40px rgba(0,0,0,.18);overflow:hidden}
  body.jarvis-chat-open #jarvis-chat-drawer{display:flex}
  #jarvis-chat-drawer .chat-caption{font:9px monospace;letter-spacing:.22em;color:var(--primaria);padding:0 2px 8px;flex:none}
  #jarvis-chat-drawer #lista-conversa{display:flex!important;flex:1!important;min-height:0!important;max-height:none!important;overflow-y:auto!important;overflow-x:hidden!important;flex-direction:column!important;justify-content:flex-start!important;gap:9px!important;margin:0!important;padding:2px 3px 8px!important;list-style:none!important}
  #jarvis-chat-drawer #lista-conversa li{font-size:13px!important;line-height:1.4!important}
  #jarvis-chat-drawer #lista-conversa li .quem{font-size:9px!important;letter-spacing:.1em}
  #mobile-hud-bar,#mobile-hud-backdrop{display:none!important}
  #btn-tela{display:none!important}
}
#jarvis-settings-shortcuts{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:4px 0 16px}
#jarvis-settings-shortcuts button{min-height:48px;border:1px solid var(--linha);border-radius:10px;background:rgba(15,54,49,.34);color:var(--texto);font:12px sans-serif;text-align:left;padding:10px 12px}
#jarvis-settings-shortcuts button:active{border-color:var(--primaria);background:rgba(47,181,168,.12)}
@media(max-width:700px){
  .config-cartao{width:calc(100vw - 20px)!important;max-width:none!important;max-height:calc(100dvh - 20px)!important;border-radius:18px!important}
  .config-cabeca{padding:16px!important}
  .config-corpo{padding:14px!important}
  .abas{overflow-x:auto!important;scrollbar-width:none}
  .config-rodape{padding:10px 14px!important}
}
</style>
<script id="jarvis-mobile-shell-vnext-js">
(function(){
 const $=id=>document.getElementById(id);
 const gear=$('btn-config'),visual=$('btn-trocar'),mic=$('btn-mudo'),chat=$('lista-conversa');
 if(visual)visual.style.display='none';
 const capture=$('btn-tela');if(capture)capture.remove();
 const oldBar=$('mobile-hud-bar');if(oldBar)oldBar.remove();
 const backdrop=$('mobile-hud-backdrop');if(backdrop)backdrop.remove();
 if(chat&&!$('jarvis-chat-drawer')){
  const drawer=document.createElement('section');drawer.id='jarvis-chat-drawer';drawer.setAttribute('aria-label','Histórico da conversa');
  const caption=document.createElement('div');caption.className='chat-caption';caption.textContent='CONVERSA · JARVIS';
  const panel=chat.closest('#painel-conversa')||chat;
  drawer.appendChild(caption);
  if(panel!==chat){panel.style.display='contents';drawer.appendChild(chat)}else drawer.appendChild(chat);
  document.body.appendChild(drawer);
 }
 if(!$('jarvis-chat-toggle')){
  const toggle=document.createElement('button');toggle.id='jarvis-chat-toggle';toggle.type='button';toggle.textContent='^';toggle.setAttribute('aria-label','Abrir conversa');
  toggle.addEventListener('click',()=>{const open=document.body.classList.toggle('jarvis-chat-open');toggle.textContent=open?'⌄':'^';toggle.setAttribute('aria-label',open?'Recolher conversa':'Abrir conversa')});
  document.body.appendChild(toggle);
 }
 // Move the existing visual chooser and personalization shortcut into the real settings card.
 const cfg=$('config')||document.querySelector('.config-cartao');
 if(cfg&&!$('jarvis-settings-shortcuts')){
  const area=cfg.querySelector('.config-corpo')||cfg;
  const shortcuts=document.createElement('div');shortcuts.id='jarvis-settings-shortcuts';
  const v=document.createElement('button');v.type='button';v.textContent='✧  Trocar visual';
  v.addEventListener('click',()=>{if(visual)visual.click()});
  const p=document.createElement('button');p.type='button';p.textContent='◈  Personalizar ícone e voz';
  p.addEventListener('click',()=>{const b=$('jarvis-personalize-btn');if(b)b.click()});
  shortcuts.append(v,p);area.insertBefore(shortcuts,area.firstChild);
 }
 // The gear is the only top-level settings action; retain the existing settings behavior.
 if(gear){gear.setAttribute('aria-label','Configurações');gear.setAttribute('title','Configurações')}
})();
</script>
"""
    h=h.replace("</body>",shell+"\n</body>")
htmlp.write_text(h,encoding="utf-8")


# Gesture support and clean mobile-only presentation for the conversation drawer.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
if 'id="jarvis-chat-gestures-vnext"' not in h:
    gesture = r"""
<style id="jarvis-chat-gestures-vnext">
@media(max-width:700px){
 #barra-estados,#painel-atividade,#painel-ferramentas,#painel-tempo{display:none!important}
 #painel-conversa{display:none!important}
 #jarvis-chat-drawer #lista-conversa{display:flex!important}
 #jarvis-chat-toggle{touch-action:pan-y;user-select:none;-webkit-user-select:none}
 #jarvis-chat-drawer{touch-action:pan-y}
}
</style>
<script id="jarvis-chat-gestures-vnext">
(function(){
 const drawer=document.getElementById('jarvis-chat-drawer');
 const toggle=document.getElementById('jarvis-chat-toggle');
 if(!drawer||!toggle||drawer.dataset.gesturesReady==='1')return;
 drawer.dataset.gesturesReady='1';
 let startY=0,lastY=0,dragging=false;
 function setOpen(open){
  document.body.classList.toggle('jarvis-chat-open',open);
  toggle.textContent=open?'⌄':'^';
  toggle.setAttribute('aria-label',open?'Recolher conversa':'Abrir conversa');
 }
 function start(e){const t=e.touches?e.touches[0]:e;startY=t.clientY;lastY=startY;dragging=true}
 function move(e){if(!dragging)return;const t=e.touches?e.touches[0]:e;lastY=t.clientY}
 function end(){
  if(!dragging)return;dragging=false;
  const delta=startY-lastY;
  if(delta>28)setOpen(true);
  else if(delta< -28)setOpen(false);
 }
 drawer.addEventListener('touchstart',start,{passive:true});
 drawer.addEventListener('touchmove',move,{passive:true});
 drawer.addEventListener('touchend',end,{passive:true});
 toggle.addEventListener('touchstart',start,{passive:true});
 toggle.addEventListener('touchmove',move,{passive:true});
 toggle.addEventListener('touchend',end,{passive:true});
 // Mouse/pointer support for emulator and accessibility testing.
 drawer.addEventListener('pointerdown',e=>{if(e.pointerType==='mouse')start(e)});
 drawer.addEventListener('pointermove',e=>{if(e.pointerType==='mouse')move(e)});
 drawer.addEventListener('pointerup',e=>{if(e.pointerType==='mouse')end()});
})();
</script>
"""
    h=h.replace("</body>",gesture+"\n</body>")
htmlp.write_text(h,encoding="utf-8")


# vNext.1: keep the onboarding uncluttered, elevate opened panels, and make the chat handle draggable.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
if 'id="jarvis-mobile-refinements-vnext1"' not in h:
    refinements = r"""
<style id="jarvis-mobile-refinements-vnext1">
@media(max-width:700px){
  /* Setup screens stay focused; the shell controls are revealed only after setup. */
  body.jarvis-setup-pending #topo #btn-config,
  body.jarvis-setup-pending #btn-mudo,
  body.jarvis-setup-pending #jarvis-chat-toggle,
  body.jarvis-setup-pending #jarvis-chat-drawer {display:none!important}
  /* Every open sheet, dialog or tab surface must sit above the floating controls. */
  #topo,#btn-mudo,#jarvis-chat-toggle{z-index:40!important}
  .config-cartao,.config-modal,.modal,.painel-modal,[role="dialog"],
  #configuracoes,#painel-config,#seletor-visuais,#jarvis-personalization{
    z-index:1200!important;
  }
  #jarvis-chat-drawer{
    height:min(58dvh,520px)!important;
    background:rgba(3,15,15,.20)!important;
    border-color:rgba(95,205,188,.20)!important;
    backdrop-filter:blur(22px)!important;
    -webkit-backdrop-filter:blur(22px)!important;
    transform:translateY(calc(100% + 28px));
    opacity:0;
    display:flex!important;
    visibility:hidden;
    transition:transform .28s cubic-bezier(.2,.8,.2,1),opacity .22s ease,visibility .28s;
    touch-action:none;
  }
  body.jarvis-chat-open #jarvis-chat-drawer{
    transform:translateY(0);
    opacity:1;
    visibility:visible;
  }
  #jarvis-chat-toggle{
    touch-action:none!important;
    transition:bottom .28s ease,transform .28s ease;
  }
  body.jarvis-chat-open #jarvis-chat-toggle{
    bottom:calc(env(safe-area-inset-bottom,0px) + min(58dvh,520px) + 64px)!important;
    transform:translateX(-50%) rotate(180deg);
  }
  #jarvis-chat-drawer #lista-conversa{background:transparent!important}
  #jarvis-chat-drawer #lista-conversa li{background:rgba(8,35,32,.24)!important;border-color:rgba(90,180,165,.12)!important}
  #jarvis-settings-shortcuts{grid-template-columns:1fr!important;gap:8px!important}
  #jarvis-settings-shortcuts button{min-height:46px!important}
}
/* Speaking state: intensify the central visual's pulse/rotation without changing idle mode. */
@keyframes jarvis-speaking-pulse{
  0%,100%{filter:drop-shadow(0 0 5px rgba(66,220,197,.28));}
  50%{filter:drop-shadow(0 0 23px rgba(66,220,197,.88));}
}
@keyframes jarvis-speaking-core{
  from{transform:scale(1) rotate(0deg)}
  to{transform:scale(1.075) rotate(24deg)}
}
body.jarvis-speaking #cena canvas,
body.jarvis-speaking #cena svg,
body.jarvis-speaking #visual canvas{
  animation:jarvis-speaking-pulse .62s ease-in-out infinite!important;
}
body.jarvis-speaking #cena .nucleo,
body.jarvis-speaking #cena .core,
body.jarvis-speaking #cena .centro,
body.jarvis-speaking #visual .nucleo,
body.jarvis-speaking #visual .core{
  animation:jarvis-speaking-core .48s linear infinite alternate!important;
  transform-origin:center!important;
}
</style>
<script id="jarvis-mobile-refinements-vnext1">
(function(){
 const $=id=>document.getElementById(id);
 const body=document.body;
 const gear=$('btn-config'),mic=$('btn-mudo'),toggle=$('jarvis-chat-toggle');
 const personalize=$('jarvis-personalize-btn');
 if(personalize)personalize.remove();

 function setupPending(){
  const c=window.JARVIS_CONFIG||{};
  const pending=c.precisaConfigurar===true||c.primeiraVez===true||
    body.classList.contains('configurando')||body.classList.contains('jarvis-intro-active');
  return pending;
 }
 function syncSetup(){
  const pending=setupPending();
  body.classList.toggle('jarvis-setup-pending',pending);
  if(gear)gear.style.pointerEvents=pending?'none':'';
  if(mic)mic.style.pointerEvents=pending?'none':'';
 }
 syncSetup();
 const observer=new MutationObserver(syncSetup);
 observer.observe(body,{attributes:true,attributeFilter:['class']});
 let lastSetup=setupPending();
 const setupTimer=setInterval(()=>{
  const now=setupPending();
  if(now!==lastSetup){lastSetup=now;syncSetup()}
  if(!now&&window.JARVIS_CONFIG&&window.JARVIS_CONFIG.precisaConfigurar===false){
    clearInterval(setupTimer);
  }
 },450);
 /* Wrap the existing state setter so the visual knows exactly when speech starts/stops. */
 if(window.jarvis&&typeof window.jarvis.setState==='function'&&!window.jarvis.__speakingHook){
  const original=window.jarvis.setState.bind(window.jarvis);
  window.jarvis.setState=function(state){
   const result=original(state);
   const speaking=String(state||'').toLowerCase()==='speaking'||String(state||'').toLowerCase()==='falando';
   body.classList.toggle('jarvis-speaking',speaking);
   return result;
  };
  window.jarvis.__speakingHook=true;
 }
 /* Also observe common state attributes/classes in case the state setter predates this script. */
 const stateObserver=new MutationObserver(()=>{
  const state=(body.dataset.state||body.dataset.status||'').toLowerCase();
  const active=body.classList.contains('speaking')||body.classList.contains('falando')||
    document.documentElement.classList.contains('speaking')||state==='speaking'||state==='falando';
  body.classList.toggle('jarvis-speaking',active);
 });
 stateObserver.observe(body,{attributes:true,attributeFilter:['class','data-state','data-status']});
 if(toggle){
  let startY=0,lastY=0,drag=false,swiped=false;
  const open=()=>body.classList.add('jarvis-chat-open');
  const close=()=>body.classList.remove('jarvis-chat-open');
  const set=(v)=>{body.classList.toggle('jarvis-chat-open',v);toggle.textContent=v?'⌄':'^';toggle.setAttribute('aria-label',v?'Recolher conversa':'Abrir conversa')};
  toggle.addEventListener('click',e=>{
   if(swiped){e.preventDefault();e.stopImmediatePropagation();swiped=false;return}
   set(!body.classList.contains('jarvis-chat-open'));
  },true);
  function down(e){const p=e.touches?e.touches[0]:e;startY=p.clientY;lastY=startY;drag=true;swiped=false}
  function move(e){
   if(!drag)return;
   const p=e.touches?e.touches[0]:e;lastY=p.clientY;
   const delta=startY-lastY;
   if(Math.abs(delta)>7)swiped=true;
   const drawer=$('jarvis-chat-drawer');
   if(drawer&&body.classList.contains('jarvis-chat-open')&&delta<0){
    drawer.style.transition='none';drawer.style.transform='translateY('+Math.max(0,-delta)+'px)';
   }
  }
  function up(){
   if(!drag)return;drag=false;
   const delta=startY-lastY;
   if(Math.abs(delta)>24){
    set(delta>0);
    swiped=true;
    setTimeout(()=>{swiped=false},420);
   }
   const drawer=$('jarvis-chat-drawer');
   if(drawer){drawer.style.transition='';drawer.style.transform=''}
  }
  toggle.addEventListener('touchstart',down,{passive:true});
  toggle.addEventListener('touchmove',move,{passive:true});
  toggle.addEventListener('touchend',up,{passive:true});
  toggle.addEventListener('pointerdown',e=>{if(e.pointerType==='mouse')down(e)});
  toggle.addEventListener('pointermove',e=>{if(e.pointerType==='mouse')move(e)});
  toggle.addEventListener('pointerup',e=>{if(e.pointerType==='mouse')up()});
 }
})();
</script>
"""
    h = h.replace("</body>", refinements + "\n</body>")
htmlp.write_text(h, encoding="utf-8")


# vNext.2: reflect the live onboarding class, lower the status label, and use a bare wide chat chevron.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
if 'id="jarvis-mobile-refinements-vnext2"' not in h:
    patch = r"""
<style id="jarvis-mobile-refinements-vnext2">
@media(max-width:700px){
  /* The onboarding controller removes .configurando on completion; do not rely on stale boot flags. */
  body.jarvis-setup-pending #topo #btn-config,
  body.jarvis-setup-pending #btn-mudo,
  body.jarvis-setup-pending #jarvis-chat-toggle,
  body.jarvis-setup-pending #jarvis-chat-drawer{display:none!important}
  #simples-status{top:calc(50% + 94px)!important}
  #jarvis-chat-toggle{
    width:76px!important;
    height:48px!important;
    padding:0!important;
    border:0!important;
    outline:0!important;
    border-radius:0!important;
    background:transparent!important;
    box-shadow:none!important;
    backdrop-filter:none!important;
    -webkit-backdrop-filter:none!important;
    color:var(--primaria)!important;
    font:700 42px/1 sans-serif!important;
    letter-spacing:-.12em!important;
    text-shadow:0 0 12px rgba(65,205,185,.28);
    display:flex!important;
    align-items:center!important;
    justify-content:center!important;
  }
  body.jarvis-chat-open #jarvis-chat-toggle{
    background:transparent!important;
    box-shadow:none!important;
    transform:translateX(-50%) rotate(180deg)!important;
  }
}
</style>
<script id="jarvis-mobile-refinements-vnext2">
(function(){
 const body=document.body, toggle=document.getElementById('jarvis-chat-toggle');
 const gear=document.getElementById('btn-config'),mic=document.getElementById('btn-mudo');
 function pending(){
  /* The actual onboarding shell class is authoritative. Intro animation also stays uncluttered. */
  return body.classList.contains('configurando')||body.classList.contains('jarvis-intro-active');
 }
 function sync(){
  const hide=pending();
  body.classList.toggle('jarvis-setup-pending',hide);
  if(gear)gear.style.pointerEvents=hide?'none':'';
  if(mic)mic.style.pointerEvents=hide?'none':'';
  if(!hide){
   [gear,mic,toggle].forEach(el=>{if(el){el.style.removeProperty('display');el.style.removeProperty('visibility')}});
  }
 }
 sync();
 const mo=new MutationObserver(sync);
 mo.observe(body,{attributes:true,attributeFilter:['class']});
 /* Poll briefly because onboarding may be completed by changing its own controller state. */
 let checks=0;
 const timer=setInterval(()=>{sync();if(++checks>80)clearInterval(timer)},250);
 if(toggle){
  let y0=0,y1=0,drag=false,swiped=false;
  const apply=open=>{
   body.classList.toggle('jarvis-chat-open',open);
   toggle.textContent=open?'⌄':'⌃';
   toggle.setAttribute('aria-label',open?'Fechar conversa':'Abrir conversa');
  };
  /* One click handler only: stop the older bubble handler to avoid a double toggle. */
  toggle.addEventListener('click',e=>{
   e.preventDefault();e.stopImmediatePropagation();
   if(swiped){swiped=false;return}
   apply(!body.classList.contains('jarvis-chat-open'));
  },true);
  const down=e=>{const p=e.touches?e.touches[0]:e;y0=y1=p.clientY;drag=true;swiped=false};
  const move=e=>{if(!drag)return;const p=e.touches?e.touches[0]:e;y1=p.clientY;if(Math.abs(y0-y1)>8)swiped=true};
  const up=()=>{
   if(!drag)return;drag=false;
   const d=y0-y1;
   if(Math.abs(d)>24){apply(d>0);swiped=true;setTimeout(()=>swiped=false,380)}
  };
  toggle.addEventListener('touchstart',down,{passive:true});
  toggle.addEventListener('touchmove',move,{passive:true});
  toggle.addEventListener('touchend',up,{passive:true});
  toggle.addEventListener('pointerdown',e=>{if(e.pointerType==='mouse')down(e)});
  toggle.addEventListener('pointermove',e=>{if(e.pointerType==='mouse')move(e)});
  toggle.addEventListener('pointerup',e=>{if(e.pointerType==='mouse')up()});
 }
})();
</script>
"""
    h = h.replace("</body>", patch + "\n</body>")
htmlp.write_text(h, encoding="utf-8")
