from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/SherpaOfflineAsr.kt"
s = kt.read_text(encoding="utf-8")

# Suspend recognition while Jarvis is speaking or while a turn is being handled.
if "private var muted = false" not in s:
    s = s.replace("private val running = AtomicBoolean(false)", "private val running = AtomicBoolean(false)\n    @Volatile private var muted = false")
if "fun setMuted(value: Boolean)" not in s:
    marker = "    fun prepareAndStart() {"
    s = s.replace(marker, """    fun setMuted(value: Boolean) {
        muted = value
        if (value) onLevel(0f)
    }

""" + marker, 1)

# Add Android acoustic echo cancellation and noise suppression to the AudioRecord session.
if "AcousticEchoCanceler" not in s:
    s = s.replace("import android.media.AudioManager", "import android.media.AudioManager\nimport android.media.audiofx.AcousticEchoCanceler\nimport android.media.audiofx.NoiseSuppressor")
if "private var echoCanceler:" not in s:
    s = s.replace("@Volatile private var recorder: AudioRecord? = null",
                  "@Volatile private var recorder: AudioRecord? = null\n    private var echoCanceler: AcousticEchoCanceler? = null\n    private var noiseSuppressor: NoiseSuppressor? = null")
if "echoCanceler = AcousticEchoCanceler.create" not in s:
    s = s.replace("recorder = rec\n        running.set(true)",
"""recorder = rec
        try {
            if (AcousticEchoCanceler.isAvailable()) {
                echoCanceler = AcousticEchoCanceler.create(rec.audioSessionId)?.apply { enabled = true }
            }
            if (NoiseSuppressor.isAvailable()) {
                noiseSuppressor = NoiseSuppressor.create(rec.audioSessionId)?.apply { enabled = true }
            }
        } catch (_: Exception) { }
        running.set(true)""")

# Drop every captured frame while muted; this prevents TTS playback from becoming a user command.
if "if (muted) {" not in s:
    s = s.replace("                if (n <= 0) continue\n                var energy = 0.0",
"""                if (n <= 0) continue
                if (muted) {
                    utterance.clear()
                    speechStarted = false
                    silenceSamples = 0
                    voicedSamples = 0
                    onLevel(0f)
                    continue
                }
                var energy = 0.0""")

# Adaptive noise floor and longer minimum speech duration reduce false activations from taps/fans.
if "var noiseFloor = 260f" not in s:
    s = s.replace("            var voicedSamples = 0",
                  "            var voicedSamples = 0\n            var noiseFloor = 260f")
s = s.replace("                val voiced = rms > 560f",
"""                val threshold = maxOf(560f, noiseFloor * 2.25f)
                val voiced = rms > threshold
                if (!speechStarted && !voiced) noiseFloor = (noiseFloor * 0.94f + rms * 0.06f).coerceIn(120f, 1800f)""")
s = s.replace("                val voiced = rms > 420f",
"""                val threshold = maxOf(560f, noiseFloor * 2.25f)
                val voiced = rms > threshold
                if (!speechStarted && !voiced) noiseFloor = (noiseFloor * 0.94f + rms * 0.06f).coerceIn(120f, 1800f)""")
s = s.replace("if (voicedSamples >= RATE * 3 / 5 && decoding.compareAndSet(false, true))",
              "if (voicedSamples >= RATE * 3 / 4 && decoding.compareAndSet(false, true))")
s = s.replace("if (voicedSamples >= RATE / 3 && decoding.compareAndSet(false, true))",
              "if (voicedSamples >= RATE * 3 / 4 && decoding.compareAndSet(false, true))")

# Release audio effects along with the recorder.
if "echoCanceler?.release()" not in s:
    s = s.replace("        recorder = null\n        onLevel(0f)",
"""        recorder = null
        try { echoCanceler?.release() } catch (_: Exception) {}
        try { noiseSuppressor?.release() } catch (_: Exception) {}
        echoCanceler = null
        noiseSuppressor = null
        onLevel(0f)""")
kt.write_text(s, encoding="utf-8")

