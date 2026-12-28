from pathlib import Path

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
s = kt.read_text(encoding="utf-8")

# Measure Piper phonemization independently from Kokoro synthesis.
old = '        val result = requireNotNull(piperPhonemizeText(text, "pt")) { "Piper não retornou resultado." }'
new = '''        val phonemizeStarted = android.os.SystemClock.elapsedRealtime()
        val result = requireNotNull(piperPhonemizeText(text, "pt")) { "Piper não retornou resultado." }
        android.util.Log.i("JarvisLatency", "piper_ms=" +
            (android.os.SystemClock.elapsedRealtime() - phonemizeStarted) +
            "; chars=" + text.length)'''
if old in s:
    s = s.replace(old, new, 1)
elif 'Log.i("JarvisLatency", "piper_ms="' not in s:
    raise SystemExit("Não encontrei a chamada Piper para instrumentar.")

# Measure full Sherpa inference (the audio is fully generated before playback).
old = '                val audio = current.generateWithConfig("", genConfig)'
new = '''                val synthesisStarted = android.os.SystemClock.elapsedRealtime()
                val audio = current.generateWithConfig("", genConfig)
                android.util.Log.i("JarvisLatency", "kokoro_ms=" +
                    (android.os.SystemClock.elapsedRealtime() - synthesisStarted) +
                    "; samples=" + audio.samples.size + "; sampleRate=" + audio.sampleRate)'''
if old in s:
    s = s.replace(old, new, 1)
elif 'Log.i("JarvisLatency", "kokoro_ms="' not in s:
    raise SystemExit("Não encontrei a chamada Kokoro para instrumentar.")

# Mark the transition from synthesis to audio output.
if "track.play()" in s and 'Log.i("JarvisLatency", "audio_track_start")' not in s:
    s = s.replace("                track.play()", '''                android.util.Log.i("JarvisLatency", "audio_track_start")
                track.play()''', 1)
elif "track.play()" not in s:
    raise SystemExit("Não encontrei track.play() para marcar o início da reprodução.")

kt.write_text(s, encoding="utf-8")
print("Latency diagnostics added: Piper, Kokoro inference and AudioTrack start.")
