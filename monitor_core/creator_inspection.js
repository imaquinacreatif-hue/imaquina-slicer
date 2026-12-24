'use strict';
let cameraCalibration=null;
const cameraChecks425=new Map();
function directCameraUrl(p,r){
 for(const value of [p.camera,r?.cameraReported,`http://${p.ip}:8080/?action=stream`]){
  try{const url=new URL(value);if(url.protocol==='http:'&&url.hostname===p.ip&&!url.username&&!url.password){if(url.searchParams.get('action')==='snapshot')url.searchParams.set('action','stream');return url.href;}}catch(e){}
 }
 return null;
}
const cameraSteps=['Origen físico de los ejes · X0 Y0','Esquina X máximo Y0','Esquina X máximo Y máximo','Esquina X0 Y máximo','Base de la referencia vertical','Marca intermedia de la referencia','Marca superior de la referencia'];
function renderCreatorInspection(){
 for(const p of state.printers||[]){
  if(!(p.camera||state.readings?.[p.id]?.cameraReported||p.protocol==='flashforge'||p.protocol==='moonraker'))continue;
  const camera=diagnosticTarget(p.id,'camera');
  if(camera){
   let status=camera.querySelector('.foreign-inspection-status');
   if(!status){status=document.createElement('div');status.className='foreign-inspection-status';camera.append(status);}
   const analysis=state.vision?.[p.id]?.layerAnalysis;
   const inactive=['projection-calibration-required','calibration-required','registration-pending','waiting-gcode','unavailable','stale','disabled'].includes(analysis?.status);
   const msg=p.visionEnabled===false?'Vigilancia desactivada':!p.layerCameraCalibration?'DETECCIÓN DE OBJETOS Y COMPARACIÓN DE CAPAS INACTIVAS: configura la cama / cámara con la cama vacía. Confianza del modelo disponible; alertas sin comparación bloqueadas.':(inactive?'COMPARACIÓN DE CAPAS INACTIVA: ':'')+(analysis?.message||'Esperando la primera revisión de objetos');
   const direct=directCameraUrl(p,state.readings?.[p.id]);
   status.innerHTML=`<p>${esc(msg)}</p><button class="small-btn" data-camera-calibration="${p.id}">Configurar cama / cámara</button> <button type="button" class="small-btn" data-check-camera="${p.id}" ${cameraChecks425.get(p.id)?.pending?'disabled':''}>Comprobar cámara</button> <span data-camera-check-result="${p.id}" style="color:${cameraChecks425.get(p.id)?.error?'#ff6b76':cameraChecks425.get(p.id)?.pending?'#6be7ab':''}">${esc(cameraChecks425.get(p.id)?.message||'')}</span> <a class="small-btn" href="/api/camera-notices-diagnostic?id=${encodeURIComponent(p.id)}" download="diagnostico-camara-avisos.json">Descargar diagnóstico de cámara y avisos</a>${direct?` <a class="small-btn" href="${esc(direct)}" target="_blank" rel="noopener noreferrer">Comparar cámara directa</a>`:''}`;
  }
  const panel=diagnosticTarget(p.id,'inspection');if(!panel)continue;
  let box=panel.querySelector('.creator-inspection');if(!box){box=document.createElement('section');box.className='creator-inspection';panel.append(box);}
  const analysis=state.vision?.[p.id]?.layerAnalysis,heads=state.vision?.[p.id]?.headTracking;
  const secondary=state.vision?.[p.id]?.secondaryAnalysis;
  box.innerHTML=`<strong>Revisión visual por capas</strong>${renderFailureNetwork(p)}${secondary?`<p class="measurement-note">${esc(secondary.message)}</p>`:''}<p>${esc(analysis?.message||'Esperando imagen y G-code del trabajo activo')}</p>${p.visionEnabled!==false&&(analysis?.nozzleAttachment||analysis?.kind==='nozzle-attached-part')?`<p class="measurement-note">Primera capa / boquilla: ${esc(analysis.nozzleAttachment?.message||analysis.message)}</p>`:''}${analysis?.completedLayer?`<p>Capa terminada ${esc(analysis.completedLayer)} · Z previsto ${esc(analysis.expectedZ??'—')} mm${analysis.actualHeight!=null?' · altura visual estimada '+esc(analysis.actualHeight.toFixed(2))+' mm':''}</p>`:''}${analysis?.resolutionMm?`<p class="measurement-note">Tolerancia visual mínima: ${esc(analysis.resolutionMm.toFixed(2))} mm. No mide cambios menores que la resolución de esta cámara.</p>`:''}<p>${esc(heads?.message||'Reconocimiento de cabezales pendiente')} · ${heads?.zones?.length||0} zonas automáticas</p><button class="small-btn" data-camera-calibration="${p.id}">Calibrar cámara</button><button class="small-btn" data-creator-inspection-settings="${p.id}">Opciones de revisión</button>`;
 }
}
function drawCameraCalibration(){
 if(!cameraCalibration?.image)return;const steps=$('#layer-camera-height')?.checked?7:4;const canvas=$('#layer-camera-canvas'),ctx=canvas.getContext('2d');ctx.drawImage(cameraCalibration.image,0,0,canvas.width,canvas.height);
 ctx.strokeStyle='#ffb536';ctx.fillStyle='#ffb536';ctx.lineWidth=3;ctx.font='16px sans-serif';
 const points=cameraCalibration.points;
 for(let i=0;i<points.length;i++){const [x,y]=points[i];ctx.beginPath();ctx.arc(x*canvas.width,y*canvas.height,6,0,2*Math.PI);ctx.stroke();ctx.fillText(String(i+1),x*canvas.width+9,y*canvas.height);}
 if(points.length>=4){ctx.beginPath();points.slice(0,4).forEach(([x,y],i)=>i?ctx.lineTo(x*canvas.width,y*canvas.height):ctx.moveTo(x*canvas.width,y*canvas.height));ctx.closePath();ctx.stroke();}
 if(points.length===7){ctx.beginPath();ctx.moveTo(points[4][0]*canvas.width,points[4][1]*canvas.height);ctx.lineTo(points[6][0]*canvas.width,points[6][1]*canvas.height);ctx.stroke();}
 if(cameraCalibration.previewSignature!==JSON.stringify(calibrationPayload())){cameraCalibration.previewToken=null;$('#layer-camera-overlay').hidden=true;$('#layer-camera-confirm').checked=false;}
 $('#layer-camera-step').textContent=points.length<steps?'Marca: '+cameraSteps[points.length]:'Revisa las esquinas y la altura de referencia antes de guardar.';
 const ready=points.length===steps&&!!cameraCalibration.previewToken;$('#layer-camera-confirm').disabled=!ready;
 $('#layer-camera-requirement').textContent=points.length<steps?'Marca los siete puntos para continuar.':!ready?'Genera la proyección XYZ del G-code para habilitar la confirmación.':!$('#layer-camera-confirm').checked?'Revisa la proyección y marca la confirmación para habilitar Guardar.':'Todo listo para guardar la calibración de esta máquina.';
 $('#layer-camera-save').disabled=points.length!==steps||!cameraCalibration.previewToken||!$('#layer-camera-confirm').checked;
}
function showCameraCalibrationBusy(message){
 const box=$('#layer-camera-busy');if(!box)return;
 $('#layer-camera-busy-text').textContent=message;box.hidden=!message;
 $('#layer-camera-dialog').setAttribute('aria-busy',message?'true':'false');
 if(message)box.scrollIntoView({block:'nearest'});
}
async function openCameraCalibration(pid,guided=false){
 if(!guided)return openCalibrationGuide(pid);
 const p=state.printers.find(p=>p.id===pid);if(!p)return;
 let dialog=$('#layer-camera-dialog');if(!dialog){
  dialog=document.createElement('dialog');dialog.id='layer-camera-dialog';dialog.className='viewer-dialog';dialog.innerHTML='<div class="dialog-head"><h2>Calibración de cámara</h2><button class="close" data-close="layer-camera-dialog">×</button></div><p>Haz esta configuración con la cama visible y sin piezas u objetos ajenos. La referencia vertical es necesaria para comparar piezas con altura. Se guarda para esta máquina. Marca las cuatro esquinas siguiendo los ejes reales del G-code (no los lados de la pantalla), después base y dos marcas medidas de una referencia vertical. Después de marcar los siete puntos, pulsa primero Ver proyección XYZ del G-code. Comprueba en la imagen la orientación de la pieza y de la torre, si existe. Solo si no coincide, usa Girar origen XY o Invertir sentido XY y vuelve a generar la proyección. Retira la referencia antes de imprimir.</p><p id="layer-camera-machine"></p><strong id="layer-camera-step"></strong><canvas id="layer-camera-canvas" width="640" height="480"></canvas><label>Ancho de la cama (mm)<input id="layer-camera-width" type="number" min="50" max="2000" value="256"></label><label>Fondo de la cama (mm)<input id="layer-camera-depth" type="number" min="50" max="2000" value="256"></label><label class="checkbox"><input id="layer-camera-height" type="checkbox" checked disabled>Añadir referencia para estimación de altura</label><label>Altura de la marca intermedia (mm)<input id="layer-camera-middle" type="number" min="1" max="199" value="20" step="0.1"></label><label>Altura de la marca superior (mm)<input id="layer-camera-reference" type="number" min="5" max="200" value="40" step="0.1"></label><p class="measurement-note">La revisión detecta anomalías visibles. Una cámara monocular no garantiza medir diferencias de una sola capa cuando ocupan menos de un píxel.</p><ol class="calibration-orientation-help"><li>Primero pulsa Ver proyección XYZ del G-code para comprobar la orientación de la pieza y de la torre, si existe, sobre la imagen de la cama.</li><li>Si el origen está en otra esquina, usa Girar origen XY: asigna el origen a la siguiente esquina marcada. Si la proyección está reflejada, usa Invertir sentido XY: invierte el orden de las cuatro esquinas. Estos botones no mueven la impresora.</li><li>Después de cada cambio, vuelve a pulsar Ver proyección XYZ del G-code y compara otra vez. Si ya coincide, no necesitas girar ni invertir; confirma la revisión antes de guardar.</li></ol><div class="calibration-orientation-controls"><button class="small-btn" id="layer-camera-preview">Ver proyección XYZ del G-code</button><button class="small-btn" id="layer-camera-rotate">Girar origen XY</button><button class="small-btn" id="layer-camera-mirror">Invertir sentido XY</button></div><div id="layer-camera-busy" class="calibration-busy" role="status" aria-live="polite" hidden><span id="layer-camera-busy-text"></span><progress aria-label="Procesamiento de calibración"></progress></div><p id="layer-camera-preview-info" role="status"></p><img id="layer-camera-overlay" hidden style="width:100%;max-width:960px" alt="Proyección XYZ del G-code"><p id="layer-camera-requirement" role="status"></p><label class="checkbox"><input id="layer-camera-confirm" type="checkbox">He comprobado que la orientación XY, la posición de la pieza / torre y la altura prevista corresponden a mi máquina y a las medidas de referencia.</label><p id="layer-camera-error" role="status"></p><div class="dialog-actions"><button class="small-btn" id="layer-camera-undo">Deshacer punto</button><button class="small-btn" id="layer-camera-refresh">Actualizar imagen</button><button class="primary" id="layer-camera-save" disabled>Guardar calibración</button></div>';document.body.append(dialog);
  $('#layer-camera-canvas').addEventListener('pointerdown',e=>{if(!cameraCalibration?.image||cameraCalibration.points.length>=($('#layer-camera-height').checked?7:4))return;const rect=e.currentTarget.getBoundingClientRect();cameraCalibration.points.push([Math.max(0,Math.min(1,(e.clientX-rect.left)/rect.width)),Math.max(0,Math.min(1,(e.clientY-rect.top)/rect.height))]);drawCameraCalibration();});
  $('#layer-camera-confirm').addEventListener('change',drawCameraCalibration);
  for(const id of ['layer-camera-width','layer-camera-depth','layer-camera-middle','layer-camera-reference'])$('#'+id).addEventListener('input',drawCameraCalibration);
  for(const [id,indices] of [['layer-camera-rotate',[1,2,3,0]],['layer-camera-mirror',[3,2,1,0]]])$('#'+id).addEventListener('click',()=>{const c=cameraCalibration;if(c.points.length<4)return;const old=c.points.slice(0,4);c.points=[...indices.map(i=>old[i]),...c.points.slice(4)];drawCameraCalibration();});
  $('#layer-camera-preview').addEventListener('click',async()=>{const c=cameraCalibration;if(c.points.length!==7){$('#layer-camera-error').textContent='Marca las cuatro esquinas y los tres puntos de altura primero.';return;}const button=$('#layer-camera-preview');button.disabled=true;button.textContent='Generando proyección XYZ…';showCameraCalibrationBusy('Generando proyección XYZ del G-code… Esperando la respuesta del monitor.');const payload=calibrationPayload();try{const result=await api('layer-projection-preview',payload);if(c!==cameraCalibration||JSON.stringify(payload)!==JSON.stringify(calibrationPayload()))return;c.previewToken=result.token;c.previewSignature=JSON.stringify(payload);$('#layer-camera-overlay').src=result.image;$('#layer-camera-overlay').hidden=false;$('#layer-camera-preview-info').textContent=result.message+' · '+result.layers+' capas · altura '+result.height+' mm';$('#layer-camera-error').textContent='';drawCameraCalibration();$('#layer-camera-preview-info').scrollIntoView({block:'start'});}catch(e){$('#layer-camera-error').textContent=e.message;}finally{button.disabled=false;button.textContent='Ver proyección XYZ del G-code';showCameraCalibrationBusy('');}});
  $('#layer-camera-height').addEventListener('change',()=>{cameraCalibration.points=cameraCalibration.points.slice(0,4);drawCameraCalibration();});
  $('#layer-camera-undo').addEventListener('click',()=>{cameraCalibration.points.pop();drawCameraCalibration();});
  $('#layer-camera-refresh').addEventListener('click',()=>openCameraCalibration(cameraCalibration.pid,true));
  $('#layer-camera-save').addEventListener('click',async()=>{
   const button=$('#layer-camera-save');button.disabled=true;showCameraCalibrationBusy('Guardando calibración… Esperando la respuesta del monitor.');
   try{await saveCameraCalibration({...calibrationPayload(),previewToken:cameraCalibration.previewToken,alignmentConfirmed:$('#layer-camera-confirm').checked});dialog.close();await load();render();toast('Calibración guardada para esta máquina');}
   catch(e){$('#layer-camera-error').textContent=e.message;}finally{button.disabled=false;showCameraCalibrationBusy('');}
  });
 }
 $('#layer-camera-width').value=p.layerCameraCalibration?.bedSize?.[0]||256;$('#layer-camera-depth').value=p.layerCameraCalibration?.bedSize?.[1]||256;
 $('#layer-camera-overlay').hidden=true;$('#layer-camera-confirm').checked=false;$('#layer-camera-preview-info').textContent='';
 cameraCalibration={pid,points:[],image:null};const active=cameraCalibration;$('#layer-camera-machine').textContent=p.name;$('#layer-camera-error').textContent='Obteniendo una imagen reciente…';$('#layer-camera-save').disabled=true;if(!dialog.open)dialog.showModal();
 try{
  const response=await fetch('/api/camera-frame?id='+encodeURIComponent(pid)+'&fresh=1&t='+Date.now(),{cache:'no-store'});if(!response.ok)throw Error('La cámara no tiene una imagen reciente');
  const blob=await response.blob(),url=URL.createObjectURL(blob),image=new Image();image.src=url;try{await image.decode();}finally{URL.revokeObjectURL(url);}
  if(cameraCalibration!==active||!dialog.open)return;const canvas=$('#layer-camera-canvas');canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;active.image=image;
  const reader=new FileReader();active.jpeg=await new Promise((resolve,reject)=>{reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(blob);});
  $('#layer-camera-error').textContent='';drawCameraCalibration();
 }catch(e){if(cameraCalibration===active)$('#layer-camera-error').textContent=e.message;}
}
async function creatorInspectionOptions(pid){
 const p=state.printers.find(p=>p.id===pid);if(!p)return;let dialog=$('#creator-options-dialog');
 if(!dialog){dialog=document.createElement('dialog');dialog.id='creator-options-dialog';dialog.innerHTML='<div class="dialog-head"><h2>Revisión de cámara</h2><button class="close" data-close="creator-options-dialog">×</button></div><form id="creator-options-form"><label class="checkbox"><input type="checkbox" name="autoHeadExclusion">Reconocer y excluir cuerpos de cabezales automáticamente</label><label class="checkbox"><input type="checkbox" name="layerInspectionEnabled">Comparar imagen de capas terminadas con el G-code</label><p class="measurement-note">Las exclusiones manuales siguen disponibles. El detector de espagueti sigue activo. La revisión de objetos requiere calibración y G-code vinculado.</p><p id="creator-options-error"></p><button class="primary" type="submit">Guardar</button></form>';document.body.append(dialog);$('#creator-options-form').addEventListener('submit',async e=>{e.preventDefault();const f=e.currentTarget;try{await api('creator-inspection-options',{id:f.dataset.printer,autoHeadExclusion:f.elements.autoHeadExclusion.checked,layerInspectionEnabled:f.elements.layerInspectionEnabled.checked});dialog.close();await load();}catch(error){$('#creator-options-error').textContent=error.message;}});}
 const form=$('#creator-options-form');form.dataset.printer=pid;form.elements.autoHeadExclusion.closest('label').hidden=!creatorMachine(p);form.elements.autoHeadExclusion.checked=p.autoHeadExclusion!==false;form.elements.layerInspectionEnabled.checked=p.layerInspectionEnabled!==false;$('#creator-options-error').textContent='';dialog.showModal();
}
document.addEventListener('click',async e=>{const button=e.target.closest('button');if(!button)return;try{if(button.dataset.cameraCalibration)await openCameraCalibration(button.dataset.cameraCalibration);if(button.dataset.creatorInspectionSettings)await creatorInspectionOptions(button.dataset.creatorInspectionSettings);}catch(error){toast(error.message);}});

