from pathlib import Path
import re
root=Path("jarvis-android-native/app/src/main")
kt=root/"java/com/jarvis/android/KokoroOfflineTts.kt"
s=kt.read_text(encoding="utf-8")
helpers = r'''
    private fun findModelAsset(): File? =
        modelDir.walkTopDown().firstOrNull { it.isFile && it.extension.equals("onnx", true) && it.length() >= MODEL_BYTES_MIN }
    private fun findVoicesAsset(): File? =
        modelDir.walkTopDown().firstOrNull { it.isFile && it.name.endsWith(".bin", true) &&
            (it.name.equals("voices.bin", true) || it.name.equals("voices-v1.0.bin", true) || it.name.startsWith("voices", true)) }
    private fun findTokensAsset(): File? =
        modelDir.walkTopDown().firstOrNull { it.isFile && it.name.equals("tokens.txt", true) }
    private fun validateExtractedPackage() {
        val model=findModelAsset()
        val voices=findVoicesAsset()
        val tokens=findTokensAsset()
        val espeak=findDirectory(modelDir,"espeak-ng-data")
        if(model==null || voices==null || tokens==null || espeak==null) {
            val summary=modelDir.walkTopDown().filter { it.isFile }
                .filter { it.extension.equals("onnx",true) ||
                    (it.name.contains("voices",true) && it.extension.equals("bin",true)) ||
                    it.name.equals("tokens.txt",true) }
                .take(100).joinToString { it.relativeTo(modelDir).path + " (" + it.length() + " bytes)" }
            error("Pacote Kokoro incompleto após extração. modelo=" + (model?.length()?:0) +
                " bytes; vozes=" + (voices?.length()?:0) + " bytes; tokens=" + (tokens?.length()?:0) +
                " bytes; espeak=" + (espeak!=null) + ". Arquivos essenciais: " +
                if(summary.isBlank()) "nenhum" else summary)
        }
    }
'''
if "private fun findModelAsset()" not in s:
    anchor="    fun hasModel(): Boolean {"
    if anchor not in s: raise SystemExit("Não encontrei hasModel() no Kotlin.")
    s=s.replace(anchor,helpers+"\n"+anchor,1)
s=re.sub(r'    fun hasModel\(\): Boolean \{[\s\S]*?\n    \}',
'''    fun hasModel(): Boolean =
        findModelAsset()!=null && findVoicesAsset()!=null &&
            findTokensAsset()!=null && findDirectory(modelDir,"espeak-ng-data")!=null''',s,count=1)
