'use strict';
function homeBrand(p){const profile=(state.printerCatalog||[]).find(c=>c.id===p.catalogId);return String(profile?.brand||p.brand||'Otras marcas').trim()||'Otras marcas';}
function homeConnectorHealth(p){
 const h=state.connectorHealth?.[p.id];if(!h)return '';
 const phases={'authorizing':'Comprobando autorización','authorized':'Autorización aceptada','communicating':'Lectura reciente verificada','communicating-partial':'Lectura parcial','authorization-required':'Requiere autorización','connection-error':'Sin lectura reciente'};
 const labels={telemetry:'Estado',job:'Trabajo',files:'Descarga de archivo',pause:'Pausa',resume:'Reanudación',camera:'Cámara nativa',liveXYZ:'XYZ en movimiento'};
 const caps=Object.entries(labels).map(([key,label])=>`${label}: ${h.capabilities?.[key]?'disponible en el conector':'no implementado'}`).join(' · ');
 return `<details class="home-connector-health"><summary>${esc(phases[h.phase]||'Conector pendiente')}</summary><p>${esc(p.protocol)} · ${esc(h.message||'Las capacidades del conector no certifican una prueba física del equipo.')}</p><p>${esc(caps)}</p></details>`;
}
function renderHome(){
 const el=$('#home-brands');if(!el)return;
 const groups=new Map();for(const p of state.printers){const brand=homeBrand(p),key=brand.normalize('NFKD').toLowerCase();if(!groups.has(key))groups.set(key,{brand,printers:[]});groups.get(key).printers.push(p);}
 const online=state.printers.filter(p=>reading(p.id)),working=online.filter(p=>['printing','paused','heating'].includes(reading(p.id)?.status));
 $('#home-total').textContent=state.printers.length;$('#home-working').textContent=working.length;$('#home-online').textContent=online.length;
 updateLiveMarkup(el,[...groups.values()].sort((a,b)=>b.printers.length-a.printers.length||a.brand.localeCompare(b.brand,'es')).map((g,index)=>`<section class="home-brand-group ${g.printers.length>1?'has-many':''}" id="home-brand-${index}"><div class="home-group-title"><h2>${esc(g.brand)}</h2><span>${g.printers.length} ${g.printers.length===1?'impresora':'impresoras'}</span></div><div class="home-machine-grid">${g.printers.map(p=>{
  const r=reading(p.id),status=r?labels[r.status]||r.status:p.protocol==='manual'?'Registro manual':'Sin lectura reciente',printing=r&&['printing','paused','heating'].includes(r.status),pct=typeof r?.progress==='number'&&Number.isFinite(r.progress)?Math.max(0,Math.min(100,r.progress)):null;
  return `<article class="home-machine" id="home-card-${esc(p.id)}"><button type="button" class="home-open-machine" data-home-printer="${esc(p.id)}" aria-label="Abrir monitoreo de ${esc(p.name)}"><div class="home-machine-top"><span class="home-model">${esc(p.model||g.brand)}</span><span class="home-status ${r?'is-online state-'+esc(r.status):''}"><i></i>${esc(status)}</span></div><div class="home-machine-image"><img src="${esc(printerImage(p))}" alt="${esc(p.model||p.name)}" loading="lazy"></div><div class="home-machine-title"><h3>${esc(p.name)}</h3><span aria-hidden="true">↗</span></div><p class="home-machine-address">${esc(p.ip||'Conexión pendiente')}</p><div class="home-machine-job">${esc(printing?r.filename||'Trabajo en curso':'Lista para consultar')}</div>${printing&&pct!==null?`<div class="home-progress-label"><span>Avance reportado</span><strong>${progressText(pct)}%</strong></div><div class="home-progress"><span style="width:${pct}%"></span></div>`:'<p class="home-open-hint">Abrir cámara, pieza y monitoreo →</p>'}</button>${homeConnectorHealth(p)}<div class="home-machine-links"><button type="button" data-home-records="jobs" data-home-record-printer="${esc(p.id)}">Trabajos</button><button type="button" data-home-records="history" data-home-record-printer="${esc(p.id)}">Historial</button><button type="button" data-config="${esc(p.id)}">Conexión</button></div></article>`;
 }).join('')}</div></section>`).join('')||'<div class="home-empty"><h2>Agrega tu primera impresora</h2><p>Tu flota aparecerá aquí, organizada por marca.</p><button type="button" class="primary" data-home-add>Agregar impresora</button></div>');
}
function openHomeAdd(){
 let dialog=$('#home-add-dialog');if(!dialog){dialog=document.createElement('dialog');dialog.id='home-add-dialog';dialog.className='home-connect-dialog';dialog.innerHTML='<div class="dialog-head"><h2>Agregar impresora</h2><button type="button" class="close" data-close="home-add-dialog" aria-label="Cerrar">×</button></div><p class="home-dialog-intro">Elige cómo quieres conectar la impresora a tu granja.</p><div class="home-connection-options"><button type="button" data-home-connect="manual"><span class="home-choice-icon" aria-hidden="true">◎</span><span><strong>Ingresar dirección IP</strong><small>Selecciona el modelo e introduce los datos de conexión de la impresora.</small></span><span aria-hidden="true">→</span></button><button type="button" data-home-connect="scan"><span class="home-choice-icon" aria-hidden="true">⌁</span><span><strong>Buscar en la red</strong><small>Identifica equipos por su protocolo y completa solo los datos de acceso necesarios.</small></span><span aria-hidden="true">→</span></button></div><div class="dialog-actions"><button type="button" class="small-btn" data-close="home-add-dialog">Cancelar</button></div>';document.body.append(dialog);}
 if(!dialog.open)dialog.showModal();
}
document.addEventListener('click',e=>{
 const button=e.target.closest('button,a');if(!button)return;
 if(button.hasAttribute('data-home-add')||button.id==='add-printer'||button.hasAttribute('data-add-equipment')){e.preventDefault();e.stopImmediatePropagation();openHomeAdd();return;}
 if(button.dataset.homeConnect){e.preventDefault();e.stopImmediatePropagation();$('#home-add-dialog').close();if(button.dataset.homeConnect==='manual')openConfig();else openPrinterDiscovery();return;}
 if(button.dataset.homePrinter){e.preventDefault();e.stopImmediatePropagation();selectMachine(button.dataset.homePrinter);switchView('floor');$('#printers').scrollIntoView?.({behavior:'smooth',block:'start'});return;}
 if(button.dataset.homeRecords){e.preventDefault();e.stopImmediatePropagation();const kind=button.dataset.homeRecords,pid=button.dataset.homeRecordPrinter;if(!['jobs','history'].includes(kind)||!state.printers.some(p=>p.id===pid))return;switchView(kind);const selector=$('#'+kind+'-printer');selector.value=pid;selector.dispatchEvent(new Event('change',{bubbles:true}));return;}
 if(button.hasAttribute('data-home-brand')){e.preventDefault();switchView('dashboard');}
},true);

