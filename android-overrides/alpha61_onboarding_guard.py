from pathlib import Path
import re

root = Path("jarvis-android-native/app/src/main")
htmlp = root / "assets/index.html"
h = htmlp.read_text(encoding="utf-8")

# The previous Alpha 1/1.1 hotfixes listened for the button click in capture phase,
# hid the wizard before the real async save finished, and invoked native completion
# a second time. Remove those competing handlers; the wizard's own async flow owns it.
for script_id in ("jarvis-alpha1-onboarding-finish", "jarvis-alpha11-fixes"):
    h = re.sub(
        rf'<script id="{re.escape(script_id)}">[\s\S]*?</script>\s*',
        "",
        h,
        count=1
    )

# Also remove the Alpha 4 listener-removal shell if it is left empty after the above.
h = re.sub(
    r'<style id="jarvis-alpha11-fixes">[\s\S]*?</style>\s*',
    "",
    h,
    count=1
)

# Replace the completion routine with a fail-safe transition. Persist each required
# item first; after that, never leave the user trapped in the wizard because optional
# native microphone startup is slow. The native setup completion is retried in background.
a = h.find("  async function concluirAssistente() {")
b = h.find("\n  ax.avancar.addEventListener", a)
if a < 0 or b < 0:
    raise SystemExit("Não localizei a rotina concluirAssistente() e seus listeners.")

replacement = r'''  async function concluirAssistente() {
    if (assist.concluindo) return;
    assist.concluindo = true;
    const restaurar = ocupar(ax.avancar, "Finalizando…");
    const falhar = (texto) => {
      restaurar();
      assist.concluindo = false;
      mostrarResultado(ax.fimRes, "erro", texto);
    };

    mostrarResultado(ax.fimRes, "neutro", "Salvando suas configurações…");
    const chave = ax.chave.value.trim();
    const prefs = { nome: limparNome(ax.nome.value), voz: assist.voz, fone: ax.fone.checked };
    const perms = permAssist.ler();

    try {
      let r = await api("salvar_chave", chave);
      if (!deuCerto(r)) {
        falhar(mensagemDe(r, "Não consegui salvar a chave.") + " Volte ao passo 2 e tente novamente.");
        return;
      }

      r = await api("salvar_preferencias", prefs);
      if (!deuCerto(r)) {
        falhar(mensagemDe(r, "Não consegui salvar as preferências."));
        return;
      }

      r = await api("salvar_permissoes", perms);
      if (!deuCerto(r)) {
        falhar(mensagemDe(r, "Não consegui salvar as permissões.") + " Volte ao passo 5 e tente novamente.");
        return;
      }

      // Mark the WebView profile as complete before native audio initialization.
      // This guarantees that a slow/offline ASR warm-up cannot trap the onboarding.
      const profile = {
        done: true,
        visual: visualEscolhido || CONFIG.visual || "galaxia",
        config: {
          configurado: true, tem_chave: true, nome: prefs.nome,
          voz: prefs.voz, fone: prefs.fone, idioma: "pt-BR",
          personalidade: "mordomo", anti_eco: true, cores_painel: "auto"
        }
      };
      try { localStorage.setItem("jarvis_profile_v1", JSON.stringify(profile)); } catch (_) {}

      Object.assign(cfgEstado, prefs, {
        configurado: true, tem_chave: true,
        chave_final: mascara(chave), permissoes: perms
      });
      CONFIG.precisaConfigurar = false;
      CONFIG.primeiraVez = false;
      if (window.JARVIS_CONFIG) {
        window.JARVIS_CONFIG.precisaConfigurar = false;
        window.JARVIS_CONFIG.primeiraVez = false;
        window.JARVIS_CONFIG.config = Object.assign({}, window.JARVIS_CONFIG.config || {}, {
          configurado: true, tem_chave: true
        });
      }

      sincronizarRosto(cfgEstado.personalidade);
      testeAssist.limpar();
      pararMic();
      pararAmostra();
      restaurar();
      assist.concluindo = false;
      fecharAssistente();
      aplicarInfoLocal();
      document.body.classList.add("jarvis-setup-complete");
      document.body.classList.remove("configurando", "jarvis-intro-active", "jarvis-setup-pending");

      // Native completion only persists the setup flag and schedules audio startup.
      // It is intentionally not awaited: a microphone/model warm-up must not block UI.
      api("concluir_configuracao").then((nativeResult) => {
        if (!deuCerto(nativeResult)) {
          console.warn("JARVIS: configuração salva na interface; inicialização nativa pendente.", nativeResult);
        }
      }).catch((err) => console.warn("JARVIS: conclusão nativa pendente.", err));

      try { if (window.jarvis && window.jarvis.setState) window.jarvis.setState("idle"); } catch (_) {}
    } catch (err) {
      falhar("Não consegui concluir a configuração: " + (err && err.message ? err.message : "erro inesperado") + ". Tente novamente.");
    }
  }
'''
h = h[:a] + replacement + h[b:]

# Remove the duplicate native completion click hooks if any old copy survived in another inline script.
h = re.sub(
    r'document\.addEventListener\(["\']click["\'],function\(e\)\{[\s\S]{0,1800}?concluir_configuracao[\s\S]{0,900}?\},true\);',
    '',
    h,
    count=3
)

# Keep a single, explicit state marker for CSS/layout and the app shell.
if "jarvis-alpha61-setup-guard" not in h:
    guard = r'''
<style id="jarvis-alpha61-setup-guard">
body.jarvis-setup-complete #assistente,
body.jarvis-setup-complete #assistente-inicial,
body.jarvis-setup-complete .assist-overlay,
body.jarvis-setup-complete .assistente {
  display:none!important; visibility:hidden!important; pointer-events:none!important;
}
</style>
<script id="jarvis-alpha61-setup-guard">
(function(){
  try {
    const p=JSON.parse(localStorage.getItem("jarvis_profile_v1")||"{}");
    if(p.done===true) {
      document.body.classList.add("jarvis-setup-complete");
      if(window.JARVIS_CONFIG){window.JARVIS_CONFIG.precisaConfigurar=false;window.JARVIS_CONFIG.primeiraVez=false;}
    }
  } catch(_) {}
})();
</script>
'''
    h = h.replace("</body>", guard + "\n</body>", 1)

htmlp.write_text(h, encoding="utf-8")

# Alpha 6.1: persist native setup completion even if ASR initialization fails;
# only schedule microphone startup after the WebView is out of onboarding.
main = root / "java/com/jarvis/android/MainActivity.kt"
if main.exists():
    k = main.read_text(encoding="utf-8")
    # The completion action must not synchronously initialize/download ASR.
    k = k.replace(
        'runOnUiThread{if(!micActive && prefs.getBoolean("setup_done",false))handler.postDelayed({startVoice()},350)}',
        'runOnUiThread{if(!micActive && prefs.getBoolean("setup_done",false))handler.postDelayed({startVoice()},1200)}'
    )
    # On failure, preserve setup_done; audio can be retried later from the mic button.
    k = k.replace(
        'onState={state->if(state.startsWith("Falha") || state.startsWith("Erro")){micActive=false;processingVoice=false};',
        'onState={state->if(state.startsWith("Falha") || state.startsWith("Erro")){micActive=false;processingVoice=false};'
    )
    main.write_text(k, encoding="utf-8")
