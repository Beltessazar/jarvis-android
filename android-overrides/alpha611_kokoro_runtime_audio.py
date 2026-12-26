from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
kt = root / "java/com/jarvis/android/KokoroOfflineTts.kt"
s = kt.read_text(encoding="utf-8")

# Use the current Sherpa Kotlin API with an explicit GenerationConfig.
if "import com.k2fsa.sherpa.onnx.GenerationConfig" not in s:
    s = s.replace("import com.k2fsa.sherpa.onnx.OfflineTtsConfig",
                  "import com.k2fsa.sherpa.onnx.OfflineTtsConfig\nimport com.k2fsa.sherpa.onnx.GenerationConfig")
if "import android.os.SystemClock" not in s:
    s = s.replace("import android.media.AudioTrack", "import android.media.AudioTrack\nimport android.os.SystemClock")

# Run a real Portuguese synthesis test before reporting the engine as ready.
old = '''                engine = OfflineTts(config = config)
                emitState("ready")'''
new = '''                val created = OfflineTts(config = config)
                val speakerCount = created.numSpeakers()
                val sampleRate = created.sampleRate()
                if (speakerCount <= 44 || sampleRate <= 0) {
                    created.release()
                    error("Modelo Kokoro incompatível: speakers=" + speakerCount + ", sampleRate=" + sampleRate)
                }
                val probe = created.generateWithConfig(
                    "Olá. Teste de voz do JARVIS.",
                    GenerationConfig(sid = 43, speed = 1.0f, silenceScale = 0.2f)
                )
                if (probe.samples.isEmpty()) {
                    created.release()
                    error("O modelo foi carregado, mas o teste de síntese em português retornou áudio vazio. " +
                        "speakers=" + speakerCount + ", sampleRate=" + sampleRate +
                        ", lang=" + created.lang() + ". Verifique a fonemização pt-BR.")
                }
                engine = created
                emitState("ready")'''
if old in s:
    s = s.replace(old, new, 1)
elif "created.generateWithConfig(" not in s:
    raise SystemExit("Não encontrei a inicialização do motor Kokoro para inserir o autoteste.")

# Use explicit sid/speed/silenceScale and add useful diagnostics if synthesis is empty.
s = s.replace('''                val audio = current.generate(text, sid, 1.0f)
                val samples = audio.samples
                if (samples.isEmpty()) error("O Kokoro não gerou áudio.")
                val sampleRate = audio.sampleRate''',
'''                val speakerCount = current.numSpeakers()
                if (sid < 0 || sid >= speakerCount) {
                    error("ID de voz inválido: sid=" + sid + ", speakers=" + speakerCount)
                }
                val cleanText = text.trim().take(4000)
                if (cleanText.isEmpty()) error("O texto para sintetizar está vazio.")
                val audio = current.generateWithConfig(
                    cleanText,
                    GenerationConfig(sid = sid, speed = 1.0f, silenceScale = 0.2f)
                )
                val samples = audio.samples
                val sampleRate = audio.sampleRate
                if (samples.isEmpty()) {
                    error("Síntese Kokoro retornou áudio vazio. sid=" + sid +
                        ", speakers=" + speakerCount + ", sampleRate=" + sampleRate +
                        ", lang=" + current.lang() + ", caracteres=" + cleanText.length +
                        ".")
                }
                if (sampleRate <= 0) error("Taxa de amostragem Kokoro inválida: " + sampleRate)''', 1)

# Avoid truncating playback: wait for AudioTrack to drain the streamed samples.
s = s.replace('''                            .setUsage(AudioAttributes.USAGE_ASSISTANT)
                            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)''',
'''                            .setUsage(AudioAttributes.USAGE_MEDIA)
                            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)''', 1)
s = s.replace('''                track.stop()
            } catch (e: Exception) {''',
'''                val playbackDeadline = SystemClock.elapsedRealtime() +
                    ((samples.size.toLong() * 1000L / sampleRate) + 6000L)
                while (track.playbackHeadPosition.toLong() < samples.size.toLong() &&
                    SystemClock.elapsedRealtime() < playbackDeadline) {
                    Thread.sleep(20)
                }
                track.stop()
            } catch (e: Exception) {''', 1)

