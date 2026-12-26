from pathlib import Path
import re
root=Path("jarvis-android-native/app/src/main")
kt=root/"java/com/jarvis/android/MainActivity.kt"
html=root/"assets/index.html"
print("=== PROJECT FILES ===")
for p in sorted(Path("jarvis-android-native").rglob("*")):
 if p.is_file() and (p.suffix in [".kt",".gradle",".kts"] or "Sherpa" in p.name): print("FILE",p)
for gp in [Path("jarvis-android-native/app/build.gradle.kts"),Path("jarvis-android-native/build.gradle.kts"),Path("jarvis-android-native/settings.gradle.kts")]:
 if gp.exists(): print("\n=== GRADLE",gp,"===\n",gp.read_text(encoding="utf-8"))
if kt.exists():
 s=kt.read_text(encoding="utf-8")
 for term in ["private fun resumeAfterTurn","private fun speakGemini","private fun speakLocal","private fun speak(s:String)"]:
  m=re.search(re.escape(term),s)
  if m: print("\n=== FULL METHOD",term,"===\n",s[m.start():min(len(s),m.start()+7000)])
 for term in ["speakGemini","speak(","resumeAfterTurn","MediaPlayer","SpeechRecognizer","Sherpa"]:
  print("\n=== Kotlin matches:",term,"===")
  for m in list(re.finditer(re.escape(term),s))[:8]:
   a=max(0,m.start()-260);b=min(len(s),m.start()+700)
   print(s[a:b].replace("\n"," ")[:1000])
for sp in Path("jarvis-android-native").rglob("*Sherpa*.kt"):
 print("\n=== SHERPA SOURCE",sp,"===\n",sp.read_text(encoding="utf-8")[:10000])
if html.exists():
 s=html.read_text(encoding="utf-8")
 for term in ["setup_done","onboarding","settings","tts_voice","voice"]:
  print("\n=== HTML matches:",term,"===")
  for m in list(re.finditer(term,s,re.I))[:5]:
   print(s[max(0,m.start()-180):min(len(s),m.start()+450)].replace("\n"," ")[:700])
