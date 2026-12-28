from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
s = kt.read_text(encoding="utf-8")

# Temporary, in-app diagnostics. Remove this script and its workflow step to retire it.
if "private var diagPiperMs" not in s:
    anchor = '    @Volatile private var selectedVoice = "pm_alex"'
    if anchor not in s:
        raise SystemExit("Não encontrei selectedVoice no KokoroOfflineTts.")
    s = s.replace(anchor, anchor + '''
    @Volatile private var diagPiperMs: Long = -1L
    @Volatile private var diagKokoroMs: Long = -1L
    @Volatile private var diagAudioStartMs: Long = -1L
    @Volatile private var diagChars: Int = 0
    @Volatile private var diagUpdatedAt: Long = 0L

    fun diagnostics(): org.json.JSONObject = org.json.JSONObject()
        .put("piper_ms", diagPiperMs)
        .put("kokoro_ms", diagKokoroMs)
        .put("audio_start_ms", diagAudioStartMs)
        .put("chars", diagChars)
        .put("updated_at", diagUpdatedAt)
''', 1)

# Store the measurements in memory so the WebView can display them.
old = '        val result = requireNotNull(piperPhonemizeText(text, "pt")) { "Piper não retornou resultado." }'
new = '''        val piperStarted = android.os.SystemClock.elapsedRealtime()
        val result = requireNotNull(piperPhonemizeText(text, "pt")) { "Piper não retornou resultado." }
        diagPiperMs = android.os.SystemClock.elapsedRealtime() - piperStarted
        diagChars = text.length
        diagUpdatedAt = System.currentTimeMillis()'''
if old in s:
    s = s.replace(old, new, 1)
elif "diagPiperMs = android.os.SystemClock.elapsedRealtime()" not in s:
    raise SystemExit("Não encontrei a chamada Piper para medir.")

old = '                val audio = current.generateWithConfig("", genConfig)'
new = '''                val kokoroStarted = android.os.SystemClock.elapsedRealtime()
                val audio = current.generateWithConfig("", genConfig)
                diagKokoroMs = android.os.SystemClock.elapsedRealtime() - kokoroStarted
                diagUpdatedAt = System.currentTimeMillis()'''
if old in s:
    s = s.replace(old, new, 1)
elif "diagKokoroMs = android.os.SystemClock.elapsedRealtime()" not in s:
    raise SystemExit("Não encontrei a chamada Kokoro para medir.")

old = '                track.play()'
new = '''                diagAudioStartMs = android.os.SystemClock.elapsedRealtime()
                diagUpdatedAt = System.currentTimeMillis()
                track.play()'''
if old in s:
    s = s.replace(old, new, 1)
elif "diagAudioStartMs = android.os.SystemClock.elapsedRealtime()" not in s:
    raise SystemExit("Não encontrei track.play() para medir.")

kt.write_text(s, encoding="utf-8")

# Add a read-only bridge action to the existing AndroidJarvis.invoke dispatcher.
main = root / "java/com/jarvis/android/MainActivity.kt"
m = main.read_text(encoding="utf-8")
if '"kokoro_diagnostics"->' not in m:
    anchor = '    "kokoro_status"->'
    if anchor not in m:
        raise SystemExit("Não encontrei o dispatcher kokoro_status em MainActivity.")
    m = m.replace(anchor, '    "kokoro_diagnostics"->{kokoroOfflineTts.diagnostics().toString()}\n' + anchor, 1)
main.write_text(m, encoding="utf-8")

# A compact floating panel is isolated in one HTML block and can be removed cleanly.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
if 'id="jarvis-latency-panel"' not in h:
    ui = r"""
<style id="jarvis-latency-panel-style">
#jarvis-latency-toggle{position:fixed;left:10px;bottom:calc(12px + env(safe-area-inset-bottom));z-index:15000;border:1px solid #53d8c1;border-radius:8px;background:#071817;color:#a8fff0;padding:7px 9px;font:10px monospace;opacity:.88}
#jarvis-latency-panel{position:fixed;left:10px;right:10px;bottom:calc(54px + env(safe-area-inset-bottom));z-index:15001;display:none;background:rgba(4,18,17,.97);border:1px solid #3fcbb7;border-radius:12px;padding:12px;color:#d9fff7;font:12px monospace;box-shadow:0 8px 30px #000}
#jarvis-latency-panel.open{display:block}
#jarvis-latency-panel .lat-row{display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid #21443e}
#jarvis-latency-panel .lat-note{font:10px sans-serif;color:#91bdb4;margin-top:8px;line-height:1.4}
#jarvis-latency-panel button{background:#123a33;color:#bafff1;border:1px solid #398b7b;border-radius:6px;padding:5px 8px;font:10px monospace}
</style>
<button id="jarvis-latency-toggle" type="button">DIAGNÓSTICO</button>
<section id="jarvis-latency-panel" aria-label="Diagnóstico de voz">
 <div style="display:flex;justify-content:space-between;align-items:center"><b>TEMPO DE RESPOSTA DA VOZ</b><button id="jarvis-latency-close" type="button">FECHAR</button></div>
 <div class="lat-row"><span>Piper · fonetização</span><b id="lat-piper">Aguardando</b></div>
 <div class="lat-row"><span>Kokoro · geração</span><b id="lat-kokoro">Aguardando</b></div>
 <div class="lat-row"><span>Início do áudio</span><b id="lat-audio">Aguardando</b></div>
 <div class="lat-row"><span>Texto processado</span><b id="lat-chars">—</b></div>
 <div class="lat-note">Toque em OUVIR ou envie uma mensagem ao J.A.R.V.I.S. Os valores são atualizados automaticamente após cada fala.</div>
</section>
<script id="jarvis-latency-panel">
(function(){
 const panel=document.getElementById("jarvis-latency-panel");
 const show=(id,v)=>{const el=document.getElementById(id);if(el)el.textContent=v};
 const fmt=v=>typeof v==="number"&&v>=0?v+" ms":"Aguardando";
 const read=()=>{
  try{
   const d=JSON.parse(window.AndroidJarvis.invoke("kokoro_diagnostics","[]")||"{}");
   show("lat-piper",fmt(d.piper_ms));
   show("lat-kokoro",fmt(d.kokoro_ms));
   show("lat-audio",fmt(d.audio_start_ms));
   show("lat-chars",typeof d.chars==="number"?d.chars+" caracteres":"—");
  }catch(e){}
 };
 document.getElementById("jarvis-latency-toggle").addEventListener("click",()=>{panel.classList.toggle("open");read()});
 document.getElementById("jarvis-latency-close").addEventListener("click",()=>panel.classList.remove("open"));
 setInterval(()=>{if(panel.classList.contains("open"))read()},700);
 window.jarvisLatencyRefresh=read;
})();
</script>
"""
    h = h.replace("</body>", ui + "\n</body>", 1)
htmlp.write_text(h, encoding="utf-8")
print("Painel temporário de latência instalado: botão DIAGNÓSTICO + leitura dos tempos nativos.")
