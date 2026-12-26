from pathlib import Path

p = Path("jarvis-android-native/app/src/main/java/com/jarvis/android/SherpaOfflineAsr.kt")
s = p.read_text(encoding="utf-8")

# Keep Whisper inference lighter on memory-constrained Android devices.
s2 = s.replace("numThreads = 2, debug = false, modelType = \"whisper\"",
               "numThreads = 1, debug = false, modelType = \"whisper\"")
if s2 == s and "numThreads = 1, debug = false, modelType = \"whisper\"" not in s:
    raise SystemExit("Não encontrei a configuração de threads do Whisper.")

# Open the microphone first so the onboarding level meter can respond immediately.
old = """                recognizer = OfflineRecognizer(config = config)
                if (startRequested) startRecording()"""
new = """                if (startRequested) {
                    startRecording()
                    onState("Microfone ativo. Finalizando a preparação do reconhecimento offline…")
                }
                recognizer = OfflineRecognizer(config = config)
                if (startRequested) onState("Escuta offline ativa · Sherpa / Whisper")"""
if old in s2:
    s2 = s2.replace(old, new, 1)
elif "Microfone ativo. Finalizando a preparação" not in s2:
    raise SystemExit("Não encontrei a sequência de inicialização do Whisper para reordenar.")

# Do not spin forever on AudioRecord errors: report them and stop capture cleanly.
old_read = """                val n = try { rec.read(chunk, 0, chunk.size) } catch (_: Exception) { -1 }
                if (n <= 0) continue"""
new_read = """                val n = try { rec.read(chunk, 0, chunk.size) } catch (e: Exception) {
                    onState("Falha na leitura do microfone: " + (e.message ?: "erro de áudio"))
                    running.set(false)
                    break
                }
                if (n < 0) {
                    onState("O Android interrompeu a captura do microfone (código " + n + ").")
                    running.set(false)
                    break
                }
                if (n == 0) continue"""
if old_read in s2:
    s2 = s2.replace(old_read, new_read, 1)
elif "O Android interrompeu a captura do microfone" not in s2:
    raise SystemExit("Não encontrei o loop de leitura do AudioRecord.")

# Catch Java-side memory exhaustion before it can leave a half-initialized recorder.
marker = """            } catch (e: Exception) {
                startRequested = false
                onState("Falha ao preparar escuta offline: " + (e.message ?: "erro desconhecido"))
            } finally {"""
replacement = """            } catch (e: OutOfMemoryError) {
                startRequested = false
                running.set(false)
                try { recorder?.stop() } catch (_: Exception) {}
                try { recorder?.release() } catch (_: Exception) {}
                recorder = null
                onState("Memória insuficiente para carregar o reconhecimento offline. O microfone foi interrompido com segurança.")
            } catch (e: Exception) {
                startRequested = false
                running.set(false)
                try { recorder?.stop() } catch (_: Exception) {}
                try { recorder?.release() } catch (_: Exception) {}
                recorder = null
                onState("Falha ao preparar escuta offline: " + (e.message ?: "erro desconhecido"))
            } finally {"""
if marker in s2:
    s2 = s2.replace(marker, replacement, 1)
elif "Memória insuficiente para carregar o reconhecimento offline" not in s2:
    raise SystemExit("Não encontrei o tratamento de erro da preparação.")

p.write_text(s2, encoding="utf-8")
print("Microfone inicia antes do Whisper; inferência limitada a 1 thread; erros de captura tratados.")
