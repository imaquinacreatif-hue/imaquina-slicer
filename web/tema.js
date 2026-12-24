'use strict';
// 051 · Estudio: los controles globales pasan a la barra de módulos (arriba) y debajo queda la franja con cada impresora.
// Solo presentación: los botones son los mismos elementos (mismos id), con los mismos manejadores de siempre.
(()=>{
 const FIRST='imaquina-tema-051';
 const actions=document.querySelector('main>header .header-actions'),bar=document.querySelector('.sidebar');
 if(actions&&bar)bar.append(actions);
 // 053: solo modo oscuro; ya no se estrena el tema claro.
 localStorage.setItem(FIRST,'1');
 const header=document.querySelector('main>header'),strip=document.createElement('div');strip.className='fleet-strip';strip.setAttribute('aria-label','Impresoras');header?.prepend(strip);
 const T=s=>window.ImaquinaI18n?.t?window.ImaquinaI18n.t(s):s;
 function item(p){const r=reading(p),ok=fresh(p),st=String(r.status||'').toLowerCase(),pct=Number(r.progress);
  const running=ok&&['printing','paused','heating'].includes(st),idle=ok&&['idle','ready','complete','completed'].includes(st);
  let val='—',cls='',sub=ok?status(p):T('Sin conexión');
  if(running&&Number.isFinite(pct)){val=Math.round(pct)+'%';cls='run';const parts=[];if(r.layer&&r.layers)parts.push(T('Capa')+' '+r.layer+' / '+r.layers);if(Number.isFinite(r.remaining))parts.push(T('faltan')+' '+time(r.remaining));if(parts.length)sub=parts.join(' · ')}
  else if(idle){val=T('Libre');cls='ok'}else if(ok&&st==='error'){val='!';cls='bad'}
  // 061: lectura conservada (la última falló): se dice su antigüedad en vez de «Sin conexión».
  const age=typeof readingAge==='function'?readingAge(p):0;if(ok&&age>8000)sub=T('Última lectura hace')+' '+Math.round(age/1000)+' s';
  return `<button type="button" data-strip-printer="${esc(p.id)}" title="${esc(p.name)} · ${esc(status(p))}"><span class="fs-name" data-user-content>${esc(p.name)}</span><span class="fs-val ${cls}">${esc(val)}</span><span class="fs-sub">${esc(sub)}</span>${running&&Number.isFinite(pct)?`<span class="fs-bar"><i style="width:${Math.max(0,Math.min(100,pct))}%"></i></span>`:''}</button>`}
 function paint(){if(!strip.isConnected)return;const list=typeof printers==='function'?printers():[];const n=list.length,d=list.filter(p=>fresh(p)).length;
  const html=`<div class="fs-sum"><b>${n===1?T('1 impresora'):n+' '+T('impresoras')}</b><span>${d} ${T('con datos')}</span></div>`+list.map(item).join('');
  if(strip.dataset.html!==html){strip.dataset.html=html;strip.innerHTML=html}}
 strip.addEventListener('click',e=>{const b=e.target.closest('[data-strip-printer]');if(b&&typeof go==='function')go('monitor','dashboard')});
 paint();setInterval(paint,1000);
 // El Monitor se carga en su propio marco: cuando aparece o se recarga, toma el mismo tema.
 function monitorStyle(){try{const d=monitorDoc();if(!d?.head||d.getElementById('imaquina-tema-051'))return;const l=d.createElement('link');l.id='imaquina-tema-051';l.rel='stylesheet';l.href='/slicer/tema_monitor.css?v='+encodeURIComponent(state.slicer?.version||'');d.head.append(l)}catch{}}
 setInterval(()=>{monitorStyle();window.ImaquinaBarra?.monitorTheme?.()},1000);
})();
// 052: el Laminador ocupa exactamente la ventana bajo la barra superior (sin desplazar la página).
(()=>{function lamTop(){const l=document.querySelector('.lam');if(!l)return;const t=Math.round(l.getBoundingClientRect().top+scrollY);if(document.documentElement.style.getPropertyValue('--lam-top')!==t+'px')document.documentElement.style.setProperty('--lam-top',t+'px')}
 const c=document.getElementById('content');if(c&&window.MutationObserver)new MutationObserver(lamTop).observe(c,{childList:true});addEventListener('resize',lamTop);setInterval(lamTop,1000)})();