function renderGcodeWall(){
 const grid=$('#gcode-grid');if(!grid)return;
 if(view!=='gcodes'){updateLiveMarkup(grid,'');return;}
 updateLiveMarkup(grid,state.printers.map(p=>`<article class="gcode-wall-card" id="gcode-card-${esc(p.id)}" data-gcode-card="${esc(p.id)}"><h2>${esc(p.name)}</h2>${modelPanel(p)}</article>`).join('')||'<p class="muted">Agrega una impresora desde Inicio para ver su G-code.</p>');
}
function standbyHeadView(printer,model,progress,raw,now){
 const xyz=raw?.position,stamp=raw?.positionObservedAt;
 if(printer?.protocol!=='creality'||model.scene?.physicalHeads!==1||!progress.playback?.hideHead||progress.playback.demo||!raw?.ok||!Number.isFinite(stamp)||now<stamp||now-stamp>6000||!Array.isArray(xyz)||xyz.length!==3||!xyz.every(Number.isFinite))return progress;
 return {...progress,playback:{...progress.playback,hideHead:false,pose:{x:xyz[0],y:xyz[1],z:xyz[2],tool:0,extruding:false,measured:true}},label:progress.label+' · Cabezal en espera: última posición reportada'};
}

// UI-only wait notice: reads existing clock state; never anchors or advances it.
function layerWaitVisible(task,progress,raw){
 if(!task?.model||progress?.playback?.demo||raw?.status!=='printing')return false;
 const c=task.commandClock;if(task.multiheadRecovery?.hold&&task.multiheadRecovery.key===c?.key&&task.multiheadRecovery.hold.layer===raw.layer)return true;if(c?.running===true)return false;
 const hot=(raw.thermals||[]).filter(v=>/cabezal|nozzle|extrud/i.test(v.name||'')&&v.target>=170),reheating=hot.length>0&&hot.every(v=>Number.isFinite(v.actual)&&v.actual<v.target-10);
 if(c?.waiting===true&&c.reason==='observed-preparation'&&raw.layer>=1&&raw.elapsed>0&&!reheating)return true;
 return task.startupClock?.waitingJoin===true||c?.waiting===true&&!c.prepared&&['waiting-boundary','interrupted','waiting-confirmed-layer-boundary'].includes(c.reason)||c?.reason==='waiting-confirmed-layer-boundary'||/esperando el siguiente cambio de capa|límite de capa observado/.test(progress?.label||'')&&progress?.playback?.hideHead===true;
}
function synchronizationNotice(task,progress,raw){
 const c=task?.commandClock;if(!task?.model||progress?.playback?.demo||raw?.status!=='printing')return null;
 if(c?.reason==='waiting-native-head-change')return 'Esperando confirmación del siguiente cambio de cabezal · recorrido conservado';
 if(task.layerValidation?.counterConflict&&task.thermalExecution?.phaseUnconfirmed||c?.reason==='waiting-confirmed-layer-boundary'&&task.headAssignment?.phase==='contradictory-evidence')return 'Sincronización pendiente: datos de capa o cabezal contradictorios';
 if(layerWaitVisible(task,progress,raw))return 'La animación se reanudará en el siguiente cambio de capa';return null;
}
function updateLayerWaitNotice(panel,task,progress,raw){
 const notice=panel.querySelector('.model-layer-wait');if(!notice)return;const text=synchronizationNotice(task,progress,raw);notice.hidden=!text;
 if(text)notice.textContent=typeof I18n!=='undefined'?I18n.t(text):text;
}
// Enlarge the same live canvas, without a second viewer or playback clock.
let enlargedModelPanel=null;
function restoreModelPanel(){if(!enlargedModelPanel)return;const panel=enlargedModelPanel;panel.classList.remove('model-expanded');panel.querySelector('.model-restore').hidden=true;enlargedModelPanel=null;document.body.classList.remove('model-expanded-open');resizeModelCanvas(panel);paintModel(panel.dataset.modelPanel);panel.querySelector('.model-enlarge')?.focus();}
function enlargeModelPanel(panel){if(!panel)return;if(enlargedModelPanel===panel)return;restoreModelPanel();enlargedModelPanel=panel;panel.classList.add('model-expanded');panel.querySelector('.model-restore').hidden=false;document.body.classList.add('model-expanded-open');resizeModelCanvas(panel);paintModel(panel.dataset.modelPanel);panel.querySelector('.model-restore').focus();}
if(typeof document!=='undefined'){
 let press=null;
 document.addEventListener('pointerdown',e=>{if(e.target.matches('.model-surface canvas'))press={canvas:e.target,x:e.clientX,y:e.clientY};});
 document.addEventListener('pointerup',e=>{const p=press;press=null;if(p&&p.canvas===e.target&&Math.hypot(e.clientX-p.x,e.clientY-p.y)<5)enlargeModelPanel(e.target.closest('[data-model-panel]'));});
 document.addEventListener('click',e=>{if(e.target.closest('.model-restore'))restoreModelPanel();else if(e.target.closest('.model-enlarge'))enlargeModelPanel(e.target.closest('[data-model-panel]'));});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&enlargedModelPanel){restoreModelPanel();e.preventDefault();}});
 if(typeof MutationObserver!=='undefined')new MutationObserver(()=>{if(enlargedModelPanel&&!enlargedModelPanel.isConnected)restoreModelPanel();}).observe(document.body,{childList:true,subtree:true});
}

