from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
main = root / "java/com/jarvis/android/MainActivity.kt"
k = main.read_text(encoding="utf-8")

# Do not open the microphone just because the WebView finished loading.
auto = 'webViewClient=object:WebViewClient(){override fun onPageFinished(view:WebView?,url:String?){super.onPageFinished(view,url);if((prefs.getString("gemini_key","")?:"").isNotBlank())handler.postDelayed({startVoice()},1100)}};addJavascriptInterface'
if auto in k:
    k = k.replace(auto, 'webViewClient=WebViewClient();addJavascriptInterface', 1)

# Resume only after onboarding has actually been saved.
k = k.replace('handler.postDelayed({if(!isFinishing)startVoice()},700)',
              'handler.postDelayed({if(!isFinishing && prefs.getBoolean("setup_done",false) && (prefs.getString("gemini_key","")?:"").isNotBlank())startVoice()},700)')
k = k.replace('prefs.edit().putBoolean("setup_complete",true).apply();',
              'prefs.edit().putBoolean("setup_complete",true).putBoolean("setup_done",true).apply();')
k = k.replace('if(!micActive)handler.postDelayed({startVoice()},350)',
              'if(!micActive && prefs.getBoolean("setup_done",false))handler.postDelayed({startVoice()},350)')

# Gemini TTS: keep delivery instructions out of the verbatim transcript.
old = 'JSONObject().put("text","Fale em português brasileiro, com tom de mordomo britânico educado, calmo e cordial. Leia exatamente este texto: $text")'
new = 'JSONObject().put("text",text).put("speechMetadata",JSONObject().put("style","Português brasileiro; voz de mordomo britânico, calma, cordial e natural."))'
if old in k:
    k = k.replace(old, new, 1)
elif 'put("speechMetadata"' not in k:
    raise SystemExit("Não encontrei o texto de instruções do Gemini TTS para separar do texto falado.")

# Never silently fall back to the Android/Google voice if Gemini TTS fails.
old_fallback = 'runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.addLine(\'sistema\',${JSONObject.quote("Voz Gemini indisponível; usando a voz local: "+message)})",null);speak(text)}'
new_fallback = 'runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.addLine(\'sistema\',${JSONObject.quote("Falha na voz Gemini: "+message)})",null);resumeAfterTurn()}'
k = k.replace(old_fallback, new_fallback)
k = k.replace(';speak(text)}', ';resumeAfterTurn()}')

# Give the conversation model a concise, explicit instruction and lower randomness.
k = k.replace('.put("generationConfig",JSONObject().put("maxOutputTokens",400).put("temperature",0.7))',
              '.put("systemInstruction",JSONObject().put("parts",JSONArray().put(JSONObject().put("text","Você é J.A.R.V.I.S., assistente de voz em português brasileiro. Responda somente ao pedido claramente reconhecido. Seja objetivo, cordial e breve, com no máximo três frases. Se a fala estiver ambígua ou incompleta, peça para a pessoa repetir; não invente contexto nem transforme ruídos em pedidos."))))\n    .put("generationConfig",JSONObject().put("maxOutputTokens",180).put("temperature",0.35))')

main.write_text(k, encoding="utf-8")

# Reliable resumable downloads: preserve partial bytes and continue with HTTP Range.
kt = root / "java/com/jarvis/android/SherpaOfflineAsr.kt"
s = kt.read_text(encoding="utf-8")
old_download = '''                    if (!modelFile.exists() || modelFile.length() != size || sha256(modelFile) != hash) {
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
                    }'''
new_download = '''                    downloadResumable(modelFile, name, hash, size)
                    if (!startRequested) return@thread'''
if old_download in s:
    s = s.replace(old_download, new_download, 1)
elif 'downloadResumable(modelFile, name, hash, size)' not in s:
    raise SystemExit("Não encontrei o bloco de download Alpha 5.")

