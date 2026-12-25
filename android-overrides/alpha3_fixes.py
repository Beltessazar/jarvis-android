from pathlib import Path
import re

main_root = Path("jarvis-android-native/app/src/main")
kt = main_root / "java/com/jarvis/android/SherpaOfflineAsr.kt"
s = kt.read_text(encoding="utf-8")

if "private val preparing = AtomicBoolean(false)" not in s:
    s = s.replace("private val running = AtomicBoolean(false)",
                  "private val running = AtomicBoolean(false)\n    private val preparing = AtomicBoolean(false)")
s = s.replace("if (running.get()) return\n        onState(\"Preparando reconhecimento offline…\")",
              "if (running.get() || !preparing.compareAndSet(false, true)) return\n        onState(\"Preparando reconhecimento offline…\")")
s = s.replace("if (!file.exists() || file.length() != size || sha256(file) != hash) {",
              "downloadResumable(file, name, hash, size)\n                    if (false) {")
pattern = r'                    if \(false\) \{[\s\S]*?if \(file\.length\(\) != size \|\| sha256\(file\) != hash\) throw IllegalStateException\("Falha na verificação do arquivo \$name"\)\n                    \}'
s, n = re.subn(pattern, "", s, count=1)
if n != 1:
    raise SystemExit("Não consegui substituir o download antigo do modelo Whisper.")
s = s.replace("            } catch (e: Exception) {\n                onState(\"Falha ao preparar escuta offline: \" + (e.message ?: \"erro desconhecido\"))\n            }",
              "            } catch (e: Exception) {\n                onState(\"Falha ao preparar escuta offline: \" + (e.message ?: \"erro desconhecido\"))\n            } finally {\n                preparing.set(false)\n            }")

helper = r'''
    private fun downloadResumable(file: File, name: String, expectedHash: String, expectedSize: Long) {
        if (file.exists() && file.length() == expectedSize && sha256(file) == expectedHash) return
        file.parentFile?.mkdirs()
        var attempt = 0
        var lastError: Exception? = null
        while (attempt < 8) {
            var connection: HttpURLConnection? = null
            try {
                var offset = if (file.exists()) file.length() else 0L
                if (offset > expectedSize) { file.delete(); offset = 0L }
                connection = (URL(BASE + name).openConnection() as HttpURLConnection).apply {
                    connectTimeout = 30000
                    readTimeout = 180000
                    instanceFollowRedirects = true
                    useCaches = false
                    setRequestProperty("User-Agent", "Jarvis-Android/Alpha-3")
                    if (offset > 0L) setRequestProperty("Range", "bytes=$offset-")
                }
                val status = connection.responseCode
                if (status !in 200..299) throw IllegalStateException("HTTP $status ao baixar $name")
                val append = offset > 0L && status == HttpURLConnection.HTTP_PARTIAL
                if (!append) { file.delete(); offset = 0L }
                connection.inputStream.use { input ->
                    java.io.FileOutputStream(file, append).use { output ->
                        val buffer = ByteArray(64 * 1024)
                        while (true) {
                            val count = input.read(buffer)
                            if (count < 0) break
                            output.write(buffer, 0, count)
                        }
                        output.fd.sync()
                    }
                }
                connection.disconnect()
                connection = null
                if (file.length() == expectedSize) {
                    if (sha256(file) == expectedHash) return
                    file.delete()
                    throw IllegalStateException("SHA-256 inválido em $name; arquivo baixado novamente.")
                }
                if (file.length() > expectedSize) {
                    file.delete()
                    throw IllegalStateException("Tamanho excedido ao baixar $name.")
                }
                lastError = IllegalStateException("Download incompleto de $name (${file.length()}/$expectedSize bytes).")
            } catch (e: Exception) {
                lastError = e
                if (e.message?.contains("HTTP 4") == true) throw e
            } finally {
                try { connection?.disconnect() } catch (_: Exception) {}
            }
            attempt++
            if (attempt < 8) try { Thread.sleep(700L * attempt) } catch (_: InterruptedException) {
                Thread.currentThread().interrupt()
                throw IllegalStateException("Download interrompido.")
            }
        }
        throw IllegalStateException("Não foi possível concluir $name após 8 tentativas: " + (lastError?.message ?: "erro de rede"))
    }

'''
if "private fun downloadResumable(" not in s:
    s = s.replace("    private fun sha256(file: File): String {", helper + "    private fun sha256(file: File): String {")
s = s.replace("val voiced = rms > 420f", "val voiced = rms > 560f")
s = s.replace("if (voicedSamples >= RATE / 3 && decoding.compareAndSet(false, true))",
              "if (voicedSamples >= RATE * 3 / 5 && decoding.compareAndSet(false, true))")
s = s.replace('''            val text = r.getResult(stream).text.trim()
            stream.release()
            if (text.isNotBlank()) onText(text)''',
'''            val text = r.getResult(stream).text.trim()
            stream.release()
            val tokens = text.lowercase().replace(Regex("[^\\p{L}\\p{N} ]"), " ").trim().split(Regex("\\s+")).filter { it.isNotBlank() }
            val repeated = tokens.size >= 5 && tokens.zipWithNext().count { it.first == it.second } >= tokens.size / 2
            if (text.isNotBlank() && !repeated) onText(text)''')
