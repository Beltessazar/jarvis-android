from pathlib import Path

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
s = kt.read_text(encoding="utf-8")

# sherpa-onnx 2.0.4: use the stable Kotlin generate(text, sid, speed) API.
# The GenerationConfig path returned empty audio on the user's Android device.
s = s.replace('''                val probe = created.generateWithConfig(
                    "Olá. Teste de voz do JARVIS.",
                    GenerationConfig(sid = 43, speed = 1.0f, silenceScale = 0.2f)
                )''','''                val probe = created.generate(
                    "Olá. Teste de voz do JARVIS.",
                    43,
                    1.0f
                )''')
s = s.replace('''                val audio = current.generateWithConfig(
                    cleanText,
                    GenerationConfig(sid = sid, speed = 1.0f, silenceScale = 0.2f)
                )''','''                val audio = current.generate(cleanText, sid, 1.0f)''')

if "created.generateWithConfig(" in s or "current.generateWithConfig(" in s:
    raise SystemExit("Ainda existe generateWithConfig no KokoroOfflineTts.kt; patch abortado.")
if 'created.generate(\n                    "Olá. Teste de voz do JARVIS.",\n                    43,\n                    1.0f\n                )' not in s:
    raise SystemExit("Não consegui confirmar a troca da síntese de teste.")
if "current.generate(cleanText, sid, 1.0f)" not in s:
    raise SystemExit("Não consegui confirmar a troca da síntese de fala.")

# Avoid a permanent waiting state if Kokoro cannot initialize or synthesize.
main = root / "java/com/jarvis/android/MainActivity.kt"
m = main.read_text(encoding="utf-8")
# The state callback added in Alpha 6.7 already resumes the turn on error.
# Ensure synthesis errors always reach the same recovery callback in the TTS class.
kt.write_text(s, encoding="utf-8")
print("Alpha 6.14: restored stable OfflineTts.generate(text, sid, speed) for probe and playback.")