# Prevent duplicate recognition callbacks and gate listening until the current answer has finished.
main = root / "java/com/jarvis/android/MainActivity.kt"
k = main.read_text(encoding="utf-8")
k = k.replace("if(micActive){\n      processingVoice=true",
              "if(micActive && !processingVoice){\n      processingVoice=true\n      sherpaAsr?.setMuted(true)")
k = k.replace("if(micActive){\n      processingVoice=true\n",
              "if(micActive && !processingVoice){\n      processingVoice=true\n      sherpaAsr?.setMuted(true)\n")
if "sherpaAsr?.setMuted(false)" not in k:
    k = k.replace("private fun resumeAfterTurn(){\n   processingVoice=false",
                  "private fun resumeAfterTurn(){\n   sherpaAsr?.setMuted(false)\n   processingVoice=false")
# Also mute for manually triggered TTS/test speech, and resume after it ends.
k = k.replace("private fun speak(s:String){\n", "private fun speak(s:String){\n  sherpaAsr?.setMuted(true)\n")
# Stop any older Gemini audio before starting a new speech response.
if "private var activeGeminiPlayer:MediaPlayer?=null" not in k:
    k = k.replace("private var sherpaAsr:SherpaOfflineAsr?=null",
                  "private var sherpaAsr:SherpaOfflineAsr?=null\n private var activeGeminiPlayer:MediaPlayer?=null")
k = k.replace(" private fun speakGemini(text:String){\n",
""" private fun speakGemini(text:String){
  try{activeGeminiPlayer?.stop()}catch(_:Exception){}
  try{activeGeminiPlayer?.release()}catch(_:Exception){}
  activeGeminiPlayer=null
  sherpaAsr?.setMuted(true)
""")
k = k.replace("player=MediaPlayer()\n", "player=MediaPlayer()\n      activeGeminiPlayer=player\n")
k = k.replace("player?.setOnCompletionListener{mp->try{mp.release()}catch(_:Exception){};file.delete();resumeAfterTurn()}",
"""player?.setOnCompletionListener{mp->try{mp.release()}catch(_:Exception){};if(activeGeminiPlayer===mp)activeGeminiPlayer=null;file.delete();resumeAfterTurn()}""")
k = k.replace("player?.setOnErrorListener{mp,what,extra->try{mp.release()}catch(_:Exception){};file.delete();web.evaluateJavascript",
"""player?.setOnErrorListener{mp,what,extra->try{mp.release()}catch(_:Exception){};if(activeGeminiPlayer===mp)activeGeminiPlayer=null;file.delete();web.evaluateJavascript""")
# A late completion callback must not restart listening if a newer response owns the player.
main.write_text(k, encoding="utf-8")

# Remove the old onboarding click hook that called native completion three times.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
start = h.find('<script id="jarvis-alpha11-fixes">')
if start >= 0:
    end = h.find("</script>", start)
    block = h[start:end]
    block2, count = re.subn(r'\s*document\.addEventListener\("click",function\(e\)\{[\s\S]*?\},true\);\s*', "\n", block, count=1)
    if count:
        h = h[:start] + block2 + h[end:]
# Publish the selected visual ID as a stable machine-readable state for the face layer.
needle = "    el.nomeVisual.textContent = defAtual.nome || defAtual.id;"
if "document.body.dataset.jarvisVisual" not in h:
    h = h.replace(needle, "    document.body.dataset.jarvisVisual = defAtual.id;\n" + needle, 1)
h = h.replace('const active=!!name&&(name.textContent||"").trim().toLowerCase()==="rosto";',
              'const active=(document.body.dataset.jarvisVisual||"")==="rosto" || (!!name&&(name.textContent||"").trim().toLowerCase()==="rosto");')
# If visual state changes before the label observer fires, the face still follows the body state.
if 'new MutationObserver(syncVisual).observe(document.body' not in h:
    h = h.replace('if(name)new MutationObserver(syncVisual).observe(name,{childList:true,subtree:true,characterData:true});',
                  'if(name)new MutationObserver(syncVisual).observe(name,{childList:true,subtree:true,characterData:true});\n    new MutationObserver(syncVisual).observe(document.body,{attributes:true,attributeFilter:["data-jarvis-visual"]});')
htmlp.write_text(h, encoding="utf-8")