// Capture the measured display latency at the moment the diagnostic is downloaded.
document.addEventListener('click',event=>{
 const link=event.target.closest('a[href^="/api/camera-notices-diagnostic"]');if(!link)return;
 const url=new URL(link.href,location.href),task=cameras.get(url.searchParams.get('id'));
 if(task?.surfaceMetrics)url.searchParams.set('surface',JSON.stringify(task.surfaceMetrics));link.href=url.pathname+url.search;
});

async function saveCameraCalibration(payload){
 const result=await api('layer-camera-calibration',payload);
 if(result?.ok!==true||!result.profile?.id)throw Error('El monitor no confirmó el guardado de la calibración.');
 const response=await fetch('/api/taller',{cache:'no-store'}),current=await response.json();
 if(!response.ok||current.error)throw Error('No se pudo comprobar la calibración guardada. Revisa la conexión con el monitor.');
 const machine=current.printers?.find(p=>p.id===payload.id),profile=machine?.layerCameraCalibration;
 if(profile?.id!==result.profile.id||!profile.metricHeight||profile.projective==null||profile.projectionValidation!=='manual-overlay-xyz-v1')throw Error('La calibración no aparece guardada para esta impresora. Revisa el diagnóstico antes de repetirla.');
 state.printers=state.printers.map(p=>p.id===payload.id?{...p,layerCameraCalibration:profile,layerInspectionEnabled:machine.layerInspectionEnabled}:p);
 return profile;
}

