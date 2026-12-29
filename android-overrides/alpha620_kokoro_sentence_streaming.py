from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
s = kt.read_text(encoding="utf-8")

# Stream Kokoro sentence-by-sentence. This keeps the same FP32 model, voices,
# Piper frontend and speaker IDs; it changes only when generated audio is played.
if "private fun splitSpeechChunks(" not in s:
    anchor = "    fun speak(text: String) {"
    helper = r'''    private fun splitSpeechChunks(text: String): List<String> {
        val sentences = Regex("(?<=[.!?;:])\\s+").split(text.trim())
        val chunks = mutableListOf<String>()
        var pending = StringBuilder()
        fun flushPending() {
            val value = pending.toString().trim()
            if (value.isNotEmpty()) chunks.add(value)
            pending = StringBuilder()
        }
        for (sentence in sentences) {
            var remaining = sentence.trim()
            val maxChars = if (chunks.isEmpty()) 220 else 320
            while (remaining.length > maxChars) {
                val room = (maxChars - pending.length - if (pending.isNotEmpty()) 1 else 0).coerceAtLeast(40)
                var cut = remaining.lastIndexOf(' ', minOf(room, remaining.length - 1))
                if (cut < 40) cut = remaining.lastIndexOf(' ', minOf(maxChars, remaining.length - 1))
                if (cut < 1) cut = minOf(maxChars, remaining.length)
                if (pending.isNotEmpty()) { pending.append(' '); pending.append(remaining.substring(0, cut).trim()); flushPending() }
                else chunks.add(remaining.substring(0, cut).trim())
                remaining = remaining.substring(cut).trim()
            }
            if (remaining.isNotEmpty()) {
                val combinedLength = if (pending.isEmpty()) remaining.length else pending.length + 1 + remaining.length
                if (combinedLength <= (if (chunks.isEmpty()) 220 else 320)) { if (pending.isNotEmpty()) pending.append(' '); pending.append(remaining) }
                else { flushPending(); pending.append(remaining) }
            }
        }
        flushPending()
        return chunks.ifEmpty { listOf(text.trim()) }
    }
'''

    if anchor not in s:
        raise SystemExit("Não encontrei speak() para adicionar divisão em frases.")
    s = s.replace(anchor, helper + anchor, 1)

start = s.find("                val speakerCount = current.numSpeakers()", s.find("    fun speak(text: String)"))
end_marker = "                track.stop()"
end = s.find(end_marker, start)
if start < 0 or end < 0:
    raise SystemExit("Não encontrei o bloco completo de síntese/reprodução Kokoro.")
end += len(end_marker)