kt.write_text(s, encoding="utf-8")

face_source = Path("android-overrides/jarvis-face.js")
assets = main_root / "assets"
assets.mkdir(parents=True, exist_ok=True)
(assets / "jarvis-face.js").write_text(face_source.read_text(encoding="utf-8"), encoding="utf-8")
htmlp = assets / "index.html"
h = htmlp.read_text(encoding="utf-8")
if 'src="jarvis-face.js"' not in h:
    h = h.replace("</head>", '<script src="jarvis-face.js"></script>\n</head>', 1)

registration = r'''
<script id="jarvis-alpha3-face-visual">
(function(){
  if(!window.JarvisVisuais) return;
  window.JarvisVisuais.registrar({
    id:"rosto", nome:"Rosto", descricao:"Rosto holográfico pontilhado com piscadas e boca animada.",
    paleta:"petroleo", hud:true,
    criar:function(){return {desenhar:function(ctx,q){
      const cx=q.x+q.w/2, cy=q.y+q.h/2, r=Math.min(q.w*.31,q.h*.42);
      ctx.save();ctx.strokeStyle=q.cores.primaria;ctx.fillStyle=q.cores.primaria;
      ctx.shadowColor=q.cores.primaria;ctx.shadowBlur=10;ctx.lineWidth=1.5;
      ctx.beginPath();ctx.ellipse(cx,cy,r,r*1.18,0,0,Math.PI*2);ctx.stroke();
      for(const side of [-1,1]){ctx.beginPath();ctx.ellipse(cx+side*r*.39,cy-r*.22,r*.22,r*.105,0,0,Math.PI*2);ctx.stroke();ctx.beginPath();ctx.arc(cx+side*r*.39,cy-r*.22,2.5,0,Math.PI*2);ctx.fill();}
      ctx.beginPath();ctx.moveTo(cx,cy-r*.06);ctx.lineTo(cx-r*.05,cy+r*.20);ctx.lineTo(cx+r*.06,cy+r*.20);ctx.stroke();
      const mouth=r*(q.estado==="speaking"?.18:.07);ctx.beginPath();ctx.ellipse(cx,cy+r*.49,r*.29,mouth,0,0,Math.PI*2);ctx.stroke();
      ctx.restore();
    }}};
  });
})();
</script>
'''
shell_marker = '<script>\n"use strict";\n// Shell da janela do Jarvis'
if 'id="jarvis-alpha3-face-visual"' not in h:
    if shell_marker not in h: raise SystemExit("Não encontrei o ponto de registro dos visuais.")
    h = h.replace(shell_marker, registration + '\n' + shell_marker, 1)

face_css = r'''
<style id="jarvis-alpha3-face-style">
#jarvis-face-overlay{position:fixed;z-index:3;left:calc(var(--col,280px) + 28px);right:calc(var(--col,280px) + 28px);top:68px;bottom:18%;display:none;pointer-events:none;opacity:.98}
#jarvis-face-overlay canvas{width:100%;height:100%}
@media(max-width:700px){#jarvis-face-overlay{left:8px;right:8px;top:62px;bottom:calc(82px + env(safe-area-inset-bottom))}}
</style>
'''
if 'id="jarvis-alpha3-face-style"' not in h:
    h = h.replace("</head>", face_css + "\n</head>", 1)

face_runtime = r'''
<script id="jarvis-alpha3-face-runtime">
(function(){
  function boot(){
    if(!window.JarvisFace || document.getElementById("jarvis-face-overlay")) return;
    const host=document.createElement("div");host.id="jarvis-face-overlay";host.setAttribute("aria-hidden","true");document.body.appendChild(host);
    let face;try{face=new window.JarvisFace(host,{color:"#2FB5A8",pointSpacing:7,pointRadius:1.15,glow:true});}catch(e){console.error("Jarvis face:",e);return;}
    const name=document.getElementById("nome-visual"),state=document.getElementById("pilula-texto");
    function syncVisual(){const active=!!name&&(name.textContent||"").trim().toLowerCase()==="rosto";host.style.display=active?"block":"none";if(!active)face.setSpeaking(false);else syncState();}
    function syncState(){face.setSpeaking(!!state&&(state.textContent||"").trim().toLowerCase()==="falando");}
    if(name)new MutationObserver(syncVisual).observe(name,{childList:true,subtree:true,characterData:true});
    if(state)new MutationObserver(syncState).observe(state,{childList:true,subtree:true,characterData:true});
    syncVisual();syncState();window.jarvisFace=face;
    window.addEventListener("pagehide",()=>face.destroy(),{once:true});
  }
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",boot,{once:true});else boot();
})();
</script>
'''
if 'id="jarvis-alpha3-face-runtime"' not in h:
    h = h.replace("</body>", face_runtime + "\n</body>", 1)
htmlp.write_text(h, encoding="utf-8")
