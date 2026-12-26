from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/MainActivity.kt"
s = kt.read_text(encoding="utf-8")

# The Android app already ships sherpa-onnx 2.0.4 for offline Whisper ASR.
# Reuse that runtime for Kokoro TTS; the large FP32 model is downloaded on demand.
manager = r'''package com.jarvis.android

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import com.k2fsa.sherpa.onnx.OfflineTts
import com.k2fsa.sherpa.onnx.OfflineTtsConfig
import com.k2fsa.sherpa.onnx.OfflineTtsKokoroModelConfig
import com.k2fsa.sherpa.onnx.OfflineTtsModelConfig
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean
import java.util.zip.ZipInputStream
import kotlin.concurrent.thread
import kotlin.math.max

class KokoroOfflineTts(
    private val context: Context,
    private val onState: (String) -> Unit,
    private val onComplete: () -> Unit
) {
    companion object {
        private const val MODEL_URL = "https://huggingface.co/cristianoaredes/kokoro-pt-br/resolve/main/letrinhas-kokoro-pt.zip"
        private const val MODEL_BYTES_MIN = 300_000_000L
        private val VOICES = mapOf("pm_alex" to 43, "pm_santa" to 44, "pf_dora" to 42)
    }

    private val modelDir = File(context.filesDir, "kokoro-pt-br")
    private val archive = File(context.cacheDir, "kokoro-pt-br.zip")
    private val preparing = AtomicBoolean(false)
    private val worker = Executors.newSingleThreadExecutor { r -> Thread(r, "jarvis-kokoro-tts").apply { isDaemon = true } }
    @Volatile private var engine: OfflineTts? = null
    @Volatile private var selectedVoice = "pm_alex"

    fun setVoice(name: String): Boolean {
        if (!VOICES.containsKey(name)) return false
        selectedVoice = name
        return true
    }

    fun hasModel(): Boolean {
        val model = findFile(modelDir, "model.onnx")
        val voices = findFile(modelDir, "voices.bin")
        val tokens = findFile(modelDir, "tokens.txt")
        return model?.length()?.let { it >= MODEL_BYTES_MIN } == true &&
            voices?.length()?.let { it > 1000L } == true &&
            tokens?.length()?.let { it > 1000L } == true
    }

    fun isReady(): Boolean = engine != null

    fun prepare() {
        if (engine != null || !preparing.compareAndSet(false, true)) return
        thread(name = "jarvis-kokoro-setup") {
            try {
                modelDir.mkdirs()
                if (!hasModel()) {
                    onState("download:0")
                    downloadModel()
                    onState("extract")
                    extractArchive()
                    archive.delete()
                }
                val model = findFile(modelDir, "model.onnx") ?: error("model.onnx não encontrado")
                val voices = findFile(modelDir, "voices.bin") ?: error("voices.bin não encontrado")
                val tokens = findFile(modelDir, "tokens.txt") ?: error("tokens.txt não encontrado")
                val espeak = findDirectory(modelDir, "espeak-ng-data")
                val kokoro = OfflineTtsKokoroModelConfig.builder()
                    .setModel(model.absolutePath)
                    .setVoices(voices.absolutePath)
                    .setTokens(tokens.absolutePath)
                    .setLang("pt")
                    .apply { if (espeak != null) setDataDir(espeak.absolutePath) }
                    .build()
                val modelConfig = OfflineTtsModelConfig.builder()
                    .setKokoro(kokoro)
                    .setNumThreads(max(2, Runtime.getRuntime().availableProcessors().coerceAtMost(4)))
                    .setDebug(false)
                    .setProvider("cpu")
                    .build()
                val config = OfflineTtsConfig.builder()
                    .setModel(modelConfig)
                    .setMaxNumSentences(1)
                    .setSilenceScale(0.2f)
                    .build()
                engine = OfflineTts(config)
                onState("ready")
            } catch (e: Exception) {
                onState("error:" + (e.message ?: "Falha ao preparar o Kokoro"))
            } finally {
                preparing.set(false)
            }
        }
    }

    fun speak(text: String) {
        val current = engine
        if (current == null) {
            onState("error:As vozes Kokoro ainda não estão prontas.")
            onComplete()
            return
        }
        val sid = VOICES[selectedVoice] ?: 43
        worker.execute {
            var track: AudioTrack? = null
            try {
                val audio = current.generate(text, sid, 1.0f)
                val samples = audio.samples
                if (samples.isEmpty()) error("O Kokoro não gerou áudio.")
                val sampleRate = audio.sampleRate
                val minBuffer = AudioTrack.getMinBufferSize(
                    sampleRate, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT
                ).coerceAtLeast(4096)
                track = AudioTrack.Builder()
                    .setAudioAttributes(
                        AudioAttributes.Builder()
                            .setUsage(AudioAttributes.USAGE_ASSISTANT)
                            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                            .build()
                    )
                    .setAudioFormat(
                        AudioFormat.Builder()
                            .setSampleRate(sampleRate)
                            .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                            .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                            .build()
                    )
                    .setBufferSizeInBytes(minBuffer * 4)
                    .setTransferMode(AudioTrack.MODE_STREAM)
                    .build()
                track.play()
                val chunk = ShortArray(4096)
                var offset = 0
                while (offset < samples.size) {
                    val count = minOf(chunk.size, samples.size - offset)
                    for (i in 0 until count) {
                        val value = (samples[offset + i].coerceIn(-1f, 1f) * 32767f).toInt()
                        chunk[i] = value.toShort()
                    }
                    var written = 0
                    while (written < count) {
                        val n = track.write(chunk, written, count - written, AudioTrack.WRITE_BLOCKING)
                        if (n < 0) error("Falha ao enviar áudio para a saída do aparelho: $n")
                        written += n
                    }
                    offset += count
                }
                track.stop()
            } catch (e: Exception) {
                onState("error:" + (e.message ?: "Falha ao reproduzir a voz Kokoro"))
            } finally {
                try { track?.release() } catch (_: Exception) {}
                onComplete()
            }
        }
    }

    private fun downloadModel() {
        var connection: HttpURLConnection? = null
        try {
            connection = (URL(MODEL_URL).openConnection() as HttpURLConnection).apply {
                connectTimeout = 30000
                readTimeout = 180000
                instanceFollowRedirects = true
                setRequestProperty("User-Agent", "JARVIS-Android/Alpha-6.7")
            }
            val status = connection.responseCode
            if (status !in 200..299) error("HTTP $status ao baixar as vozes.")
            val total = connection.contentLengthLong
            connection.inputStream.use { input ->
                FileOutputStream(archive).use { output ->
                    val buffer = ByteArray(128 * 1024)
                    var received = 0L
                    var lastPercent = -1
                    while (true) {
                        val count = input.read(buffer)
                        if (count < 0) break
                        output.write(buffer, 0, count)
                        received += count
                        if (total > 0L) {
                            val percent = ((received * 100L) / total).toInt().coerceIn(0, 100)
                            if (percent != lastPercent) {
                                lastPercent = percent
                                onState("download:$percent")
                            }
                        }
                    }
                    output.fd.sync()
                }
            }
            if (archive.length() < MODEL_BYTES_MIN) error("O pacote baixado está incompleto.")
        } finally {
            connection?.disconnect()
        }
    }

    private fun extractArchive() {
        val base = modelDir.canonicalFile
        ZipInputStream(archive.inputStream().buffered()).use { zip ->
            while (true) {
                val entry = zip.nextEntry ?: break
                val target = File(modelDir, entry.name).canonicalFile
                if (!target.path.startsWith(base.path + File.separator) && target != base) {
                    error("Caminho inválido dentro do pacote de vozes.")
                }
                if (entry.isDirectory) target.mkdirs() else {
                    target.parentFile?.mkdirs()
                    FileOutputStream(target).use { out -> zip.copyTo(out) }
                }
                zip.closeEntry()
            }
        }
        if (!hasModel()) error("O pacote Kokoro não contém os arquivos esperados.")
    }

    private fun findFile(dir: File, name: String): File? {
        if (!dir.exists()) return null
        dir.listFiles()?.forEach { file ->
            if (file.isFile && file.name == name) return file
            if (file.isDirectory) findFile(file, name)?.let { return it }
        }
        return null
    }

    private fun findDirectory(dir: File, name: String): File? {
        if (!dir.exists()) return null
        dir.listFiles()?.forEach { file ->
            if (file.isDirectory && file.name == name) return file
            if (file.isDirectory) findDirectory(file, name)?.let { return it }
        }
        return null
    }
}
'''
manager_path = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
manager_path.write_text(manager, encoding="utf-8")

