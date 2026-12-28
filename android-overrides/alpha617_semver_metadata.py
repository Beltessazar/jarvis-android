from pathlib import Path

gradle = Path("jarvis-android-native/app/build.gradle.kts")
s = gradle.read_text(encoding="utf-8")

# Override only the user-visible Android version name. Keep versionCode untouched.
marker = 'versionName = "0.1.0-alpha.6"'
if marker not in s:
    s += """

// J.A.R.V.I.S. SemVer prerelease identity
android {
    defaultConfig {
        versionName = "0.1.0-alpha.6"
    }
}
"""
import re
s = re.sub(r'versionCode\\s*=\\s*\\d+', 'versionCode = 100', s)
gradle.write_text(s, encoding="utf-8")
print("Android versionName=0.1.0-alpha.6; stable base versionCode=100.")
