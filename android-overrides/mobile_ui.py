from pathlib import Path

p = Path("jarvis-android-native/app/src/main/assets/index.html")
s = p.read_text(encoding="utf-8")

# Keep each visual's original drawing code, but show the same full HUD for Globe and Aura.
old_hud = '''  function modoHud(def) {
    return def.hud === true ? "true" : def.hud === "minimo" ? "minimo" : "false";
  }'''
new_hud = '''  function modoHud(def) {
    if (def.id === "globo" || def.id === "aura") return "true";
    return def.hud === true ? "true" : def.hud === "minimo" ? "minimo" : "false";
  }'''
s = s.replace(old_hud, new_hud)

# Canvas area: on phones, drawers overlay the canvas instead of squeezing it.
a = s.index("  function calcularArea() {")
b = s.index("\n  function redimensionar() {", a)
area = '''  function calcularArea() {
    const viewport = window.visualViewport;
    const W = Math.max(1, Math.round(viewport ? viewport.width : document.documentElement.clientWidth));
    const H = Math.max(1, Math.round(viewport ? viewport.height : document.documentElement.clientHeight));
    const mobile = W <= 700;
    const modo = defAtual ? modoHud(defAtual) : "false";
    if (corpo.classList.contains("configurando")) {
      const cartao = el.assistente.querySelector(".assist-cartao");
      const boasVindas = el.assistente.dataset.passo === "1";
      const baixo = boasVindas && cartao ? cartao.offsetHeight + 30 : 0;
      area.x = 0; area.y = mobile ? 52 : 44; area.w = W;
      area.h = Math.max(1, H - area.y - baixo);
      if (!boasVindas && cartao && W >= 1100) area.w = Math.max(1, cartao.getBoundingClientRect().left - 16);
    } else if (mobile) {
      area.x = 0; area.y = 54; area.w = W;
      area.h = Math.max(1, H - 54 - 72);
    } else if (modo === "true") {
      const col = W < 1100 ? 240 : 280;
      const lateral = 16 + col + 16;
      area.x = lateral; area.y = 56;
      area.w = Math.max(1, W - lateral * 2);
      area.h = Math.max(1, H - 56 - 156);
    } else if (modo === "minimo") {
      area.x = 0; area.y = 0; area.w = W; area.h = H;
    } else {
      area.x = 0; area.y = 52; area.w = W; area.h = Math.max(1, H - 52 - 100);
    }
  }'''
s = s[:a] + area + s[b:]