// Shared diagnostics workspace. No connector, inference or playback state is owned here.
let diagnosticPrinter=null;
function diagnosticTarget(pid,section){
 const root=document.getElementById('diagnostics-content');
 if(!root)return null;
 const card=[...root.children].find(n=>n.dataset.diagnosticPrinter===pid);
 return card?.querySelector('[data-diagnostic-section="'+section+'"]')||null;
}
function renderDiagnostics(){
 const root=$('#diagnostics-content'),select=$('#diagnostics-printer');if(!root||!select)return;
 const printers=state.printers||[],ids=new Set(printers.map(p=>p.id));
 if(!ids.has(diagnosticPrinter))diagnosticPrinter=printers[0]?.id||null;
 const signature=JSON.stringify(printers.map(p=>[p.id,p.name]));
 if(select.dataset.signature!==signature){select.replaceChildren();for(const p of printers){const o=document.createElement('option');o.value=p.id;o.textContent=p.name;o.dataset.noTranslate='';select.append(o);}select.dataset.signature=signature;}
 select.value=diagnosticPrinter||'';select.disabled=!printers.length;
 for(const card of [...root.children])if(!ids.has(card.dataset.diagnosticPrinter))card.remove();
 for(const p of printers){
  let card=[...root.children].find(n=>n.dataset.diagnosticPrinter===p.id);
  if(!card){card=document.createElement('article');card.className='diagnostic-machine';card.dataset.diagnosticPrinter=p.id;
   card.innerHTML='<h2 data-diagnostic-name data-no-translate></h2>'+['overview','exports','protocol','file','simulation','supervisor','camera','inspection','checks','coverage'].map(s=>'<section class="diagnostic-section" data-diagnostic-section="'+s+'"></section>').join('');root.append(card);}
  card.hidden=p.id!==diagnosticPrinter;card.querySelector('[data-diagnostic-name]').textContent=p.name;
  const profile=machineRuntimeProfile(p),r=state.readings?.[p.id];
  updateLiveMarkup(diagnosticTarget(p.id,'overview'),'<h3>Estado de comunicación</h3><p>'+esc(r?.error||state.connectorHealth?.[p.id]?.message||(reading(p.id)?'Respuesta reciente recibida':'Sin lectura reciente'))+'</p><p>'+esc(p.model||p.brand||p.protocol)+'</p><button class="small-btn" data-test="'+esc(p.id)+'" '+(state.mode!=='local'||!p.ip?'disabled':'')+'>Probar conexión</button>'+ (cameras.get(p.id)?.el?.querySelector('.camera-message')?.textContent?'<p>'+esc(cameras.get(p.id).el.querySelector('.camera-message').textContent)+'</p>':''));
  const protocol=diagnosticTarget(p.id,'protocol'),open=protocol.querySelector('details')?.open;updateLiveMarkup(protocol,fleetProtocolStatus(p).replace('<details ',open?'<details open ':'<details '));
  const exports=diagnosticTarget(p.id,'exports');if(!exports.querySelector('[data-telemetry]')){const b=document.createElement('button');b.className='small-btn';b.setAttribute('data-telemetry',p.id);b.textContent='Exportar lectura';b.disabled=state.mode!=='local';exports.append(b);}
  const file=diagnosticTarget(p.id,'file');updateLiveMarkup(file,'<h3>Archivo y captura</h3><p>'+esc(models.get(p.id)?.diagnosticLabel||'')+'</p><p>'+esc(state.modelImport?.[p.id]?.message||'Esperando archivo del trabajo activo')+'</p>'+(p.protocol==='flashforge'?'<button class="small-btn" data-open-capture="'+esc(p.id)+'">Diagnóstico del envío automático</button><button class="small-btn" data-lan-reception="'+esc(p.id)+'">Recepción LAN</button>':'')+'<button class="small-btn" data-viewer="'+esc(p.id)+'">Abrir vista</button><button class="small-btn" data-model-demo="'+esc(p.id)+'">▶ Demo / volver al seguimiento</button>');
  const coverage=diagnosticTarget(p.id,'coverage'),template=document.createElement('template');template.innerHTML=visionNote(p);const detail=template.content.querySelector('.vision-coverage');updateLiveMarkup(coverage,profile.cameraAvailable&&detail?detail.outerHTML:'');
  const cameraTools=diagnosticTarget(p.id,'camera');if(profile.cameraAvailable&&!cameraTools.querySelector('[data-vision-zones]')){const b=document.createElement('button');b.className='small-btn';b.setAttribute('data-vision-zones',p.id);b.textContent='Excluir zonas IA';cameraTools.append(b);}
  for(const key of ['camera','inspection','checks','coverage'])diagnosticTarget(p.id,key).hidden=!profile.cameraAvailable;
 }
 if(!printers.length){let empty=root.querySelector('.diagnostic-empty');if(!empty){empty=document.createElement('p');empty.className='diagnostic-empty';empty.textContent='Agrega una impresora desde Inicio para ver sus herramientas de diagnóstico.';root.append(empty);}}
 creatorReadingTools();
}
document.addEventListener('change',event=>{if(event.target.id==='diagnostics-printer'){diagnosticPrinter=event.target.value;renderDiagnostics();renderCreatorInspection();renderCreatorChecks();renderToolChangeSettings();renderSupervisor();}});
function operationalVisionNote(p){
 const v=state.vision?.[p.id];let html=visionNote(p).replace(/<details class="vision-coverage"[\s\S]*?<\/details>/,'');


 if(v?.status==='limited'&&v?.neuralAnalysis?.status==='monitoring')html=html.replace('Vigilancia pendiente','Vigilancia parcial · comparación principal pendiente');
 return html;
}
function machineActionNotice(p){
 const calibration=p.layerCameraCalibration;let text='',action='';
 if(state.fleetProtocolAssets?.ok===false){text='Se requiere reinstalar para reparar los archivos del monitor.';action='diagnostics';}
 else if(state.readings?.[p.id]?.error){text='No se pudo obtener una lectura reciente de esta impresora.';action='diagnostics';}
 else if(p.visionEnabled!==false&&machineHasCamera(p)&&!calibration){text='Completa la calibración de cama y cámara para activar la comparación visual.';action='calibration';}
 else if(p.visionEnabled!==false&&machineHasCamera(p)&&(!calibration.metricHeight||calibration.projective==null||calibration.projectionValidation!=='manual-overlay-xyz-v1')){text='La calibración guardada está incompleta. Revisa la proyección de cama y cámara.';action='calibration';}
 else if(p.visionSetupPending){text='Completa la configuración de vigilancia visual.';action='diagnostics';}
 if(!text)return '';
 return '<div class="machine-action-notice" role="status"><span>'+esc(text)+'</span><button class="small-btn" '+(action==='calibration'?'data-camera-calibration':'data-open-machine-diagnostics')+'="'+esc(p.id)+'">'+(action==='calibration'?'Configurar cama / cámara':'Revisar diagnóstico')+'</button></div>';
}
document.addEventListener('click',event=>{const b=event.target.closest('[data-open-machine-diagnostics]');if(b){diagnosticPrinter=b.dataset.openMachineDiagnostics;switchView('diagnostics');}});
function modelActivity(pid){
 const task=models.get(pid),raw=reading(pid),imported=state.modelImport?.[pid];
 if(task?.model&&!modelBlocked(pid))return null;
 if(task?.error)return {title:'No se pudo preparar el G-code',detail:task.error,error:true};
 if(task?.loading){const phase=task.parseProgress?.phase||'queued',labels={queued:'Esperando turno para procesar el archivo',parsing:'Leyendo movimientos del G-code',timing:'Calculando tiempos de movimientos',groups:'Preparando secuencia de movimientos','phase-plan':'Identificando preparación, purga e impresión','compact-retry':'Preparando almacenamiento para un archivo grande',downloading:'Descargando el G-code de la impresora',packing:'Preparando el modelo para el visor',junctions:'Calculando transiciones de velocidad','lookahead-backward':'Revisando frenado de movimientos','lookahead-forward':'Revisando aceleración de movimientos',cached:'Recuperando el modelo ya procesado'};
  const progress=task.parseProgress||{},detail=Number.isFinite(progress.line)?'Líneas revisadas: '+progress.line:Number.isFinite(progress.current)&&Number.isFinite(progress.total)&&progress.total>0?progress.current+' / '+progress.total:'';
  return {title:labels[phase]||'Preparando el G-code',detail,active:true};}
 if(!['printing','paused','heating'].includes(raw?.status))return {title:'Sin impresión activa',detail:''};
 const file=state.supervisor?.[pid]?.resilience?.file,run=(state.runs||[]).find(v=>v.printer===pid&&!v.finished),same=!!file&&!!run&&file.job===run.id;
 if(same&&file.phase==='recovering')return {title:'Buscando el G-code de esta impresión…',detail:'Recuperación automática en curso',active:true};
 if(same&&file.phase==='queued')return {title:'Esperando turno para recuperar el G-code…',detail:'La solicitud está en la cola de recuperación',active:true};
 const failed=!!imported&&imported.ok===false&&(!run||imported.job===run.id)||same&&['evidence-required','retry-scheduled','download-unavailable'].includes(file.phase);
 if(failed){const reason=(file?.diagnosis||imported?.diagnosis||{}).reason,causes={'no-compatible-candidate':'No se encontró una copia compatible con el modelo y las capas del trabajo actual.','no-candidates':'No se encontró el archivo del trabajo actual.','thumbnail-mismatch':'El archivo encontrado no coincide con la vista previa de la impresora.','ambiguous-toolpaths':'Se encontraron varios recorridos distintos; no se puede elegir uno con seguridad.','native-preview-unavailable':'La impresora no proporcionó una vista previa válida para verificar el archivo.','scan-budget':'La búsqueda conserva el avance y continuará con los archivos pendientes.','sources-changing':'Hay archivos cambiando o inaccesibles; se volverán a verificar.'};let detail=causes[reason]||'La recuperación no pudo verificar el archivo del trabajo actual.';const diagnosis=file?.diagnosis||imported?.diagnosis||{};if(reason==='scan-budget'&&Number.isFinite(diagnosis.checkedSources)&&Number.isFinite(diagnosis.scanTotalSources))detail+=' · '+(typeof I18n!=='undefined'?I18n.t('Archivos revisados: {checked} / {total}').replace('{checked}',diagnosis.checkedSources).replace('{total}',diagnosis.scanTotalSources):'Archivos revisados: '+diagnosis.checkedSources+' / '+diagnosis.scanTotalSources);if(same&&Number.isFinite(file.nextRetryAt)&&file.nextRetryAt>Date.now()-serverOffset)detail+=' · '+(typeof I18n!=='undefined'?I18n.t('Próximo reintento en {seconds} segundos').replace('{seconds}',Math.ceil((file.nextRetryAt-(Date.now()-serverOffset))/1000)):'Próximo reintento en '+Math.ceil((file.nextRetryAt-(Date.now()-serverOffset))/1000)+' segundos');return {title:'No se pudo cargar el G-code',detail,error:true};}
 if(state.models?.[pid]?.activeBinding===true)return {title:'G-code recibido. Preparando el visor…',detail:'',active:true};
 return {title:'G-code no disponible para el trabajo actual',detail:'Esperando el estado de recuperación; todavía no hay un archivo vinculado.'};
}
function updateModelActivity(panel,pid){
 const box=panel.querySelector('.model-empty'),activity=modelActivity(pid);if(!box)return;
 box.hidden=!activity;if(!activity)return;
 box.querySelector('strong').textContent=activity.title;box.querySelector('p').textContent=activity.detail;box.classList.toggle('model-activity-error',!!activity.error);box.classList.toggle('gcode-state-active',!!activity.active&&!activity.error);box.setAttribute('role',activity.error?'alert':'status');
}
function resizeModelCanvas(panel){
 const canvas=panel.querySelector('.model-surface canvas');if(!canvas)return;
 const expanded=panel.classList.contains('model-expanded');let w=700,h=380;
 if(expanded){const rect=canvas.parentElement.getBoundingClientRect();w=Math.max(320,Math.round(rect.width));h=Math.max(280,Math.round(rect.height));}
 if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;delete canvas._geometryCache;const task=models.get(panel.dataset.modelPanel);if(task)delete task.paintKey;}
}
if(typeof window!=='undefined')window.addEventListener('resize',()=>{if(enlargedModelPanel){resizeModelCanvas(enlargedModelPanel);paintModel(enlargedModelPanel.dataset.modelPanel);}});

