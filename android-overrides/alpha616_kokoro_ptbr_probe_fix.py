from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
s = kt.read_text(encoding="utf-8")

# PiperPhonemizeResult is nullable; Alpha 6.15 already unwraps it with Elvis.
old_result = 'val result = piperPhonemizeText(text, "pt")'
new_result = 'val result = requireNotNull(piperPhonemizeText(text, "pt")) { "Piper não retornou resultado." }'
if old_result in s:
    s = s.replace(old_result, new_result, 1)
elif re.search(r'val result = piperPhonemizeText\\(text, "pt-br"\\)\\s*\\?:\\s*error', s):
    # Existing Alpha 6.15 null guard is preserved; language is normalized below.
    pass
elif re.search(r'val result = piperPhonemizeText\\(text, "pt"\\)\\s*\\?:\\s*error', s):
    pass
else:
    raise SystemExit("Não encontrei a declaração Piper nem a validação nula existente.")

# Piper's registered language key is Portuguese ("pt").
s = s.replace('piperPhonemizeText(text, "pt-br")', 'piperPhonemizeText(text, "pt")')

# Validate Piper's output before it reaches Sherpa.
old = '''            if (result.numSentences <= 0) error("O fonemizador não retornou frases.")
            return Array(result.numSentences) { index -> result.getPhonemes(index) }'''
new = '''            if (result.numSentences <= 0) error("Piper não retornou frases para o idioma pt.")
            val phonemes = Array(result.numSentences) { index ->
                result.getPhonemes(index).also { values ->
                    if (values.isEmpty()) error("Piper retornou uma frase sem fonemas (índice $index).")
                }
            }
            android.util.Log.i("JarvisKokoro", "Piper OK; lang=pt; sentences=${result.numSentences}; codepoints=${phonemes.sumOf { it.size }}")
            return phonemes'''
if old in s:
    s = s.replace(old, new, 1)
elif "Piper OK; lang=pt;" not in s:
    raise SystemExit("Não encontrei o bloco de validação do Piper.")

# Ensure the startup probe consumes Piper phonemes.
if 'val probePhonemes = phonemeCodepoints("Olá. Teste de voz do JARVIS.")' not in s:
    probe_pattern = r'val probe = created\.generate\(\s*"Olá\. Teste de voz do JARVIS\.",\s*43,\s*1\.0f\s*\)'
    replacement = '''val probePhonemes = phonemeCodepoints("Olá. Teste de voz do JARVIS.")
                val probeConfig = GenerationConfig(sid = 43, speed = 1.0f, phonemeCodepoints = probePhonemes)
                val probe = created.generateWithConfig("", probeConfig)'''
    s, n = re.subn(probe_pattern, replacement, s, count=1)
    if n != 1:
        raise SystemExit("Não encontrei a síntese do autoteste para aplicar fonemas.")

# Validate probe audio metadata.
if "Autoteste Kokoro inválido:" not in s:
    anchor = 'val probe = created.generateWithConfig("", probeConfig)'
    addition = '''val probe = created.generateWithConfig("", probeConfig)
                if (probe.samples.isEmpty() || probe.sampleRate <= 0) {
                    created.release()
                    error("Autoteste Kokoro inválido: samples=" + probe.samples.size +
                        ", sampleRate=" + probe.sampleRate)
                }
                android.util.Log.i("JarvisKokoro", "probe OK; samples=" + probe.samples.size +
                    "; sampleRate=" + probe.sampleRate)'''
    if anchor not in s:
        raise SystemExit("Não encontrei a chamada do autoteste fonetizado.")
    s = s.replace(anchor, addition, 1)

# Replace normal playback with Piper phonemes + GenerationConfig.
old_play = "val audio = current.generate(cleanText, sid, 1.0f)"
new_play = '''val phonemes = phonemeCodepoints(cleanText)
                if (phonemes.isEmpty() || phonemes.all { it.isEmpty() }) {
                    error("Piper não produziu fonemas utilizáveis para a fala.")
                }
                val genConfig = GenerationConfig(sid = sid, speed = 1.0f, phonemeCodepoints = phonemes)
                android.util.Log.i("JarvisKokoro", "generate; sid=" + sid +
                    "; phonemeSentences=" + phonemes.size +
                    "; codepoints=" + phonemes.sumOf { it.size })
                val audio = current.generateWithConfig("", genConfig)'''
if old_play in s:
    s = s.replace(old_play, new_play, 1)
elif 'val audio = current.generateWithConfig("", genConfig)' not in s:
    raise SystemExit("Não encontrei a chamada generate(cleanText, sid, 1.0f) nem uma síntese fonetizada.")

# Do not inject a literal backslash-n into Kotlin source. Keep metadata validation in the runtime probe.
if 'piperPhonemizeText(text, "pt-br")' in s:
    raise SystemExit("Ainda existe idioma pt-br no Piper.")
if "current.generate(cleanText, sid, 1.0f)" in s:
    raise SystemExit("A reprodução normal ainda está chamando generate() sem fonetização.")

kt.write_text(s, encoding="utf-8")
print("Alpha 6.16: Piper pt language, startup probe and normal playback phonemized; Kotlin source newline handling fixed.")
