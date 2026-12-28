from pathlib import Path
import re

gradle = Path("jarvis-android-native/app/build.gradle.kts")
s = gradle.read_text(encoding="utf-8")

# SemVer 2.0.0 prerelease identity. versionCode remains Android's monotonic integer.
def replace_one(pattern, replacement, label):
    global s
    updated, count = re.subn(pattern, replacement, s, count=1, flags=re.MULTILINE)
    if count != 1:
        raise SystemExit(f"Não foi possível definir {label}: declaração não encontrada ou ambígua.")
    s = updated

replace_one(r'^\s*versionCode\s*=\s*\d+\s*$', '        versionCode = 617', 'versionCode')
replace_one(r'^\s*versionName\s*=\s*"[^"]*"\s*$', '        versionName = "0.1.0-alpha.2"', 'versionName')

gradle.write_text(s, encoding="utf-8")
print("Android versionName=0.1.0-alpha.2; versionCode=617")