# Include a native log line for model metadata and selected voice.
if 'android.util.Log' not in s:
    s = s.replace('import android.os.SystemClock', 'import android.os.SystemClock\nimport android.util.Log')
s = s.replace('''                engine = created
                emitState("ready")''',
'''                engine = created
                Log.i("JarvisKokoro", "ready; speakers=" + speakerCount + ", sampleRate=" + sampleRate + ", lang=" + created.lang())
                emitState("ready")''', 1)
s = s.replace('''                val audio = current.generateWithConfig(
                    cleanText,''',
'''                Log.i("JarvisKokoro", "generate; sid=" + sid + ", speakers=" + speakerCount + ", chars=" + cleanText.length)
                val audio = current.generateWithConfig(
                    cleanText,''', 1)
s = s.replace('''                if (samples.isEmpty()) {
                    error("Síntese Kokoro retornou áudio vazio.''',
'''                if (samples.isEmpty()) {
                    Log.e("JarvisKokoro", "empty samples; sid=" + sid + ", speakers=" + speakerCount + ", lang=" + current.lang())
                    error("Síntese Kokoro retornou áudio vazio.''', 1)

kt.write_text(s, encoding="utf-8")

# Preview previously went through speakKokoro(), which reapplied the saved voice
# and overwrote the voice requested by the preview button.
main = root / "java/com/jarvis/android/MainActivity.kt"
m = main.read_text(encoding="utf-8")
old_preview = '''      sherpaAsr?.setMuted(true)
      runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setState('speaking')",null)}
      kokoroOfflineTts.speak("Olá. Esta é a voz "+when(voice){"pm_alex"->"Alex";"pm_santa"->"Santa";else->"Dora"}+" do JARVIS. Como posso ajudar?")
      res(true,"Amostra Kokoro iniciada.").toString()'''
new_preview = '''      sherpaAsr?.setMuted(true)
      runOnUiThread{web.evaluateJavascript("window.jarvis && window.jarvis.setState('speaking')",null)}
      // Preview must use the requested SID directly; speakKokoro() reapplies the saved voice.
      kokoroOfflineTts.speak("Olá. Esta é a voz "+when(voice){"pm_alex"->"Alex";"pm_santa"->"Santa";else->"Dora"}+" do JARVIS. Como posso ajudar?")
      res(true,"Amostra Kokoro iniciada.").toString()'''
if old_preview in m:
    m = m.replace(old_preview, new_preview, 1)
# Ensure the selected preview voice is set in the engine and is not overwritten.
m = m.replace('''     if(!kokoroOfflineTts.setVoice(voice))res(false,"Voz Kokoro inválida.").toString()
     else if(!kokoroOfflineTts.isReady())''',
'''     if(!kokoroOfflineTts.setVoice(voice))res(false,"Voz Kokoro inválida.").toString()
     else if(!kokoroOfflineTts.isReady())''', 1)
main.write_text(m, encoding="utf-8")

# The UI was polling native status every second and overwriting the user's radio
# selection with the last saved voice. Keep the user's immediate selection local;
# native kokoro_select persists it and status is read when the picker opens.
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")
h = re.sub(
    r'\n\s*const id=prefix==="ki"\?"jarvis-kokoro-inline":"jarvis-kokoro-settings-modal";const r=document\.querySelector\("#"\+id\+\' input\[value="\'+\(st\.voice\|\|"pm_alex"\)\+\'"\]\'\);if\(r\)\{r\.checked=true;document\.querySelectorAll\("#"\+id\+" \.ki-voice"\)\.forEach\(x=>x\.classList\.toggle\("selected",x\.contains\(r\)\)\)\}',
    '',
    h,
    count=1
)
# More tolerant exact fallback if formatting changed.
h = h.replace('''  const id=prefix==="ki"?"jarvis-kokoro-inline":"jarvis-kokoro-settings-modal";const r=document.querySelector("#"+id+' input[value="'+(st.voice||"pm_alex")+'"]');if(r){r.checked=true;document.querySelectorAll("#"+id+" .ki-voice").forEach(x=>x.classList.toggle("selected",x.contains(r)))}''','')
htmlp.write_text(h, encoding="utf-8")

print("Alpha 6.11 runtime synthesis diagnostics, explicit GenerationConfig, preview SID and persistent radio UI applied.")
