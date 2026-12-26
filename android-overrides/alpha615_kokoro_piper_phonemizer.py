from pathlib import Path

root = Path("jarvis-android-native/app/src/main")
gradle = Path("jarvis-android-native/app/build.gradle.kts")
g = gradle.read_text(encoding="utf-8")
dep = '    implementation("com.github.csukuangfj.piper-phonemize:piper-phonemize:v1.6.1")'
if dep not in g:
    if "dependencies {" not in g:
        raise SystemExit("Bloco dependencies não encontrado no app/build.gradle.kts")
    g = g.replace("dependencies {", "dependencies {\n" + dep, 1)
    gradle.write_text(g, encoding="utf-8")

kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
s = kt.read_text(encoding="utf-8")
# Alpha 6.14 already imports GenerationConfig; keep exactly one import.
lines = s.splitlines()
seen_generation_import = False
clean_lines = []
for line in lines:
    if line.strip() == "import com.k2fsa.sherpa.onnx.GenerationConfig":
        if seen_generation_import:
            continue
        seen_generation_import = True
    clean_lines.append(line)
s = "\n".join(clean_lines) + "\n"
imports = """import com.github.csukuangfj.piper.phonemize.piperPhonemizeInitialize
import com.github.csukuangfj.piper.phonemize.piperPhonemizeText
import com.k2fsa.sherpa.onnx.GenerationConfig
"""
if "piperPhonemizeInitialize" not in s:
    s = s.replace("import com.k2fsa.sherpa.onnx.OfflineTts\n", imports + "import com.k2fsa.sherpa.onnx.OfflineTts\n", 1)

# Piper-phonemize is now an explicit frontend: Sherpa-ONNX 2.x ignores dataDir.
if "piperPhonemizeInitialize(context)" not in s:
    s = s.replace(
        "                val model = findFile(modelDir, \"model.onnx\")",
        """                // Sherpa-ONNX 2.x no longer bundles eSpeak NG. Initialize the
                // separate Piper phonemizer, which carries its own compatible data.
                piperPhonemizeInitialize(context)
                val model = findFile(modelDir, "model.onnx")""",
        1
    )

# Phonemize Brazilian Portuguese outside Sherpa and pass Unicode codepoints.
marker = "    fun speak(text: String) {"
helper = """    private fun phonemeCodepoints(text: String): Array<IntArray> {
        val result = piperPhonemizeText(text, "pt-br")
            ?: error("O fonemizador não conseguiu processar o texto em português brasileiro.")
        try {
            if (result.numSentences <= 0) error("O fonemizador não retornou frases.")
            return Array(result.numSentences) { index -> result.getPhonemes(index) }
        } finally {
            result.close()
        }
    }

"""
if "private fun phonemeCodepoints(" not in s:
    if marker not in s:
        raise SystemExit("Não encontrei a função speak() para inserir o fonemizador.")
    s = s.replace(marker, helper + marker, 1)

# Replace both the onboarding self-test and normal playback with pre-phonemized input.
s = s.replace(
    """val probe = created.generate(
                    "Olá. Teste de voz do JARVIS.",
                    43,
                    1.0f
                )""",
    """val probePhonemes = phonemeCodepoints("Olá. Teste de voz do JARVIS.")
                val probeConfig = GenerationConfig(sid = 43, speed = 1.0f, phonemeCodepoints = probePhonemes)
                val probe = created.generateWithConfig("", probeConfig)"""
)
s = s.replace(
    "val audio = current.generate(text, sid, 1.0f)",
    """val phonemes = phonemeCodepoints(text.trim().take(4000))
                val genConfig = GenerationConfig(sid = sid, speed = 1.0f, phonemeCodepoints = phonemes)
                val audio = current.generateWithConfig("", genConfig)"""
)
if "created.generate(" in s or "current.generate(text, sid, 1.0f)" in s:
    raise SystemExit("Ainda existe chamada generate(text) sem fonemização.")

kt.write_text(s, encoding="utf-8")
print("Alpha 6.15: Piper phonemize pt-br integrated; Sherpa receives phonemeCodepoints.")
