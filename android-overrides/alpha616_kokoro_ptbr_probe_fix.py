from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
s = kt.read_text(encoding="utf-8")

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

# Ensure the startup probe consumes Piper phonemes (Alpha 6.15 may have inserted it already).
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

# Critical: Alpha 6.15 left normal playback on generate(cleanText,...).
# Replace that exact Alpha 6.14-compatible call with Piper phonemes + GenerationConfig.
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

# Reject empty audio and invalid sample rates before AudioTrack.
old_meta = '''                val samples = audio.samples
                if (samples.isEmpty()) error("O Kokoro não gerou áudio.")
                val sampleRate = audio.sampleRate'''
new_meta = '''                val samples = audio.samples
                val sampleRate = audio.sampleRate
                if (samples.isEmpty() || sampleRate <= 0) {
                    android.util.Log.e("JarvisKokoro", "invalid audio; sid=" + sid +
                        "; samples=" + samples.size + "; sampleRate=" + sampleRate)
                    error("Kokoro retornou áudio inválido: samples=" + samples.size +
                        ", sampleRate=" + sampleRate + ".")
                }'''
if old_meta in s:
    s = s.replace(old_meta, new_meta, 1)
elif "invalid audio; sid=" not in s:
    raise SystemExit("Não encontrei a validação de áudio para garantir sampleRate válido.")

if 'piperPhonemizeText(text, "pt-br")' in s:
    raise SystemExit("Ainda existe idioma pt-br no Piper.")
if "current.generate(cleanText, sid, 1.0f)" in s:
    raise SystemExit("A reprodução normal ainda está chamando generate() sem fonetização.")

kt.write_text(s, encoding="utf-8")
print("Alpha 6.16: Piper pt language, startup probe and normal playback phonemized; audio metadata validated.")
