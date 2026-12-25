from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")

# Remove the Alpha 6.2 duplicate handle and both scripts that were accidentally
# emitted into the visible document on some WebView builds.
h = re.sub(r'<style id="jarvis-alpha62-clean-text-artifacts">[\s\S]*?</script>\s*', '', h, count=1)
h = re.sub(r'<style id="jarvis-alpha62-chat-handle-css">[\s\S]*?</script>\s*', '', h, count=1)
h = h.replace(r'\n\n<style id="jarvis-v9-polish">', '\n\n<style id="jarvis-v9-polish">')
h = re.sub(r'(?m)^\\n\s*$', '', h)

# The project already has #jarvis-chat-toggle with tap + swipe behavior.
# Keep that single control and enforce the requested arrow direction.
if 'id="jarvis-alpha63-single-chat-arrow"' not in h:
    patch = r'''
<style id="jarvis-alpha63-single-chat-arrow">
@media(max-width:700px){
 #jarvis-alpha62-chat-handle{display:none!important}
 #jarvis-chat-toggle{
  display:flex!important;visibility:visible!important;opacity:1!important;
  z-index:75!important;pointer-events:auto!important;
 }
}
</style>
<script id="jarvis-alpha63-single-chat-arrow">
(function(){
 const body=document.body,toggle=document.getElementById("jarvis-chat-toggle");
 if(!toggle)return;
 function sync(){
  const opened=body.classList.contains("jarvis-chat-open");
  toggle.textContent=opened?"⌄":"⌃";
  toggle.setAttribute("aria-label",opened?"Fechar conversa":"Abrir conversa");
  toggle.setAttribute("aria-expanded",String(opened));
 }
 sync();
 new MutationObserver(sync).observe(body,{attributes:true,attributeFilter:["class"]});
})();
</script>
'''
    h = h.replace("</body>", patch + "\n</body>", 1)
htmlp.write_text(h, encoding="utf-8")

# Do not silently replace the selected Gemini voice with the Android/Google
# default voice after quota errors. Notify and finish the turn; retry Gemini on
# the next user turn. Gemini remains the sole speaking voice when available.
main = root / "java/com/jarvis/android/MainActivity.kt"
k = main.read_text(encoding="utf-8")
k = k.replace('''     speak(text)
    }
   }''', '''     resumeAfterTurn()
    }
   }''', 1)
k = k.replace('''  if(System.currentTimeMillis() < prefs.getLong("gemini_tts_retry_after",0L)){
   runOnUiThread{speak(text)}
   return
  }''', '''  if(System.currentTimeMillis() < prefs.getLong("gemini_tts_retry_after",0L)){
   runOnUiThread{
    web.evaluateJavascript("window.jarvis && window.jarvis.addLine('sistema','A voz Gemini está temporariamente limitada. Não vou trocar para outra voz sem sua autorização.')",null)
    resumeAfterTurn()
   }
   return
  }''', 1)
main.write_text(k, encoding="utf-8")