function operationalModelStatus(task,progress,raw){
 const source=progress?.playback?.observationSource==='reported-commanded-gcode'?(progress.playback.commandedBufferedSeconds>0?' · reproducción suavizada con retraso visual · no es posición física en tiempo real':' · posiciones programadas; pueden adelantarse al movimiento físico'):'';
 if(task?.startupPlayback?.held&&task.startupPlayback.reason==='logical-tool-unconfirmed'&&!source)return 'Reproducción retenida: falta una referencia G-code comparable · cabezal físico sin confirmar';
 if(progress?.playback?.assignmentPending&&(!source||progress.playback.commandedReferenceFresh!==false&&!progress.playback.hideHead))return 'Simulación estimada · capa '+progress.count+' / '+task.model.layers.length+' · cabezal físico sin confirmar'+source;
 if(layerWaitVisible(task,progress,raw))return 'Esperando el siguiente cambio de capa';
 if(progress?.playback?.demo)return 'Demostración local · sin sincronizar';
 if(raw?.status==='paused')return 'Impresión en pausa';
 if(raw?.status==='heating'||task.commandClock?.prepared&&!task.commandClock?.running)return 'Preparación de la impresora';
 if(source&&progress.playback.commandedReferenceFresh===false)return 'Referencia programada no disponible · último avance estimado conservado';
 if(source&&progress.playback.hideHead)return 'Esperando dos referencias G-code coherentes · sin anclaje de reproducción';
 return 'Simulación estimada · capa '+progress.count+' / '+task.model.layers.length+source;
}

