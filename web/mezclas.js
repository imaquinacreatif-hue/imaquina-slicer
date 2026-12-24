/* © 2026 Imaquina Creatif — Alebrije Slicer. AGPL-3.0-or-later. Licencia comercial: imaquinacreatif@gmail.com */
/* 057: mezcla de colores (renders F, G y H aprobados) y menú de slot con la muestra del color.
   Las recetas son las de Snapmaker Orca (`mixed_filament_definitions`): la mezcla N es el filamento slots+N.
   Imaquina solo cambia filamentos y porcentajes de una fila; el resto de sus campos se conserva tal cual. */
(function(){
const T=s=>window.ImaquinaI18n?.t?window.ImaquinaI18n.t(s):s,H=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function parseMix(row){if(typeof row!=='string')return null;const t=row.split(',').map(s=>s.trim());if(t.length<4)return null;
 const g=(t.slice(5).find(x=>/^g[\d/]+$/.test(x))||'').slice(1),w=(t.slice(5).find(x=>/^w[\d/]+$/.test(x))||'').slice(1),u=(t.slice(5).find(x=>/^u\d+$/.test(x))||'u0').slice(1);
 let ids=g?(g.includes('/')?g.split('/').filter(Boolean).map(Number):[...g].map(Number)):[],weights=w?w.split('/').filter(Boolean).map(Number):[];
 if(ids.length<2||weights.length!==ids.length){const b=Math.min(100,Number(t[4])||50);ids=[Number(t[0]),Number(t[1])];weights=[100-b,b]}
 return {row,ids,weights,stable:Number(u)}}
function buildRow(ids,weights,stable,base){const g=ids.every(v=>v<9)?ids.join(''):'/'+ids.join('/'),head=[ids[0],ids[1],1,1,weights[1],0].map(String);
 if(base){const rest=base.split(',').map(s=>s.trim()).slice(6).filter(x=>!/^[gw][\d/]*$/.test(x));return [...head,'g'+g,'w'+weights.join('/'),...rest].join(',')}
 return [...head,'g'+g,'w'+weights.join('/'),'m0','z0','xa0','xb0','d0','o0','u'+stable].join(',')}
const physical=()=>typeof slotCount==='function'?slotCount():4;
function mixes(){return (state.form?.mixes||[]).map(parseMix).filter(Boolean)}
function slotColorOf(slot){return (typeof slotState==='function'&&slotState(slot)?.color)||(typeof configuredSlot==='function'&&configuredSlot(slot)?.color)||state.form?.colors?.[slot-1]||'#808080'}
/* Color aproximado: media de los colores de sus filamentos según el porcentaje (de lejos se ve así). */
function mixColor(m){const c=[0,0,0];m.ids.forEach((id,i)=>{const h=String(slotColorOf(id)).replace('#','');for(let k=0;k<3;k++)c[k]+=parseInt(h.substr(2*k,2),16)*m.weights[i]/100});return '#'+c.map(v=>Math.round(v).toString(16).padStart(2,'0')).join('').toUpperCase()}
/* Slots físicos que usa un filamento (él mismo o los de su mezcla). */
function mixPhys(v){const n=physical();if(!(v>n))return [v];const m=mixes()[v-n-1];return m?m.ids:[v]}
function mixRecipe(m){return m.ids.map((id,i)=>'T'+id+' '+m.weights[i]+'%').join(' + ')}
function purgeMachine(){return Boolean(state.options?.machine?.singleExtruderMultiMaterial||String(state.options?.machine?.single_extruder_multi_material||'0')==='1')}
function mixAllowed(){return !purgeMachine()||state.form?.allowPurgeMixes===true}
function mixSlotOptions(){const n=physical();return mixes().map((m,i)=>({slot:n+1+i,color:mixColor(m),label:'M'+(n+1+i)+' · '+mixRecipe(m),ok:mixAllowed()&&m.ids.every(id=>id<=n&&(typeof slotAssignable!=='function'||slotAssignable(id)))}))}
function usedBy(slot){const f=state.form;return Object.entries(f?.mapping||{}).filter(([id,v])=>v===slot&&isPrintable(state.geometry?.parts.find(p=>p.id===id))).length}
function engineOk(){return state.mixEngine!==false}
/* Render F: sección «Mezcla de colores» (debajo de las piezas). */
function mixSectionHTML(){const f=state.form;if(!f)return '';const n=physical(),list=mixes();if(!list.length&&n<2)return '';
 const used=list.map((_,i)=>usedBy(n+1+i)),show=state.mixShowAll?list:list.slice(0,7),purge=purgeMachine();
 const rows=show.map((m,i)=>`<div class="mix-row" data-mix="${i}"><i class="swatch mix-sw" style="background:${H(mixColor(m))}"></i><b class="mix-n" data-no-translate>M${n+1+i}</b><div class="mix-parts">${m.ids.map((id,k)=>`<span class="mix-chip" data-no-translate><i class="dot" style="background:${H(slotColorOf(id))}"></i>T${id} ${m.weights[k]}%</span>`).join('')}<small>${used[i]?H(T(used[i]===1?'usada en 1 pieza':'usada en {a} piezas').replace('{a}',used[i])):H(T('sin usar'))}</small></div><button type="button" class="mix-edit" data-mix-edit="${i}" title="${H(T('Editar mezcla'))}">⋯</button></div>`).join('');
 const engine=engineOk()?`<span class="mix-engine">✓ ${H(T('Se lamina con el motor de Snapmaker Orca'))}</span>`:'';
 const missing=!engineOk()&&list.some((_,i)=>used[i])?`<div class="mix-warn"><b>${H(T('Falta Snapmaker Orca.'))}</b> ${H(T('Este proyecto usa mezclas y solo el programa oficial de Snapmaker sabe laminarlas. Instálalo (gratuito, snapmaker.com) y vuelve a pulsar «Laminar». No hace falta abrirlo.'))}</div><div class="mix-muted">${H(T('Las mezclas se conservan en el proyecto; las piezas con mezcla quedan marcadas.'))}</div><button type="button" class="mix-recheck" data-mix-recheck>${H(T('Comprobar de nuevo'))}</button>`:'';
 const purgeBox=purge?`<div class="mix-warn">${H(T('En esta impresora cada cambio de color purga filamento. Una mezcla cambia de color en casi todas las capas: gastaría mucho más filamento y tiempo.'))}</div><label class="mix-allow"><input type="checkbox" data-mix-allow${f.allowPurgeMixes?' checked':''}> ${H(T('Usar mezclas aunque gaste más (el resumen muestra la purga estimada)'))}</label><div class="mix-muted">${H(T('Por defecto queda desactivado. En impresoras con un cabezal por color (como la U1) se usa sin este aviso.'))}</div>`:'';
 return `<section class="mix-box${purge?' purge':''}" id="mix-box"><div class="mix-head"><h3><span>${H(T('Mezcla de colores'))}</span>${list.length?` · <span data-no-translate>${list.length}</span>`:''}</h3>${n>=2&&(!purge||f.allowPurgeMixes)?`<button type="button" class="mix-add" data-mix-new>+ ${H(T('Nueva mezcla'))}</button>`:''}${purge?`<span class="mix-engine purge" title="${H(state.options?.machine?.name||'')}"><span data-no-translate>${H(String(state.options?.machine?.name||'').replace(/\s*\(.*\)\s*$/,''))}</span> · ${H(T('purga en cada cambio'))}</span>`:''}</div>
 ${purge?purgeBox:engine?`<div>${engine}</div>`:''}${missing}<div class="mix-muted">${H(T('Colores nuevos alternando tus filamentos por capas. El color es aproximado: el real depende del filamento.'))}</div>${rows}${list.length>7?`<div class="mix-more"><button type="button" data-mix-all>${H(state.mixShowAll?T('Ver menos'):T('Ver las {a} mezclas').replace('{a}',list.length))}</button></div>`:''}</section>`}
/* Render G: editar o crear una mezcla. */
function mixEditor(index){const f=state.form,n=physical(),list=mixes(),old=index>=0?list[index]:null,slot=index>=0?n+1+index:n+1+list.length;
 let ids=old?[...old.ids]:[1,2].filter(v=>v<=n),weights=old?[...old.weights]:[50,50],mode=String(f.mixGradientMode||'0');
 const used=index>=0?usedBy(slot):0;
 const draw=()=>{const m={ids,weights},bands=Array.from({length:20},(_,k)=>{let acc=0,pos=(k*37)%100;for(let i=0;i<ids.length;i++){acc+=weights[i];if(pos<acc)return ids[i]}return ids[0]});
  $('#modal-body').innerHTML=`<div class="mixdlg"><div class="mixdlg-top"><h2>${H(T('Mezcla'))} <span data-no-translate>M${slot}</span></h2></div><p class="muted">${used?H(used===1?T('Usada en 1 pieza · los cambios se aplican a ella'):T('Usada en {a} piezas · los cambios se aplican a todas').replace('{a}',used)):H(T('Elige de 2 a 4 filamentos y cuánto de cada uno'))}</p>
  <div class="mixdlg-grid"><div><div class="mixdlg-prev"><div class="mixdlg-big" style="background:${H(mixColor(m))}"></div>${bands.map(id=>`<i style="background:${H(slotColorOf(id))}"></i>`).join('')}</div><p class="muted small">${H(T('Arriba: color aproximado de lejos. Abajo: cómo se alternan las capas.'))}</p></div>
  <div><b>${H(T('Filamentos de la mezcla'))}</b>${ids.map((id,i)=>`<div class="mixdlg-comp"><select data-mixc="${i}">${Array.from({length:n},(_,k)=>k+1).map(s=>`<option value="${s}"${s===id?' selected':''}${ids.includes(s)&&s!==id?' disabled':''}>${H(typeof slotCaption==='function'?slotCaption(s).replace(/ · #[0-9A-Fa-f]{6}/,''):'T'+s)}</option>`).join('')}</select><i class="swatch" style="background:${H(slotColorOf(id))}"></i><input type="range" min="5" max="95" step="1" value="${weights[i]}" data-mixw="${i}"><span class="mixdlg-pct" data-no-translate>${weights[i]} %</span><button type="button" class="mixdlg-x" data-mixdel="${i}"${ids.length<=2?' disabled':''} title="${H(T('Quitar'))}">✕</button></div>`).join('')}
  <button type="button" data-mixadd${ids.length>=Math.min(4,n)?' disabled':''}>+ ${H(T('Añadir filamento'))}</button> <span class="muted small">${H(T('hasta 4 · los porcentajes suman 100 %'))}</span>
  <div class="mixdlg-mode"><b>${H(T('Cómo se mezcla'))}</b> <span class="muted small">${H(T('(para todas las mezclas del proyecto)'))}</span><div class="seg"><button type="button" data-mixmode="0" class="${mode==='0'?'on':''}">${H(T('Por capas (recomendado)'))}</button><button type="button" data-mixmode="1" class="${mode==='1'?'on':''}">${H(T('Degradado en altura'))}</button></div></div></div></div>
  <div class="mixdlg-foot">${index>=0?`<button type="button" data-mixremove${used?` disabled title="${H(T('Cambia primero el slot de las piezas que la usan'))}"`:''}>${H(T('Eliminar mezcla'))}</button>`:''}<span style="flex:1"></span><button type="button" data-mixcancel>${H(T('Cancelar'))}</button><button type="button" class="primary" data-mixsave>${H(T('Guardar mezcla'))}</button></div></div>`;
  window.ImaquinaI18n?.apply?.($('#modal-body'));bind()};
 /* 069: cada % se elige LIBRE (mover uno no mueve los demás). Se normaliza a 100 % (la proporción) solo al guardar. */
 const norm=ws=>{const s=ws.reduce((a,b)=>a+b,0)||1;const out=ws.map(w=>Math.max(1,Math.round(w/s*100)));out[out.length-1]+=100-out.reduce((a,b)=>a+b,0);return out};
 const bind=()=>{const b=$('#modal-body');
  b.querySelectorAll('[data-mixc]').forEach(s=>s.onchange=()=>{ids[Number(s.dataset.mixc)]=Number(s.value);draw()});
  /* En vivo, sin reconstruir el modal: así el deslizador NO se destruye a media arrastrada (antes iba «clic por clic»). */
  b.querySelectorAll('[data-mixw]').forEach(r=>r.oninput=()=>{const i=Number(r.dataset.mixw);weights[i]=Number(r.value);const c=r.closest('.mixdlg-comp'),pct=c&&c.querySelector('.mixdlg-pct');if(pct)pct.textContent=weights[i]+' %';const nw=norm(weights),big=b.querySelector('.mixdlg-big');if(big)big.style.background=mixColor({ids,weights:nw});b.querySelectorAll('.mixdlg-prev i').forEach((el,k)=>{let acc=0,pos=(k*37)%100,id=ids[0];for(let q=0;q<ids.length;q++){acc+=nw[q];if(pos<acc){id=ids[q];break}}el.style.background=slotColorOf(id)})});
  b.querySelectorAll('[data-mixdel]').forEach(x=>x.onclick=()=>{const i=Number(x.dataset.mixdel);ids.splice(i,1);weights.splice(i,1);draw()});
  b.querySelector('[data-mixadd]').onclick=()=>{const free=Array.from({length:n},(_,k)=>k+1).find(s=>!ids.includes(s));if(!free)return;ids.push(free);weights.push(20);draw()};
  b.querySelectorAll('[data-mixmode]').forEach(x=>x.onclick=()=>{mode=x.dataset.mixmode;draw()});
  b.querySelector('[data-mixcancel]').onclick=()=>$('#modal').close();
  b.querySelector('[data-mixremove]')?.addEventListener('click',()=>{removeMix(index);$('#modal').close()});
  b.querySelector('[data-mixsave]').onclick=()=>{if(ids.length<2||new Set(ids).size!==ids.length)return;weights=norm(weights);/* 069: se normaliza a 100 % al guardar */
   const all=f.mixes||[],stable=old?old.stable:Math.max(n,...list.map(m=>m.stable))+1,row=buildRow(ids,weights,stable,old?.row);
   f.mixes=index>=0?all.map((r,i)=>i===index?row:r):[...all,row];f.mixGradientMode=mode;changed();$('#modal').close()}};
 modal('<div></div>');draw()}
/* Borrar una mezcla corre el número de las siguientes: las piezas que las usan se reasignan a su nuevo número. */
function removeMix(index){const f=state.form,n=physical(),gone=n+1+index;f.mixes=(f.mixes||[]).filter((_,i)=>i!==index);
 for(const id of Object.keys(f.mapping||{})){const v=f.mapping[id];if(v===gone)f.mapping[id]=0;else if(v>gone)f.mapping[id]=v-1}changed()}
function changed(){if(typeof slotEdited==='function')slotEdited();if(typeof saveWorkspaceSoon==='function')saveWorkspaceSoon();refreshMixBox()}
function refreshMixBox(){const box=$('#mix-box');if(box){box.outerHTML=mixSectionHTML();window.ImaquinaI18n?.apply?.($('#mix-box')||document)}enhanceSlotSelects()}
/* Menú de slot con la muestra del color (sin códigos #): reemplaza a la vista la lista del sistema, que sigue debajo. */
function slotLabel(slot){const n=physical();if(slot>n){const m=mixes()[slot-n-1];return m?'M'+slot+' · '+mixRecipe(m):'T'+slot}return typeof slotCaption==='function'?slotCaption(slot).replace(/ · #[0-9A-Fa-f]{6}/g,''):'T'+slot}
function colorOf(slot){const n=physical();if(slot>n){const m=mixes()[slot-n-1];return m?mixColor(m):'transparent'}return slot?slotColorOf(slot):'transparent'}
function enhanceSlotSelects(root=document){root.querySelectorAll('.lam-panel select[data-part],.lam-panel select[data-paint-part],.panel-pane[data-pane="colores"] select[data-part],.panel-pane[data-pane="colores"] select[data-paint-part],#piece-strip select[data-part],#piece-strip select[data-paint-part]').forEach(sel=>{  /* 060: también la franja «Piezas y colores» */
 let btn=sel.nextElementSibling?.classList?.contains('slot-pick')?sel.nextElementSibling:null;
 if(!btn){btn=document.createElement('button');btn.type='button';btn.className='slot-pick';sel.after(btn);sel.classList.add('slot-native');btn.onclick=e=>{e.preventDefault();e.stopPropagation();openPicker(sel,btn)}}
 const v=Number(sel.value)||0,strip=!!sel.closest('#piece-strip'),html=`${v||!strip?`<i class="swatch" style="background:${H(colorOf(v))}"></i>`:''}<span>${H(v?slotLabel(v):T(strip?'Elegir color':'Seleccionar slot'))}</span><b>▾</b>`;if(btn._h!==html){btn._h=html;btn.innerHTML=html;btn.title=v?slotLabel(v)+(colorName(v)?' · '+colorName(v):''):''}btn.classList.toggle('pend',!v);if(btn.disabled!==sel.disabled)btn.disabled=sel.disabled})}  /* sin cambios no se toca el DOM (el observador no entra en bucle) */
// 060: nombre del color de la bobina (sin códigos #), para reconocerla a simple vista.
function colorName(v){try{const c=colorOf(v);return v<=physical()&&/^#[0-9a-f]{6}/i.test(c||'')&&window.ImaquinaColores?ImaquinaColores.colorName(c.slice(0,7),(document.documentElement.lang||'es').slice(0,2)):''}catch{return ''}}
// El select puede haberse redibujado mientras el menú estaba abierto: se busca el actual por sus datos.
function liveSelect(sel){if(sel.isConnected)return sel;const q=sel.dataset.zone!==undefined?`select[data-paint-part="${CSS.escape(sel.dataset.paintPart)}"][data-zone="${CSS.escape(sel.dataset.zone)}"]`:`select[data-part="${CSS.escape(sel.dataset.part||'')}"]`;const box=sel._box&&document.querySelector(sel._box);return (box&&box.querySelector(q))||document.querySelector(q)||sel}
function closePicker(){document.querySelector('.slot-menu')?.remove();document.removeEventListener('pointerdown',outside,true)}
function outside(e){if(!e.target.closest('.slot-menu,.slot-pick'))closePicker()}
function openPicker(sel,btn){closePicker();const n=physical(),opts=[...sel.options].filter(o=>Number(o.value)>0),phys=opts.filter(o=>Number(o.value)<=n),mix=opts.filter(o=>Number(o.value)>n);
 const item=o=>{const v=Number(o.value);return `<button type="button" class="slot-opt${Number(sel.value)===v?' on':''}" data-v="${v}"${o.disabled?' disabled':''}><i class="swatch" style="background:${H(colorOf(v))}"></i><span>${H(slotLabel(v))}</span>${colorName(v)?`<small>${H(colorName(v))}</small>`:''}</button>`};
 sel._box=sel.closest('#piece-strip')?'#piece-strip':sel.closest('.panel-pane')?'.panel-pane[data-pane="colores"]':null;
 const m=document.createElement('div');m.className='slot-menu';m.innerHTML=`<div class="slot-g">${H(T('Filamentos (slots)'))}</div>${phys.map(item).join('')}${mix.length?`<div class="slot-g">${H(T('Mezclas'))}</div>${mix.map(item).join('')}`:''}`;
 document.body.appendChild(m);const r=btn.getBoundingClientRect(),h=Math.min(m.scrollHeight,innerHeight*.6);m.style.maxHeight=h+'px';m.style.left=Math.max(8,Math.min(innerWidth-m.offsetWidth-8,r.right-m.offsetWidth))+'px';m.style.top=(r.bottom+h+8<innerHeight?r.bottom+4:Math.max(8,r.top-h-4))+'px';
 m.querySelectorAll('[data-v]').forEach(b=>b.onclick=()=>{const s=liveSelect(sel);s.value=b.dataset.v;s.dispatchEvent(new Event('change',{bubbles:true}));s.dispatchEvent(new Event('input',{bubbles:true}));closePicker();setTimeout(()=>enhanceSlotSelects(),0)});
 window.ImaquinaI18n?.apply?.(m);setTimeout(()=>document.addEventListener('pointerdown',outside,true),0)}
document.addEventListener('click',e=>{const t=e.target;
 if(t.closest('[data-mix-edit]')){mixEditor(Number(t.closest('[data-mix-edit]').dataset.mixEdit));return}
 if(t.closest('[data-mix-new]')){mixEditor(-1);return}
 if(t.closest('[data-mix-all]')){state.mixShowAll=!state.mixShowAll;refreshMixBox();return}
 if(t.closest('[data-mix-recheck]')){checkEngine(true);return}});
document.addEventListener('change',e=>{if(e.target.matches?.('[data-mix-allow]')){state.form.allowPurgeMixes=e.target.checked;changed()}});
/* ¿Está instalado Snapmaker Orca? (solo se lee la lista de laminadores detectados; no se abre nada). */
async function checkEngine(again){try{const r=again||!state.slicer?.engines?await api('/slicer-api/status'):state.slicer;const e=(r.engines||[]).find(e=>e.id==='snapmaker');state.mixEngine=Boolean(e?.installed)}catch(_){state.mixEngine=undefined}refreshMixBox()}
new MutationObserver(()=>{clearTimeout(enhanceSlotSelects.t);enhanceSlotSelects.t=setTimeout(()=>enhanceSlotSelects(),60)}).observe(document.documentElement,{childList:true,subtree:true});
Object.assign(window,{parseMix,buildRow,mixPhys,mixSlotOptions,mixSectionHTML,mixColor,mixes,enhanceSlotSelects,ImaquinaMezclas:{slotColor:colorOf,parseMix,buildRow,mixPhys,mixes,mixColor,mixEditor,removeMix,checkEngine,slotLabel}});
setTimeout(()=>checkEngine(false),1500);
})();
