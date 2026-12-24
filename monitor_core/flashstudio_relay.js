'use strict';
// Separate controls; the approved model renderer, parser and animation are untouched.
function installFlashStudioRelayControls(){
 if(state.mode!=='local')return;
 for(const p of state.printers){
  if(p.protocol!=='flashforge')continue;
  const panel=document.querySelector('[data-connection-printer="'+p.id+'"]');
  if(!panel||panel.querySelector('[data-flashstudio-relay]'))continue;
  const button=document.createElement('button');button.type='button';button.className='small-btn';
  button.dataset.flashstudioRelay=p.id;button.textContent='Recepción desde Flash Studio';panel.append(button);
 }
 const box=document.querySelector('#flashstudio-relay-dialog');
 if(box?.open)renderFlashStudioRelayDialog(box.dataset.printer);
}
function renderFlashStudioRelayDialog(pid){
 const box=document.querySelector('#flashstudio-relay-dialog');if(!box)return;
 const p=state.printers.find(x=>x.id===pid);if(!p){box.close();return;}
 const r=state.flashStudioTransfers?.[pid]||{};
 const signature=JSON.stringify([p.name,r]);if(box.dataset.signature===signature)return;box.dataset.signature=signature;
 box.querySelector('[data-relay-title]').textContent='Recepción de G-code · '+p.name;
 box.querySelector('[data-relay-info]').innerHTML=r.enabled?
  `<p>En Flash Studio, agrega una conexión LAN a <strong>${esc(r.address||'')}</strong>, puerto <strong>8898</strong>, con el mismo número de serie y código LAN de esta impresora.</p><p>Selecciona esa conexión para enviar el siguiente trabajo. Flash Studio y este programa deben estar abiertos en la misma PC. La conexión directa a la IP original no pasa por el receptor.</p><p>${r.listening?'Receptor abierto':'Receptor sin conexión'} · ${esc(r.message||'Esperando el próximo envío')}</p>${r.upload?`<p>Archivo: ${esc(r.upload.name)} · ${r.upload.bytes} bytes · ${r.upload.boundJob?'vinculado al trabajo':'pendiente de vinculación'}</p>`:''}`:
  '<p>Activa el receptor para conservar el archivo exacto que Flash Studio envía a esta impresora y cargarlo cuando ella confirme el trabajo.</p>';
 const toggle=box.querySelector('[data-relay-toggle]');toggle.textContent=r.enabled?'Desactivar receptor':'Activar receptor';toggle.dataset.enabled=String(!r.enabled);
 box.querySelector('[data-relay-note]').textContent='La compatibilidad de esta conexión con tu versión de Flash Studio requiere una prueba de envío. Conserva la conexión original para volver a ella si Flash Studio no acepta la dirección local.';
}
document.addEventListener('click',async e=>{
 const button=e.target.closest('button');if(!button)return;
 if(button.dataset.flashstudioRelay){
  let box=document.querySelector('#flashstudio-relay-dialog');
  if(!box){box=document.createElement('dialog');box.id='flashstudio-relay-dialog';box.innerHTML='<div class="dialog-head"><h2 data-relay-title></h2><button type="button" data-relay-close class="close">×</button></div><div data-relay-info></div><p class="measurement-note" data-relay-note></p><p data-relay-error role="alert"></p><button type="button" data-relay-toggle class="primary"></button>';document.body.append(box);}
  box.dataset.printer=button.dataset.flashstudioRelay;box.dataset.signature='';renderFlashStudioRelayDialog(box.dataset.printer);box.showModal();
 }
 if(button.hasAttribute('data-relay-close'))document.querySelector('#flashstudio-relay-dialog').close();
 if(button.hasAttribute('data-relay-toggle')){
  const box=document.querySelector('#flashstudio-relay-dialog');button.disabled=true;
  try{await api('flashstudio-relay',{id:box.dataset.printer,enabled:button.dataset.enabled==='true'});await load();box.dataset.signature='';renderFlashStudioRelayDialog(box.dataset.printer);box.querySelector('[data-relay-error]').textContent='';}
  catch(error){box.querySelector('[data-relay-error]').textContent=error.message;}
  finally{button.disabled=false;}
 }
});
setInterval(installFlashStudioRelayControls,1000);
