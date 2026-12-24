'use strict';
(function(){
 let dialog,busy=false,selected=null;
 const node=s=>dialog.querySelector(s);
 const tr=(s,values={})=>{const text=typeof I18n!=='undefined'?I18n.t(s):s;return text.replace(/\{([a-zA-Z]+)\}/g,(_,key)=>values[key]??'{'+key+'}');};
 function say(s,error=false){const status=node('[data-status]');status.textContent=s;status.classList.toggle('network-error',error);}

 const endpoint=p=>p.ip+(Number.isInteger(p.port)&&p.port>0?':'+p.port:p.protocol==='flashforge'?':8898':'');
 function scanning(active){const status=node('[data-status]');status.classList.toggle('network-scanning',active);}
 function controls(){for(const b of dialog.querySelectorAll('button:not([data-close]),[data-route-radio],[data-ip]'))b.disabled=busy;node('[data-submit]').disabled=busy||!selected;}
 function markSelection(){
  for(const row of dialog.querySelectorAll('[data-discovery-route]')){
   const active=row.dataset.discoveryRoute===selected?.token;row.classList.toggle('selected',active);row.setAttribute('aria-selected',String(active));
   const radio=row.querySelector('[data-route-radio]');if(radio)radio.checked=active;
  }
 }
 function renderRoutes(printers){
  const groups=new Map();for(const p of printers){if(!groups.has(p.ip))groups.set(p.ip,[]);groups.get(p.ip).push(p);}
  node('[data-results]').replaceChildren();
  for(const [ip,routes] of [...groups].sort(([a],[b])=>a.localeCompare(b,undefined,{numeric:true}))){
   const heading=document.createElement('tr'),cell=document.createElement('th'),title=document.createElement('strong'),note=document.createElement('small');
   heading.className='discovery-host';heading.dataset.discoveryHost=ip;cell.colSpan=3;cell.scope='row';title.textContent=ip;title.dataset.noTranslate='';
   note.textContent=tr('Accesos en esta dirección: {count}. Selecciona uno para comprobarlo.',{count:routes.length});cell.append(title,note);heading.append(cell);node('[data-results]').append(heading);
   for(const p of routes.sort((a,b)=>String(a.protocol).localeCompare(String(b.protocol))||a.port-b.port)){
    const row=document.createElement('tr'),name=document.createElement('td'),address=document.createElement('td'),protocol=document.createElement('td'),label=document.createElement('label'),radio=document.createElement('input'),text=document.createElement('span');
    row.dataset.discoveryRoute=p.token;radio.type='radio';radio.name='discovery-route';radio.value=p.token;radio.dataset.routeRadio='';radio.disabled=busy;radio.setAttribute('aria-label',tr('Seleccionar {name} — {address} — {protocol}',{name:p.name,address:endpoint(p),protocol:p.protocol}));
    label.className='discovery-route-label';text.textContent=p.name;text.dataset.noTranslate='';label.append(radio,text);name.append(label);address.textContent=endpoint(p);address.dataset.noTranslate='';protocol.textContent=p.protocol+(p.support==='pending'?' · pendiente':' · identificado');
    row.append(name,address,protocol);row.addEventListener('click',()=>choose(p));radio.addEventListener('change',()=>choose(p));node('[data-results]').append(row);
   }
  }
  return groups.size;
 }

 function choose(p){
  if(busy)return;
  const changed=selected?.token!==p.token;selected=p;markSelection();controls();const f=node('form');f.hidden=false;
  if(!changed)return;
  for(const key of ['token','code','apiKey','serial','username','catalogId'])f.elements[key].value='';
  f.elements.token.value=p.token;f.elements.username.value='maker';f.elements.authMode.value='digest';
  const code=['lanCode','bambu'].includes(p.credentialKind),digest=p.credentialKind==='digest',key=['apiKey','apiKeyOptional','snapmaker'].includes(p.credentialKind);
  node('[data-code]').hidden=!code;node('[data-serial]').hidden=p.credentialKind!=='bambu';node('[data-key]').hidden=!digest&&!key;node('[data-user]').hidden=!digest;node('[data-auth]').hidden=!digest;
  f.elements.code.required=code&&(p.protocol!=='flashforge'||typeof FlashForgeAccount==='undefined');f.elements.serial.required=p.credentialKind==='bambu';f.elements.apiKey.required=digest||p.credentialKind==='apiKey';
  node('[data-key-label]').textContent=digest?'Contraseña PrusaLink / clave API':'Clave API o token (solo si el equipo lo requiere)';
  node('[data-selected]').textContent=tr('Acceso seleccionado: {name} — {address} — {protocol}',{name:p.name,address:endpoint(p),protocol:p.protocol});
  node('[data-limit]').textContent=p.support==='pending'?'Identificado; falta un conector compatible. Este registro no habilita monitoreo.':p.protocol==='snapmaker-sacp'?'Confirma la autorización de Imaquina Print en la pantalla de la impresora.':p.protocol==='bambu'?'Introduce serie y código de acceso LAN. Autoriza la integración en el firmware si la impresora lo requiere.':p.protocol==='creality'?'Se comprobará la identidad y la lectura Creality sin exigir temperatura y estado en un mismo mensaje.':'Se comprobarán identidad, autorización y lectura antes de registrar.';
  if(p.protocol==='flashforge'&&typeof FlashForgeAccount!=='undefined')FlashForgeAccount.attach(node('[data-limit]'));
  const select=f.elements.catalogId;select.replaceChildren();const empty=document.createElement('option');empty.value='';empty.textContent='Perfil automático / capacidades reportadas';select.append(empty);
  for(const profile of state.printerCatalog||[]){if(profile.protocol!==p.protocol)continue;const o=document.createElement('option');o.value=profile.id;o.textContent=profile.brand+' · '+profile.model;select.append(o);}
  select.value=p.catalogId||'';node('[data-submit]').textContent=p.support==='pending'?'Registrar como pendiente':'Conectar acceso seleccionado';
  say(tr('Acceso seleccionado. Revisa los datos y pulsa el botón de conexión.'));f.scrollIntoView?.({block:'nearest',behavior:'smooth'});
 }
 async function scan(){
  busy=true;selected=null;controls();scanning(true);node('form').hidden=true;for(const key of ['token','code','apiKey','serial'])if(node('form').elements?.[key])node('form').elements[key].value='';node('[data-results]').replaceChildren();node('[data-diagnostics]').textContent='';say('Buscando servicios e identidades de impresoras en la red local…');
  try{
   const ip=node('[data-ip]').value.trim(),r=await api('discover-printers',ip?{ip}:{});say(r.message+(r.limited?' Búsqueda acotada; el diagnóstico indica el alcance.':''));
   const printers=r.printers||[],hosts=renderRoutes(printers);
   if(printers.length)say(tr('Direcciones encontradas: {hosts}. Accesos identificados: {routes}. Selecciona un acceso para verificar su conexión.',{hosts,routes:printers.length})+(r.limited?' '+tr('Búsqueda acotada; el diagnóstico indica el alcance.'):''));
   node('[data-diagnostics]').textContent=(r.diagnostics||[]).map(d=>d.ip+(d.coverage?' · '+d.coverage+' · TCP '+d.portsCompleted+'/'+d.portsPlanned:'')+'\n'+d.events.map(e=>'  '+e.stage+' · '+e.code+(e.port?' · puerto '+e.port:'')).join('\n')).join('\n\n')||'No hubo respuestas de servicios en el alcance consultado.';
   if(r.discoveryErrors?.length)node('[data-diagnostics]').textContent+='\nServicios de búsqueda no disponibles: '+r.discoveryErrors.join(', ');
  }catch(e){say(e.message,true);}finally{scanning(false);busy=false;controls();}
 }
 window.openPrinterDiscovery=async function(){
  if(!dialog){
   dialog=document.createElement('dialog');dialog.className='home-discovery-dialog';dialog.id='discovery-dialog';
   dialog.innerHTML='<div class="dialog-head"><h2>Buscar impresoras en la red</h2><button class="close" data-close="discovery-dialog">×</button></div><p>Descubrimiento, autorización y comunicación se verifican por separado. El catálogo describe modelos; cada conector confirma las funciones disponibles. Modo LAN significa la opción activada en la impresora; modo Wi-Fi, la opción desactivada. Se prueba el servicio local en ambos casos; algunas vías de nube aún no están integradas.</p><label>Comprobar una IP concreta (opcional)<input data-ip inputmode="decimal" placeholder="Vacío: buscar en la red local"></label><p data-status role="status"></p><div class="discovery-table-wrap"><table class="discovery-table"><thead><tr><th>Seleccionar acceso</th><th>Dirección y puerto</th><th>Servicio identificado</th></tr></thead><tbody data-results></tbody></table></div><details><summary>Diagnóstico del descubrimiento</summary><pre data-diagnostics style="white-space:pre-wrap"></pre></details><form hidden><p data-selected class="discovery-selected" role="status"></p><p data-limit></p><input name="token" type="hidden"><label data-serial>Número de serie<input name="serial" autocomplete="off" maxlength="100"></label><label data-code>Código de acceso local (opcional si vinculas tu cuenta FlashForge)<input name="code" type="password" autocomplete="off" maxlength="200"></label><label data-auth>Autorización<select name="authMode"><option value="digest">HTTP Digest</option><option value="apiKey">Clave API</option></select></label><label data-user>Usuario PrusaLink<input name="username" autocomplete="username" maxlength="100"></label><label data-key><span data-key-label>Clave API</span><input name="apiKey" type="password" autocomplete="off" maxlength="200"></label><label>Perfil del catálogo<select name="catalogId"></select></label><button type="submit" data-submit class="primary" disabled>Conectar acceso seleccionado</button></form><div class="dialog-actions"><button type="button" class="small-btn" data-scan>Buscar de nuevo</button><button type="button" class="small-btn" data-manual>Alta manual / catálogo</button><button type="button" class="small-btn" data-close="discovery-dialog">Cancelar</button></div>';
   dialog.addEventListener('close',()=>scanning(false));dialog.addEventListener('cancel',()=>scanning(false));
   document.body.append(dialog);node('[data-scan]').addEventListener('click',scan);node('[data-manual]').addEventListener('click',()=>{dialog.close();openConfig();});
   node('form').elements.authMode.addEventListener('change',()=>{node('[data-user]').hidden=node('form').elements.authMode.value!=='digest';});
   node('form').addEventListener('submit',async e=>{
    e.preventDefault();if(busy||!selected)return;const f=e.currentTarget;busy=true;controls();scanning(true);say(selected.protocol==='snapmaker-sacp'?'Solicitando autorización; confirma en la pantalla de la impresora…':tr('Verificando el acceso {address}…',{address:endpoint(selected)}));
    try{const payload=Object.fromEntries(new FormData(f));const r=await api('pair-discovered-printer',payload);f.elements.code.value='';f.elements.apiKey.value='';await load();toast(r.message);dialog.close();}catch(error){say(error.message,true);}finally{scanning(false);busy=false;controls();}
   });
  }
  if(!dialog.open)dialog.showModal();if(!busy)await scan();
 };
 document.addEventListener('click',e=>{if(e.target.closest('#discover-printers'))window.openPrinterDiscovery();});
})();
