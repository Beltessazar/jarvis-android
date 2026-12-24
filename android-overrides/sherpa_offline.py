from pathlib import Path
import re

# Add sherpa-onnx Android runtime through JitPack.
settings = Path("jarvis-android-native/settings.gradle.kts")
ss = settings.read_text(encoding="utf-8")
if "https://jitpack.io" not in ss:
    pattern = r"dependencyResolutionManagement\\s*\\{\\s*repositories\\s*\\{[^}]*\\}\\s*\\}"
    replacement = """dependencyResolutionManagement {
    repositories {
        google()
        mavenCentral()
        maven { url = uri("https://jitpack.io") }
    }
}"""
    if re.search(pattern, ss):
        ss = re.sub(pattern, lambda _m: replacement, ss, count=1)
    else:
        ss += "\n\n" + replacement + "\n"
settings.write_text(ss, encoding="utf-8")

gradle = Path("jarvis-android-native/app/build.gradle.kts")
g = gradle.read_text(encoding="utf-8")
if "com.github.k2-fsa.sherpa-onnx:sherpa-onnx" not in g:
    g = g.replace("dependencies {", 'dependencies {\n    implementation("com.github.k2-fsa.sherpa-onnx:sherpa-onnx:v2.0.4")', 1)
gradle.write_text(g, encoding="utf-8")