css = r'''
<style id="jarvis-mobile-layout-v5">
@media (max-width:700px) {
  html, body { width:100%; height:100%; height:100dvh; overflow:hidden; }
  #topo { height:54px; padding:0 9px; gap:7px; z-index:30; }
  #marca { font-size:11px; letter-spacing:.32em; }
  #topo .separador { display:none; }
  #nome-visual { max-width:21vw; font-size:8px; letter-spacing:.1em; }
  #pilula { padding:4px 7px; gap:5px; }
  #pilula .rotulo { font-size:8px; letter-spacing:.12em; }
  #btn-trocar { min-height:36px; padding:5px 7px; gap:5px; font-size:9px; }
  #btn-trocar svg { width:15px; height:15px; }
  #cena { position:absolute; inset:0; width:100%; height:100%; }
  #hud-completo .coluna, #rodape { display:none !important; }
  body[data-mobile-drawer="left"] #hud-completo #col-esq,
  body[data-mobile-drawer="right"] #hud-completo #col-dir {
    display:flex !important; position:fixed !important; z-index:45 !important;
    left:10px !important; right:10px !important; top:auto !important;
    bottom:calc(72px + env(safe-area-inset-bottom)) !important;
    width:auto !important; max-height:min(62dvh,560px) !important;
    overflow-y:auto !important; overscroll-behavior:contain;
    padding:9px !important; gap:9px !important;
    background:rgba(3,13,13,.97); border:1px solid var(--linha);
    border-radius:12px; box-shadow:0 12px 40px rgba(0,0,0,.55);
    backdrop-filter:blur(16px); -webkit-backdrop-filter:blur(16px);
  }
  #hud-completo .coluna .painel { flex:none; min-height:0; max-height:none; overflow:visible; padding:10px; }
  #painel-conversa { min-height:170px !important; max-height:34dvh !important; }
  #painel-conversa { display:flex !important; flex-direction:column !important; min-height:220px !important; max-height:62dvh !important; }\n  #lista-conversa { display:block; flex:1 1 auto; min-height:100px; max-height:100%; overflow-y:auto !important; overscroll-behavior:contain; -webkit-overflow-scrolling:touch; }
  #lista-atividade { max-height:160px; overflow:auto; }
  #mobile-hud-backdrop { display:none; position:fixed; inset:54px 0 0; z-index:40; background:rgba(0,0,0,.28); }
  body[data-mobile-drawer] #mobile-hud-backdrop { display:block; }
  #mobile-hud-bar {
    display:none; position:fixed; z-index:50; left:10px; right:10px;
    bottom:calc(8px + env(safe-area-inset-bottom)); height:54px;
    grid-template-columns:repeat(3,1fr); gap:8px; padding:6px;
    border:1px solid var(--linha); border-radius:14px;
    background:rgba(4,17,17,.94); box-shadow:0 5px 22px rgba(0,0,0,.35);
    backdrop-filter:blur(14px); -webkit-backdrop-filter:blur(14px);
  }
  body[data-hud="true"]:not(.configurando) #mobile-hud-bar { display:grid; }
  body.configurando #mobile-hud-bar, body.configurando #mobile-hud-backdrop { display:none !important; }
  #mobile-hud-bar button { border-radius:9px; font-size:11px; letter-spacing:.04em; display:flex; align-items:center; justify-content:center; gap:6px; min-width:0; }
  #mobile-hud-bar button[aria-pressed="true"] { border-color:var(--primaria); color:var(--primaria); background:rgba(40,180,160,.10); }
  #mobile-hud-bar svg { width:16px; height:16px; flex:none; }
  #escolha { padding:calc(14px + env(safe-area-inset-top)) 12px calc(20px + env(safe-area-inset-bottom)); }
  #escolha .cabeca { align-items:flex-start; gap:10px; margin-bottom:14px; }
  #escolha h1 { font-size:19px; line-height:1.25; }
  #escolha .sub { font-size:11px; line-height:1.4; }
  #btn-voltar { padding:8px 10px; white-space:nowrap; font-size:11px; }
  #grade { --cols:2; --vao:10px; gap:10px; padding-bottom:12px; }
  .cartao { flex-basis:calc((100% - var(--vao))/2) !important; min-height:0; }
  .cartao canvas { width:100%; height:104px; aspect-ratio:1.35 / 1; object-fit:contain; }
  .cartao .info { padding:8px; }
  .cartao .titulo { font-size:12px; gap:4px; }
  .cartao .descricao, .cartao .info p { font-size:10px; line-height:1.35; }
  .cfg { padding:calc(8px + env(safe-area-inset-top)) 8px calc(8px + env(safe-area-inset-bottom)) !important; }
  .config-cartao, .assist-cartao { width:100% !important; max-width:none !important; max-height:calc(100dvh - 16px - env(safe-area-inset-top) - env(safe-area-inset-bottom)) !important; overflow-y:auto !important; }
}
</style>
'''
if 'id="jarvis-mobile-layout-v5"' not in s:
    s = s.replace("</head>", css + "\n</head>")

