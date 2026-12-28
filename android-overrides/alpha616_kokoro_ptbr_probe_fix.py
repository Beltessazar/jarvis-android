from pathlib import Path

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
s = kt.read_text(encoding="utf-8")

s = s.replace('piperPhonemizeText(text, "pt-br")', 'piperPhonemizeText(text, "pt")')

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
elif 'Piper OK; lang=pt;' not in s:
    raise SystemExit("Não encontrei o bloco de validação do Piper.")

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
                    "; sampleRate=" + probe.sampleRate + "; phonemeSentences=" + probePhonemes.size)'''
if old_probe in s:
    s = s.replace(old_probe, new_probe, 1)
elif 'Autoteste Kokoro inválido:' not in s:
    raise SystemExit("Bloco de probe da Alpha 6.15 não encontrado.")

old_audio = '''                val audio = current.generateWithConfig("", genConfig)
                val samples = audio.samples
                if (samples.isEmpty()) error("O Kokoro não gerou áudio.")
                val sampleRate = audio.sampleRate'''
new_audio = '''                if (phonemes.isEmpty() || phonemes.all { it.isEmpty() }) {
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
if old_audio in s:
    s = s.replace(old_audio, new_audio, 1)
elif 'invalid audio; sid=' not in s:
    raise SystemExit("Não encontrei o bloco de síntese normal.")

if 'piperPhonemizeText(text, "pt-br")' in s:
    raise SystemExit("Ainda existe idioma pt-br no Piper.")

kt.write_text(s, encoding="utf-8")
print("Alpha 6.16: Piper pt, probe validation and audio metadata checks applied.")
