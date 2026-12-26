from pathlib import Path
import re
root=Path("jarvis-android-native/app/src/main")
kt=root/"java/com/jarvis/android/MainActivity.kt"
html=root/"assets/index.html"
print("=== PROJECT FILES ===")
for p in [Path("jarvis-android-native/app/build.gradle.kts"),Path("jarvis-android-native/app/build.gradle"),kt,html]:
 print(p, p.exists(), p.stat().st_size if p.exists() else 0)
if kt.exists():
 s=kt.read_text(encoding="utf-8")
 for term in ["speakGemini","speak(","resumeAfterTurn","MediaPlayer","SpeechRecognizer","Sherpa"]:
  print("\n=== Kotlin matches:",term,"===")
  for m in list(re.finditer(re.escape(term),s))[:8]:
   a=max(0,m.start()-260);b=min(len(s),m.start()+700)
   print(s[a:b].replace("\n"," ")[:1000])
if html.exists():
 s=html.read_text(encoding="utf-8")
 for term in ["setup_done","onboarding","settings","tts_voice","voice"]:
  print("\n=== HTML matches:",term,"===")
  for m in list(re.finditer(term,s,re.I))[:5]:
   print(s[max(0,m.start()-180):min(len(s),m.start()+450)].replace("\n"," ")[:700])