markup = r'''
<div id="mobile-hud-backdrop" aria-hidden="true"></div>
<nav id="mobile-hud-bar" aria-label="Painéis do Jarvis">
  <button type="button" data-mobile-panel="left" aria-pressed="false" aria-label="Abrir conversa e áudio">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 5.5h16v11H9l-5 3v-14Z"/><path d="M8 9h8M8 13h5"/></svg><span>Conversa</span>
  </button>
  <button type="button" data-mobile-panel="right" aria-pressed="false" aria-label="Abrir painel de dados">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="4" y="4" width="7" height="7" rx="1"/><rect x="13" y="4" width="7" height="7" rx="1"/><rect x="4" y="13" width="7" height="7" rx="1"/><rect x="13" y="13" width="7" height="7" rx="1"/></svg><span>Painel</span>
  </button>
  <button type="button" data-mobile-panel="activity" aria-pressed="false" aria-label="Abrir atividade">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 18V6m0 12h16"/><path d="m7 14 3-4 3 2 4-6"/></svg><span>Atividade</span>
  </button>
</nav>
<script id="jarvis-mobile-drawers-v5">
(function(){
  const body=document.body, bar=document.getElementById('mobile-hud-bar');
  if(!bar) return;
  const backdrop=document.getElementById('mobile-hud-backdrop');
  const buttons=[...bar.querySelectorAll('[data-mobile-panel]')];
  const hud=document.getElementById('hud-completo');
  function close(){body.removeAttribute('data-mobile-drawer');buttons.forEach(b=>b.setAttribute('aria-pressed','false'));if(hud)hud.hidden=body.dataset.hud!=='true';}
  function open(which){
    if(hud)hud.hidden=false;
    body.dataset.mobileDrawer=(which==='left'?'left':'right');
    buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mobilePanel===which)));
    if(which==='activity')requestAnimationFrame(()=>{const p=document.getElementById('painel-atividade');if(p)p.scrollIntoView({block:'end',behavior:'smooth'});});
  }
  buttons.forEach(b=>b.addEventListener('click',()=>{
    const which=b.dataset.mobilePanel;
    if((which==='left'&&body.dataset.mobileDrawer==='left')||((which==='right'||which==='activity')&&body.dataset.mobileDrawer==='right'))close();
    else open(which);
  }));
  backdrop.addEventListener('click',close);
  document.addEventListener('keydown',e=>{if(e.key==='Escape')close();});
  const visual=document.getElementById('btn-trocar');if(visual)visual.addEventListener('click',close,{capture:true});
  window.addEventListener('resize',()=>{if(innerWidth>700)close();});
  if(window.visualViewport)window.visualViewport.addEventListener('resize',()=>{if(innerWidth>700)close();});
})();
</script>
'''
if 'id="mobile-hud-bar"' not in s:
    s = s.replace("</body>", markup + "\n</body>")

if 'visualViewport.addEventListener("resize", redimensionar)' not in s:
    s = s.replace('window.addEventListener("resize", redimensionar);', 'window.addEventListener("resize", redimensionar);\n  if (window.visualViewport) window.visualViewport.addEventListener("resize", redimensionar);')


# Android cold-start: paint the window and WebView dark before HTML/JS finishes loading.
main = Path("jarvis-android-native/app/src/main/java/com/jarvis/android/MainActivity.kt")
k = main.read_text(encoding="utf-8")
k = k.replace(
    "window.statusBarColor=android.graphics.Color.rgb(3,6,5);window.navigationBarColor=android.graphics.Color.rgb(3,6,5)",
    "window.statusBarColor=android.graphics.Color.rgb(3,6,5);window.navigationBarColor=android.graphics.Color.rgb(3,6,5);window.setBackgroundDrawable(android.graphics.drawable.ColorDrawable(android.graphics.Color.rgb(1,7,7)));window.decorView.setBackgroundColor(android.graphics.Color.rgb(1,7,7))"
)
k = k.replace(
    "web=WebView(this).apply{settings.javaScriptEnabled=true;",
    "web=WebView(this).apply{setBackgroundColor(android.graphics.Color.rgb(1,7,7));settings.javaScriptEnabled=true;"
)
main.write_text(k, encoding="utf-8")
manifest = Path("jarvis-android-native/app/src/main/AndroidManifest.xml")
m = manifest.read_text(encoding="utf-8")
m = m.replace('android:theme="@android:style/Theme.Material.Light.NoActionBar"', 'android:theme="@android:style/Theme.Material.NoActionBar"')
manifest.write_text(m, encoding="utf-8")


p.write_text(s, encoding="utf-8")