# A first-run, resumable download of the multilingual INT8 Whisper Tiny model.
# Files are verified by SHA-256 before being accepted.
src = Path("jarvis-android-native/app/src/main/java/com/jarvis/android/SherpaOfflineAsr.kt")
src.write_text(r'''package com.jarvis.android

import android.content.Context
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.media.AudioManager
import android.media.AudioDeviceInfo
import android.os.Process
import com.k2fsa.sherpa.onnx.*
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.Executors
import kotlin.concurrent.thread
import kotlin.math.sqrt

/**
 * On-device multilingual Whisper Tiny. Model downloads once, then all audio
 * recognition is performed locally; no Android SpeechRecognizer/Google service.
 */
class SherpaOfflineAsr(private val context: Context, private val onText: (String) -> Unit,
                       private val onLevel: (Float) -> Unit, private val onState: (String) -> Unit) {
    companion object {
        private const val RATE = 16000
        private const val BASE = "https://huggingface.co/csukuangfj/sherpa-onnx-whisper-tiny/resolve/main/"
        private val FILES = listOf(
            Triple("tiny-encoder.int8.onnx", "d24fb083ae3b1041fc24e97971d60e280c9342201fbb67b0ab428a8b4a51a434", 12937772L),
            Triple("tiny-decoder.int8.onnx", "d2fece8dd42771f1df975c6c0445770d0c292bf7547c2cae04a6c0cc57540925", 89855401L),
            Triple("tiny-tokens.txt", "b34b360dbb493e781e479794586d661700670d65564001f23024971d1f2fa126", 816730L)
        )
    }
    private val running = AtomicBoolean(false)
    private val decoding = AtomicBoolean(false)
    private val decoder = Executors.newSingleThreadExecutor { task -> Thread(task, "sherpa-asr-decode").apply { isDaemon = true; priority = Thread.MIN_PRIORITY } }
    @Volatile private var lastLevelAt = 0L
    @Volatile private var recorder: AudioRecord? = null
    @Volatile private var worker: Thread? = null
    @Volatile private var recognizer: OfflineRecognizer? = null
    private val modelDir = File(context.filesDir, "sherpa-whisper-tiny")

    fun prepareAndStart() {
        if (running.get()) return
        onState("Preparando reconhecimento offline…")
        thread(name = "sherpa-model-setup") {
            try {
                modelDir.mkdirs()
                for ((name, hash, size) in FILES) {
                    val file = File(modelDir, name)
                    if (!file.exists() || file.length() != size || sha256(file) != hash) {
                        file.delete()
                        val conn = (URL(BASE + name).openConnection() as HttpURLConnection)
                        conn.connectTimeout = 20000; conn.readTimeout = 120000
                        conn.setRequestProperty("User-Agent", "Jarvis-Android")
                        conn.inputStream.use { input ->
                            file.outputStream().use { output ->
                                val buf = ByteArray(64 * 1024)
                                while (true) { val n = input.read(buf); if (n < 0) break; output.write(buf, 0, n) }
                            }
                        }
                        conn.disconnect()
                        if (file.length() != size || sha256(file) != hash) throw IllegalStateException("Falha na verificação do arquivo $name")
                    }
                }
                val config = OfflineRecognizerConfig(
                    featConfig = FeatureConfig(sampleRate = RATE, featureDim = 80),
                    modelConfig = OfflineModelConfig(
                        whisper = OfflineWhisperModelConfig(
                            encoder = File(modelDir, "tiny-encoder.int8.onnx").absolutePath,
                            decoder = File(modelDir, "tiny-decoder.int8.onnx").absolutePath,
                            language = "pt", task = "transcribe"
                        ),
                        tokens = File(modelDir, "tiny-tokens.txt").absolutePath,
                        numThreads = 2, debug = false, modelType = "whisper"
                    )
                )
                recognizer = OfflineRecognizer(config = config)
                startRecording()
            } catch (e: Exception) {
                onState("Falha ao preparar escuta offline: " + (e.message ?: "erro desconhecido"))
            }
        }
    }

    private fun sha256(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input -> val b = ByteArray(64 * 1024); while (true) { val n=input.read(b); if(n<0) break; digest.update(b,0,n) } }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }

    private fun startRecording() {
        val min = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        if (min <= 0) throw IllegalStateException("Microfone indisponível")
        val rec = AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, RATE,
            AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, maxOf(min * 2, RATE))
        if (rec.state != AudioRecord.STATE_INITIALIZED) { rec.release(); throw IllegalStateException("Não foi possível abrir o microfone") }
        recorder = rec
        running.set(true)
        rec.startRecording()
        onState("Escuta offline ativa · Sherpa / Whisper")
        worker = thread(name = "sherpa-offline-mic") {
            Process.setThreadPriority(Process.THREAD_PRIORITY_AUDIO)
            val chunk = ShortArray(1600)
            val utterance = ArrayList<Float>(RATE * 12)
            var speechStarted = false
            var silenceSamples = 0
            var voicedSamples = 0
            while (running.get()) {
                val n = try { rec.read(chunk, 0, chunk.size) } catch (_: Exception) { -1 }
                if (n <= 0) continue
                var energy = 0.0
                for (i in 0 until n) { val v = chunk[i].toInt(); energy += v.toDouble() * v.toDouble() }
                val rms = sqrt(energy / n).toFloat()
                val now = android.os.SystemClock.elapsedRealtime()
                if (now - lastLevelAt >= 250L) {
                    lastLevelAt = now
                    val level = ((rms - 180f) / 3500f).coerceIn(0f, 1f)
                    onLevel(level)
                }
                val voiced = rms > 420f
                if (voiced) { speechStarted = true; silenceSamples = 0; voicedSamples += n }
                else if (speechStarted) silenceSamples += n
                if (speechStarted) for (i in 0 until n) utterance.add(chunk[i] / 32768.0f)
                if (speechStarted && (silenceSamples >= RATE * 0.72 || utterance.size >= RATE * 18)) {
                    val audio = utterance.toFloatArray()
                    utterance.clear()
                    speechStarted = false; silenceSamples = 0
                    if (voicedSamples >= RATE / 3 && decoding.compareAndSet(false, true)) {
                        decoder.execute {
                            try { decode(audio) } finally { decoding.set(false) }
                        }
                    }
                    voicedSamples = 0
                }
            }
            try { rec.stop() } catch (_: Exception) {}
            rec.release()
        }
    }

    private fun decode(samples: FloatArray) {
        Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND)
        try {
            onState("Processando fala localmente…")
            val r = recognizer ?: return
            val stream = r.createStream()
            stream.acceptWaveform(samples, RATE)
            r.decode(stream)
            val text = r.getResult(stream).text.trim()
            stream.release()
            if (text.isNotBlank()) onText(text)
            if (running.get()) onState("Escuta offline ativa · Sherpa / Whisper")
        } catch (e: Exception) {
            onState("Erro no reconhecimento offline: " + (e.message ?: "erro"))
        }
    }

    fun stop() {
        running.set(false)
        try { recorder?.stop() } catch (_: Exception) {}
        try { worker?.join(700) } catch (_: Exception) {}
        recorder = null
        onLevel(0f)
        onState("Escuta pausada")
    }
    fun close() {
        stop()
        try { decoder.shutdownNow() } catch (_: Exception) {}
        try { recognizer?.release() } catch (_: Exception) {}
        recognizer = null
    }
}
''', encoding="utf-8")