# Add a lazy native engine and a single speech dispatcher.
if "private val kokoroOfflineTts" not in s:
    match = re.search(r"class\\s+MainActivity\\b[^\\{]*\\{", s)
    if not match:
        raise SystemExit("Não encontrei a classe MainActivity.")
    marker = match.group(0)
    prop = r'''
 private val kokoroOfflineTts by lazy {
  KokoroOfflineTts(this,
   onState={state->
    runOnUiThread{
     val js="window.jarvisKokoroState && window.jarvisKokoroState("+JSONObject.quote(state)+")"
     try{web.evaluateJavascript(js,null)}catch(_:Exception){}
     if(state=="ready")prefs.edit().putBoolean("kokoro_ready",true).apply()
    }
   },
   onComplete={runOnUiThread{resumeAfterTurn()}}
  )
 }
'''
    s = s.replace(marker, marker + prop, 1)

# Replace the Gemini audio request: Gemini supplies text; Kokoro speaks locally.
a = s.find(" private fun speakGemini(text:String){")
b = s.find("\n private fun speakLocal(s:String){", a)
if a < 0 or b < 0:
    raise SystemExit("Não encontrei os limites da função speakGemini.")
replacement = r''' private fun speakGemini(text:String){
  speakKokoro(text)
 }
 private fun speakKokoro(text:String){
  sherpaAsr?.setMuted(true)
  runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setState('speaking')",null)}
  if(kokoroOfflineTts.isReady()){
   kokoroOfflineTts.speak(text)
   return
  }
  if(kokoroOfflineTts.hasModel())kokoroOfflineTts.prepare()
  // Até o pacote ser baixado e inicializado, manter uma voz local de contingência.
  speakLocal(text)
 }
'''
s = s[:a] + replacement + s[b:]