replacement = r'''                val speakerCount = current.numSpeakers()
                if (sid < 0 || sid >= speakerCount) {
                    error("ID de voz inválido: sid=" + sid + ", speakers=" + speakerCount)
                }
                val cleanText = text.trim().take(4000)
                if (cleanText.isEmpty()) error("O texto para sintetizar está vazio.")

                val utteranceStarted = SystemClock.elapsedRealtime()
                val pieces = splitSpeechChunks(cleanText)
                var totalSynthesisMs = 0L
                var totalSamples = 0L
                var outputSampleRate = 0
                val minBufferBase = AudioTrack.getMinBufferSize(
                    24000, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT
                ).coerceAtLeast(4096)

                val firstPiece = pieces.first()
                val firstPhonemes = phonemeCodepoints(firstPiece)
                if (firstPhonemes.isEmpty() || firstPhonemes.all { it.isEmpty() }) {
                    error("Piper não produziu fonemas utilizáveis para a primeira frase.")
                }
                val firstConfig = GenerationConfig(sid = sid, speed = 1.0f, phonemeCodepoints = firstPhonemes)
                val firstStarted = SystemClock.elapsedRealtime()
                val firstAudio = current.generateWithConfig("", firstConfig)
                totalSynthesisMs += SystemClock.elapsedRealtime() - firstStarted
                // Pre-generate a second, larger phrase before playback starts. This
                // gives the producer time to stay ahead of playback and avoids gaps.
                val secondSamples: FloatArray? = if (pieces.size > 1) {
                    val secondPiece = pieces[1]
                    val secondPhonemes = phonemeCodepoints(secondPiece)
                    if (secondPhonemes.isEmpty() || secondPhonemes.all { it.isEmpty() }) {
                        error("Piper não produziu fonemas utilizáveis para a segunda frase.")
                    }
                    val secondStarted = SystemClock.elapsedRealtime()
                    val secondAudio = current.generateWithConfig(
                        "", GenerationConfig(sid = sid, speed = 1.0f, phonemeCodepoints = secondPhonemes)
                    )
                    totalSynthesisMs += SystemClock.elapsedRealtime() - secondStarted
                    if (secondAudio.samples.isEmpty() || secondAudio.sampleRate != firstAudio.sampleRate) {
                        error("Kokoro gerou áudio inválido para a segunda frase.")
                    }
                    android.util.Log.i("JarvisLatency", "kokoro_prebuffer_ms=" +
                        (SystemClock.elapsedRealtime() - secondStarted) + "; chars=" + secondPiece.length)
                    secondAudio.samples
                } else null
                val sampleRate = firstAudio.sampleRate
                if (firstAudio.samples.isEmpty() || sampleRate <= 0) error("Kokoro não gerou áudio válido para a primeira frase.")
                outputSampleRate = sampleRate

                val minBuffer = AudioTrack.getMinBufferSize(
                    sampleRate, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT
                ).coerceAtLeast(minBufferBase)
                track = AudioTrack.Builder()
                    .setAudioAttributes(
                        AudioAttributes.Builder()
                            .setUsage(AudioAttributes.USAGE_MEDIA)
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

                diagAudioStartMs = SystemClock.elapsedRealtime() - utteranceStarted
                diagUpdatedAt = System.currentTimeMillis()
                android.util.Log.i("JarvisLatency", "first_audio_after_ms=" + diagAudioStartMs)
                val outputTrack = track ?: error("AudioTrack não inicializado.")
                outputTrack.play()

                fun toPcm(samples: FloatArray): ByteArray {
                    val bytes = ByteArray(samples.size * 2)
                    for (i in samples.indices) {
                        val value = (samples[i].coerceIn(-1f, 1f) * 32767f).toInt()
                        bytes[i * 2] = (value and 0xff).toByte()
                        bytes[i * 2 + 1] = ((value shr 8) and 0xff).toByte()
                    }
                    return bytes
                }
                fun writePcm(bytes: ByteArray) {
                    var offset = 0
                    while (offset < bytes.size) {
                        val n = outputTrack.write(bytes, offset, bytes.size - offset, AudioTrack.WRITE_BLOCKING)
                        if (n < 0) error("Falha ao enviar áudio para a saída do aparelho: " + n)
                        offset += n
                    }
                }

                val firstPcm = toPcm(firstAudio.samples)
                val secondPcm = secondSamples?.let { toPcm(it) }
                totalSamples += firstAudio.samples.size.toLong()
                if (secondSamples != null) totalSamples += secondSamples.size.toLong()
                android.util.Log.i("JarvisLatency", "kokoro_chunk_ms=" + (SystemClock.elapsedRealtime() - firstStarted) +
                    "; chunk=1/" + pieces.size + "; chars=" + firstPiece.length)

                // A dedicated producer synthesizes upcoming phrases while AudioTrack
                // continuously consumes already-generated PCM from a small queue.
                val pcmQueue = java.util.concurrent.ArrayBlockingQueue<ByteArray>(2)
                val producerError = java.util.concurrent.atomic.AtomicReference<Throwable?>(null)
                val producer = Thread({
                    try {
                        for (pieceIndex in 2 until pieces.size) {
                            val piece = pieces[pieceIndex]
                            val phonemes = phonemeCodepoints(piece)
                            if (phonemes.isEmpty() || phonemes.all { it.isEmpty() }) {
                                error("Piper não produziu fonemas utilizáveis para a frase " + (pieceIndex + 1))
                            }
                            val config = GenerationConfig(sid = sid, speed = 1.0f, phonemeCodepoints = phonemes)
                            val started = SystemClock.elapsedRealtime()
                            val audio = current.generateWithConfig("", config)
                            val elapsed = SystemClock.elapsedRealtime() - started
                            if (audio.samples.isEmpty() || audio.sampleRate != outputSampleRate) {
                                error("Kokoro gerou áudio inválido ou com taxa diferente no trecho " + (pieceIndex + 1))
                            }
                            totalSynthesisMs += elapsed
                            android.util.Log.i("JarvisLatency", "kokoro_chunk_ms=" + elapsed +
                                "; chunk=" + (pieceIndex + 1) + "/" + pieces.size + "; chars=" + piece.length)
                            pcmQueue.put(toPcm(audio.samples))
                        }
                    } catch (e: Throwable) {
                        producerError.set(e)
                    } finally {
                        try { pcmQueue.put(ByteArray(0)) } catch (_: InterruptedException) {}
                    }
                }, "jarvis-kokoro-producer")

                producer.start()
                writePcm(firstPcm)
                if (secondPcm != null) writePcm(secondPcm)
                while (true) {
                    val nextPcm = pcmQueue.take()
                    if (nextPcm.isEmpty()) break
                    totalSamples += nextPcm.size / 2L
                    writePcm(nextPcm)
                }
                producer.join()
                producerError.get()?.let { throw it }


                diagPiperMs = diagPiperMs.coerceAtLeast(0L)
                diagKokoroMs = totalSynthesisMs
                diagChars = cleanText.length
                diagUpdatedAt = System.currentTimeMillis()
                android.util.Log.i(
                    "JarvisLatency",
                    "kokoro_total_ms=" + totalSynthesisMs +
                        "; first_audio_after_ms=" + diagAudioStartMs +
                        "; chunks=" + pieces.size + "; chars=" + cleanText.length
                )

                val finalTrack = track ?: error("Nenhum áudio foi enviado ao AudioTrack.")
                val playbackDeadline = SystemClock.elapsedRealtime() +
                    ((totalSamples * 1000L / outputSampleRate) + 8000L)
                while (finalTrack.playbackHeadPosition.toLong() < totalSamples &&
                    SystemClock.elapsedRealtime() < playbackDeadline) {
                    Thread.sleep(20)
                }
                finalTrack.stop()'''
s = s[:start] + replacement + s[end:]

# Preserve the diagnostic panel API, but show a relative first-audio delay rather
# than the old absolute elapsedRealtime counter.
kt.write_text(s, encoding="utf-8")
print("Alpha 6.20: Kokoro now synthesizes and plays sentence chunks incrementally; same FP32 model retained.")