# Keep the existing Gemini/TTS turn lifecycle working with the continuous Sherpa mic.
main = Path("jarvis-android-native/app/src/main/java/com/jarvis/android/MainActivity.kt")
k = main.read_text(encoding="utf-8")
if "private fun resumeAfterTurn(){" not in k:
    marker = "private fun speakGemini(text:String){"
    helper = """  private fun resumeAfterTurn(){
   processingVoice=false
   runOnUiThread{
    if(micActive)web.evaluateJavascript("window.jarvis && window.jarvis.setState('listening')",null)
    else web.evaluateJavascript("window.jarvis && window.jarvis.setState('idle')",null)
   }
  }
"""
    if marker not in k:
        raise SystemExit("Não foi possível localizar speakGemini para inserir resumeAfterTurn.")
    k = k.replace(marker, helper + "  " + marker, 1)
main.write_text(k, encoding="utf-8")

# Replace the Android SpeechRecognizer path with Sherpa. Keep the existing JS bridge
# so the Gemini conversation pipeline and selected TTS remain unchanged.
main = Path("jarvis-android-native/app/src/main/java/com/jarvis/android/MainActivity.kt")
k = main.read_text(encoding="utf-8")
if "private var sherpaAsr:SherpaOfflineAsr?=null" not in k:
    k = k.replace("private var speech:SpeechRecognizer?=null", "private var speech:SpeechRecognizer?=null\n private var sherpaAsr:SherpaOfflineAsr?=null")
start = k.find(" private fun startVoice(){")
end = k.find(" private fun answerVoice(", start)
if start < 0 or end < 0:
    raise SystemExit("Não foi possível localizar startVoice/answerVoice para integrar o Sherpa.")
replacement = r''' private fun startVoice(){
  if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){
   ActivityCompat.requestPermissions(this,arrayOf(Manifest.permission.RECORD_AUDIO),41);return
  }
  if(sherpaAsr==null){
   sherpaAsr=SherpaOfflineAsr(this,
    onText={words->
     if(micActive){
      processingVoice=true
      runOnUiThread{
       web.evaluateJavascript("window.jarvis && window.jarvis.setState('thinking')",null)
       web.evaluateJavascript("window.jarvisAndroidVoiceResult && window.jarvisAndroidVoiceResult("+JSONObject.quote(words)+")",null)
      }
     }
    },
    onLevel={level->runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setMicTeste($level)",null)}},
    onState={state->runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema',"+JSONObject.quote(state)+")",null)}}
   )
  }
  micActive=true
  sherpaAsr?.prepareAndStart()
 }
'''
k = k[:start] + replacement + k[end:]
# Replace legacy stop/mute paths to stop Sherpa instead of Android SpeechRecognizer.
k = k.replace('try{speech?.cancel();speech?.destroy()}catch(_:Exception){};speech=null', 'try{speech?.cancel();speech?.destroy()}catch(_:Exception){};speech=null;sherpaAsr?.stop()')
k = k.replace('try{speech?.destroy()}catch(_:Exception){};web.destroy()', 'try{speech?.destroy()}catch(_:Exception){};sherpaAsr?.close();web.destroy()')
# If app goes to background, pause the native microphone capture.
if 'sherpaAsr?.stop()' not in k[k.find('override fun onPause()'):k.find('override fun onResume()')]:
    k = k.replace('override fun onPause(){\n  if(micActive){', 'override fun onPause(){\n  if(micActive){\n   sherpaAsr?.stop()')