# Normal assistant and test-sound calls always use the local Kokoro dispatcher.
s = re.sub(
    r' private fun speak\(s:String\)\{[\s\S]*?\n \}',
    ' private fun speak(s:String){ speakKokoro(s) }',
    s, count=1
)

# Expose a small native bridge for download, status, selection and voice samples.
if '"kokoro_download"' not in s:
    anchor = '    "personalization_state"->personalizationState().toString()'
    if anchor not in s:
        anchor = '    "estado_config"->state().toString()'
    cases = r'''    "kokoro_status"->{
     if(kokoroOfflineTts.hasModel() && !kokoroOfflineTts.isReady())kokoroOfflineTts.prepare()
     JSONObject().put("ok",true).put("ready",kokoroOfflineTts.isReady()).put("voice",prefs.getString("kokoro_voice","pm_alex")?:"pm_alex").toString()
    }
    "kokoro_download"->{kokoroOfflineTts.prepare();res(true,"Preparando o pacote de voz Kokoro.").toString()}
    "kokoro_select"->{
     val voice=a.optString(0,"pm_alex")
     if(!kokoroOfflineTts.setVoice(voice))res(false,"Voz Kokoro inválida.").toString()
     else {prefs.edit().putString("kokoro_voice",voice).apply();res(true,"Voz salva.").toString()}
    }
    "kokoro_preview"->{
     val voice=a.optString(0,prefs.getString("kokoro_voice","pm_alex")?:"pm_alex")
     if(kokoroOfflineTts.setVoice(voice)){prefs.edit().putString("kokoro_voice",voice).apply();speakKokoro("Olá. Esta é a voz selecionada para o JARVIS. Como posso ajudar?");res(true,"Amostra Kokoro iniciada.").toString()}
     else res(false,"Voz Kokoro inválida.").toString()
    }
'''
    s = s.replace(anchor, cases + anchor, 1)

# Ensure selected voice is applied on every process start.
if "kokoroOfflineTts.setVoice(prefs.getString" not in s:
    # The lazy property is initialized when a voice is spoken or the UI asks status.
    # Set the selected speaker immediately before each generated utterance.
    manager_path.write_text(
        manager_path.read_text(encoding="utf-8").replace(
            'fun speak(text: String) {\\n        val current = engine',
            'fun speak(text: String) {\\n        val current = engine'
        ), encoding="utf-8"
    )
    s = s.replace('if(kokoroOfflineTts.isReady()){\n   kokoroOfflineTts.speak(text)',
                  'kokoroOfflineTts.setVoice(prefs.getString("kokoro_voice","pm_alex")?:"pm_alex")\n  if(kokoroOfflineTts.isReady()){\n   kokoroOfflineTts.speak(text)',1)