function calibrationPayload(){const c=cameraCalibration;return {id:c.pid,image:c.jpeg,corners:c.points.slice(0,4),bedSize:[+$('#layer-camera-width').value,+$('#layer-camera-depth').value],vertical:{bottom:c.points[4],middle:c.points[5],top:c.points[6],middleMillimeters:Number($('#layer-camera-middle').value),millimeters:Number($('#layer-camera-reference').value)}};}


async function openCalibrationGuide(pid){
 const p=state.printers.find(p=>p.id===pid);if(!p)return;
 let dialog=$('#calibration-guide');
 if(!dialog){
  dialog=document.createElement('dialog');dialog.id='calibration-guide';dialog.innerHTML='<div class="dialog-head"><h2>Calibración paso a paso</h2><button class="close" data-close="calibration-guide">×</button></div><p id="calibration-guide-machine"></p><ol><li>Carga manualmente un G-code de referencia para esta impresora. Si está imprimiendo, usa el archivo exacto del trabajo actual. Cargar el archivo no inicia una impresión.</li><li>Después de cargarlo, pulsa Continuar a los siete puntos para volver a la calibración.</li><li>Deja la cama vacía y visible. Coloca una referencia vertical con base en la cama y marcas medidas a 20 y 40 mm. No basta con escribir esas alturas.</li><li>Marca en orden las cuatro esquinas según los ejes reales: X0 Y0, X máximo Y0, X máximo Y máximo, X0 Y máximo. Después marca base, 20 mm y 40 mm de la misma referencia vertical.</li><li>Primero pulsa Ver proyección XYZ del G-code y espera a que termine el indicador de carga. Comprueba posición, tamaño, orientación y altura de pieza y torre, si existe. Solo después decide si necesitas Girar origen XY (cambiar la esquina del origen) o Invertir sentido XY (invertir el orden de las esquinas). Después de cada cambio, vuelve a generar la proyección y comprueba de nuevo.</li><li>Marca la confirmación y guarda. La calibración se conserva para esta máquina. Retira la referencia antes de imprimir; vuelve a calibrar si mueves la cámara o cambias la placa.</li></ol><label>Cargar G-code de referencia<input id="calibration-guide-file" type="file" accept=".gcode,.g,.gc"></label><p id="calibration-guide-status" role="status"></p><button class="primary" id="calibration-guide-next" disabled>Continuar a los siete puntos</button>';document.body.append(dialog);
  $('#calibration-guide-file').addEventListener('change',async e=>{
   const file=e.target.files[0],id=dialog.dataset.printer;if(!file)return;
   const next=$('#calibration-guide-next'),status=$('#calibration-guide-status');next.disabled=true;e.target.disabled=true;
   try{if(file.size>512000000)throw Error('Usa un G-code de hasta 512 MB');status.textContent='Cargando y validando el G-code de referencia…';if(file.size>100000000)await uploadLargeGcode(file,id,p=>{status.textContent='Enviando el G-code al monitor… '+Math.round(p.current/1000000)+' / '+Math.round(p.total/1000000)+' MB';});else await api('gcode',{id,name:file.name,text:await file.text()});await load();if(dialog.dataset.printer!==id)return;dialog.dataset.loaded=id;status.textContent='G-code cargado. Continúa a la calibración y marca los siete puntos.';next.disabled=false;}
   catch(error){status.textContent=error.message;}finally{e.target.disabled=false;e.target.value='';}
  });
  $('#calibration-guide-next').addEventListener('click',async()=>{const id=dialog.dataset.printer;if(dialog.dataset.loaded!==id)return;dialog.close();await openCameraCalibration(id,true);});
 }
 dialog.dataset.printer=pid;delete dialog.dataset.loaded;$('#calibration-guide-machine').textContent=p.name;$('#calibration-guide-status').textContent='Primero carga el G-code de referencia; después podrás marcar los siete puntos.';$('#calibration-guide-next').disabled=true;if(!dialog.open)dialog.showModal();
}

