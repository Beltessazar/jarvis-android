from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/SherpaOfflineAsr.kt"
s = kt.read_text(encoding="utf-8")

# A start request survives a pause/resume while the model is being prepared.
if "private val preparing = AtomicBoolean(false)" not in s:
    s = s.replace("private val running = AtomicBoolean(false)",
                  "private val running = AtomicBoolean(false)\n    private val preparing = AtomicBoolean(false)")
if "@Volatile private var startRequested = false" not in s:
    s = s.replace("private val preparing = AtomicBoolean(false)",
                  "private val preparing = AtomicBoolean(false)\n    @Volatile private var startRequested = false")

# Replace preparation with a single-flight state machine. The Whisper files are
# still downloaded/resumed and SHA-256 verified by the existing helper.
a = s.find("    fun prepareAndStart() {")
b = s.find("    private fun sha256(file: File): String {", a)
if a < 0 or b < 0:
    raise SystemExit("Não localizei prepareAndStart/sha256 em SherpaOfflineAsr.kt.")
prepare = r'''    fun prepareAndStart() {
        startRequested = true
        if (running.get()) return
        if (!preparing.compareAndSet(false, true)) return
        onState("Preparando reconhecimento offline…")
        thread(name = "sherpa-model-setup") {
            try {
                modelDir.mkdirs()
                for ((name, hash, size) in FILES) {
                    if (!startRequested) return@thread
                                        val modelFile = File(modelDir, name)
                    if (!modelFile.exists() || modelFile.length() != size || sha256(modelFile) != hash) {
                        modelFile.delete()
                        val connection = (URL(BASE + name).openConnection() as HttpURLConnection)
                        connection.connectTimeout = 30000
                        connection.readTimeout = 180000
                        connection.setRequestProperty("User-Agent", "Jarvis-Android/Alpha-5")
                        connection.inputStream.use { input ->
                            modelFile.outputStream().use { output ->
                                val buffer = ByteArray(64 * 1024)
                                while (true) { val count = input.read(buffer); if (count < 0) break; output.write(buffer, 0, count) }
                            }
                        }
                        connection.disconnect()
                        if (modelFile.length() != size || sha256(modelFile) != hash) throw IllegalStateException("Falha na verificação do arquivo " + name)
                    }
                }
                if (recognizer == null) {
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
                }
                if (startRequested) startRecording()
            } catch (e: Exception) {
                startRequested = false
                onState("Falha ao preparar escuta offline: " + (e.message ?: "erro desconhecido"))
            } finally {
                preparing.set(false)
                // A resume request may arrive while the first preparation is finishing.
                if (startRequested && !running.get()) prepareAndStart()
            }
        }
    }

'''
s = s[:a] + prepare + s[b:]

# startRecording is idempotent and never opens the microphone after a stop request.
s = s.replace("    private fun startRecording() {",
              "    @Synchronized private fun startRecording() {\n        val previousWorker = worker\n        if (previousWorker?.isAlive == true) {\n            try { previousWorker.join(1800) } catch (_: InterruptedException) { Thread.currentThread().interrupt(); return }\n            if (previousWorker.isAlive) throw IllegalStateException(\"A captura anterior ainda está sendo encerrada.\")\n        }\n        if (!startRequested || running.get()) return")
s = s.replace("        running.set(true)\n        rec.startRecording()",
              "        if (!startRequested || !running.compareAndSet(false, true)) { rec.release(); return }\n        try { rec.startRecording() } catch (e: Exception) { running.set(false); rec.release(); throw e }")

# Stop is safe to call repeatedly, including during model download or app backgrounding.
a = s.find("    fun stop() {")
b = s.find("    fun close() {", a)
if a < 0 or b < 0:
    raise SystemExit("Não localizei stop/close em SherpaOfflineAsr.kt.")
stop = r'''    fun stop() {
        startRequested = false
        val wasRunning = running.getAndSet(false)
        val rec = recorder
        try { rec?.stop() } catch (_: Exception) {}
        recorder = null
        try { echoCanceler?.release() } catch (_: Exception) {}
        try { noiseSuppressor?.release() } catch (_: Exception) {}
        echoCanceler = null
        noiseSuppressor = null
        onLevel(0f)
        if (wasRunning) onState("Escuta pausada")
    }
'''
s = s[:a] + stop + s[b:]
# close must cancel any pending model-start request before releasing the recognizer.
s = s.replace("    fun close() {\n        stop()", "    fun close() {\n        stop()")
kt.write_text(s, encoding="utf-8")

# MainActivity: start one warm-up/listening session once the key is saved, so Whisper
# can finish its first model load before the final onboarding screen. startVoice is idempotent.
main = root / "java/com/jarvis/android/MainActivity.kt"
k = main.read_text(encoding="utf-8")
k = k.replace("private var micActive=false", "@Volatile private var micActive=false")
k = k.replace("private var processingVoice=false", "@Volatile private var processingVoice=false")
k = k.replace(
    'if((prefs.getString("gemini_key","")?:"").isNotBlank())handler.postDelayed({startVoice()},1100)',
    'if((prefs.getString("gemini_key","")?:"").isNotBlank())handler.postDelayed({startVoice()},1100)'
)

old = '"concluir_configuracao"->{runOnUiThread{handler.postDelayed({startVoice()},900)};res(true,"Jarvis pronto. Escuta ativada.").toString()}'
new = '"concluir_configuracao"->{prefs.edit().putBoolean("setup_complete",true).apply();runOnUiThread{if(!micActive)handler.postDelayed({startVoice()},350)};res(true,"Configuração concluída. Preparando a escuta.").toString()}'
if old in k:
    k = k.replace(old, new)
elif '"concluir_configuracao"' not in k:
    raise SystemExit("Não localizei a ação concluir_configuracao em MainActivity.kt.")

# Prevent repeated starts from duplicate UI events; onResume sets micActive=false
# before invoking startVoice, so a genuine resume still restarts normally.
if "private fun startVoice(){\n  if(micActive)return" not in k:
    k = k.replace(" private fun startVoice(){\n", " private fun startVoice(){\n  if(micActive)return\n", 1)

# Do not leave a stale thinking/speaking state when the Activity is backgrounded.
k = k.replace("override fun onPause(){\n  if(micActive){",
              "override fun onPause(){\n  if(micActive){\n   processingVoice=false")

# If the model or microphone cannot initialize, clear the active flag so the
# user can retry instead of leaving the mic button permanently latched.
k = k.replace(
    "onState={state->runOnUiThread{web.evaluateJavascript(\"window.jarvis && window.jarvis.addLine('sistema',\"+JSONObject.quote(state)+\")\",null)}}",
    "onState={state->if(state.startsWith(\"Falha\") || state.startsWith(\"Erro\")){micActive=false;processingVoice=false};runOnUiThread{web.evaluateJavascript(\"window.jarvis && window.jarvis.addLine('sistema',\"+JSONObject.quote(state)+\")\",null)}}"
)

main.write_text(k, encoding="utf-8")