s=s.replace('findFile(modelDir, "model.onnx") ?: error("model.onnx não encontrado")','findModelAsset() ?: error("Arquivo ONNX do Kokoro não encontrado")')
s=s.replace('findFile(modelDir, "voices.bin") ?: error("voices.bin não encontrado")','findVoicesAsset() ?: error("Arquivo de vozes Kokoro não encontrado")')
s=s.replace('findFile(modelDir, "tokens.txt") ?: error("tokens.txt não encontrado")','findTokensAsset() ?: error("Arquivo tokens.txt não encontrado")')
s=re.sub(r'^\s*val model = .*
s=re.sub(r'        if \(!hasModel\(\)\) \{[\s\S]*?\n        \}', '        validateExtractedPackage()', s, count=1)
s=s.replace('        if (!hasModel()) error("O pacote Kokoro não contém os arquivos esperados.")','        validateExtractedPackage()')
kt.write_text(s,encoding="utf-8")
htmlp=root/"assets/index.html"
h=htmlp.read_text(encoding="utf-8")
h=h.replace("MINHA VOZ · KOKORO OFFLINE","MINHA VOZ").replace("MINHA VOZ ·  KOKORO OFFLINE","MINHA VOZ")
needle='''  const status=$(prefix+"-status"),fill=$(prefix+"-fill"),bar=$(prefix+"-progress"),retry=$(prefix+"-retry");if(!status)return;'''
repl='''  const status=$(prefix+"-status"),fill=$(prefix+"-fill"),bar=$(prefix+"-progress"),retry=$(prefix+"-retry");if(!status)return;
  if(retry)retry.style.display=st.state==="error"?"inline-block":"none";'''
if needle not in h: raise SystemExit("Não encontrei update() para controlar o botão de nova tentativa.")
h=h.replace(needle,repl,1)
htmlp.write_text(h,encoding="utf-8")
print("Alpha 6.10 patch applied.")
, '                val model = findModelAsset() ?: error("Arquivo ONNX do Kokoro não encontrado")', s, count=1, flags=re.M)
s=re.sub(r'^\s*val voices = .*
s=re.sub(r'        if \(!hasModel\(\)\) \{[\s\S]*?\n        \}', '        validateExtractedPackage()', s, count=1)
s=s.replace('        if (!hasModel()) error("O pacote Kokoro não contém os arquivos esperados.")','        validateExtractedPackage()')
kt.write_text(s,encoding="utf-8")
htmlp=root/"assets/index.html"
h=htmlp.read_text(encoding="utf-8")
h=h.replace("MINHA VOZ · KOKORO OFFLINE","MINHA VOZ").replace("MINHA VOZ ·  KOKORO OFFLINE","MINHA VOZ")
needle='''  const status=$(prefix+"-status"),fill=$(prefix+"-fill"),bar=$(prefix+"-progress"),retry=$(prefix+"-retry");if(!status)return;'''
repl='''  const status=$(prefix+"-status"),fill=$(prefix+"-fill"),bar=$(prefix+"-progress"),retry=$(prefix+"-retry");if(!status)return;
  if(retry)retry.style.display=st.state==="error"?"inline-block":"none";'''
if needle not in h: raise SystemExit("Não encontrei update() para controlar o botão de nova tentativa.")
h=h.replace(needle,repl,1)
htmlp.write_text(h,encoding="utf-8")
print("Alpha 6.10 patch applied.")
, '                val voices = findVoicesAsset() ?: error("Arquivo de vozes Kokoro não encontrado")', s, count=1, flags=re.M)
s=re.sub(r'^\s*val tokens = .*
s=re.sub(r'        if \(!hasModel\(\)\) \{[\s\S]*?\n        \}', '        validateExtractedPackage()', s, count=1)
s=s.replace('        if (!hasModel()) error("O pacote Kokoro não contém os arquivos esperados.")','        validateExtractedPackage()')
kt.write_text(s,encoding="utf-8")
htmlp=root/"assets/index.html"
h=htmlp.read_text(encoding="utf-8")
h=h.replace("MINHA VOZ · KOKORO OFFLINE","MINHA VOZ").replace("MINHA VOZ ·  KOKORO OFFLINE","MINHA VOZ")
needle='''  const status=$(prefix+"-status"),fill=$(prefix+"-fill"),bar=$(prefix+"-progress"),retry=$(prefix+"-retry");if(!status)return;'''
repl='''  const status=$(prefix+"-status"),fill=$(prefix+"-fill"),bar=$(prefix+"-progress"),retry=$(prefix+"-retry");if(!status)return;
  if(retry)retry.style.display=st.state==="error"?"inline-block":"none";'''
if needle not in h: raise SystemExit("Não encontrei update() para controlar o botão de nova tentativa.")
h=h.replace(needle,repl,1)
htmlp.write_text(h,encoding="utf-8")
print("Alpha 6.10 patch applied.")
, '                val tokens = findTokensAsset() ?: error("Arquivo tokens.txt não encontrado")', s, count=1, flags=re.M)
s=re.sub(r'        if \(!hasModel\(\)\) \{[\s\S]*?\n        \}', '        validateExtractedPackage()', s, count=1)
s=s.replace('        if (!hasModel()) error("O pacote Kokoro não contém os arquivos esperados.")','        validateExtractedPackage()')
kt.write_text(s,encoding="utf-8")
htmlp=root/"assets/index.html"
h=htmlp.read_text(encoding="utf-8")
h=h.replace("MINHA VOZ · KOKORO OFFLINE","MINHA VOZ").replace("MINHA VOZ ·  KOKORO OFFLINE","MINHA VOZ")
needle='''  const status=$(prefix+"-status"),fill=$(prefix+"-fill"),bar=$(prefix+"-progress"),retry=$(prefix+"-retry");if(!status)return;'''
repl='''  const status=$(prefix+"-status"),fill=$(prefix+"-fill"),bar=$(prefix+"-progress"),retry=$(prefix+"-retry");if(!status)return;
  if(retry)retry.style.display=st.state==="error"?"inline-block":"none";'''
if needle not in h: raise SystemExit("Não encontrei update() para controlar o botão de nova tentativa.")
h=h.replace(needle,repl,1)
htmlp.write_text(h,encoding="utf-8")
print("Alpha 6.10 patch applied.")
