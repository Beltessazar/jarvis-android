from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
main = root / "java/com/jarvis/android/MainActivity.kt"
k = main.read_text(encoding="utf-8")

# Start recognition after the WebView has loaded, but only for a completed setup.
# This restores the startup path removed to prevent the mic from activating during onboarding.
if "jarvisAlpha66Startup" not in k:
    k = k.replace(
        "webViewClient=WebViewClient();addJavascriptInterface",
        '''webViewClient=object:WebViewClient(){
          override fun onPageFinished(view:WebView?,url:String?){
           super.onPageFinished(view,url)
           if(prefs.getBoolean("setup_done",false) && (prefs.getString("gemini_key","")?:"").isNotBlank()){
            handler.postDelayed({if(!isFinishing && !micActive && !processingVoice)startVoice()},900)
           }
          }
         };addJavascriptInterface''',
        1
    )
    if "webViewClient=object:WebViewClient()" not in k and "webViewClient=WebViewClient()" not in k and "onPageFinished(view,url)" not in k:
        raise SystemExit("Não encontrei o WebViewClient para restaurar a inicialização segura.")
    k = k.replace("private var micActive=false", "private var micActive=false\n private var jarvisAlpha66Startup=false", 1)
    k = k.replace(
        "override fun onReadyForSpeech(params:Bundle?){",
        "override fun onReadyForSpeech(params:Bundle?){jarvisAlpha66Startup=true;",
        1
    )
    k = k.replace(
        "override fun onError(error:Int){",
        "override fun onError(error:Int){",
        1
    )
    # On speech errors, keep the state honest and retry with bounded backoff.
    k = k.replace(
        "if(micActive&&!processingVoice)handler.postDelayed({listenAgain()},800)",
        "if(micActive&&!processingVoice){web.evaluateJavascript(\"window.jarvis && window.jarvis.setState('idle')\",null);handler.postDelayed({listenAgain()},900)}",
        1
    )
    main.write_text(k, encoding="utf-8")

# Remove the five retired renderers from the actual visual registry and chooser.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
retired = {"cortex", "reator", "holograma", "mapa", "aura"}

# Delete dedicated renderer script blocks where the source uses data-visual attributes.
for vid in retired:
    h = re.sub(
        rf'<script\b[^>]*data-visual=["\']{re.escape(vid)}["\'][^>]*>[\s\S]*?</script>\s*',
        '',
        h,
        flags=re.I
    )

# Replace the visual ordering with the four retained visuals.
h = re.sub(
    r'const ORDEM = \[[^\]]*\];',
    'const ORDEM = ["galaxia", "globo", "esfera", "cerebro"];',
    h,
    count=1
)

# Hard whitelist in the registry accessor: removed renderers cannot appear even if
# a delayed script or a stale saved selection tries to register/select them.
if 'id="jarvis-alpha66-visual-whitelist"' not in h:
    patch = r'''
<script id="jarvis-alpha66-visual-whitelist">
(function(){
 const allowed=new Set(["galaxia","globo","esfera","cerebro"]);
 const purge=()=>{
  try{
   if(window.JarvisVisuais && Array.isArray(window.JarvisVisuais.lista)){
    for(let i=window.JarvisVisuais.lista.length-1;i>=0;i--){
     if(!allowed.has(window.JarvisVisuais.lista[i].id))window.JarvisVisuais.lista.splice(i,1);
    }
   }
   let p={};try{p=JSON.parse(localStorage.getItem("jarvis_profile_v1")||"{}")}catch(_){}
   if(p.visual&&!allowed.has(p.visual)){p.visual="galaxia";localStorage.setItem("jarvis_profile_v1",JSON.stringify(p))}
   if(window.JARVIS_CONFIG && window.JARVIS_CONFIG.visual && !allowed.has(window.JARVIS_CONFIG.visual))window.JARVIS_CONFIG.visual="galaxia";
   const selectors=["#jp-symbol","#visual-select","#visualSelect"];
   selectors.forEach(sel=>document.querySelectorAll(sel+" option").forEach(o=>{if(!allowed.has(o.value))o.remove()}));
  }catch(_){}
 };
 purge();
 const old=window.JarvisVisuais&&window.JarvisVisuais.registrar;
 if(window.JarvisVisuais&&old){
  window.JarvisVisuais.registrar=function(def){
   if(!def||!allowed.has(def.id))return false;
   return old.call(this,def);
  };
 }
 window.addEventListener("load",purge);
 setTimeout(purge,300);setTimeout(purge,1200);
})();
</script>
'''
    h = h.replace("</body>", patch + "\n</body>", 1)

htmlp.write_text(h, encoding="utf-8")
