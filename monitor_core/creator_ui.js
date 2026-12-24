'use strict';
function creatorHeadSummary(run){
 if(!run)return '';
 if(run.creatorAccountingVersion&&run.creatorAccountingVersion!==2)return '<p class="measurement-note">Consumo histórico no verificado: el contador inicial no identifica material de este trabajo.</p>';
 const heads=Object.values(run.heads||{}).sort((a,b)=>a.tool-b.tool),unknown=run.unassignedHeadMeters||0;
 return `<section class="head-consumption"><h4>Consumo por cabezal · estimado</h4><table><thead><tr><th>Cabezal</th><th>Material</th><th>Metros</th><th>Gramos</th></tr></thead><tbody>${heads.map(h=>`<tr><td>Cabezal ${h.tool+1}</td><td>${esc(h.material||'—')}</td><td>${numberText(h.meters,' m',3)}</td><td>${gramsText(h.grams)}</td></tr>`).join('')}${unknown>0?`<tr><td>Sin asignar / cambios</td><td>—</td><td>${numberText(unknown,' m',3)}</td><td>Incluido en el total cuando el material es conocido</td></tr>`:''}</tbody></table><p class="measurement-note">Total registrado: ${numberText(run.totalMeters,' m',3)}. El reparto usa el selector y las temperaturas en lecturas consecutivas; no es un sensor por cabezal. Los intervalos de cambio quedan sin asignar.</p></section>`;
}

async function creatorCameraTick(task){
 if(typeof creatorLiveTick==='function')return creatorLiveTick(task);
 if(cameras.get(task.pid)!==task||task.el.dataset?.cameraPanel&&task.el.dataset.cameraPanel!==task.pid)return;
 const img=task.el.querySelector('img'),placeholder=task.el.querySelector('.camera-placeholder'),message=task.el.querySelector('.camera-message');
 message.hidden=true;message.textContent='';
 const visible=['floor','cameras'].includes(view)&&task.el.isConnected&&task.el.getClientRects().length&&!document.hidden;
 if(!visible){if(task.streaming){img.removeAttribute('src');task.streaming=false}task.timer=setTimeout(()=>creatorCameraTick(task),500);return}
 const openStream=()=>{
  task.streaming=true;task.opened=Date.now();
  img.onload=()=>{if(cameras.get(task.pid)!==task||task.el.dataset?.cameraPanel&&task.el.dataset.cameraPanel!==task.pid)return;img.hidden=false;placeholder.hidden=true;task.failed=false};
  img.onerror=()=>{if(cameras.get(task.pid)===task)task.failed=true};
  img.src='/api/camera-live?id='+encodeURIComponent(task.pid)+'&t='+Date.now();
 };
 if(!task.streaming)openStream();
 // A separate freshness check never replaces a healthy multipart connection.
 task.controller=new AbortController();const timeout=setTimeout(()=>task.controller.abort(),4000);
 try{
  const response=await fetch('/api/camera-check?id='+encodeURIComponent(task.pid),{cache:'no-store',signal:task.controller.signal});
  const check=await response.json();if(cameras.get(task.pid)!==task||task.el.dataset?.cameraPanel&&task.el.dataset.cameraPanel!==task.pid)return;
  if(response.ok&&check.ok){
   if(task.failed||task.networkLost){openStream();task.networkLost=false}
   task.outage=0;
  }else{
   task.outage=task.outage||Date.now();
   if(Date.now()-task.opened>10000)openStream();
   if(Date.now()-task.outage>15000){img.hidden=true;placeholder.hidden=false;placeholder.textContent='Cámara sin conexión · reconectando…'}
  }
 }catch(e){task.networkLost=true;/* Keep the image; reopen once connectivity returns. */}
 finally{clearTimeout(timeout);if(cameras.get(task.pid)===task)task.timer=setTimeout(()=>creatorCameraTick(task),3000)}
}

