/* 060 (render S) + 061 (render U, aprobados): mesas de trabajo por impresora y hasta 3 camas por impresora.
   Cada cama recuerda su archivo, placa y vista; el estado editable (posiciones, copias, colores, slots, partes añadidas…)
   se guarda en el servicio por archivo, impresora y cama (project_workspace.py, la cama 1 con la clave de siempre) y los
   laminados vuelven solos por impresora, archivo, placa y disposición. Cambiar de impresora o de cama guarda al momento lo
   abierto y abre lo otro tal como se dejó. Vale para todas las marcas, actuales y futuras. El archivo original no cambia. */
(()=>{
 const OLD='imaquina-mesas',KEY='imaquina-camas',MAX=3,IDS=['1','2','3'];
 let camas={};try{camas=JSON.parse(localStorage.getItem(KEY)||'null')||null}catch{camas=null}
 if(!camas){camas={};try{const old=JSON.parse(localStorage.getItem(OLD)||'{}')||{};for(const [pid,m] of Object.entries(old))if(m?.project)camas[pid]={active:'1',beds:{'1':{...m}}}}catch{}}
 const store=()=>{try{localStorage.setItem(KEY,JSON.stringify(camas))}catch{}};
 const H=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const T=s=>window.ImaquinaI18n?.t?.(s)??s;
 const sha=p=>p?.sha256||null;
 const of=pid=>camas[pid]??={active:'1',beds:{'1':{}}};
 const bedOf=(pid,id)=>of(pid).beds[id]||null;
 const activeBed=pid=>bedOf(pid,of(pid).active)||{};
 const bedIds=pid=>IDS.filter(id=>of(pid).beds[id]);
 let lastSel=null;
 // La cama abierta es la activa de la impresora elegida (también si se cambió de impresora desde el panel).
 function syncBed(){if(!state.selected)return;if(state.selected!==lastSel||!of(state.selected).beds[state.bed||'1']){lastSel=state.selected;state.bed=of(state.selected).active||'1'}}
 function record(){
  syncBed();
  if(state.page!=='preparar'||state.nativeMode||!state.selected||!state.project||restoring||state.loading||!state.geometry)return;  // mientras se reabre una cama no se sobrescribe lo que tenía
  const c=of(state.selected),id=state.bed||'1',old=c.beds[id]||{};
  const plates=state.allGeometry?.plates?.length||old.plates||1;
  // 065: se recuerda también si la cama estaba en la vista de laminado, para reponerla al volver (cada una de las 3 camas
  // conserva su último estado, incluida la impresa, sin tocar el bloqueo de envío). Si no, al volver a la cama en impresión
  // se perdía la vista de laminado.
  const v={printer:state.selected,project:state.project,plate:state.plate||'1',plates,overview:!!state.overview,soloPlate:!!state.soloPlate,layers:state.view==='layers',sha:sha(state.project)||state.allGeometry?.sourceSha256||null};
  if(old.project?.path!==v.project.path||old.plate!==v.plate||old.overview!==v.overview||old.soloPlate!==v.soloPlate||old.plates!==v.plates||old.layers!==v.layers||old.sha!==v.sha){c.beds[id]={...old,...v,at:Date.now()};c.active=id;store()}
  else if(c.active!==id){c.active=id;store()}
 }
 function badge(p){const words=String(p.model||p.name||'').split(/[\s_-]+/).filter(Boolean),up=[...words].reverse().find(w=>/^[A-Z0-9]{2,5}$/.test(w));
  if(up)return up;const d=words.find(w=>/^\d+$/.test(w));return ((words[0]||'?')[0]+(d||(words[1]||'')[0]||'')).toUpperCase()}
 const jobSha=j=>j.sourceSha256||j.report?.sourceSha256;
 function sliced(pid,m){const key=m?.sha;if(!key)return 0;return new Set((state.slicer?.jobs||[]).filter(j=>j.printer===pid&&j.status==='completed'&&jobSha(j)===key).map(j=>j.report?.plate||'1')).size}
 // ¿Qué cama se está imprimiendo? La del último envío aceptado a esa impresora, mientras la impresora siga trabajando.
 function printing(pid){const p=printers().find(p=>p.id===pid),r=p?reading(p):{};if(!r.ok||!BUSY_STATES.includes(r.status))return null;
  const j=(state.slicer?.jobs||[]).filter(j=>j.printer===pid&&j.transfer&&['started','start-requested','uploaded'].includes(j.transfer.status)).sort((a,b)=>(b.transfer.requestedAt||0)-(a.transfer.requestedAt||0))[0];
  const ids=bedIds(pid),bed=j?ids.find(id=>of(pid).beds[id].sent===j.id)||ids.find(id=>of(pid).beds[id].sha&&of(pid).beds[id].sha===jobSha(j)):null;
  return {bed:bed||null,r,job:j||null}}
 const pct=r=>Number.isFinite(Number(r?.progress))?Math.round(Number(r.progress)):null;
 const left=r=>Number.isFinite(r?.remaining)&&typeof time==='function'?time(r.remaining):'';
 function mesasHTML(){
  const list=typeof printers==='function'?printers():[];if(list.length<2)return '';
  const tabs=list.map(p=>{const on=p.id===state.selected,ids=bedIds(p.id),m=activeBed(p.id),name=m?.project?.name,n=m?sliced(p.id,m):0,plates=m?.plates||1,pr=printing(p.id);
   const used=ids.filter(id=>of(p.id).beds[id].project).length;
   const sub=used>1?`<span data-no-translate>${used}</span> ${T('camas')}${pr?' · '+T('1 imprimiéndose'):''}`:name?`<span data-user-content>${H(name)}</span> · <span data-no-translate>${plates}</span> ${T(plates===1?'placa':'placas')}`:T('vacía');
   const st=pr?`<span class="mesa-st prn">${T('imprimiendo')}${pct(pr.r)!=null?` <span data-no-translate>${pct(pr.r)} %</span>`:''}</span>`:!name?'<span class="mesa-st none">—</span>':n?`<span class="mesa-st ok">${plates===1?T('laminada'):`<span data-no-translate>${n}</span> ${T(n===1?'laminada':'laminadas')}`}</span>`:`<span class="mesa-st pend">${T('sin laminar')}</span>`;
   return `<button type="button" class="mesa${on?' on':''}" role="tab" aria-selected="${on}" data-mesa="${H(p.id)}"><span class="mesa-ic" data-no-translate>${H(badge(p))}</span><span class="mesa-tx"><b data-user-content>${H(p.name||p.model)}</b><small>${sub}</small></span>${st}</button>`}).join('');
  const other=state.project?`<button type="button" class="mesa mesa-add" data-mesa-add aria-haspopup="menu">＋ ${T('Otra impresora')}</button>`:'';
  return `<nav class="mesas" id="mesas" role="tablist" aria-label="${H(T('Mesas de trabajo por impresora'))}">${tabs}${other}</nav>`;
 }
 function camasHTML(){
  const pid=state.selected;if(!pid||!printers().some(p=>p.id===pid))return '';
  const p=printers().find(p=>p.id===pid),ids=bedIds(pid),pr=printing(pid),cur=state.bed||'1';
  const card=id=>{const b=of(pid).beds[id],on=id===cur,name=b.label||b.project?.name,prn=pr&&pr.bed===id,n=b.project?sliced(pid,b):0;
   const sub=prn?`${T('En la impresora')}${pr.r.layer&&pr.r.layers?` · ${T('capa')} <span data-no-translate>${H(pr.r.layer+'/'+pr.r.layers)}</span>`:''}${left(pr.r)?` · ${T('faltan')} <span data-no-translate>${H(left(pr.r))}</span>`:''}`:b.project?(b.label?`<span data-user-content>${H(b.project.name)}</span> · `:'')+`<span data-no-translate>${b.plates||1}</span> ${T((b.plates||1)===1?'placa':'placas')}`:T('Abre o importa un archivo');
   const st=prn?`<span class="mesa-st prn">${T('imprimiendo')}</span>`:!b.project?`<span class="mesa-st none">${T('vacía')}</span>`:n?`<span class="mesa-st ok">${T('laminada')}</span>`:`<span class="mesa-st pend">${T('sin laminar')}</span>`;
   return `<div class="cama${on?' on':''}${prn?' prn':''}" role="tab" aria-selected="${on}" data-cama="${id}" tabindex="0"><span class="cama-num" data-no-translate>${id}</span><span class="cama-tx"><b ${name?'data-user-content':''}>${name?H(name):T('Cama')+' '+id}</b><small>${sub}</small>${prn&&pct(pr.r)!=null?`<span class="cama-bar"><i style="width:${Math.max(0,Math.min(100,pct(pr.r)))}%"></i></span>`:''}</span>${st}<button type="button" class="cama-menu-btn" data-cama-menu="${id}" aria-label="${H(T('Opciones de la cama'))}" aria-haspopup="menu">⋮</button></div>`};
  const full=ids.length>=MAX;
  const add=`<button type="button" class="cama cama-add" data-cama-add ${full?'disabled title="'+H(T('Máximo 3 camas'))+'"':''}><span class="cama-num">＋</span><span class="cama-tx"><b>${T('Nueva cama')}</b><small><span data-no-translate>${ids.length}</span> ${T('de 3 en uso')}</small></span></button>`;
  return `<section class="camas" id="camas" aria-label="${H(T('Camas de la impresora'))}"><h4><span>${T('Camas de')} <b data-user-content>${H(p.name||p.model)}</b></span><span class="muted">· ${T('cada una con su archivo, posiciones, copias, colores y laminado')}</span></h4><div class="camas-row" role="tablist">${ids.map(card).join('')}${add}</div></section>`;
 }
 function html(){try{record()}catch{}if(state.nativeMode)return '';queueMicrotask(titleNote);return mesasHTML()+camasHTML()}
 // Con más de una cama, el título dice cuál está abierta: «Cama 2 de la AD5X».
 function titleNote(){try{const box=document.querySelector('.lam-title');if(!box)return;const pid=state.selected,many=pid&&bedIds(pid).length>1,p=many&&printers().find(p=>p.id===pid);
  let el=box.querySelector('.cama-of');if(!many||!p||!state.project){el?.remove();return}
  const h=`${T('Cama')} <span data-no-translate>${H(state.bed||'1')}</span> ${T('de la')} <span data-user-content>${H(p.name||p.model)}</span>`;
  if(!el){el=document.createElement('span');el.className='cama-of';box.querySelector('h1')?.after(el)}if(el._h!==h){el._h=h;el.innerHTML=h;window.ImaquinaI18n?.apply?.(el)}}catch{}}
 // Guarda al momento la cama abierta (sin esperar el retraso normal del guardado).
 async function flush(){
  try{clearTimeout(workspaceTimer)}catch{}
  if(!state.project||!state.selected||!state.form||state.loading)return;
  const snapshot=JSON.parse(JSON.stringify({project:state.project.path,printer:state.selected,bed:state.bed||'1',workspace:{form:state.form,plate:state.plate,plateDimensions:state.plateDimensions,syncPalette:state.syncPalette}}));
  try{await workspaceChain.catch(()=>{});await api('/slicer-api/workspace',snapshot)}catch(e){toast(T('No se guardaron los ajustes: ')+e.message)}
 }
 let busy=false,restoring=false;
 async function openBed(pid,id,force=false){
  id=id||of(pid).active||'1';
  if(busy||!force&&pid===state.selected&&id===(state.bed||'1'))return;busy=true;
  try{
   // Si el Laminador está cargando, se espera a que termine (como mucho 60 s) en vez de ignorar el clic.
   for(let i=0;i<240&&(state.loading||state.preparing||state.nativePreparing);i++)await new Promise(r=>setTimeout(r,250));
   if(!force&&pid===state.selected&&id===(state.bed||'1'))return;
   if(!force){await flush();record()}
   if(!of(pid).beds[id])return;  // se cerró mientras tanto
   of(pid).active=id;store();
   const m=of(pid).beds[id];
   clearLayerPreview();
   state.nativeMode=false;state.selected=pid;lastSel=pid;state.bed=id;state.desiredMachine=null;state.workspaceKey='';state.options=null;state.form=null;state.objectUndo=[];state.prepared=null;state.selection=null;
   if(m?.project){state.project=m.project;state.freshOpen=null;state.geometry=null;state.triangles=null;state.dimensions=null;restoreView({...m,printer:pid,bed:id})}
   else{state.project=null;state.freshOpen=null;state.geometry=null;state.allGeometry=null;state.triangles=null;state.dimensions=null;state.plate='1'}
   render();
  }finally{busy=false}
 }
 const open=pid=>openBed(pid,of(pid).active);
 // Al cargar otro archivo el Laminador empieza en su primera placa; aquí se vuelve a la placa y la vista que tenía esa cama.
 function restoreView(m){const want=m.project.path,t0=Date.now();let calm=0;clearInterval(restoreView.t);restoring=true;
  const done=()=>{clearInterval(restoreView.t);restoring=false};
  // La carga pasa por varias fases (escena, perfiles, espacio guardado) y alguna vuelve a la primera placa: se repone la
  // vista hasta que se mantiene estable 2 s seguidos con todo cargado.
  restoreView.t=setInterval(()=>{if(Date.now()-t0>60000||state.project?.path!==want||m.printer&&state.selected!==m.printer||m.bed&&(state.bed||'1')!==m.bed)return done();
   if(state.loading||!state.geometry||!state.form||state.preparing){calm=0;return}
   const plate=String(m.plate||'1'),ok=!!state.overview===!!m.overview&&(m.overview||String(state.plate)===plate&&!!state.soloPlate===!!m.soloPlate);
   // 062: si esta cama ya tiene un laminado vigente (mismo objeto y ajustes), se vuelve a ver sin laminar otra vez.
   if(ok){if(++calm>=8){const j=window.currentSliceJob?.();
     if(j&&!state.layerJob&&!state.autoLayerJob&&!state.preparing){state.autoShownFor=null;state.autoLayerJob=j.id;render()}
     // 065: la cama estaba en vista de laminado pero la vigencia aún no cuadra (p. ej. la lectura de la impresora en
     // impresión parpadeó y rompió la firma un instante): se sigue intentando hasta 20 s en vez de rendirse al primer
     // momento estable. Así al volver a la cama que se imprime no se pierde la vista de laminado.
     else if(m.layers&&!j&&!state.layerJob&&!state.autoLayerJob&&Date.now()-t0<20000){calm=6;return}
     done()}return}
   calm=0;state.soloPlate=!!m.soloPlate;
   if(!m.overview&&String(state.plate)!==plate&&typeof choosePlate==='function')choosePlate(plate);
   state.overview=!!m.overview;render()},250)}
 // Si la persona elige otra placa o vista mientras tanto, manda su clic.
 document.addEventListener('pointerdown',e=>{if(restoring&&e.isTrusted&&e.target.closest?.('.lam-plates,.plate-overview')){clearInterval(restoreView.t);restoring=false}},true);
 function closeMenu(){document.querySelectorAll('.mesa-menu').forEach(m=>m.remove())}
 function place(m,btn){document.body.append(m);const r=btn.getBoundingClientRect();m.style.top=(r.bottom+6)+'px';m.style.left=Math.max(8,Math.min(innerWidth-m.offsetWidth-8,r.left))+'px';window.ImaquinaI18n?.apply?.(m)}
 function carryMenu(btn){closeMenu();const list=printers().filter(p=>p.id!==state.selected);if(!list.length)return;
  const m=document.createElement('div');m.className='mesa-menu';m.setAttribute('role','menu');
  m.innerHTML=`<div class="mesa-menu-h">${H(T('Llevar este archivo a…'))}</div>`+list.map(p=>{const b=activeBed(p.id);return `<button type="button" role="menuitem" data-mesa-copy="${H(p.id)}"><span class="mesa-ic" data-no-translate>${H(badge(p))}</span><span data-user-content>${H(p.name||p.model)}</span>${b?.project?`<small>${H(T('reemplaza'))} <span data-user-content>${H(b.project.name)}</span></small>`:''}</button>`}).join('');
  place(m,btn)}
 function bedMenu(btn,id){closeMenu();const m=document.createElement('div');m.className='mesa-menu cama-menu';m.setAttribute('role','menu');m.dataset.cama=id;
  const full=bedIds(state.selected).length>=MAX,b=of(state.selected).beds[id]||{};
  m.innerHTML=`<button type="button" role="menuitem" data-cama-act="rename">${T('Cambiar nombre')}</button><button type="button" role="menuitem" data-cama-act="dup" ${full||!b.project?'disabled':''}>${T('Duplicar esta cama')}</button><button type="button" role="menuitem" data-cama-act="carry" ${b.project&&printers().length>1?'':'disabled'}>${T('Llevar a otra impresora…')}</button><button type="button" role="menuitem" data-cama-act="close">${T('Cerrar cama')}</button>`;
  place(m,btn)}
 // Llevar el archivo abierto a otra impresora: lo mismo que elegirla en «Impresora» del panel (se conserva el archivo).
 async function carry(id){closeMenu();await flush();record();const sel=document.querySelector('#destination');
  if(sel&&[...sel.options].some(o=>o.value===id)){sel.value=id;sel.dispatchEvent(new Event('change',{bubbles:true}))}}
 async function newBed(){const pid=state.selected;if(!pid)return;const id=IDS.find(i=>!of(pid).beds[i]);if(!id)return;of(pid).beds[id]={};store();await openBed(pid,id)}
 async function dupBed(id){const pid=state.selected,src=of(pid).beds[id],to=IDS.find(i=>!of(pid).beds[i]);if(!src?.project||!to)return;
  if(id===(state.bed||'1'))await flush();
  try{const w=await api('/slicer-api/workspace?project='+encodeURIComponent(src.project.path)+'&printer='+encodeURIComponent(pid)+'&bed='+id);if(w?.workspace)await api('/slicer-api/workspace',{project:src.project.path,printer:pid,bed:to,workspace:w.workspace})}catch(e){toast(e.message);return}
  of(pid).beds[to]={...src,label:src.label?src.label+' (2)':'',sent:null,at:Date.now()};store();await openBed(pid,to)}
 async function closeBed(id){for(let i=0;i<240&&busy;i++)await new Promise(r=>setTimeout(r,250));const pid=state.selected,c=of(pid);
  if(bedIds(pid).length<=1){c.beds={'1':{}};c.active='1';store();if((state.bed||'1')==='1'&&id==='1'){await flush();clearLayerPreview();state.project=null;state.geometry=null;state.allGeometry=null;state.form=null;state.workspaceKey='';state.prepared=null;state.bed='1';render()}else await openBed(pid,'1');return}
  const wasOpen=id===(state.bed||'1');if(wasOpen)await flush();delete c.beds[id];const next=bedIds(pid)[0];if(c.active===id)c.active=next;store();
  if(wasOpen)await openBed(pid,next,true);else render()}
 function rename(id){const menu=document.querySelector('.cama-menu');if(!menu)return;const b=of(state.selected).beds[id]||{};
  menu.innerHTML=`<label class="cama-rename">${T('Nombre de la cama')}<input type="text" maxlength="40" value="${H(b.label||b.project?.name||'')}"></label>`;window.ImaquinaI18n?.apply?.(menu);
  const input=menu.querySelector('input');input.focus();input.select();
  input.addEventListener('keydown',e=>{if(e.key==='Enter'){b.label=input.value.trim().slice(0,40);of(state.selected).beds[id]=b;store();closeMenu();refreshBar()}if(e.key==='Escape')closeMenu()})}
 document.addEventListener('click',e=>{
  // Cada envío queda anotado en la cama desde la que se envió (para saber cuál se imprime).
  const send=e.target.closest?.('[data-send]');if(send&&state.selected){const b=of(state.selected).beds[state.bed||'1'];if(b){b.sent=send.dataset.send;store()}}
  const t=e.target.closest?.('[data-mesa],[data-mesa-add],[data-mesa-copy],[data-cama],[data-cama-add],[data-cama-menu],[data-cama-act]');
  if(!t){if(!e.target.closest?.('.mesa-menu'))closeMenu();return}
  e.preventDefault();
  if(t.dataset.camaAct){const id=t.closest('.cama-menu')?.dataset.cama,a=t.dataset.camaAct;if(a==='rename')return rename(id);closeMenu();
   if(a==='dup')return dupBed(id);if(a==='close')return closeBed(id);
   if(a==='carry'){if(id!==(state.bed||'1'))return openBed(state.selected,id).then(()=>setTimeout(()=>{const b=document.querySelector(`#camas [data-cama-menu="${id}"]`);if(b)carryMenu(b)},300));return carryMenu(t.closest('.cama-menu')?document.querySelector(`#camas [data-cama-menu="${id}"]`)||document.querySelector('#camas'):t)}return}
  if(t.dataset.camaMenu!==undefined){e.stopPropagation();return document.querySelector(`.cama-menu[data-cama="${t.dataset.camaMenu}"]`)?closeMenu():bedMenu(t,t.dataset.camaMenu)}
  if(t.dataset.camaAdd!==undefined){closeMenu();return newBed()}
  if(t.dataset.cama!==undefined){closeMenu();return openBed(state.selected,t.dataset.cama)}
  if(t.dataset.mesaCopy!==undefined)return carry(t.dataset.mesaCopy);
  if(t.dataset.mesaAdd!==undefined)return document.querySelector('.mesa-menu')?closeMenu():carryMenu(t);
  closeMenu();open(t.dataset.mesa)});
 document.addEventListener('keydown',e=>{if(e.key==='Escape')closeMenu();if((e.key==='Enter'||e.key===' ')&&e.target.matches?.('#camas [data-cama]')){e.preventDefault();openBed(state.selected,e.target.dataset.cama)}});
 // El estado de las pestañas (laminada, imprimiendo…) se actualiza solo, sin redibujar el Laminador.
 function swap(id,h){const el=document.getElementById(id);if(!el)return false;if(!h){el.remove();return true}if(el._h!==h){const t=document.createElement('div');t.innerHTML=h;const n=t.firstElementChild;n._h=h;el.replaceWith(n);window.ImaquinaI18n?.apply?.(n)}return true}
 function refreshBar(){try{if(state.page!=='preparar'||!document.querySelector('.lam'))return;record();if(state.nativeMode)return;
   const m=mesasHTML(),c=camasHTML();
   if(!swap('mesas',m)&&m)document.querySelector('.lam-head')?.insertAdjacentHTML('afterend',m);
   if(!swap('camas',c)&&c)(document.getElementById('mesas')||document.querySelector('.lam-head'))?.insertAdjacentHTML('afterend',c);
   waitNote();titleNote()}catch{}}
 // Aviso fijo bajo el botón Enviar cuando la impresora imprime otra cama (render U): nada de ventanas.
 function waitNote(){const btn=[...document.querySelectorAll('.lam-panel [data-send]')].find(b=>b.offsetParent);const old=document.querySelector('.cama-wait');
  const pr=state.selected&&printing(state.selected),cur=state.bed||'1';
  if(!btn||!pr||!pr.bed||pr.bed===cur){old?.remove();return}
  const b=of(state.selected).beds[pr.bed]||{},p=printers().find(p=>p.id===state.selected),nm=b.label||(T('Cama')+' '+pr.bed);
  const h=`${T('La impresora está imprimiendo')} <b data-user-content>${H(nm)}</b> (<span data-no-translate>${pct(pr.r)??'—'} %</span>${left(pr.r)?`, ${T('faltan')} <span data-no-translate>${H(left(pr.r))}</span>`:''}). ${T('Esta cama queda lista; podrás enviarla en cuanto termine y retires la pieza.')}`;
  if(old&&old._h===h&&old.nextElementSibling===btn)return;old?.remove();const d=document.createElement('div');d.className='cama-wait';d._h=h;d.innerHTML=h;btn.before(d);window.ImaquinaI18n?.apply?.(d)}
 // Texto del botón Enviar: con varias camas dice cuál se envía, y si la impresora imprime otra cama, cuál y su avance.
 function busyText(pid){const pr=printing(pid),cur=pid===state.selected?state.bed||'1':null;if(!pr||!pr.bed||pr.bed===cur)return '';const b=of(pid).beds[pr.bed]||{};
  return `<span>${T('Impresora ocupada')}</span><span data-no-translate> · </span><span ${b.label?'data-user-content':''}>${H(b.label||T('Cama')+' '+pr.bed)}</span>${pct(pr.r)!=null?`<span data-no-translate> · ${pct(pr.r)} %</span>`:''}`}
 function sendText(pid){if(pid!==state.selected||bedIds(pid).filter(id=>of(pid).beds[id].project).length<2)return '';const p=printers().find(p=>p.id===pid);
  return `<span>${T('Enviar cama')}</span> <span data-no-translate>${H(state.bed||'1')}</span><span data-no-translate> · </span><span data-user-content>${H(p?.name||'')}</span>`}
 setInterval(refreshBar,1500);
 // El panel se vuelve a dibujar con cada lectura del servicio: el aviso de espera se repone en el mismo cuadro.
 let noteQueued=false;new MutationObserver(()=>{if(noteQueued||state.page!=='preparar')return;noteQueued=true;requestAnimationFrame(()=>{noteQueued=false;try{waitNote()}catch{}})}).observe(document.body,{childList:true,subtree:true});
 window.ImaquinaMesas={get busy(){return busy},html,open,openBed,carry,flush,newBed,closeBed,dupBed,busyText,sendText,printing,
  _mesas:()=>Object.fromEntries(Object.keys(camas).map(pid=>[pid,activeBed(pid)])),_camas:()=>camas};
})();
/* 061: tiempos de la interfaz en registros\tiempos-interfaz.json, para encontrar la lentitud en el equipo de la persona:
   cambio de máquina en el Laminador (hasta ver el modelo) y cambio de pantalla (hasta el siguiente cuadro dibujado). */
