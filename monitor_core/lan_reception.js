'use strict';
// Independent status/control surface. No changes to the approved model renderer.
function lanStateText(r){
 const labels={'active':'Recepción LAN activa','listening':'Receptor abierto; esperando tráfico LAN','starting':'Iniciando recepción LAN',
  'waiting-permission':'Esperando permiso de Windows','permission-denied':'Permiso de Windows pendiente',
  'waiting-interface':'Esperando interfaz de red','expired':'Recepción LAN sin respuesta',
  'stopped':'Recepción LAN detenida','disabled':'Recepción LAN desactivada',
  'not-started':'Recepción LAN pendiente','unsupported':'Recepción LAN requiere Windows','error':'Error de recepción LAN'};
 return labels[r?.state]||'Comprobando recepción LAN';
}
function lanSpeedText(r){
 if(!r)return 'Esperando datos de la impresora';
 if(r.speedState==='confirmed'&&typeof r.speed==='number')return `${r.speed} mm/s · lectura nativa`;
 if(r.speedState==='native-zero')return 'La impresora devuelve 0 mm/s; velocidad de movimiento sin confirmar';
 return 'Sin lectura de velocidad reciente';
}
function lanAccessExplanation(r){
 const phases={'read-config':'leer la configuración del receptor','publish-status':'guardar el estado del receptor',
  'publish-event':'guardar el archivo o evento recibido','open-raw-socket':'abrir la captura de red',
  'configure-receive-buffer':'preparar la captura de red','bind-interface':'conectar la captura a la interfaz de red',
  'enable-ip-reception':'habilitar la recepción de paquetes','receive-packet':'recibir un paquete de red',
  'wait-for-packets':'esperar paquetes de red'};
 return r.errorType?`${r.message||'El receptor se detuvo.'} Operación: ${phases[r.phase]||r.phase||'no registrada'}. Código de Windows: ${r.winerror??r.errno??'no disponible'}.`:null;
}
function installLANReceptionControls(){
 if(state.mode!=='local')return;
 for(const p of state.printers){
  if(p.protocol!=='flashforge'||Number(p.port||8898)!==8898)continue;
  const panel=document.querySelector('[data-connection-printer="'+p.id+'"]');
  if(!panel)continue;
  let button=panel.querySelector('[data-lan-reception]');
  if(!button){button=document.createElement('button');button.type='button';button.className='small-btn';button.dataset.lanReception=p.id;panel.append(button);}
  button.textContent=lanStateText(state.lanReception);
 }
 const box=document.querySelector('#lan-reception-dialog');
 if(box?.open)renderLANReceptionDialog(box.dataset.printer);
}
function renderLANReceptionDialog(pid){
 const box=document.querySelector('#lan-reception-dialog');if(!box)return;
 const p=state.printers.find(x=>x.id===pid);if(!p){box.close();return;}
 const r=state.lanReception||{},transfer=state.flashStudioTransfers?.[pid]||{},reading=state.readings?.[pid];
 box.querySelector('[data-lan-title]').textContent='Recepción LAN · '+p.name;
 box.querySelector('[data-lan-status]').textContent=lanStateText(r);
 box.querySelector('[data-lan-info]').textContent=lanAccessExplanation(r)||r.message||r.lastIssue||'Abre Imaquina Print antes de enviar el siguiente trabajo desde Flash Studio en esta misma PC. Conserva la conexión LAN habitual de la impresora.';
 box.querySelector('[data-lan-file]').textContent=transfer.upload?`${transfer.upload.name} · ${transfer.upload.bytes} bytes · ${transfer.upload.boundJob?'G-code vinculado':'esperando vinculación al trabajo'}`:(transfer.message||'Esperando el siguiente archivo enviado y aceptado por la impresora.');
 box.querySelector('[data-lan-speed]').textContent=lanSpeedText(reading);
 box.querySelector('[data-lan-source]').textContent=reading?.speedSource?`Origen: ${reading.speedSource==='printer-detail-lan'?'respuesta LAN de la impresora':'consulta nativa a la impresora'}. Ajuste: ${reading.speedAdjustmentPercent??'—'} %. El ajuste porcentual es independiente de los mm/s.`:'';
 box.querySelector('[data-lan-count]').textContent=`Paquetes de las impresoras: ${r.packets||0}. La recuperación requiere capturar el envío completo; no recupera retroactivamente un archivo enviado con el monitor cerrado.`;
 const toggle=box.querySelector('[data-lan-toggle]');toggle.dataset.enabled=String(!r.enabled);toggle.textContent=r.enabled?'Desactivar recepción LAN':'Activar recepción LAN';
 const retry=box.querySelector('[data-lan-retry]');retry.hidden=r.state==='active';
}
document.addEventListener('click',async e=>{
 const button=e.target.closest('button');if(!button)return;
 if(button.dataset.lanReception){
  let box=document.querySelector('#lan-reception-dialog');
  if(!box){box=document.createElement('dialog');box.id='lan-reception-dialog';box.innerHTML='<div class="dialog-head"><h2 data-lan-title></h2><button type="button" data-lan-close class="close">×</button></div><strong data-lan-status role="status"></strong><p data-lan-info></p><p data-lan-file></p><p data-lan-speed></p><p class="measurement-note" data-lan-source></p><p class="measurement-note" data-lan-count></p><p>Windows solicita permiso para el receptor auxiliar. Se aplica a las FlashForge HTTP 8898 actuales y futuras. No requiere cambiar la conexión de Flash Studio.</p><p data-lan-error role="alert"></p><button type="button" data-lan-retry class="primary">Reintentar recepción LAN</button> <button type="button" data-lan-toggle></button>';document.body.append(box);}
  box.dataset.printer=button.dataset.lanReception;renderLANReceptionDialog(box.dataset.printer);box.showModal();
 }
 if(button.hasAttribute('data-lan-close'))document.querySelector('#lan-reception-dialog').close();
 if(button.hasAttribute('data-lan-toggle')||button.hasAttribute('data-lan-retry')){
  const box=document.querySelector('#lan-reception-dialog');button.disabled=true;
  try{await api('lan-reception',{enabled:button.hasAttribute('data-lan-retry')||button.dataset.enabled==='true'});await load();renderLANReceptionDialog(box.dataset.printer);box.querySelector('[data-lan-error]').textContent='';}
  catch(error){box.querySelector('[data-lan-error]').textContent=error.message;}
  finally{button.disabled=false;}
 }
});
setInterval(installLANReceptionControls,1000);