# v1: make the final onboarding action idempotent and always dismiss its overlay.
p = Path("jarvis-android-native/app/src/main/assets/index.html")
s = p.read_text(encoding="utf-8")
if 'id="jarvis-alpha1-onboarding-finish"' not in s:
    patch = r"""
<style id="jarvis-alpha1-onboarding-finish">
body.jarvis-setup-complete #assistente,
body.jarvis-setup-complete .assistente,
body.jarvis-setup-complete .assist-overlay,
body.jarvis-setup-complete #assistente-inicial,
body.jarvis-setup-complete .assist-cartao { display:none!important; visibility:hidden!important; opacity:0!important; pointer-events:none!important; }
body.jarvis-setup-complete .assist-overlay,
body.jarvis-setup-complete .assistente { display:none!important; visibility:hidden!important; pointer-events:none!important; }
</style>
<script id="jarvis-alpha1-onboarding-finish">
(function(){
  const done=()=>{
    try{
      const profile=JSON.parse(localStorage.getItem('jarvis_profile_v1')||'{}');
      profile.done=true; profile.config=Object.assign({},profile.config||{},{configurado:true,tem_chave:true});
      localStorage.setItem('jarvis_profile_v1',JSON.stringify(profile));
    }catch(_){}
    if(window.JARVIS_CONFIG){window.JARVIS_CONFIG.precisaConfigurar=false;window.JARVIS_CONFIG.primeiraVez=false;window.JARVIS_CONFIG.config=Object.assign({},window.JARVIS_CONFIG.config||{},{configurado:true,tem_chave:true});}
    document.body.classList.add('jarvis-setup-complete');
    document.body.classList.remove('configurando','jarvis-intro-active','jarvis-setup-pending');
    ['assistente','assistente-inicial'].forEach(id=>{const e=document.getElementById(id);if(e){e.hidden=true;e.style.display='none';}});
    const card=document.querySelector('.assist-cartao');
    if(card){card.hidden=true;card.style.cssText+=';display:none!important;visibility:hidden!important;opacity:0!important;pointer-events:none!important';let p=card;for(let i=0;i<5&&p.parentElement;i++,p=p.parentElement){if(p.id==='assistente'||p.classList.contains('assistente')||p.classList.contains('assist-overlay')){p.hidden=true;p.style.display='none';break;}}}
    try{if(window.AndroidJarvis)window.AndroidJarvis.invoke('concluir_configuracao','[]');}catch(_){}
    try{document.documentElement.classList.add('jarvis-ready');}catch(_){};try{if(window.jarvis&&window.jarvis.setState)window.jarvis.setState('listening');}catch(_){}
  };
  document.addEventListener('click',function(e){
    const b=e.target&&e.target.closest?e.target.closest('button,[role="button"]'):null;
    if(!b)return;
    const label=(b.innerText||b.textContent||'').replace(/\s+/g,' ').trim().toLowerCase();
    if(label.includes('começar a usar')||label.includes('comecar a usar')){
      setTimeout(done,120);
    }
  },true);
  if(window.JARVIS_CONFIG&&window.JARVIS_CONFIG.precisaConfigurar===false)document.body.classList.add('jarvis-setup-complete');
})();
</script>
"""
    s=s.replace("</body>",patch+"\\n</body>")
p.write_text(s,encoding="utf-8")