function renderCreatorNotices(){
 const events=[];
 for(const [pid,record] of Object.entries(state.machineNotices||{}))for(const event of record.events||[])if(!event.attended&&event.source!=='inferred')events.push({pid,...event});
 let dialog=$('#machine-notice-dialog');
 if(!dialog){
  dialog=document.createElement('dialog');dialog.id='machine-notice-dialog';dialog.className='floating-vision-alert';dialog.innerHTML='<h2>Avisos de la impresora</h2><div id="machine-notice-list" aria-live="polite"></div>';dialog.addEventListener('cancel',e=>e.preventDefault());document.body.append(dialog);
 }
 const signature=JSON.stringify(events.map(e=>[e.pid,e.id,e.message,e.code,e.active,e.attended]));
 if(dialog.dataset.noticeSignature!==signature){dialog.dataset.noticeSignature=signature;$('#machine-notice-list').innerHTML=events.map(event=>{
  const p=state.printers.find(p=>p.id===event.pid),r=reading(event.pid);
  return `<section class="vision-alert"><strong>${esc(p?.name||event.pid)}${event.code?' · '+esc(event.code):''}</strong><p>${esc(event.message)}</p><p class="muted">${event.source==='native'?'Mensaje recibido de la máquina':event.source==='inferred'?'Estado inferido de la telemetría; el texto de la pantalla puede no estar disponible':'Estado recibido de la máquina'} · ${event.active?'activo':'ya no reportado'} · ${new Date(event.firstSeen).toLocaleTimeString('es-CA')}</p><button class="primary" data-attend-machine="${event.id}" data-printer="${event.pid}">Atender · marcar como visto</button>${event.active&&r?.status==='paused'?`<button class="small-btn" data-print-control="resume" data-printer="${event.pid}">Solicitar reanudación</button>`:''}<p class="measurement-note">Marcar como visto registra tu atención en la app. Si la pantalla pide Aceptar, atiéndela en la impresora.</p></section>`;
 }).join('');}
 if(!events.length&&dialog.open)dialog.close();
 const visionDialog=$('#floating-vision-alert');let inline=$('#machine-notice-inline');
 if(events.length&&visionDialog?.open){
  if(dialog.open)dialog.close();
  if(!inline){inline=document.createElement('section');inline.id='machine-notice-inline';visionDialog.append(inline);}
  inline.hidden=false;
  if(inline.dataset.noticeSignature!==signature){inline.dataset.noticeSignature=signature;inline.innerHTML='<h3>Avisos de la impresora</h3>'+$('#machine-notice-list').innerHTML;}
 }else{
  if(inline)inline.hidden=true;
  if(events.length&&!dialog.open)dialog.showModal();
 }
}

