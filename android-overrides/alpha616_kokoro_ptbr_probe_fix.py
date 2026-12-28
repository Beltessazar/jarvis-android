from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
s = kt.read_text(encoding="utf-8")

# eSpeak NG's registered voice identifier is "pt" (Portuguese), not "pt-br".
s = s.replace('piperPhonemizeText(text, "pt-br")', 'piperPhonemizeText(text, "pt")')

# Validate Piper output before handing codepoints to Sherpa.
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
if old not in s:
    raise SystemExit("Não encontrei o bloco de validação do Piper.")
s = s.replace(old, new, 1)

# Alpha 6.15 already phonemizes the startup probe; validate that same path.
old_probe = '''                val probePhonemes = phonemeCodepoints("Olá. Teste de voz do JARVIS.")
                val probeConfig = GenerationConfig(sid = 43, speed = 1.0f, phonemeCodepoints = probePhonemes)
                val probe = created.generateWithConfig("", probeConfig)'''
new_probe = '''                val probePhonemes = phonemeCodepoints("Olá. Teste de voz do JARVIS.")
                val probeConfig = GenerationConfig(
                    sid = 43,
                    speed = 1.0f,
                    phonemeCodepoints = probePhonemes
                )
                val probe = created.generateWithConfig("", probeConfig)
                if (probe.samples.isEmpty() || probe.sampleRate <= 0) {
                    created.release()
                    error("Autoteste Kokoro inválido: samples=" + probe.samples.size +
                        ", sampleRate=" + probe.sampleRate +
                        ", phonemeSentences=" + probePhonemes.size)
                }
                android.util.Log.i("JarvisKokoro", "probe OK; samples=" + probe.samples.size +
                    "; sampleRate=" + probe.sampleRate + "; phonemeSentences=" + probePhonemes.size)
if old_probe not in s:
    raise SystemExit("Bloco de probe da Alpha 6.15 não encontrado.")
s = s.replace(old_probe, new_probe, 1)

# Reject empty/invalid phonemization and invalid audio metadata before AudioTrack.
old = '''                val audio = current.generateWithConfig("", genConfig)
                val samples = audio.samples
                if (samples.isEmpty()) error("O Kokoro não gerou áudio.")
                val sampleRate = audio.sampleRate'''
new = '''                if (phonemes.isEmpty() || phonemes.all { it.isEmpty() }) {
                    error("Piper não produziu fonemas utilizáveis para a fala.")
                }
                android.util.Log.i("JarvisKokoro", "generate; sid=" + sid +
                    "; phonemeSentences=" + phonemes.size +
                    "; codepoints=" + phonemes.sumOf { it.size })
                val audio = current.generateWithConfig("", genConfig)
                val samples = audio.samples
                val sampleRate = audio.sampleRate
                if (samples.isEmpty() || sampleRate <= 0) {
                    android.util.Log.e("JarvisKokoro", "invalid audio; sid=" + sid +
                        "; samples=" + samples.size + "; sampleRate=" + sampleRate)
                    error("Kokoro retornou áudio inválido: samples=" + samples.size +
                        ", sampleRate=" + sampleRate + ".")
                }'''
if old not in s:
    raise SystemExit("Não encontrei o bloco de síntese normal para adicionar validação.")
s = s.replace(old, new, 1)

# Keep language and phonemizer identifiers aligned and ensure no stale pt-br call remains.
if 'piperPhonemizeText(text, "pt-br")' in s:
    raise SystemExit("Ainda existe idioma pt-br no Piper.")
if 'val probe = created.generateWithConfig(\n                    "Olá.' in s:
    raise SystemExit("O autoteste ainda envia texto cru ao Kokoro.")

kt.write_text(s, encoding="utf-8")
print("Alpha 6.16: Piper pt voice, phoneme validation, pre-phonemized startup probe and audio metadata checks applied.")