# v9 polish: isolate transcript scrolling, translucent glass panels and a theme-aware intro.
h = Path('jarvis-android-native/app/src/main/assets/index.html')
html = h.read_text(encoding='utf-8')
# Fix a literal escaped newline accidentally emitted by the prior CSS injection.
html = html.replace('!important; }\\\\n  #lista-conversa', '!important; }\\n  #lista-conversa')
html = html.replace('!important; }\\n  #lista-conversa', '!important; }\n  #lista-conversa')
polish = r'''
<style id="jarvis-v9-polish">
@media(max-width:700px){
  /* Only the message list scrolls; the conversation panel title and controls stay put. */
  #painel-conversa{display:flex!important;flex-direction:column!important;min-height:0!important;max-height:62dvh!important;overflow:hidden!important;flex:1 1 auto!important}
  #painel-conversa>.rotulo,#painel-conversa>.rodinha,#painel-conversa>canvas{flex:none!important}
  #lista-conversa{display:flex!important;flex:1 1 auto!important;flex-direction:column!important;justify-content:flex-start!important;min-height:0!important;max-height:none!important;overflow-x:hidden!important;overflow-y:auto!important;overscroll-behavior:contain!important;-webkit-overflow-scrolling:touch!important;padding:2px 5px 8px 0!important}
  #hud-completo .coluna{overflow:hidden!important}
  #hud-completo .coluna .painel{overflow:hidden!important}
  body[data-mobile-drawer="left"] #hud-completo #col-esq,
  body[data-mobile-drawer="right"] #hud-completo #col-dir{overflow:hidden!important}
}
#hud-completo .painel,.config-cartao,.assist-cartao,#mobile-hud-bar{
  background:rgba(4,17,17,.56)!important;
  -webkit-backdrop-filter:blur(18px) saturate(135%)!important;
  backdrop-filter:blur(18px) saturate(135%)!important;
  border-color:color-mix(in srgb,var(--primaria) 42%,transparent)!important;
}
body[data-mobile-drawer] #hud-completo .coluna{
  background:rgba(3,13,13,.64)!important;
  -webkit-backdrop-filter:blur(20px) saturate(135%)!important;
  backdrop-filter:blur(20px) saturate(135%)!important;
}
#jarvis-entry-intro{position:fixed;inset:0;z-index:9999;display:flex;align-items:center;justify-content:center;flex-direction:column;gap:15px;background:radial-gradient(circle at center,rgba(10,40,38,.56),rgba(1,5,6,.94) 68%);opacity:1;transition:opacity .55s ease;pointer-events:all}
#jarvis-entry-intro.out{opacity:0;pointer-events:none}
#jarvis-entry-intro .core{width:104px;height:104px;border-radius:50%;display:grid;place-items:center;position:relative;color:var(--primaria);font-size:44px;text-shadow:0 0 24px var(--primaria);animation:jarvisCoreIn .8s cubic-bezier(.2,.8,.2,1) both}
#jarvis-entry-intro .core:before,#jarvis-entry-intro .core:after{content:"";position:absolute;inset:-13px;border:1px solid var(--primaria);border-radius:50%;opacity:.65;animation:jarvisOrbit 2.1s ease-out infinite}
#jarvis-entry-intro .core:after{inset:-25px;opacity:.3;animation-delay:.35s}
#jarvis-entry-intro .caption{font:10px monospace;letter-spacing:.34em;text-transform:uppercase;color:var(--primaria);opacity:0;animation:jarvisFade .45s ease .9s forwards}
@keyframes jarvisCoreIn{from{opacity:0;transform:scale(.35) rotate(-25deg);filter:blur(8px)}to{opacity:1;transform:scale(1);filter:blur(0)}}
@keyframes jarvisOrbit{0%{transform:scale(.72) rotate(0);opacity:0}35%{opacity:.65}100%{transform:scale(1.18) rotate(120deg);opacity:0}}
@keyframes jarvisFade{to{opacity:1}}
body.jarvis-intro-active #topo,body.jarvis-intro-active #hud-completo,body.jarvis-intro-active #mobile-hud-bar,body.jarvis-intro-active #rodape{opacity:0;transform:translateY(8px)}
#topo,#hud-completo,#mobile-hud-bar,#rodape{transition:opacity .45s ease,transform .45s ease}
body.jarvis-intro-active #topo{transition-delay:1.95s}
body.jarvis-intro-active #hud-completo{transition-delay:2.12s}
body.jarvis-intro-active #mobile-hud-bar{transition-delay:2.3s}
body.jarvis-intro-active #rodape{transition-delay:2.42s}
</style>
<script id="jarvis-v9-entry">
(function(){
 const visualMap={galaxia:"✦",globo:"◎",cortex:"⌘",reator:"◉",holograma:"◇",mapa:"⌖",esfera:"◌",aura:"✧",cerebro:"Ψ",rostos:"◈"};
 let profile={};try{profile=JSON.parse(localStorage.getItem("jarvis_profile_v1")||"{}")}catch(_){}
 const chosen=profile.visual||"galaxia";
 const callName=String((profile.config&&profile.config.nome)||profile.nome||"").trim();
 const icon=visualMap[chosen]||"✦";
 const start=()=>{
  if(document.getElementById("jarvis-entry-intro"))return;
  document.body.classList.add("jarvis-intro-active");
  const layer=document.createElement("div");layer.id="jarvis-entry-intro";
  const core=document.createElement("div");core.className="core";core.textContent=icon;
  const caption=document.createElement("div");caption.className="caption";caption.textContent=callName?("Olá, "+callName):"Olá";
  layer.append(core,caption);document.body.appendChild(layer);
  setTimeout(()=>{document.body.classList.remove("jarvis-intro-active");layer.classList.add("out");setTimeout(()=>layer.remove(),650)},2650);
 };
 if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start,{once:true});else start();
})();
</script>
'''
if 'id="jarvis-v9-polish"' not in html:
    html = html.replace('</body>', polish + '\n</body>')
h.write_text(html,encoding='utf-8')