let zoneEditor=null;
function validAlertImage(value){return typeof value==='string'&&value.length<=5600000&&/^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(value);}
function installAlertExclusions(){
 for(const figure of document.querySelectorAll('[data-capture-incident]')){
  if(figure.querySelector('[data-exclude-alert]'))continue;
  const id=figure.dataset.captureIncident;
  const entry=Object.entries(state.vision||{}).find(([,v])=>v.incident?.id===id);
  if(!entry||entry[1].incident.simulated||!validAlertImage(entry[1].incident.capture))continue;
  const button=document.createElement('button');button.type='button';button.className='small-btn';button.dataset.excludeAlert=id;button.dataset.printer=entry[0];
  button.textContent=entry[1].incident.status==='alerting'?'Atender y excluir zona / elemento':'Excluir zona / elemento de esta captura';
  figure.append(button);
 }
}
async function excludeFromAlert(pid,id){
 const incident=state.vision?.[pid]?.incident;
 if(!incident||incident.id!==id||incident.simulated||!validAlertImage(incident.capture))throw Error('La alerta cambió; vuelve a abrir su captura.');
 const capture=incident.capture;
 // The explicit button attends only this incident. It never resumes a paused job.
 if(incident.status==='alerting'){
  await api('acknowledge-alert',{id:pid,incident:id});
  await load();
 }
 await openZoneEditor(pid,capture);
}
function zoneRect(a,b){const x=Math.min(a.x,b.x),y=Math.min(a.y,b.y);return {x,y,w:Math.abs(a.x-b.x),h:Math.abs(a.y-b.y)}}
function drawZones(){
 if(!zoneEditor?.image)return;
 const canvas=$('#zone-canvas'),ctx=canvas.getContext('2d'),w=canvas.width,h=canvas.height;ctx.drawImage(zoneEditor.image,0,0,w,h);
 const zones=[...(zoneEditor.dock?[{x:.41,y:0,w:.51,h:.32}]:[]),...zoneEditor.zones,...(zoneEditor.preview?[zoneEditor.preview]:[])];
 zones.forEach((z,i)=>{ctx.fillStyle='rgba(255,170,40,.25)';ctx.strokeStyle='#ffad32';ctx.lineWidth=Math.max(2,w/250);ctx.fillRect(z.x*w,z.y*h,z.w*w,z.h*h);ctx.strokeRect(z.x*w,z.y*h,z.w*w,z.h*h);ctx.fillStyle='#ffffff';ctx.fillText(i===0&&zoneEditor.dock?'Cabezas estacionadas':String(i+1),z.x*w+6,z.y*h+18)});
 const heads=state.vision?.[zoneEditor.pid]?.headTracking?.zones||[];ctx.strokeStyle='#5bd9ff';heads.forEach(z=>{ctx.strokeRect(z.x*w,z.y*h,z.w*w,z.h*h);ctx.fillStyle='#5bd9ff';ctx.fillText('Cabezal automático',z.x*w+4,z.y*h+15)});
 $('#zone-count').textContent=zoneEditor.zones.length+' zonas manuales · '+heads.length+' cabezales reconocidos automáticamente';
}
async function openZoneEditor(pid,alertImage=null){
 const p=state.printers.find(p=>p.id===pid);if(!p)return;
 let dialog=$('#zones-dialog');
 if(!dialog){
  dialog=document.createElement('dialog');dialog.id='zones-dialog';dialog.className='viewer-dialog';dialog.innerHTML='<div class="dialog-head"><h2>Excluir zonas de la IA</h2><button class="close" data-close="zones-dialog" aria-label="Cerrar">×</button></div><p id="zones-machine"></p><p>Arrastra sobre la imagen para excluir una zona. En iPhone, dibuja con el dedo. La IA no vigilará el área marcada.</p><canvas id="zone-canvas" width="640" height="480"></canvas><p id="zone-count"></p><label class="checkbox"><input id="zone-dock" type="checkbox">Excluir cabezales estacionados (desactiva esta zona inicial para dibujar la tuya)</label><div class="dialog-actions"><button class="small-btn" id="zone-undo">Quitar última zona</button><button class="small-btn" id="zone-clear">Borrar zonas manuales</button></div><fieldset id="zone-scope" hidden><legend>¿Cómo se aplica esta selección?</legend><label><input type="radio" name="zone-scope" value="permanent" checked>Permanente para esta máquina</label><label><input type="radio" name="zone-scope" value="job">Solo esta impresión</label></fieldset><p id="zones-error" role="status"></p><div class="dialog-actions"><button class="primary" id="zone-save" disabled>Guardar exclusiones</button></div>';
  document.body.append(dialog);const canvas=$('#zone-canvas');
  const point=e=>{const r=canvas.getBoundingClientRect();return {x:Math.max(0,Math.min(1,(e.clientX-r.left)/r.width)),y:Math.max(0,Math.min(1,(e.clientY-r.top)/r.height))}};
  canvas.addEventListener('pointerdown',e=>{if(!zoneEditor?.image)return;zoneEditor.start=point(e);canvas.setPointerCapture?.(e.pointerId);e.preventDefault()});
  canvas.addEventListener('pointermove',e=>{if(!zoneEditor?.start)return;zoneEditor.preview=zoneRect(zoneEditor.start,point(e));drawZones()});
  canvas.addEventListener('pointerup',e=>{if(!zoneEditor?.start)return;const z=zoneRect(zoneEditor.start,point(e));zoneEditor.start=null;zoneEditor.preview=null;if(z.w>=.005&&z.h>=.005){zoneEditor.zones.push(z);$('#zone-scope').hidden=false;}drawZones()});
  canvas.addEventListener('pointercancel',()=>{if(zoneEditor){zoneEditor.start=null;zoneEditor.preview=null;drawZones()}});
  $('#zone-dock').addEventListener('change',e=>{zoneEditor.dock=e.target.checked;$('#zone-scope').hidden=false;drawZones()});
  $('#zone-undo').addEventListener('click',()=>{zoneEditor.zones.pop();$('#zone-scope').hidden=false;drawZones()});
  $('#zone-clear').addEventListener('click',()=>{zoneEditor.zones=[];$('#zone-scope').hidden=false;drawZones()});
  $('#zone-save').addEventListener('click',async()=>{
   const button=$('#zone-save');button.disabled=true;
   try{const scope=$('input[name="zone-scope"]:checked').value;await api('vision-zones',{id:zoneEditor.pid,job:zoneEditor.job,zones:zoneEditor.zones,scope,dock:zoneEditor.dock});dialog.close();await load();toast(scope==='job'?'Exclusiones para esta impresión':'Exclusiones guardadas para esta máquina')}
   catch(e){$('#zones-error').textContent=e.message}finally{button.disabled=false}
  });
 }
 const cfg=state.visionZones?.[pid]||{},job=(state.runs||[]).find(r=>r.printer===pid&&!r.finished)?.id;
 zoneEditor={pid,job,zones:[...(cfg.hasTemporary?cfg.temporary||[]:cfg.permanent||[])],dock:cfg.dock===true,image:null};
 $('#zones-machine').textContent=p.name+(alertImage?' · imagen que activó la alerta. Marca solo el cuerpo del cabezal; una zona fija no sigue al extrusor.':'');$('#zones-error').textContent=alertImage?'Cargando captura de la alerta…':'Obteniendo imagen reciente…';$('#zone-scope').hidden=false;$('#zone-save').disabled=true;$('#zone-dock').checked=zoneEditor.dock;$('#zone-dock').closest('label').hidden=typeof creatorMachine==='function'?!creatorMachine(p):!String(p.model||'').toLowerCase().includes('creator');
 $('input[name="zone-scope"][value="permanent"]').checked=true;$('input[name="zone-scope"][value="job"]').disabled=!job;dialog.showModal();
 const requestEditor=zoneEditor;
 try{
  let url=alertImage,temporary=false;
  if(!url){const response=await fetch('/api/camera-frame?id='+encodeURIComponent(pid)+'&t='+Date.now(),{cache:'no-store'});if(!response.ok)throw Error('No hay imagen reciente para seleccionar zonas');url=URL.createObjectURL(await response.blob());temporary=true;}
  const image=new Image();
  try{await new Promise((resolve,reject)=>{image.onload=resolve;image.onerror=()=>reject(Error('No se pudo mostrar la cámara'));image.src=url})}finally{if(temporary)URL.revokeObjectURL(url)}
  if(zoneEditor!==requestEditor||!dialog.open)return;
  zoneEditor.image=image;$('#zone-canvas').width=image.naturalWidth;$('#zone-canvas').height=image.naturalHeight;drawZones();$('#zones-error').textContent='';$('#zone-save').disabled=false;
 }catch(e){if(zoneEditor===requestEditor)$('#zones-error').textContent=e.message}
}