//4.1 presentation-only progress. The approved V4.0 model, clock and painters
// are neither called nor changed here. Read native readings, never simulator time.
function gcodeProgressData(raw,now){
 const integer=v=>Number.isInteger(v)&&v>=0;
 if(!raw||raw.ok!==true||!Number.isFinite(raw.timestamp)||!Number.isFinite(now))return {source:'unavailable',percent:null,layer:null,layers:null,label:'Sin datos de avance'};
 if(now<raw.timestamp||now-raw.timestamp>=30000)return {source:'unavailable',percent:null,layer:null,layers:null,label:'Lectura desactualizada'};
 const validLayers=integer(raw.layer)&&Number.isInteger(raw.layers)&&raw.layers>0&&raw.layer<=raw.layers;
 const base={layer:validLayers?raw.layer:null,layers:validLayers?raw.layers:null};
 if(Number.isFinite(raw.progress)&&raw.progress>=0&&raw.progress<=100)return {...base,source:'reported',percent:raw.progress,label:'Avance reportado por la impresora'};
 if(validLayers)return {...base,source:'estimated',percent:raw.layer/raw.layers*100,label:'Avance estimado por capas'};
 return {...base,source:'unavailable',percent:null,label:'Sin datos de avance'};
}
function createGcodeProgress(){
 const box=document.createElement('section');box.className='gcode-progress';
 box.innerHTML='<div class="gcode-progress-head"><span class="gcode-progress-source"></span><strong class="gcode-progress-value"></strong></div><div class="gcode-progress-track" role="progressbar" aria-valuemin="0" aria-valuemax="100"><span class="gcode-progress-fill"></span></div><div class="gcode-progress-layer"><span class="gcode-progress-layer-title"></span><span class="gcode-progress-layer-value"></span></div>';
 return box;
}
function updateGcodeProgress(box,pid){
 const language=typeof I18n!=='undefined'?I18n.language:'es',t=s=>typeof I18n!=='undefined'?I18n.t(s):s;
 const raw=typeof state!=='undefined'?state.readings?.[pid]:null,offset=typeof serverOffset==='number'?serverOffset:0,data=gcodeProgressData(raw,Date.now()-offset);
 const signature=JSON.stringify([pid,language,data]);if(box._progressSignature===signature)return;box._progressSignature=signature;box.dataset.source=data.source;
 box.querySelector('.gcode-progress-source').textContent=t(data.label);
 box.querySelector('.gcode-progress-value').textContent=data.percent===null?'—':new Intl.NumberFormat(language,{maximumFractionDigits:1}).format(data.percent)+' %';
 box.querySelector('.gcode-progress-layer-title').textContent=t('Capa');box.querySelector('.gcode-progress-layer-value').textContent=data.layer===null?'—':data.layer+' / '+data.layers;
 const track=box.querySelector('.gcode-progress-track');track.setAttribute('aria-label',t(data.label));
 if(data.percent===null)track.removeAttribute('aria-valuenow');else track.setAttribute('aria-valuenow',String(data.percent));
 box.style.setProperty('--gcode-progress',(data.percent??0)+'%');
}
function renderGcodeProgress(){
 for(const panel of document.querySelectorAll('[data-model-panel]')){
  let box=panel.querySelector('.gcode-progress');if(!box){box=createGcodeProgress();const head=panel.querySelector('.model-top');if(!head)continue;head.after(box);}
  updateGcodeProgress(box,panel.dataset.modelPanel);
 }
 const dialog=document.getElementById('viewer-dialog');
 if(dialog?.open&&typeof viewerPrinter!=='undefined'&&viewerPrinter){
  let box=dialog.querySelector('.gcode-progress');if(!box){box=createGcodeProgress();dialog.querySelector('#gcode-canvas').before(box);}
  updateGcodeProgress(box,viewerPrinter);
 }
}
if(typeof window!=='undefined'&&typeof window.requestAnimationFrame==='function'){
 let pending=false;
 const schedule=()=>{if(pending)return;pending=true;window.requestAnimationFrame(()=>{pending=false;renderGcodeProgress();});};
 const start=()=>{schedule();new MutationObserver(schedule).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['open','hidden']});setInterval(schedule,1000);};
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start,{once:true});else start();
}