main.write_text(k, encoding="utf-8")

# Make the Gemini conversation request asynchronous: never block the WebView JS thread.
main = Path("jarvis-android-native/app/src/main/java/com/jarvis/android/MainActivity.kt")
k = main.read_text(encoding="utf-8")
old_dispatch = '"voice_text"->answerVoice(a.optString(0),a.optString(1)).toString()'
new_dispatch = '"voice_text"->{answerVoiceAsync(a.optString(0),a.optString(1));res(true,"Resposta em processamento.").toString()}'
k = k.replace(old_dispatch, new_dispatch)
k = k.replace('web.evaluateJavascript("window.jarvis && window.jarvis.addLine(\\'jarvis\\',${JSONObject.quote(resposta)})",null);speak(resposta)',
              'web.evaluateJavascript("window.jarvis && window.jarvis.addLine(\\'jarvis\\',${JSONObject.quote(resposta)})",null);speakGemini(resposta)')
if "private fun answerVoiceAsync(" not in k:
    marker = "private fun resumeAfterTurn(){"
    helper = """  private fun answerVoiceAsync(text:String,historyRaw:String){
   Thread({
    try{
     val result=answerVoice(text,historyRaw)
     if(!result.optBoolean("ok",false)){
      val message=result.optString("mensagem","Não consegui responder agora.")
      runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema',"+JSONObject.quote(message)+")",null)}
     }
    }catch(e:Exception){
     val message=e.message?:"Falha ao consultar o Gemini."
     runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema',"+JSONObject.quote(message)+")",null);resumeAfterTurn()}
    }
   },"jarvis-gemini-answer").start()
  }

"""
    if marker not in k:
        raise SystemExit("Não foi possível inserir o processamento assíncrono antes de resumeAfterTurn.")
    k = k.replace(marker, helper + marker, 1)
# On missing Gemini credentials, still speak with the installed Android voice.
k = k.replace('if(key.isBlank()){runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.addLine(\\'sistema\\',\\'Configure a chave Gemini para usar esta voz.\\')",null);resumeAfterTurn()};return}',
              'if(key.isBlank()){runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.addLine(\\'sistema\\',\\'Chave Gemini ausente; usando voz local.\\')",null);speak(text)};return}')
main.write_text(k, encoding="utf-8")

# Ensure the lifecycle callback is a member of MainActivity after all rewrites.
k = main.read_text(encoding="utf-8")
if "private fun resumeAfterTurn(){" not in k:
    pos = k.rfind("}")
    if pos < 0:
        raise SystemExit("Não foi possível localizar o fechamento de MainActivity.")
    helper = """
  private fun resumeAfterTurn(){
   processingVoice=false
   runOnUiThread{
    if(micActive)web.evaluateJavascript("window.jarvis && window.jarvis.setState('listening')",null)
    else web.evaluateJavascript("window.jarvis && window.jarvis.setState('idle')",null)
   }
  }

"""
    k = k[:pos] + helper + k[pos:]
main.write_text(k, encoding="utf-8")

# Temporary diagnostic: print generated Kotlin around unresolved compiler locations.
main = Path("jarvis-android-native/app/src/main/java/com/jarvis/android/MainActivity.kt")
for i, line in enumerate(main.read_text(encoding="utf-8").splitlines(), 1):
    if 95 <= i <= 112 or 138 <= i <= 210:
        print(f"MAINACTIVITY:{i}: {line}")