document.addEventListener('click',async e=>{
 const button=e.target.closest('button');if(!button)return;
 try{
  if(button.dataset.excludeAlert){button.disabled=true;try{await excludeFromAlert(button.dataset.printer,button.dataset.excludeAlert);}finally{button.disabled=false;}}
  if(button.dataset.visionZones)await openZoneEditor(button.dataset.visionZones);
  if(button.dataset.attendMachine){button.disabled=true;await api('attend-machine-notice',{id:button.dataset.printer,incident:button.dataset.attendMachine});await load();renderCreatorNotices()}
 }catch(e){button.disabled=false;toast(e.message)}
});

// Notices stay responsive even while an input prevents the main panel redraw.
if(typeof setInterval==='function')setInterval(renderCreatorNotices,1000);

// Attach actions to the existing alert renderer without changing the approved panel.js.
if(typeof MutationObserver==='function'){
 const alertZoneObserver=new MutationObserver(installAlertExclusions);
 alertZoneObserver.observe(document.body,{childList:true,subtree:true});
}
if(typeof document.querySelectorAll==='function')installAlertExclusions();

async function attendAndReviewAlert(pid,id){
 const a=state.vision?.[pid]?.incident;if(!a||a.id!==id)throw Error('La alerta cambió; vuelve a abrir su captura.');
 if(a.status==='alerting'){await api('acknowledge-alert',{id:pid,incident:id});await load();}
 if(a.simulated){toast('Alerta de prueba atendida; no se aprende de una simulación.');return;}
 let dialog=$('#visual-review-dialog');
 if(!dialog){dialog=document.createElement('dialog');dialog.id='visual-review-dialog';dialog.innerHTML='<div class="dialog-head"><h2>¿Es un fallo de impresión?</h2><button class="close" data-close="visual-review-dialog">×</button></div><p>La alerta está atendida. Clasifica lo que muestra la captura. Esto no reanuda una impresión pausada.</p><p>Si no es un fallo, se recordará solo esta apariencia para este trabajo y esta calibración. La zona seguirá vigilada y cualquier cambio se volverá a evaluar.</p><div id="visual-review-capture"></div><p id="visual-review-status" role="status"></p><button class="primary" data-review-answer="yes">Sí, es un fallo</button> <button class="small-btn" data-review-answer="no">No es un fallo</button>';document.body.append(dialog);
 dialog.addEventListener('click',async e=>{const answer=e.target.closest('[data-review-answer]');if(!answer)return;const buttons=[...dialog.querySelectorAll('[data-review-answer]')];buttons.forEach(b=>b.disabled=true);try{const result=await api('review-visual-alert',{id:dialog.dataset.printer,incident:dialog.dataset.incident,isFailure:answer.dataset.reviewAnswer==='yes'});await load();if(answer.dataset.reviewAnswer==='no'&&!result.learned){$('#visual-review-status').textContent='Respuesta registrada, pero falta evidencia visual comparable: no se ha creado ninguna exclusión.';}else{dialog.close();toast(result.learned?'Detección recordada solo para este trabajo. La zona sigue vigilada.':'Fallo confirmado por el usuario.');}}catch(error){$('#visual-review-status').textContent=error.message;}finally{buttons.forEach(b=>b.disabled=false);}});
 }
 dialog.dataset.printer=pid;dialog.dataset.incident=id;$('#visual-review-status').textContent='';$('#visual-review-capture').innerHTML=alertCapture(a);if(!dialog.open)dialog.showModal();
}
function visualReviewButton(pid,a){return !a.simulated&&a.reviewed==null&&['acknowledged','paused','pause-requested','pause-error'].includes(a.status)?`<button type="button" class="small-btn" data-review-alert="${esc(a.id)}" data-printer="${esc(pid)}">Clasificar esta alerta</button>`:'';}
document.addEventListener('click',async e=>{const button=e.target.closest('[data-review-alert]');if(!button)return;try{await attendAndReviewAlert(button.dataset.printer,button.dataset.reviewAlert);}catch(error){toast(error.message);}});
