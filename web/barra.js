'use strict';
// 034: barra superior, la misma en todos los módulos: idioma, fecha y hora, impresoras y cuántas dan datos, servidor,
// pantalla completa y contraste. Antes parte de esto estaba solo dentro de Impresoras.
(()=>{
 const THEME='imaquina-theme',I=window.ImaquinaI18n;
 function tick(){const el=$('#top-clock');if(!el)return;const now=new Date(),lang=I?.language||'es',locale={es:'es-MX',en:'en-US',fr:'fr-FR'}[lang];
  const text=now.toLocaleDateString(locale,{weekday:'short',day:'numeric',month:'short',year:'numeric'})+' · '+now.toLocaleTimeString(locale,{hour:'2-digit',minute:'2-digit',second:'2-digit'});if(el.textContent!==text){el.textContent=text;el.setAttribute('datetime',now.toISOString())}
  const n=state.fleet?printers().length:null,d=n===null?0:printers().filter(p=>fresh(p)).length,c=$('#top-fleet'),line=n===null?'…':n===1?`1 impresora · ${d} con datos`:`${n} impresoras · ${d} con datos`;if(c.dataset.line!==line){c.dataset.line=line;c.textContent=line}c.classList.toggle('ok',d>0)}
 // ---- Pantalla completa, en cualquier módulo ----
 function full(on){state.shellFull=on;const b=$('#top-full');b.classList.toggle('on',on);b.setAttribute('aria-pressed',String(on));
  if(!window.pywebview?.api){try{if(on&&!document.fullscreenElement)document.documentElement.requestFullscreen?.()?.catch?.(()=>{});else if(!on&&document.fullscreenElement&&!state.stageFull)document.exitFullscreen?.()?.catch?.(()=>{})}catch{}}
  syncExpanded()}
 document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement&&state.shellFull&&!window.pywebview?.api)full(false)});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&state.shellFull&&!document.querySelector('dialog[open]')&&!state.stageFull)full(false)});
 const restore=window.__imaquinaRestoreView;window.__imaquinaRestoreView=function(){if(state.shellFull)full(false);return restore()};
 // ---- Contraste: versión clara generada a partir de los mismos estilos. La vista 3D, la cámara y los colores de filamento no cambian. ----
 const KEEP=/stage|viewport|viewer|model-|plate-canvas|camera|w-cam|gizmo|tool-|rail|swatch|toast|process-center|slot-dot|editor3d|w-obj|preview|piece-|layer-|rotate-|pivot|hud|backdrop/i;
 const ctx=document.createElement('canvas').getContext('2d');
 function hsl(token){ctx.fillStyle='#010203';ctx.fillStyle=token;if(ctx.fillStyle==='#010203')return null;let m=/^#(..)(..)(..)$/.exec(ctx.fillStyle),a=1,v;if(m)v=m.slice(1).map(x=>parseInt(x,16)/255);else{m=/rgba?\(([^)]+)\)/.exec(ctx.fillStyle);if(!m)return null;const t=m[1].split(',').map(Number);v=t.slice(0,3).map(x=>x/255);a=t[3]??1}
  const M=Math.max(...v),n=Math.min(...v),l=(M+n)/2,c=M-n;let h=0;if(c){h=M===v[0]?((v[1]-v[2])/c)%6:M===v[1]?(v[2]-v[0])/c+2:(v[0]-v[1])/c+4;h=(h*60+360)%360}return {h,s:c?c/(1-Math.abs(2*l-1)):0,l,a}}
 const out=c=>`hsl(${c.h.toFixed(0)} ${(c.s*100).toFixed(0)}% ${(c.l*100).toFixed(0)}% / ${c.a})`;
 const accent=c=>c.s>.45&&c.l>.3&&c.l<.72&&c.a>.5;
 function change(prop,token,solid){const c=hsl(token);if(!c)return token;
  if(/^background/.test(prop)){if(accent(c)||c.l>.6)return token;return out({...c,s:Math.min(c.s,.22),l:Math.min(.925,.775+Math.min(c.l,.4)*.95)})}
  if(/^border|^outline/.test(prop)){if(accent(c))return token;return out({...c,s:Math.min(c.s,.3),l:.7})}
  if(prop==='color'||prop==='fill'){if(solid||c.l<.4)return token;return out({...c,l:accent(c)||c.s>.5?.3:Math.max(.12,1-c.l)})}return token}
 const TOKEN=/#[0-9a-f]{3,8}\b|rgba?\([^)]*\)|\b(?:white|black)\b/gi,PROPS=['background-color','background-image','color','border-top-color','border-right-color','border-bottom-color','border-left-color'];
 function build(doc=document,sheets=/style\.css/){if(!doc||doc.getElementById('theme-light'))return;let css='';const walk=(rules,wrap)=>{for(const r of rules){if(r.cssRules&&!r.selectorText){if(r.conditionText||r.media)walk(r.cssRules,'@media '+(r.conditionText||r.media.mediaText));continue}if(!r.style||!r.selectorText)continue;const keep=KEEP.test(r.selectorText);
   if(/(^|,)\s*:root/.test(r.selectorText)){let vars='';for(const p of r.style)if(p.startsWith('--')){const v=r.style.getPropertyValue(p).trim();if(hsl(v))vars+=p+':'+change(/bg|panel/.test(p)?'background':/border/.test(p)?'border':/text|muted/.test(p)?'color':'x',v)+';'}css+='body.light{color-scheme:light;'+vars+'background:var(--bg);color:var(--text)}\n';continue}
   const bg=r.style.getPropertyValue('background-color')||r.style.getPropertyValue('background'),b=hsl(bg),solid=Boolean(b&&accent(b))||/--pink|--teal/.test(r.style.getPropertyValue('background'));let decl='';for(const p of PROPS){const v=r.style.getPropertyValue(p);if(!v||v==='initial')continue;const n=keep?v:/url\(/.test(v)?v.replace(/%23[0-9a-f]{3,6}/gi,'%23284050'):v.replace(TOKEN,t=>change(p.replace('background-image','background'),t,solid));decl+=p+':'+n+(r.style.getPropertyPriority(p)?' !important':'')+';'}
   // Con variables en la forma abreviada, el navegador no da las partes: se repite tal cual para conservar el orden de los estilos.
   for(const p of ['background','border','border-color'])if(!r.style.getPropertyValue(p==='background'?'background-color':'border-top-color')){const v=r.style.getPropertyValue(p);if(v)decl+=p+':'+(keep?v:v.replace(TOKEN,t=>change(p,t,solid)))+';'}
   if(decl){const sel=r.selectorText.split(/,(?![^(]*\))/).map(s=>{s=s.trim();return /^(html|body)/.test(s)?s.replace(/^(html|body)/,'body.light'):'body.light '+s}).join(',');css+=(wrap?wrap+'{':'')+sel+'{'+decl+'}'+(wrap?'}':'')+'\n'}}};
  for(const s of doc.styleSheets){try{if(s.href&&sheets.test(s.href))walk(s.cssRules)}catch{}}
  const st=doc.createElement('style');st.id='theme-light';st.textContent=css;doc.head.append(st)}
 // 053: el programa es solo oscuro (pedido del usuario): el tema claro ya no se activa y el botón de contraste se quita.
 function theme(light){light=false;document.body.classList.toggle('light',light);localStorage.setItem(THEME,light?'light':'dark');$('#top-theme')?.setAttribute('aria-pressed','false');monitorTheme()}
 // 051: el Monitor (Impresoras, Cámaras, G-code, Diagnóstico) usa la misma versión clara, generada de sus propios estilos.
 function monitorTheme(){try{const d=monitorDoc();if(!d?.body)return;const light=document.body.classList.contains('light');if(light&&d.readyState!=='loading')build(d,/panel\.css|dashboard\.css/);d.body.classList.toggle('light',light)}catch{}}
 document.addEventListener('click',e=>{const b=e.target.closest?.('#top-full,#top-theme,#top-prefs');if(!b)return;if(b.id==='top-full')full(!state.shellFull);else if(b.id==='top-theme')theme(!document.body.classList.contains('light'));else preferences()});
 // Privacidad y permisos de Internet: es el mismo cuadro del Monitor, que antes se abría desde su encabezado.
 function preferences(){if(state.page!=='monitor')go('monitor','dashboard');let n=0;const t=setInterval(()=>{let w=null;try{w=monitorPane.querySelector('iframe')?.contentWindow}catch{}if(w?.document?.readyState==='complete'&&typeof w.preferencesDialog==='function'&&w.eval('!!state?.preferences')){clearInterval(t);w.preferencesDialog()}if(++n>60)clearInterval(t)},200)}
 $('#top-theme')?.remove();if(localStorage.getItem(THEME)==='light')theme(false);
 tick();setInterval(tick,1000);
 window.ImaquinaBarra={full,theme,tick,monitorTheme};
})();
