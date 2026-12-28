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
            val maxChars = if (chunks.isEmpty()) 90 else 160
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
                if (combinedLength <= (if (chunks.isEmpty()) 90 else 160)) { if (pending.isNotEmpty()) pending.append(' '); pending.append(remaining) }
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

                for ((pieceIndex, piece) in pieces.withIndex()) {
                    val phonemes = phonemeCodepoints(piece)
                    if (phonemes.isEmpty() || phonemes.all { it.isEmpty() }) {
                        error("Piper não produziu fonemas utilizáveis para a frase " + (pieceIndex + 1))
                    }
                    val genConfig = GenerationConfig(
                        sid = sid, speed = 1.0f, phonemeCodepoints = phonemes
                    )
                    val synthesisStarted = SystemClock.elapsedRealtime()
                    val audio = current.generateWithConfig("", genConfig)
                    val synthesisMs = SystemClock.elapsedRealtime() - synthesisStarted
                    totalSynthesisMs += synthesisMs
                    val samples = audio.samples
                    val sampleRate = audio.sampleRate
                    if (samples.isEmpty() || sampleRate <= 0) {
                        error("Kokoro não gerou áudio válido para a frase " + (pieceIndex + 1))
                    }
                    if (outputSampleRate == 0) outputSampleRate = sampleRate
                    if (sampleRate != outputSampleRate) error("A taxa de áudio mudou durante a fala.")

                    if (track == null) {
                        val minBuffer = AudioTrack.getMinBufferSize(
                            sampleRate, AudioFormat.CHANNEL_OUT_MONO,
                            AudioFormat.ENCODING_PCM_16BIT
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

                        // First audible output begins after only the first phrase is synthesized.
                        diagAudioStartMs = SystemClock.elapsedRealtime() - utteranceStarted
                        diagUpdatedAt = System.currentTimeMillis()
                        android.util.Log.i("JarvisLatency", "first_audio_after_ms=" + diagAudioStartMs)
                        val startedTrack = track ?: error("AudioTrack não foi criado.")
                        startedTrack.play()
                    }

                    val outputTrack = track ?: error("AudioTrack não inicializado.")
                    val chunk = ShortArray(4096)
                    var offset = 0
                    while (offset < samples.size) {
                        val count = minOf(chunk.size, samples.size - offset)
                        for (i in 0 until count) {
                            chunk[i] = (samples[offset + i].coerceIn(-1f, 1f) * 32767f).toInt().toShort()
                        }
                        var written = 0
                        while (written < count) {
                            val n = outputTrack.write(chunk, written, count - written, AudioTrack.WRITE_BLOCKING)
                            if (n < 0) error("Falha ao enviar áudio para a saída do aparelho: " + n)
                            written += n
                        }
                        offset += count
                    }
                    totalSamples += samples.size.toLong()
                    android.util.Log.i(
                        "JarvisLatency",
                        "kokoro_chunk_ms=" + synthesisMs + "; chunk=" + (pieceIndex + 1) +
                            "/" + pieces.size + "; chars=" + piece.length
                    )
                }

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