if 'private fun downloadResumable(' not in s:
    helper = r"""
    private fun downloadResumable(file: File, name: String, expectedHash: String, expectedSize: Long) {
        if (file.exists() && file.length() == expectedSize && sha256(file) == expectedHash) return
        file.parentFile?.mkdirs()
        var attempt = 0
        var lastError: Exception? = null
        while (attempt < 7) {
            if (!startRequested) return
            var connection: HttpURLConnection? = null
            try {
                var offset = if (file.exists()) file.length() else 0L
                if (offset > expectedSize) { file.delete(); offset = 0L }
                connection = (URL(BASE + name).openConnection() as HttpURLConnection).apply {
                    connectTimeout = 30000
                    readTimeout = 180000
                    instanceFollowRedirects = true
                    useCaches = false
                    setRequestProperty("User-Agent", "Jarvis-Android/Alpha-6")
                    if (offset > 0L) setRequestProperty("Range", "bytes=$offset-")
                }
                val status = connection.responseCode
                if (status !in 200..299) throw IllegalStateException("HTTP $status ao baixar $name")
                val append = offset > 0L && status == HttpURLConnection.HTTP_PARTIAL
                if (!append) { file.delete(); offset = 0L }
                connection.inputStream.use { input ->
                    java.io.FileOutputStream(file, append).use { output ->
                        val buffer = ByteArray(64 * 1024)
                        while (true) {
                            if (!startRequested) break
                            val count = input.read(buffer)
                            if (count < 0) break
                            output.write(buffer, 0, count)
                        }
                        output.fd.sync()
                    }
                }
                connection.disconnect()
                connection = null
                if (!startRequested) return
                if (file.length() == expectedSize) {
                    if (sha256(file) == expectedHash) return
                    file.delete()
                    throw IllegalStateException("SHA-256 inválido em $name; arquivo será baixado novamente.")
                }
                if (file.length() > expectedSize) {
                    file.delete()
                    throw IllegalStateException("Tamanho excedido ao baixar $name.")
                }
                lastError = IllegalStateException("Download incompleto de $name (${file.length()}/$expectedSize bytes).")
            } catch (e: Exception) {
                lastError = e
                if (e.message?.contains("HTTP 4") == true) throw e
            } finally {
                try { connection?.disconnect() } catch (_: Exception) {}
            }
            attempt++
            if (attempt < 7 && startRequested) try { Thread.sleep(600L * attempt) } catch (_: InterruptedException) {
                Thread.currentThread().interrupt()
                throw IllegalStateException("Download interrompido.")
            }
        }
        throw IllegalStateException("Não foi possível concluir $name após 7 tentativas: " + (lastError?.message ?: "erro de rede"))
    }

"""
    marker = '    private fun sha256(file: File): String {'
    if marker not in s: raise SystemExit("Não encontrei sha256 para inserir o download retomável.")
    s = s.replace(marker, helper + marker, 1)

# More conservative voice activity gating and a longer minimum utterance.
s = s.replace('maxOf(560f, noiseFloor * 2.25f)', 'maxOf(680f, noiseFloor * 2.55f)')
s = s.replace('voicedSamples >= RATE * 3 / 4', 'voicedSamples >= RATE * 9 / 10')
s = s.replace('silenceSamples >= RATE * 0.72', 'silenceSamples >= RATE * 0.82')

# Reject short noise hallucinations and repeated-token loops from Whisper.
old_decode = '''            val text = r.getResult(stream).text.trim()
            stream.release()
            if (text.isNotBlank()) onText(text)'''
new_decode = r'''            val text = r.getResult(stream).text.trim()
            stream.release()
            val tokens = text.lowercase()
                .replace(Regex("[^\p{L}\p{N} ]"), " ")
                .trim().split(Regex("\s+")).filter { it.isNotBlank() }
            val repeated = tokens.size >= 5 && tokens.zipWithNext().count { it.first == it.second } >= tokens.size / 2
            val longSingleWord = tokens.size == 1 && samples.size >= RATE * 1.4
            if (text.isNotBlank() && !repeated && (tokens.size >= 2 || longSingleWord)) onText(text)'''
if old_decode in s:
    s = s.replace(old_decode, new_decode, 1)
elif 'val repeated = tokens.size' in s and 'val longSingleWord' not in s:
    s = s.replace('if (text.isNotBlank() && !repeated) onText(text)',
                  'val longSingleWord = tokens.size == 1 && samples.size >= RATE * 1.4\\n            if (text.isNotBlank() && !repeated && (tokens.size >= 2 || longSingleWord)) onText(text)', 1)
elif 'val longSingleWord' not in s:
    raise SystemExit("Não encontrei o trecho de decodificação para aplicar o filtro de ruído.")

# Wait for AudioRecord's worker to finish before opening another recorder.
s = s.replace('''        val rec = recorder
        try { rec?.stop() } catch (_: Exception) {}
        recorder = null''',
'''        val rec = recorder
        try { rec?.stop() } catch (_: Exception) {}
        try { worker?.join(1600) } catch (_: InterruptedException) { Thread.currentThread().interrupt() }
        recorder = null
        worker = null''')
kt.write_text(s, encoding="utf-8")