// Independent network2 diagnostics; shared by all registered camera profiles.
function renderFailureNetwork(p){
 const n=state.vision?.[p.id]?.neuralAnalysis;
 const labels={'blobbing':'Acumulación de plástico','layer shift':'Desplazamiento de capas','normal':'Normal','spaghetti':'Espagueti','stringing':'Hilos entre piezas','under extrusion':'Falta de extrusión','warping':'Levantamiento de bordes'};
 const reasons={'waiting-gcode':'Falta el G-code vinculado al trabajo activo','calibration-required':'Falta una calibración validada','layer-conflict':'La capa y el archivo no coinciden','registration-pending':'Esperando registrar la imagen con la cama','head-localisation-required':'Falta localizar el cabezal para confirmar el plástico','geometry-not-corroborated':'La comparación visual aún no confirma la sospecha','excluded-or-outside-volume':'Detección fuera del volumen o en una exclusión'};
 const label=n?.label?I18n.t(labels[n.label]||n.label):'';
 return `<div class="neural-diagnostic"><strong>Segunda red neuronal de fallos</strong><p>${esc(n?.message||'Esperando el segundo análisis neuronal')}</p>${n?.comparisonReady===false?`<p>${esc(I18n.t(reasons[n.status]||'Comparación visual pendiente'))}</p>`:''}${label?`<p>${esc(label)} · ${Math.round((n.confidence||0)*100)} %${n.pendingReason?` · ${esc(I18n.t(reasons[n.pendingReason]||'Esperando confirmación en imágenes consecutivas'))}`:''}</p>`:''}${Number.isFinite(n?.inferenceMs)?`<p>${esc(I18n.t('Inferencia neuronal'))}: ${Math.round(n.inferenceMs)} ms</p>`:''}<label class="checkbox"><input type="checkbox" data-failure-model="${esc(p.id)}" ${p.failureModelEnabled!==false?'checked':''}>Activar la segunda red neuronal</label><p class="measurement-note">Una predicción aislada no pausa la impresión. Requiere evidencia visual y tres imágenes nuevas concordantes. El detector original y el análisis temporal conservan su funcionamiento.</p></div>`;
}
document.addEventListener('change',async event=>{
 const input=event.target;if(!input?.dataset?.failureModel)return;
 input.disabled=true;
 try{await api('failure-model-options',{id:input.dataset.failureModel,enabled:input.checked});await load();}
 catch(error){input.checked=!input.checked;toast(error.message);}
 finally{input.disabled=false;}
});

async function checkCamera425(pid){
 if(cameraChecks425.get(pid)?.pending)return;
 cameraChecks425.set(pid,{pending:true,message:I18n.t('Comprobando el flujo de cámara…')});renderCreatorInspection();
 const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),15000);
 try{
  const response=await fetch('/api/camera-check?id='+encodeURIComponent(pid),{cache:'no-store',signal:controller.signal}),data=await response.json();
  if(!response.ok||data.error||!data.ok)throw Error(data.error||data.message||'No se recibió un flujo de cámara válido. Revisa Configurar y el diagnóstico.');
  cameraChecks425.set(pid,{pending:false,message:I18n.t(data.message)+' · '+(data.framesReceived||0)+' '+I18n.t('imágenes recibidas. La latencia indicada mide recepción en la PC.')});
 }catch(error){cameraChecks425.set(pid,{pending:false,error:true,message:I18n.t('Error:')+' '+I18n.t(error.name==='AbortError'?'La comprobación de cámara superó el tiempo de espera.':error.message)});}
 finally{clearTimeout(timeout);renderCreatorInspection();}
}
document.addEventListener('click',event=>{const button=event.target.closest('[data-check-camera]');if(button)checkCamera425(button.dataset.checkCamera);});