kt.write_text(s, encoding="utf-8")

# A voice picker appears after first setup and remains reachable from a compact VOZ button.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
if 'id="jarvis-kokoro-picker"' not in h:
    ui = r'''
<style id="jarvis-kokoro-picker-css">
#jarvis-kokoro-open{position:fixed;right:12px;bottom:calc(14px + env(safe-area-inset-bottom));z-index:9000;background:rgba(5,24,22,.92);border:1px solid #4ccbb8;color:#9df2e4;border-radius:9px;padding:9px 12px;font:10px monospace;letter-spacing:.14em;display:none}
body.jarvis-setup-complete #jarvis-kokoro-open{display:block}
#jarvis-kokoro-picker{position:fixed;inset:0;z-index:12000;background:rgba(0,4,5,.88);backdrop-filter:blur(14px);display:none;align-items:center;justify-content:center;padding:14px}
#jarvis-kokoro-picker.open{display:flex}
#jarvis-kokoro-picker .kp-sheet{width:min(520px,100%);max-height:92dvh;overflow:auto;background:#071817;border:1px solid #3fcbb7;border-radius:16px;padding:18px;color:#e3f6f2;box-shadow:0 20px 70px #000}
#jarvis-kokoro-picker h2{font:13px monospace;letter-spacing:.18em;color:#76e4d2;margin:0 0 7px}
#jarvis-kokoro-picker .kp-sub{font:12px sans-serif;color:#91b8b1;line-height:1.5;margin-bottom:13px}
#jarvis-kokoro-picker .kp-voice{display:flex;align-items:center;gap:10px;padding:11px;margin:8px 0;border:1px solid #234c47;border-radius:10px;background:#0a211f}
#jarvis-kokoro-picker .kp-voice.selected{border-color:#5ee0ca;background:#10312d}
#jarvis-kokoro-picker .kp-voice input{accent-color:#4dd4be}
#jarvis-kokoro-picker .kp-name{font:12px monospace;color:#e0fff8}
#jarvis-kokoro-picker .kp-desc{font:11px sans-serif;color:#8db7af;margin-top:3px}
#jarvis-kokoro-picker button{border:1px solid #2c7168;border-radius:8px;padding:10px 12px;background:#0b2925;color:#d6fff7;font:11px monospace}
#jarvis-kokoro-picker .kp-actions{display:flex;gap:8px;margin-top:13px}
#jarvis-kokoro-picker .kp-actions button:last-child{flex:1;background:#155247;border-color:#57d9c4}
#jarvis-kokoro-picker .kp-status{font:11px sans-serif;color:#a8d8ce;min-height:18px;margin-top:10px;line-height:1.4}
#jarvis-kokoro-picker .kp-progress{height:6px;border-radius:8px;background:#173b36;overflow:hidden;margin-top:8px}
#jarvis-kokoro-picker .kp-progress>i{display:block;width:0;height:100%;background:#53d8c1;transition:width .2s}
</style>
<button id="jarvis-kokoro-open" type="button">VOZ OFFLINE</button>
<div id="jarvis-kokoro-picker" role="dialog" aria-modal="true" aria-label="Escolha da voz offline">
 <div class="kp-sheet">
  <h2>ESCOLHA A VOZ DO J.A.R.V.I.S.</h2>
  <div class="kp-sub">Vozes neurais em português brasileiro, geradas no próprio aparelho. O pacote inicial tem cerca de 329 MB e só precisa ser baixado uma vez.</div>
  <label class="kp-voice selected"><input type="radio" name="kp-voice" value="pm_alex" checked><span><div class="kp-name">Alex · Masculina</div><div class="kp-desc">Voz padrão recomendada</div></span><button type="button" data-preview="pm_alex">OUVIR</button></label>
  <label class="kp-voice"><input type="radio" name="kp-voice" value="pm_santa"><span><div class="kp-name">Santa · Masculina</div><div class="kp-desc">Segunda opção masculina</div></span><button type="button" data-preview="pm_santa">OUVIR</button></label>
  <label class="kp-voice"><input type="radio" name="kp-voice" value="pf_dora"><span><div class="kp-name">Dora · Feminina</div><div class="kp-desc">Opção feminina</div></span><button type="button" data-preview="pf_dora">OUVIR</button></label>
  <div class="kp-status" id="kp-status">Para ouvir as amostras, baixe primeiro o pacote de voz.</div>
  <div class="kp-progress"><i id="kp-progress-fill"></i></div>
  <div class="kp-actions"><button type="button" id="kp-later">AGORA NÃO</button><button type="button" id="kp-download">BAIXAR VOZES E SALVAR</button></div>
 </div>
</div>
<script id="jarvis-kokoro-picker">
(function(){
 const modal=document.getElementById("jarvis-kokoro-picker");
 const status=document.getElementById("kp-status");
 const fill=document.getElementById("kp-progress-fill");
 const download=document.getElementById("kp-download");
 if(!modal)return;
 const invoke=(name,args=[])=>{
  try{return JSON.parse(window.AndroidJarvis.invoke(name,JSON.stringify(args))||"{}")}catch(e){return {ok:false,mensagem:e.message||"Falha de comunicação"}}
 };
 const selected=()=>modal.querySelector('input[name="kp-voice"]:checked')?.value||"pm_alex";
 const setStatus=(s)=>{status.textContent=s};
 const open=()=>{modal.classList.add("open");const r=invoke("kokoro_status");if(r.ready){setStatus("Pacote instalado. As amostras já podem ser reproduzidas.");download.textContent="SALVAR VOZ ESCOLHIDA";fill.style.width="100%"}};
 const close=()=>modal.classList.remove("open");
 document.getElementById("jarvis-kokoro-open")?.addEventListener("click",open);
 document.getElementById("kp-later")?.addEventListener("click",close);
 modal.querySelectorAll('input[name="kp-voice"]').forEach(input=>input.addEventListener("change",()=>{
  modal.querySelectorAll(".kp-voice").forEach(el=>el.classList.toggle("selected",el.contains(input)));
 }));
 modal.querySelectorAll("[data-preview]").forEach(btn=>btn.addEventListener("click",()=>{
  const voice=btn.getAttribute("data-preview");
  const st=invoke("kokoro_status");
  if(!st.ready){setStatus("Baixe o pacote de voz para ouvir as amostras.");return}
  invoke("kokoro_preview",[voice]);setStatus("Gerando amostra offline…");
 }));
 download?.addEventListener("click",()=>{
  const st=invoke("kokoro_status");
  invoke("kokoro_select",[selected()]);
  if(st.ready){setStatus("Voz salva. Ela será usada nas próximas respostas.");close();return}
  setStatus("Baixando o pacote Kokoro. Mantenha o app aberto e a internet ativa…");
  download.disabled=true;download.textContent="BAIXANDO…";
  invoke("kokoro_download");
 });
 window.jarvisKokoroState=function(value){
  if(value==="ready"){fill.style.width="100%";setStatus("Vozes instaladas e prontas. Toque em OUVIR para comparar.");download.disabled=false;download.textContent="SALVAR VOZ ESCOLHIDA";return}
  if(value==="extract"){setStatus("Download concluído. Extraindo e preparando as vozes…");return}
  if(value.startsWith("download:")){const p=Number(value.split(":")[1])||0;fill.style.width=p+"%";setStatus("Baixando vozes Kokoro: "+p+"%.");return}
  if(value.startsWith("error:")){download.disabled=false;download.textContent="TENTAR NOVAMENTE";setStatus(value.slice(6));return}
 };
 let prompted=false;
 const maybePrompt=()=>{
  if(document.body.classList.contains("jarvis-setup-complete")&&!prompted&&!localStorage.getItem("jarvis_kokoro_prompted")){
   prompted=true;localStorage.setItem("jarvis_kokoro_prompted","1");setTimeout(open,650);
  }
 };
 new MutationObserver(maybePrompt).observe(document.body,{attributes:true,attributeFilter:["class"]});
 window.addEventListener("load",maybePrompt);setTimeout(maybePrompt,1200);
})();
</script>
'''
    h = h.replace("</body>", ui + "\n</body>", 1)
htmlp.write_text(h, encoding="utf-8")

print("Alpha 6.7 Kokoro patch applied.")
