from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
if not kt.exists():
    raise SystemExit("KokoroOfflineTts.kt não foi encontrado.")

s = kt.read_text(encoding="utf-8")
# Sherpa-ONNX 2.0.4 getLang() crashes natively on this device/model combination.
# Never call OfflineTts.lang(); language is already known from the selected PT-BR model.
before = s
s = re.sub(r'\s*,\s*lang\s*=\s*created\.lang\(\)', '', s)
s = re.sub(r'\s*\+\s*created\.lang\(\)', '', s)
s = re.sub(r'\s*\+\s*current\.lang\(\)', '', s)
s = re.sub(r'\s*\+\s*engine\?\.lang\(\)', '', s)
if s != before:
    kt.write_text(s, encoding="utf-8")

# Remove any status-polling path that can instantiate/load the native Kokoro engine.
main = root / "java/com/jarvis/android/MainActivity.kt"
m = main.read_text(encoding="utf-8")
case = re.search(r'("kokoro_status"\s*->\s*\{)([\s\S]*?)(\n\s*\})', m)
if case:
    body = re.sub(r'^.*kokoroOfflineTts\.prepare\(\).*\n?', '', case.group(2), flags=re.M)
    m = m[:case.start(2)] + body + m[case.end(2):]
    main.write_text(m, encoding="utf-8")
elif "kokoro_status" in m:
    # Fail safe: inspect unexpected syntax instead of silently changing unrelated code.
    if re.search(r'"kokoro_status"[\s\S]{0,500}kokoroOfflineTts\.prepare\(\)', m):
        raise SystemExit("kokoro_status tem prepare() em formato inesperado; abortando patch.")
else:
    raise SystemExit("A ação kokoro_status não foi encontrada.")

# Guard against reintroducing the unsafe JNI method in future edits.
for path in root.rglob("*.kt"):
    content = path.read_text(encoding="utf-8")
    if re.search(r'\.(?:lang)\(\)', content):
        raise SystemExit("Chamada nativa .lang() ainda presente em " + str(path))

print("Crash fix applied: removed OfflineTts.lang() JNI calls and made kokoro_status read-only.")
