from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
s = kt.read_text(encoding="utf-8")

s = s.replace("import java.util.zip.ZipInputStream", "import java.util.zip.ZipFile")
if "import java.util.zip.ZipFile" not in s:
    s = s.replace("import java.util.zip.", "import java.util.zip.ZipFile\nimport java.util.zip.", 1)

helpers = r'''
    private fun findModelAsset(): File? =
        modelDir.walkTopDown().firstOrNull {
            it.isFile && it.name.endsWith(".onnx", true) && it.length() >= MODEL_BYTES_MIN
        }
    private fun findVoicesAsset(): File? =
        modelDir.walkTopDown().firstOrNull {
            it.isFile && it.extension.equals("bin", true) && it.name.contains("voices", true) && it.length() > 1000L
        }
    private fun findTokensAsset(): File? =
        modelDir.walkTopDown().firstOrNull {
            it.isFile && it.name.equals("tokens.txt", true) && it.length() > 0L
        }
    private fun validateExtractedPackage() {
        val model = findModelAsset()
        val voices = findVoicesAsset()
        val tokens = findTokensAsset()
        val espeak = findDirectory(modelDir, "espeak-ng-data")
        if (model == null || voices == null || tokens == null || espeak == null) {
            val missing = mutableListOf<String>()
            if (model == null) missing.add("modelo ONNX")
            if (voices == null) missing.add("voices.bin")
            if (tokens == null) missing.add("tokens.txt")
            if (espeak == null) missing.add("espeak-ng-data")
            error("Pacote Kokoro incompleto. Arquivos ausentes ou vazios: " + missing.joinToString() +
                ". Tamanhos: ONNX=" + (model?.length() ?: 0) + " bytes; voices=" +
                (voices?.length() ?: 0) + " bytes; tokens=" + (tokens?.length() ?: 0) +
                " bytes; eSpeak=" + (espeak != null))
        }
    }
'''
if "private fun findModelAsset()" not in s:
    anchor = "    fun hasModel(): Boolean {"
    if anchor not in s: raise SystemExit("Não encontrei hasModel() no Kotlin.")
    s = s.replace(anchor, helpers + "\n" + anchor, 1)

s = re.sub(r'    fun hasModel\(\): Boolean \{[\s\S]*?\n    \}',
'''    fun hasModel(): Boolean =
        findModelAsset() != null && findVoicesAsset() != null &&
            findTokensAsset() != null && findDirectory(modelDir, "espeak-ng-data") != null''', s, count=1)

extractor = r'''    private fun extractArchive() {
        val base = modelDir.canonicalFile
        ZipFile(archive).use { zip ->
            val entries = zip.entries()
            while (entries.hasMoreElements()) {
                val entry = entries.nextElement()
                val target = File(modelDir, entry.name).canonicalFile
                if (!target.path.startsWith(base.path + File.separator) && target != base) {
                    error("Caminho inválido dentro do pacote de vozes.")
                }
                if (entry.isDirectory) target.mkdirs() else {
                    target.parentFile?.mkdirs()
                    zip.getInputStream(entry).use { input ->
                        target.outputStream().buffered().use { output -> input.copyTo(output, 256 * 1024) }
                    }
                }
            }
        }
        validateExtractedPackage()
    }

'''
s = re.sub(r'    private fun extractArchive\(\) \{[\s\S]*?\n    \}\n\n    private fun findFile',
           extractor + '    private fun findFile', s, count=1)
s = s.replace('findFile(modelDir, "model.onnx") ?: error("model.onnx não encontrado")',
              'findModelAsset() ?: error("Arquivo ONNX do Kokoro não encontrado")')
s = s.replace('findFile(modelDir, "voices.bin") ?: error("voices.bin não encontrado")',
              'findVoicesAsset() ?: error("Arquivo voices.bin do Kokoro não encontrado")')
s = s.replace('findFile(modelDir, "tokens.txt") ?: error("tokens.txt não encontrado")',
              'findTokensAsset() ?: error("Arquivo tokens.txt do Kokoro não encontrado")')
s = s.replace('if (file.isFile && file.name == name)', 'if (file.isFile && file.name.equals(name, ignoreCase = true))')
s = s.replace('if (file.isDirectory && file.name == name)', 'if (file.isDirectory && file.name.equals(name, ignoreCase = true))')
kt.write_text(s, encoding="utf-8")

htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
h = h.replace("MINHA VOZ · KOKORO OFFLINE", "MINHA VOZ")
h = h.replace("MINHA VOZ ·  KOKORO OFFLINE", "MINHA VOZ")
needle = 'const status=$(prefix+"-status"),fill=$(prefix+"-fill"),bar=$(prefix+"-progress"),retry=$(prefix+"-retry");if(!status)return;'
if needle in h:
    h = h.replace(needle, needle + '\n  if(retry)retry.style.display=st.state==="error"?"inline-block":"none";', 1)
else:
    pattern = r'(const status=\$\(prefix\+"-status"\),fill=\$\(prefix\+"-fill"\),bar=\$\(prefix\+"-progress"\),retry=\$\(prefix\+"-retry"\);if\(!status\)return;)'
    h, n = re.subn(pattern, r'\1\n  if(retry)retry.style.display=st.state==="error"?"inline-block":"none";', h, count=1)
    if n == 0: raise SystemExit("Não encontrei a função update() para controlar o botão de nova tentativa.")
htmlp.write_text(h, encoding="utf-8")
print("Alpha 6.10.1 patch applied.")
