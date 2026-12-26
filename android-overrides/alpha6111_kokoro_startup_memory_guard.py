from pathlib import Path
import re

root=Path("jarvis-android-native/app/src/main")
main=root/"java/com/jarvis/android/MainActivity.kt"
m=main.read_text(encoding="utf-8")

# Status polling must be read-only. Previously every WebView refresh invoked
# prepare(), loading a 350MB ONNX model while the welcome screen was still open.
old='''     if(!kokoroOfflineTts.isReady())kokoroOfflineTts.prepare()
     val status=kokoroOfflineTts.statusJson()'''
new='''     // Read-only status: never load the large ONNX model from a polling call.
     val status=kokoroOfflineTts.statusJson()'''
if old in m:
    m=m.replace(old,new,1)
elif "// Read-only status: never load the large ONNX model" not in m:
    raise SystemExit("Não encontrei a inicialização automática dentro de kokoro_status.")

# Explicit download/retry action remains the only entry point to prepare().
main.write_text(m,encoding="utf-8")

html=root/"assets/index.html"
h=html.read_text(encoding="utf-8")
old='''  if(!st.ready&&st.state!=="error")invoke("kokoro_download");'''
new='''  // Do not download or initialize Kokoro on the welcome screen/startup.
  // Start only after the user reaches the voice-personalization step.
  if(setup&&!st.ready&&st.state==="idle")invoke("kokoro_download");'''
if old in h:
    h=h.replace(old,new,1)
elif "Do not download or initialize Kokoro on the welcome screen" not in h:
    raise SystemExit("Não encontrei o acionador automático do download no refresh().")

# Keep the onboarding's voice controls disabled only while the model is not ready;
# never run a model probe or synthesis as part of app startup.
html.write_text(h,encoding="utf-8")
print("Alpha 6.11.1 startup memory guard applied.")
