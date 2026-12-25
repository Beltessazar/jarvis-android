from pathlib import Path
p = Path("jarvis-android-native/app/src/main/java/com/jarvis/android/SherpaOfflineAsr.kt")
s = p.read_text(encoding="utf-8")
s = s.replace(r'Regex("[^\p{L}\p{N} ]")', r'Regex("[^\\p{L}\\p{N} ]")')
s = s.replace(r'Regex("\s+")', r'Regex("\\s+")')
p.write_text(s, encoding="utf-8")
