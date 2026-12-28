from pathlib import Path

p = Path("jarvis-android-native/app/build.gradle.kts")
s = p.read_text(encoding="utf-8")

if "signingConfigs.create(\"jarvisStable\")" not in s:
    s += """

// Stable J.A.R.V.I.S. release identity. Private key material is injected only
// through GitHub Actions Secrets and is never committed to this repository.
android {
    signingConfigs {
        create("jarvisStable") {
            storeFile = rootProject.file(System.getenv("JARVIS_KEYSTORE_PATH") ?: "app/jarvis-release.jks")
            storePassword = System.getenv("JARVIS_KEYSTORE_PASSWORD")
            keyAlias = System.getenv("JARVIS_KEY_ALIAS")
            keyPassword = System.getenv("JARVIS_KEY_PASSWORD")
        }
    }
    buildTypes {
        getByName("release") {
            signingConfig = signingConfigs.getByName("jarvisStable")
            isMinifyEnabled = false
        }
    }
}
"""
p.write_text(s, encoding="utf-8")
print("Stable release signing configuration added.")
