import os, json, base64
from pathlib import Path

bundle = os.environ.get("JARVIS_SIGNING_BUNDLE", "").strip()
if not bundle:
    raise SystemExit("Missing GitHub Actions secret JARVIS_SIGNING_BUNDLE")
data = json.loads(base64.b64decode(bundle).decode("utf-8"))
required = ("keystore_base64", "store_password", "key_password", "key_alias")
if any(not data.get(k) for k in required):
    raise SystemExit("Signing bundle is incomplete")

app = Path("jarvis-android-native/app")
keystore = app / "jarvis-stable-signing.jks"
keystore.write_bytes(base64.b64decode(data["keystore_base64"]))
gradle = app / "build.gradle.kts"
content = gradle.read_text(encoding="utf-8")
content = content.replace('applicationId = "com.jarvis.android"', 'applicationId = "com.jarvis.android.mobiletest2"')
if 'applicationId = "com.jarvis.android.mobiletest2"' not in content:
    raise SystemExit("Could not set companion application ID")
content += """
\n// Stable signing key is injected by the private GitHub Actions secret.
android {
    signingConfigs {
        create("stable") {
            storeFile = file("jarvis-stable-signing.jks")
            storePassword = "%s"
            keyAlias = "%s"
            keyPassword = "%s"
        }
    }
    buildTypes {
        getByName("debug") {
            signingConfig = signingConfigs.getByName("stable")
        }
    }
}
""" % (data["store_password"], data["key_alias"], data["key_password"])
gradle.write_text(content, encoding="utf-8")
print("Configured companion package and stable APK signing.")
