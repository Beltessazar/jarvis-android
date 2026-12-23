from pathlib import Path

p = Path('jarvis-android-native/app/src/main/assets/index.html')
s = p.read_text(encoding='utf-8')

start = s.index('  function calcularArea() {')
end = s.index('\n  const hudOriginal = '  function modoHud(def) {\n    return def.hud === true ? "true" : def.hud === "minimo" ? "minimo" : "false";\n  }';
  const hudMobile = '  function modoHud(def) {\n    // Android: manter o desenho original, mas usar a mesma disposição de painéis em todos os visuais.\n    if (def.id === "globo" || def.id === "aura") return "true";\n    return def.hud === true ? "true" : def.hud === "minimo" ? "minimo" : "false";\n  }';
  if (s.includes(hudOriginal)) s = s.replace(hudOriginal, hudMobile);
  function redimensionar() {', start)
new = '''  function calcularArea() {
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
      // The mobile HUD is presented as drawers; it must not consume canvas width.
      const top = 54;
      const bottom = 72;
      area.x = 0; area.y = top; area.w = W;
      area.h = Math.max(1, H - top - bottom);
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
  }
'''
s = s[:start] + new + s[end:]

css = r'''
<style id="jarvis-mobile-layout-v4">
@media (max-width:700px) {
  :root { --col: min(88vw, 360px); }
  html, body { width:100%; height:100%; min-height:100%; overflow:hidden; }
  #topo { height:54px; padding:0 9px; gap:7px; z-index:30; }
  #marca { font-size:11px; letter-spacing:.32em; }
  #topo .separador { display:none; }
  #nome-visual { max-width:21vw; font-size:8px; letter-spacing:.1em; }
  #pilula { padding:4px 7px; gap:5px; }
  #pilula .rotulo { font-size:8px; letter-spacing:.12em; }
  #btn-trocar { min-height:36px; padding:5px 7px; gap:5px; font-size:9px; }
  #btn-trocar svg { width:15px; height:15px; }
  #cena { position:absolute; inset:0; width:100%; height:100%; }
  #hud-completo .coluna { display:none !important; }
  #rodape { display:none !important; }
  body[data-mobile-drawer="left"] #hud-completo #col-esq,
  body[data-mobile-drawer="right"] #hud-completo #col-dir {
    display:flex !important; position:fixed !important; z-index:45 !important;
    left:10px !important; right:10px !important; top:auto !important;
    bottom:calc(72px + env(safe-area-inset-bottom)) !important;
    width:auto !important; max-height:min(62dvh, 560px) !important;
    overflow-y:auto !important; overscroll-behavior:contain;
    padding:9px !important; gap:9px !important;
    background:rgba(3,13,13,.97); border:1px solid var(--linha);
    border-radius:12px; box-shadow:0 12px 40px rgba(0,0,0,.55);
    backdrop-filter:blur(16px); -webkit-backdrop-filter:blur(16px);
  }
  #hud-completo .coluna .painel { flex:none; min-height:0; max-height:none; overflow:visible; padding:10px; }
  #painel-conversa { min-height:170px !important; max-height:34dvh !important; }
  #lista-conversa { min-height:100px; overflow-y:auto; }
  #cv-entrada, #cv-nivel-hist, #cv-latencia { width:100%; max-height:66px; }
  #grade-sessao { grid-template-columns:1fr 1fr; }
  #lista-atividade { max-height:160px; overflow:auto; }
  #mobile-hud-backdrop { display:none; position:fixed; inset:54px 0 0; z-index:40; background:rgba(0,0,0,.28); }
  body[data-mobile-drawer] #mobile-hud-backdrop { display:block; }
  #mobile-hud-bar {
    display:none; position:fixed; z-index:50; left:10px; right:10px;
    bottom:calc(8px + env(safe-area-inset-bottom)); height:54px;
    grid-template-columns:repeat(3,1fr); gap:8px;
    padding:6px; border:1px solid var(--linha); border-radius:14px;
    background:rgba(4,17,17,.94); box-shadow:0 5px 22px rgba(0,0,0,.35);
    backdrop-filter:blur(14px); -webkit-backdrop-filter:blur(14px);
  }
  body[data-hud="true"]:not(.configurando) #mobile-hud-bar { display:grid; }\n  body.configurando #mobile-hud-bar, body.configurando #mobile-hud-backdrop { display:none !important; }\n  #mobile-hud-bar button { border-radius:9px; font-size:11px; letter-spacing:.04em; display:flex; align-items:center; justify-content:center; gap:6px; min-width:0; }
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
  button, input, textarea, select { touch-action:manipulation; }
}
</style>
'''
if 'id="jarvis-mobile-layout-v4"' not in s:
    s = s.replace('</head>', css + '\n</head>')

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
<script id="jarvis-mobile-drawers-v4">
(function(){
  const body=document.body, bar=document.getElementById('mobile-hud-bar');
  if(!bar) return;
  const backdrop=document.getElementById('mobile-hud-backdrop');
  const buttons=[...bar.querySelectorAll('[data-mobile-panel]')];
  const hud=document.getElementById('hud-completo');
  function close(){body.removeAttribute('data-mobile-drawer');buttons.forEach(b=>b.setAttribute('aria-pressed','false'));if(hud)hud.hidden=body.dataset.hud!=='true';}
  function open(which){
    if(hud)hud.hidden=false;
    if(which==='activity'){
      body.dataset.mobileDrawer='right';
      requestAnimationFrame(()=>{const p=document.getElementById('painel-atividade');if(p)p.scrollIntoView({block:'end',behavior:'smooth'});});
    } else body.dataset.mobileDrawer=which;
    buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mobilePanel===which)));
  }
  buttons.forEach(b=>b.addEventListener('click',()=>{
    const which=b.dataset.mobilePanel;
    if(which==='activity' && body.dataset.mobileDrawer==='right'){
      const p=document.getElementById('painel-atividade');
      if(p){p.scrollIntoView({block:'end',behavior:'smooth'});buttons.forEach(x=>x.setAttribute('aria-pressed',String(x===b)));return;}
    }
    if((which==='left'&&body.dataset.mobileDrawer==='left') || ((which==='right'||which==='activity')&&body.dataset.mobileDrawer==='right')) close();
    else open(which);
  }));
  backdrop.addEventListener('click',close);
  document.addEventListener('keydown',e=>{if(e.key==='Escape')close();});
  const visual=document.getElementById('btn-trocar'); if(visual) visual.addEventListener('click',close,{capture:true});
  window.addEventListener('resize',()=>{if(innerWidth>700)close();});
  if(window.visualViewport) window.visualViewport.addEventListener('resize',()=>{if(innerWidth>700)close();});
})();
</script>
'''
if 'id="mobile-hud-bar"' not in s:
    s = s.replace('</body>', markup + '\n</body>')

if 'visualViewport.addEventListener("resize", redimensionar)' not in s:
    s = s.replace('window.addEventListener("resize", redimensionar);', 'window.addEventListener("resize", redimensionar);\n  if (window.visualViewport) window.visualViewport.addEventListener("resize", redimensionar);')

p.write_text(s, encoding='utf-8')
