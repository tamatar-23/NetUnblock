/* ===== app bridge: the window talks to NetUnblock through WebView2 / WebKitGTK messages ===== */
window.NU_FPS=30;
(()=>{
const HOST=(window.chrome&&window.chrome.webview)||(window.webkit&&window.webkit.messageHandlers&&window.webkit.messageHandlers.netunblock);
const post=m=>{if(HOST)HOST.postMessage(m);else console.log('[host]',m)};
window.nuSetActive=on=>{const p=!on;if(!!window.NU_PAUSED===p)return;window.NU_PAUSED=p;if(on&&typeof frame==='function')requestAnimationFrame(frame)};
let linuxLabelsDone=false;
function applyLinuxLabels(){if(linuxLabelsDone)return;linuxLabelsDone=true;
  const rep=[['Start with Windows','Start with Linux'],['Valorant fix','Riot CDN fix'],['Valorant','Riot CDN'],['VALORANT','RIOT CDN'],['RIOT CLIENT · FRIENDS','RIOT CDN · DOWNLOADS']];
  const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  let n;while((n=w.nextNode())){let t=n.nodeValue;for(const [a,b] of rep)if(t.includes(a))t=t.split(a).join(b);if(t!==n.nodeValue)n.nodeValue=t}
  document.querySelectorAll('[data-on]').forEach(el=>{if(el.dataset.on==='RIOT CLIENT · FRIENDS')el.dataset.on='RIOT CDN · DOWNLOADS'})}
const THEMES_UI=[['ember','w1','Ember Dusk'],['dusk','w2','Title Screen'],['night','w4','Lantern Night'],['redmoon','w5','Red Moon'],['peaks','w6','Violet Peaks']];
const ACC={w1:'#ff8a5a',w2:'#ffb3c8',w4:'#ffb08a',w5:'#ff6a56',w6:'#c58cff'};
let S={on:false,mode:5,auto:false,discord:false,riot:false,theme:'ember',anim:true};

// options: the three switches of every layout, in the same order
const OPT=['auto','discord','riot'];
[['#w1 .opt'],['#w2 .it:not([data-mode-open])'],['#w4 .hang'],['#w5 .ofuda'],['#w6 .irow']].forEach(([sel])=>{
  [...document.querySelectorAll(sel)].filter(e=>!/Animations/.test(e.textContent)).slice(0,3).forEach((e,i)=>e.dataset.opt=OPT[i])});
document.querySelectorAll('.jar').forEach(j=>j.setAttribute('onclick',"tog('w4')"));

// every control asks the app; the app answers with the new state and the page follows it
const _tog=tog,_flip=flip,_lan=lan,_setMode=setMode;
tog=()=>post('toggle');
flip=el=>{if(el.dataset.opt)post('opt:'+el.dataset.opt+':'+(el.classList.contains('on')?0:1));else _flip(el)};
lan=el=>{if(el.dataset.opt)post('opt:'+el.dataset.opt+':'+(el.classList.contains('on')?0:1));else _lan(el)};
setMode=(win,i)=>post('mode:'+MODES[i][0]);
animToggle=el=>post('anim:'+(el.classList.contains('on')?1:0));

window.nuState=s=>{S=Object.assign(S,s);
  if(S.platform==='linux')applyLinuxLabels();
  document.querySelectorAll('.win').forEach(w=>{
    _setMode(w,Math.max(0,MODES.findIndex(m=>+m[0]===S.mode)));
    if(w.classList.contains('off')===S.on)_tog(w.id);
    const jar=w.querySelector('.jar');if(jar)jar.classList.toggle('on',S.on);
    w.querySelectorAll('[data-opt]').forEach(el=>{const v=!!S[el.dataset.opt];if(el.classList.contains('on')!==v){el.classList.toggle('on',v);setTxt(el,!v)}});
    w.classList.toggle('noanim',!S.anim);
    w.querySelectorAll('.it').forEach(el=>{if(/Animations/.test(el.textContent)&&el.classList.contains('on')!==S.anim){el.classList.toggle('on',S.anim);setTxt(el,!S.anim)}})});
  showTheme(S.theme);arow.classList.toggle('on',S.anim)};
window.nuLog=line=>{const d=document.createElement('div');d.textContent=line;logLines.appendChild(d);while(logLines.children.length>300)logLines.firstChild.remove();logLines.scrollTop=1e9};

// title bar: theme, minimize, close (to tray); drag the window by the bar
document.querySelectorAll('.win').forEach(w=>{const tr=w.querySelector('.trayov');if(tr)tr.remove();
  const tb=w.querySelector('.tb');const b=tb.querySelector('span:last-child');
  b.innerHTML='<i class="th" title="Theme">◐</i><i class="mn" title="Minimize">–</i><i class="cx" title="Close to tray">✕</i>';
  b.querySelector('.th').onclick=e=>{e.stopPropagation();openThemes()};
  b.querySelector('.mn').onclick=e=>{e.stopPropagation();post('min')};
  b.querySelector('.cx').onclick=e=>{e.stopPropagation();post('close')};
  tb.addEventListener('mousedown',e=>{if(e.button===0&&e.target.tagName!=='I')post('drag')})});

// links that open app windows or run checks
document.querySelectorAll('.foot span, #w2 .menu > div').forEach(el=>{const t=el.textContent.trim().toLowerCase();
  if(t==='test sites')el.addEventListener('click',()=>{openSheet(logs);post('test')});
  else if(t==='read before use')el.addEventListener('click',()=>post('guide'));
  else if(t==='support')el.addEventListener('click',()=>post('support'))});

// shared sheets
const mk=(id,html)=>{const d=document.createElement('div');d.className='appsheet';d.id=id;d.innerHTML=html;document.body.appendChild(d);d.querySelector('.mx').onclick=()=>d.classList.remove('open');return d};
const themes=mk('themes','<div class="mh"><span>Theme</span><i class="mx">✕</i></div><div class="tgrid"></div>'+
  '<div class="arow"><div>Animations<small>Turn off to keep the scene still</small></div><div class="sw2"></div></div>'+
  '<div class="alink"><span data-a="log">ACTIVITY</span><span data-a="test">TEST SITES</span><span data-a="guide">READ BEFORE USE</span></div>');
const logs=mk('logs','<div class="mh"><span>Activity</span><i class="mx">✕</i></div><div class="lines"></div><div class="lbtn">TEST SITES</div>');
const logLines=logs.querySelector('.lines'),arow=themes.querySelector('.arow');
logs.querySelector('.lbtn').onclick=()=>post('test');
arow.onclick=()=>post('anim:'+(S.anim?0:1));
themes.querySelector('[data-a=log]').onclick=()=>{themes.classList.remove('open');openSheet(logs)};
themes.querySelector('[data-a=test]').onclick=()=>{themes.classList.remove('open');openSheet(logs);post('test')};
themes.querySelector('[data-a=guide]').onclick=()=>post('guide');
function openSheet(d){d.classList.add('open')}
const grid=themes.querySelector('.tgrid');
THEMES_UI.forEach(([k,wid,name])=>{const c=document.createElement('div');c.className='tcard';c.dataset.k=k;
  c.innerHTML=`<div class="sw" style="background:radial-gradient(circle at 50% 35%,${THEMES[k].sw[0]},${THEMES[k].sw[1]} 75%)"></div><span>${name}</span>`;
  c.onclick=()=>{post('theme:'+k);showTheme(k)};grid.appendChild(c)});
// small live previews, drawn once and kept, so the picker shows the real scenes
let thumbsDone=false;
function openThemes(){openSheet(themes);if(thumbsDone)return;thumbsDone=true;
  grid.querySelectorAll('.tcard').forEach(card=>{const k=card.dataset.k,key='nu-thumb-'+k+'-v1',url=localStorage.getItem(key);
    const at=card.querySelector('span');if(url){const i=new Image();i.src=url;card.insertBefore(i,at);return}
    requestAnimationFrame(()=>{const cv=document.createElement('canvas');card.insertBefore(cv,at);const api={win:null};
      photoScene(cv,k,api).then(()=>{api.step(16);try{localStorage.setItem(key,cv.toDataURL('image/jpeg',.82))}catch(e){}})})})}
function showTheme(k){const t=THEMES_UI.find(x=>x[0]===k)||THEMES_UI[0];
  document.querySelectorAll('.card').forEach(c=>c.classList.toggle('cur',!!c.querySelector('#'+t[1])));
  grid.querySelectorAll('.tcard').forEach(c=>c.classList.toggle('cur',c.dataset.k===t[0]));
  document.body.style.setProperty('--ac',ACC[t[1]])}

showTheme(S.theme);
post('ready');
})();
