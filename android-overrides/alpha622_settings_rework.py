from pathlib import Path

p = Path("jarvis-android-native/app/src/main/assets/index.html")
s = p.read_text(encoding="utf-8")

if 'id="jarvis-settings-rework-v1"' not in s:
    patch = r"""
<style id="jarvis-settings-rework-v1">
#jarvis-settings-shortcuts,#jarvis-personalize-btn{display:none!important}
#jarvis-personalization-tab-panel{padding:4px 0 18px}
#jarvis-personalization-tab-panel .jp-section{border:1px solid var(--linha);border-radius:13px;padding:14px;margin:0 0 12px;background:rgba(7,27,25,.45)}
#jarvis-personalization-tab-panel h3{font:12px monospace;letter-spacing:.16em;color:var(--primaria);margin:0 0 10px}
#jarvis-personalization-tab-panel p{font-size:12px;color:var(--texto-secundario,#91aaa5);line-height:1.5;margin:6px 0 10px}
#jarvis-personalization-tab-panel button,#jarvis-personalization-tab-panel select{border:1px solid var(--linha);border-radius:9px;background:rgba(8,28,26,.85);color:var(--texto);padding:10px 12px;min-height:42px}
#jarvis-personalization-tab-panel .jp-primary{background:var(--primaria);color:#05201d;border-color:var(--primaria);font-weight:600}
#jarvis-personalization-tab-panel .jp-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}
#jarvis-personalization-tab-panel .jp-grid label{font-size:11px;color:var(--texto-secundario,#91aaa5);display:block;margin-bottom:5px}
#jarvis-personalization-tab-panel .jp-grid select{width:100%}
#jarvis-personalization-tab-panel .jp-voices{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
#jarvis-personalization-tab-panel .jp-voice{display:flex;flex-direction:column;gap:8px;border:1px solid var(--linha);border-radius:10px;padding:10px;background:rgba(5,22,21,.65)}
#jarvis-personalization-tab-panel .jp-voice.selected{border-color:var(--primaria);background:rgba(47,181,168,.12)}
#jarvis-personalization-tab-panel .jp-voice button{width:100%;font-size:11px}
@media(max-width:700px){#jarvis-personalization-tab-panel .jp-voices{grid-template-columns:1fr}#jarvis-personalization-tab-panel .jp-grid{grid-template-columns:1fr}}
</style>
<script id="jarvis-settings-rework-v1">
(function(){
 const $=id=>document.getElementById(id);
 const clean=t=>(t||'').replace(/\s+/g,' ').trim().toLowerCase();
 function native(name,args=[]){try{return JSON.parse(window.AndroidJarvis.invoke(name,JSON.stringify(args))||'{}')}catch(e){return {ok:false,mensagem:e.message||String(e)}}}
 function boot(){
  const cfg=document.querySelector('.config-cartao')||$('config')||document.querySelector('[aria-label="Configurações"]');
  if(!cfg)return false;
  cfg.querySelectorAll('#jarvis-settings-shortcuts').forEach(e=>e.remove());
  $('jarvis-personalize-btn')?.remove();
  const tabs=cfg.querySelector('.abas')||cfg.querySelector('[role="tablist"]');
  if(!tabs)return false;
  const tabButtons=[...tabs.querySelectorAll('button,[role="tab"],a')];
  const eleven=tabButtons.find(b=>clean(b.textContent).includes('voz personalizada')&&clean(b.textContent).includes('elevenlabs'));
  if(eleven){
   const target=eleven.getAttribute('aria-controls')||eleven.dataset.target||eleven.dataset.tab||eleven.getAttribute('href')?.replace(/^#/,'');
   eleven.remove();if(target){const pane=$(target);if(pane)pane.remove()}
  }
  const spotify=tabButtons.find(b=>clean(b.textContent)==='spotify');
  if(spotify)spotify.textContent='Conexões';
  const legacy=[...cfg.querySelectorAll('*')].filter(e=>{
   if(e.children.length>8)return false;
   const t=clean(e.innerText||e.textContent);
   return t.includes('qual voz eu uso?')&&t.includes('charon')&&t.includes('puck');
  }).sort((a,b)=>(a.innerText||a.textContent||'').length-(b.innerText||b.textContent||'').length)[0];
  if(legacy)legacy.remove()
  if($('jarvis-personalization-tab-panel'))return true;
  const first=tabButtons.find(b=>b!==eleven);
  if(!first)return false;
  const custom=first.cloneNode(true);
  custom.removeAttribute('aria-controls');custom.removeAttribute('data-tab');custom.removeAttribute('data-target');custom.removeAttribute('href');
  custom.id='jarvis-personalization-tab';custom.textContent='Personalização';custom.setAttribute('type','button');custom.setAttribute('aria-selected','false');
  custom.classList.remove('active','selecionada','ativo');tabs.appendChild(custom);
  const body=cfg.querySelector('.config-corpo')||cfg.querySelector('.config-conteudo')||cfg;
  const panel=document.createElement('section');panel.id='jarvis-personalization-tab-panel';panel.hidden=true;
  panel.innerHTML=[
   '<section class="jp-section"><h3>VISUAL</h3><p>Escolha a aparência da interface do J.A.R.V.I.S.</p><button type="button" class="jp-primary" id="jp-open-visual">✧ Escolher visual</button></section>',
   '<section class="jp-section"><h3>VOZ DO J.A.R.V.I.S.</h3><p>Selecione uma das vozes neurais em português brasileiro. A seleção será aplicada às próximas respostas.</p><div class="jp-voices">',
   '<div class="jp-voice" data-voice-card="pm_alex"><strong>Alex</strong><span>Masculina · padrão</span><button type="button" data-preview="pm_alex">Ouvir</button></div>',
   '<div class="jp-voice" data-voice-card="pm_santa"><strong>Santa</strong><span>Masculina · alternativa</span><button type="button" data-preview="pm_santa">Ouvir</button></div>',
   '<div class="jp-voice" data-voice-card="pf_dora"><strong>Dora</strong><span>Feminina</span><button type="button" data-preview="pf_dora">Ouvir</button></div></div><p id="jp-voice-status" aria-live="polite"></p></section>',
   '<section class="jp-section"><h3>ÍCONE DO APLICATIVO</h3><p>Personalize o símbolo, a cor e o acabamento do ícone exibido na tela inicial.</p><div class="jp-grid">',
   '<div><label for="jp-symbol">Símbolo</label><select id="jp-symbol"><option value="galaxia">Galáxia</option><option value="globo">Globo</option><option value="cortex">Córtex</option><option value="reator">Reator</option><option value="holograma">Holograma</option><option value="mapa">Mapa</option><option value="esfera">Esfera</option><option value="aura">Aura</option><option value="cerebro">Cérebro</option><option value="rostos">Rostos</option></select></div>',
   '<div><label for="jp-color">Cor</label><select id="jp-color"><option value="cyan">Ciano</option><option value="blue">Azul</option><option value="violet">Violeta</option><option value="green">Verde</option><option value="amber">Âmbar</option><option value="red">Vermelho</option></select></div>',
   '<div><label for="jp-bg">Acabamento</label><select id="jp-bg"><option value="solid">Sólido</option><option value="gradient">Degradê</option><option value="halo">Halo luminoso</option></select></div></div>',
   '<button type="button" class="jp-primary" id="jp-save-icon" style="margin-top:12px;width:100%">Salvar ícone</button><p id="jp-icon-status" aria-live="polite"></p></section>'
  ].join('');
  body.appendChild(panel);
  const allPanes=()=>{
   const ids=new Set(),panes=[];
   for(const b of [...tabs.querySelectorAll('button,[role="tab"],a')]){
    if(b===custom)continue;
    const id=b.getAttribute('aria-controls')||b.dataset.target||b.dataset.tab||b.getAttribute('href')?.replace(/^#/,'');
    if(id)ids.add(id);
   }
   ids.forEach(id=>{const e=$(id);if(e)panes.push(e)});
   cfg.querySelectorAll('[role="tabpanel"],.aba-conteudo,.tab-content,[data-tab-panel],[data-pane]').forEach(e=>{if(!panes.includes(e))panes.push(e)});
   return panes;
  };
  const hiddenOriginal=[];
  let customVisible=false;
  function restoreOriginal(){
   hiddenOriginal.forEach(item=>{
    item.el.hidden=item.hidden;
    item.el.style.display=item.display;
   });
   hiddenOriginal.length=0;
   customVisible=false;
  }
  function showCustom(){
   if(customVisible)return;
   const general=tabButtons.find(b=>clean(b.textContent)==='geral');
   if(general)general.click();
   setTimeout(()=>{
    // Save the exact prior state. Never force all original panes visible when leaving this tab.
    [...body.children].forEach(el=>{
     if(el===panel)return;
     hiddenOriginal.push({el,hidden:el.hidden,display:el.style.display});
     el.hidden=true;
     el.style.display='none';
    });
    panel.hidden=false;
    panel.style.display='block';
    customVisible=true;
    tabs.querySelectorAll('button,[role="tab"],a').forEach(b=>{
     b.classList.remove('active','selecionada','ativo');
     b.setAttribute('aria-selected',String(b===custom));
    });
    custom.classList.add('active');
   },0);
  }
  custom.addEventListener('click',e=>{e.preventDefault();e.stopImmediatePropagation();showCustom()},true);
  tabs.addEventListener('click',e=>{
   if(!custom.contains(e.target)){
    panel.hidden=true;
    panel.style.display='none';
    restoreOriginal();
   }
  },true);
  $('jp-open-visual').addEventListener('click',()=>{const b=$('btn-trocar');if(b)b.click();else{const chooser=$('seletor-visuais');if(chooser)chooser.style.display='flex'}});
  function updateVoiceCards(selected){panel.querySelectorAll('[data-voice-card]').forEach(c=>c.classList.toggle('selected',c.dataset.voiceCard===selected))}
  let selectedVoice='pm_alex';try{const state=native('kokoro_status');if(state.voice)selectedVoice=state.voice}catch(_){}
  updateVoiceCards(selectedVoice);
  panel.querySelectorAll('[data-preview]').forEach(b=>b.addEventListener('click',()=>{
   const id=b.dataset.preview,saved=native('kokoro_select',[id]);
   if(saved.ok){selectedVoice=id;updateVoiceCards(id);native('kokoro_preview',[id]);$('jp-voice-status').textContent='Reproduzindo amostra da voz '+({pm_alex:'Alex',pm_santa:'Santa',pf_dora:'Dora'}[id])+'.'}
   else $('jp-voice-status').textContent=saved.mensagem||'Não foi possível selecionar a voz.';
  }));
  panel.querySelectorAll('[data-voice-card]').forEach(c=>c.addEventListener('click',e=>{
   if(e.target.closest('button'))return;
   const id=c.dataset.voiceCard,r=native('kokoro_select',[id]);
   if(r.ok){selectedVoice=id;updateVoiceCards(id);$('jp-voice-status').textContent='Voz '+({pm_alex:'Alex',pm_santa:'Santa',pf_dora:'Dora'}[id])+' selecionada.'}
  }));
  const state=native('personalization_state'),parts=(state.icon||'galaxia_cyan_gradient').split('_');
  $('jp-symbol').value=parts[0]||'galaxia';$('jp-color').value=parts[1]||'cyan';$('jp-bg').value=parts[2]||'gradient';
  $('jp-save-icon').addEventListener('click',()=>{
   const result=native('personalization_save',[{icon:$('jp-symbol').value+'_'+$('jp-color').value+'_'+$('jp-bg').value,voice:'Charon',rate:1,pitch:1}]);
   $('jp-icon-status').textContent=result.mensagem||(result.ok?'Ícone atualizado.':'Não foi possível atualizar o ícone.');
  });
  return true;
 }
 let attempts=0;const timer=setInterval(()=>{if(boot()||++attempts>80)clearInterval(timer)},250);
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',boot);else boot();
})();
</script>
"""
    s = s.replace("</body>", patch + "\n</body>", 1)

p.write_text(s, encoding="utf-8")
print("Settings redesigned: remove legacy shortcuts and ElevenLabs tab, rename Spotify to Connections, add Personalization.")