(()=>{
 const send=data=>{try{Promise.resolve(api('/slicer-api/frontend-report',{phase:'tiempos',data})).catch(()=>{})}catch{}};
 window.ImaquinaTiempos={send};
 // Cambio de máquina: desde el clic en la pestaña hasta que el modelo está cargado y dibujado.
 document.addEventListener('click',e=>{const t=e.target.closest?.('#mesas [data-mesa]');if(!t||t.classList.contains('on'))return;const t0=performance.now(),to=t.dataset.mesa;
  const check=()=>{if(performance.now()-t0>120000)return;if(state.selected===to&&!state.loading&&(!state.project||state.geometry&&state.form))requestAnimationFrame(()=>requestAnimationFrame(()=>send({que:'cambio de máquina',ms:Math.round(performance.now()-t0),archivo:state.project?.name||'',piezas:state.geometry?.parts?.length||0})));else setTimeout(check,50)};setTimeout(check,50)},true);
 // Cambio de pantalla.
 if(typeof go==='function'){const orig=go;window.go=go=function(page,view){const t0=performance.now(),from=state.page;const r=orig.apply(this,arguments);requestAnimationFrame(()=>requestAnimationFrame(()=>{const ms=Math.round(performance.now()-t0);if(ms>150)send({que:'cambio de pantalla',de:from,a:page+(view?'/'+view:''),ms})}));return r}}
})();
