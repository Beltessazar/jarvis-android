from pathlib import Path

gradle = Path("jarvis-android-native/app/build.gradle.kts")
s = gradle.read_text(encoding="utf-8")

# Override only the user-visible Android version name. Keep versionCode untouched.
marker = 'versionName = "0.1.0-alpha.4"'
if marker not in s:
    s += """

// J.A.R.V.I.S. SemVer prerelease identity
android {
    defaultConfig {
        versionName = "0.1.0-alpha.4"
    }
}
"""
import re
matches = list(re.finditer(r'versionCode\s*=\s*(\d+)', s))
if matches:
    match = matches[-1]
    s = s[:match.start(1)] + str(int(match.group(1)) + 1) + s[match.end(1):]
gradle.write_text(s, encoding="utf-8")
print("Android versionName=0.1.0-alpha.4; versionCode original preserved.")
