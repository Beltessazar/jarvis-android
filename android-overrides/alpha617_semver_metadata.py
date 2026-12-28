from pathlib import Path
import re

gradle = Path("jarvis-android-native/app/build.gradle.kts")
s = gradle.read_text(encoding="utf-8")

# SemVer 2.0.0 prerelease label. Keep the existing Android versionCode untouched.
pattern = r'(?m)^(\s*versionName\s*=\s*)"[^"]*"'
s, count = re.subn(pattern, r'\g<1>"0.1.0-alpha.2"', s, count=1)
if count == 0:
    # Some Gradle Kotlin DSL files use versionName("...") rather than assignment.
    pattern = r'(?m)^(\s*versionName\s*\()\s*"[^"]*"\s*(\))'
    s, count = re.subn(pattern, r'\g<1>"0.1.0-alpha.2"\g<2>', s, count=1)

if count != 1:
    raise SystemExit("Não encontrei uma declaração versionName reconhecida no Gradle; versionCode foi preservado.")

gradle.write_text(s, encoding="utf-8")
print("Android versionName=0.1.0-alpha.2; versionCode original preservado.")
