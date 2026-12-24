/* 050: pantalla de seguimiento de la impresión (Monitor › impresora), para todas las impresoras.
   - La animación del G-code ocupa todo el ancho de la tarjeta; «Actividad en tiempo real» pasa debajo, en columnas,
     en el espacio que antes quedaba vacío.
   - El texto de la pantalla dibujada de la impresora (estado, avance, capa) se repite en un recuadro legible junto a ella.
   Se carga dentro del Monitor sin modificar monitor_core (solo estilos y un envoltorio de MachineScreen.draw). */
(function(){
 'use strict';
 if(window.ImaquinaSeguimiento)return;
 const css=`
@media(min-width:701px){
 .station-visual>.visual-stage>.model-panel.has-machine-activity:not(.model-expanded){overflow:visible;min-height:auto!important;flex:1 0 auto!important}
 .station-visual .model-panel:not(.model-expanded)>.machine-activity-layout{display:flex!important;flex-direction:column;flex:1 1 auto;min-height:0;gap:12px}
 .station-visual .model-panel:not(.model-expanded)>.machine-activity-layout>.model-surface{flex:1 1 auto;min-height:clamp(420px,58vh,720px);position:relative}
 .station-visual .model-panel:not(.model-expanded)>.machine-activity-layout>.model-surface>canvas{position:absolute;inset:0;width:100%;height:100%!important;max-height:none!important;object-fit:contain}
 .station-visual .model-panel:not(.model-expanded) .machine-activity-panel{max-height:none;overflow:visible;display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));column-gap:28px;row-gap:4px;align-items:start}
 .station-visual .model-panel:not(.model-expanded) .machine-activity-panel>h3,.station-visual .model-panel:not(.model-expanded) .machine-activity-panel>p{grid-column:1/-1}
 .station-visual .model-panel:not(.model-expanded) .machine-activity-panel>p.machine-activity-state{margin-bottom:6px}
 .station-visual .model-panel:not(.model-expanded) .machine-activity-panel section{margin-top:6px}
 /* 056 (render D aprobado): sin «Actividad en tiempo real» ni la línea «Simulación estimada» debajo de la animación;
    esos datos ya están en la columna derecha. La animación ocupa todo el espacio de la tarjeta. */
 .station-visual .model-panel.has-machine-activity:not(.model-expanded) .machine-activity-panel{display:none!important}
 .station-visual .model-panel.has-machine-activity:not(.model-expanded)>.model-status{display:none!important}
 .station-visual .model-panel.has-machine-activity:not(.model-expanded)>.machine-activity-layout>.model-surface{min-height:clamp(560px,78vh,980px)}
}`;
 function styles(){if(document.getElementById('imaquina-seguimiento'))return;const s=document.createElement('style');s.id='imaquina-seguimiento';s.textContent=css;document.head.append(s)}
 // Recuadro legible con lo que dice la pantalla de la impresora (que dibujada mide unos pocos píxeles).
 // 059: la pantalla dibujada decía «Estado no reportado / Proceso no reportado». Se pinta encima lo que la impresora
 // hace ahora (misma lectura que la barra en vivo); los mensajes propios de la máquina no se tocan.
 const UNK=['Estado no reportado','State not reported','État non signalé'],PROC=['Proceso no reportado','Process not reported','Processus non signalé'];
 function paintScreen(canvas,q,d){if(!q||q.length!==4)return;const ctx=canvas.getContext('2d'),W=240,H=120;ctx.save();ctx.beginPath();q.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.clip();
  ctx.transform((q[1][0]-q[0][0])/W,(q[1][1]-q[0][1])/W,(q[3][0]-q[0][0])/H,(q[3][1]-q[0][1])/H,q[0][0],q[0][1]);ctx.fillStyle='#061821';ctx.fillRect(0,0,W,H);ctx.textBaseline='top';
  const put=(t,f,c,y)=>{if(!t)return;ctx.font=f;ctx.fillStyle=c;let s=t;while(s.length>1&&ctx.measureText(s).width>W-24)s=s.slice(0,-1);ctx.fillText(s===t?t:s.slice(0,-1)+'…',12,y)};
  put(d.state,'bold 22px sans-serif','#70ecff',14);put(d.process,'17px sans-serif','#bed6e1',48);put(d.layer,'17px sans-serif','#e6f3f8',76);ctx.restore()}
 function honest(canvas,s){const id=canvas.closest?.('[data-model-panel]')?.dataset.modelPanel;if(!id||!s?.data)return;const d=s.data;if(!UNK.includes(d.state)&&!PROC.includes(d.process))return;
  let r=null;try{r=state.readings?.[id]}catch(e){}const st=barState(id,r),d2={...d};if(UNK.includes(d2.state))d2.state=st.title;if(PROC.includes(d2.process))d2.process=st.detail&&st.detail!==d2.state?st.detail:'';
  paintScreen(canvas,s.bounds,d2);s.data=d2}
 function label(canvas){
  const s=canvas._machineScreen;if(!s?.bounds||!s.data)return;try{honest(canvas,s)}catch(e){}
  const d=s.data,ctx=canvas.getContext('2d'),css=canvas.getBoundingClientRect().width||canvas.width,k=Math.max(.5,canvas.width/css);
  const lines=[[d.state+(d.progress?' · '+d.progress:''),'bold '+Math.round(15*k)+'px sans-serif',d.fresh?'#70ecff':'#e4c48b'],
   d.layer?[d.layer,Math.round(14*k)+'px sans-serif','#e6f3f8']:null,
   d.process&&d.process!==d.state?[d.process,Math.round(13*k)+'px sans-serif','#bed6e1']:null].filter(Boolean);
  const xs=s.bounds.map(p=>p[0]),ys=s.bounds.map(p=>p[1]),x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
  const pad=10*k,lh=22*k,maxW=260*k;ctx.save();
  let w=0;for(const [t,f] of lines){ctx.font=f;w=Math.max(w,ctx.measureText(t).width)}w=Math.min(maxW,w)+2*pad;const h=lines.length*lh+pad;
  const gap=18*k;let x,y=Math.max(4*k,Math.min(canvas.height-h-4*k,(y0+y1)/2-h/2)),ax,ay=(y0+y1)/2;
  if(x1+gap+w<=canvas.width-4*k){x=x1+gap;ax=x1}else if(x0-gap-w>=4*k){x=x0-gap-w;ax=x0}else{x=Math.max(4*k,Math.min(canvas.width-w-4*k,(x0+x1)/2-w/2));y=Math.min(canvas.height-h-4*k,y1+gap);ax=(x0+x1)/2;ay=y1}
  ctx.strokeStyle='rgba(112,236,255,.75)';ctx.lineWidth=Math.max(1,1.5*k);ctx.beginPath();ctx.moveTo(ax,ay);ctx.lineTo(x<ax?x+w:x,y+h/2);ctx.stroke();
  ctx.fillStyle='rgba(4,19,28,.92)';ctx.strokeStyle='rgba(112,236,255,.85)';ctx.beginPath();if(ctx.roundRect)ctx.roundRect(x,y,w,h,8*k);else ctx.rect(x,y,w,h);ctx.fill();ctx.stroke();
  ctx.textBaseline='middle';lines.forEach(([t,f,c],i)=>{ctx.font=f;ctx.fillStyle=c;let s2=t;while(s2.length>1&&ctx.measureText(s2).width>w-2*pad)s2=s2.slice(0,-1);ctx.fillText(s2===t?t:s2.slice(0,-1)+'…',x+pad,y+pad/2+lh*(i+.5))});
  ctx.restore();canvas._machineScreenLabel={x,y,w,h};
 }
 function wrap(){
  if(typeof MachineScreen==='undefined'||!MachineScreen.draw||MachineScreen.draw.imaquina050)return false;
  const original=MachineScreen.draw;
  const draw=function(canvas,model,zoom){const r=original.apply(this,arguments);try{if(canvas&&!canvas._buildingGeometry)label(canvas)}catch(e){}return r};
  draw.imaquina050=true;MachineScreen.draw=draw;return true;
 }
 styles();if(!wrap()){let n=0;const t=setInterval(()=>{if(wrap()||++n>40)clearInterval(t)},250)}
 // 056: «Slot reportado» salía «—» en impresoras que dicen qué cabezal está activo pero no por la vía que lee el
 // Monitor (p. ej. la U1: toolhead.extruder + estado de cada cabezal). Se deduce de esa misma lectura, sin pedir nada
 // nuevo a la impresora: primero lo que ya informa, luego el cabezal activo confirmado, luego el único cabezal activo.
 function reportedSlot(r){if(!r)return null;if(r.activeSlot||r.displaySlot)return r.activeSlot||r.displaySlot;if(!['printing','paused'].includes(r.status))return null;
  const n=r.u1Native||{},map=r.toolHeadMap||{},toSlot=t=>{const k=Object.keys(map).find(k=>map[k]===t);return (k!==undefined?Number(k):t)+1};
  if(Number.isInteger(n.activePhysical))return toSlot(n.activePhysical);
  const on=(n.headStates||[]).filter(h=>h.active===true&&h.parked===false);if(on.length===1&&Number.isInteger(on[0].index))return toSlot(on[0].index);
  if(Number.isInteger(r.activeTool))return toSlot(r.activeTool);return null}
 // 059: estado en vivo y slot estable, para todas las impresoras.
 // - El slot activo salía y desaparecía: el Monitor volvía a pintar «—» cada lectura y el relleno llegaba 0,8 s después, y la
 //   validación de los cuatro cabezales de la U1 se cae durante un cambio. Ahora se usa el cabezal que la impresora dice tener
 //   activo (toolhead.extruder) y un cambio de slot solo se acepta si se repite en dos lecturas. El relleno se hace al instante
 //   (MutationObserver), antes de que se vea el «—».
 // - «Proceso no reportado» y «La impresora no reporta un slot seleccionado» se sustituyen por lo que la máquina hace:
 //   en todas, calentando (con las temperaturas) / imprimiendo capa / en pausa / lista; en la U1, además, su propio estado
 //   (homing, nivelar, precalentar la cama, cargar filamento…), tomado de la consulta que el Monitor ya hace.
 const L=()=>{try{return (typeof I18n!=='undefined'&&I18n.language)||'es'}catch(e){return 'es'}};
 const TXT={
  es:{heat:'Calentando',print:'Imprimiendo capa {a}/{b}',printing:'Imprimiendo',paused:'En pausa',idle:'Lista para imprimir',done:'Impresión terminada',slot:'Slot {a} en uso',prep:'Preparando la impresión'},
  en:{heat:'Heating',print:'Printing layer {a}/{b}',printing:'Printing',paused:'Paused',idle:'Ready to print',done:'Print finished',slot:'Slot {a} in use',prep:'Preparing the print'},
  fr:{heat:'Chauffe',print:'Impression couche {a}/{b}',printing:'Impression',paused:'En pause',idle:'Prête à imprimer',done:'Impression terminée',slot:'Emplacement {a} utilisé',prep:'Préparation de l’impression'}};
 // Snapmaker U1 (klippy/extras/machine_state_manager.py de Snapmaker/u1-klipper): MachineMainState y ActionCode.
 const U1MAIN={2:['Calibrando el desfase XYZ','Calibrating XYZ offset','Calibration du décalage XYZ'],3:['Nivelando la cama','Leveling the bed','Nivellement du plateau'],4:['Calibrando el flujo','Calibrating flow','Calibration du débit'],5:['Calibrando vibraciones','Calibrating input shaper','Calibration des vibrations'],6:['Actualizando el firmware','Updating firmware','Mise à jour du firmware'],7:['Estado anormal','Abnormal state','État anormal'],8:['Ajustando los tornillos de la cama','Adjusting bed screws','Réglage des vis du plateau'],9:['Cargando filamento','Loading filament','Chargement du filament'],10:['Descargando filamento','Unloading filament','Déchargement du filament'],11:['Cargando filamento a mano','Loading filament manually','Chargement manuel du filament'],12:['Calibrando el punto de aparcado','Calibrating park point','Calibration du point de parcage'],13:['Calibrando el origen','Calibrating origin','Calibration de l’origine'],14:['Calibrando resonancias','Calibrating resonance','Calibration des résonances']};
 const U1ACT={1:['Haciendo homing','Homing','Prise d’origine'],2:['Detectando la placa','Detecting the plate','Détection du plateau'],3:['Precalentando la cámara','Preheating the chamber','Préchauffage de la chambre'],128:['Recuperando tras un corte de luz','Recovering after power loss','Reprise après coupure'],130:['Reanudando','Resuming','Reprise'],131:['Reponiendo filamento','Replenishing filament','Réapprovisionnement du filament'],132:['Comprobando el cambio de cabezal','Checking toolhead switch','Vérification du changement de tête'],133:['Alimentando filamento','Feeding filament','Alimentation du filament'],134:['Preextruyendo','Pre-extruding','Pré-extrusion'],135:['Descargando filamento','Unloading filament','Déchargement du filament'],136:['Detectando la cama','Detecting the bed','Détection du plateau'],200:['Limpiando la boquilla','Cleaning the nozzle','Nettoyage de la buse'],201:['Esperando a que enfríe la boquilla','Waiting for the nozzle to cool','Refroidissement de la buse'],256:['Nivelando la cama','Leveling the bed','Nivellement du plateau'],257:['Precalentando la cama','Preheating the bed','Préchauffage du plateau'],258:['Escaneando la cama','Scanning the bed','Analyse du plateau'],384:['Calibrando vibraciones','Calibrating input shaper','Calibration des vibrations'],512:['Volviendo al estado inicial','Resetting to initial state','Retour à l’état initial'],513:['Midiendo puntos de referencia','Probing reference points','Mesure des points de référence'],514:['Ajuste manual','Manual tuning','Réglage manuel'],515:['Verificando el ajuste','Verifying adjustment','Vérification du réglage'],576:['Cargando filamento','Loading filament','Chargement du filament'],640:['Descargando filamento','Unloading filament','Déchargement du filament'],704:['Cargando filamento a mano','Loading filament manually','Chargement manuel du filament'],768:['Calibrando el punto de aparcado','Calibrating park point','Calibration du point de parcage'],769:['Tomando el cabezal','Picking the toolhead','Prise de la tête'],770:['Aparcando el cabezal','Parking the toolhead','Parcage de la tête'],832:['Calibrando el origen','Calibrating origin','Calibration de l’origine'],896:['Calibrando resonancias','Calibrating resonance','Calibration des résonances']};
 for(let i=0;i<4;i++){U1ACT[192+i]=['Limpiando la boquilla T'+(i+1),'Cleaning nozzle T'+(i+1),'Nettoyage de la buse T'+(i+1)];U1ACT[196+i]=['Midiendo el desfase del cabezal T'+(i+1),'Measuring T'+(i+1)+' offset','Mesure du décalage T'+(i+1)];U1ACT[320+i]=['Calibrando el flujo T'+(i+1),'Calibrating T'+(i+1)+' flow','Calibration du débit T'+(i+1)]}
 let live={},liveAt=0;
 async function poll(){if(document.visibilityState==='hidden')return;try{const r=await fetch('/slicer-api/machine-live',{cache:'no-store'});if(r.ok){live=(await r.json()).machines||{};liveAt=Date.now()}}catch(e){}}
 setInterval(poll,2000);poll();
 const fresh=id=>{const v=live[id];return v&&Date.now()-liveAt<6000&&v.age<15?v:null};
 const fmt=(s,a,b)=>s.replace('{a}',a).replace('{b}',b);
 function heating(r){const t=(r?.thermals||[]).filter(v=>Number.isFinite(v.actual)&&Number.isFinite(v.target)&&v.target>40&&v.actual<v.target-3);
  return t.length?TXT[L()]?.heat+' '+t.slice(0,2).map(v=>String(v.name||'').slice(0,30)+' '+Math.round(v.actual)+'→'+Math.round(v.target)+' °C').join(' · '):''}
 function liveText(id,r){const lang=L(),k=lang==='en'?1:lang==='fr'?2:0,w=TXT[lang]||TXT.es,v=fresh(id);
  if(v){if(Number.isInteger(v.action)&&U1ACT[v.action])return U1ACT[v.action][k];if(Number.isInteger(v.main)&&U1MAIN[v.main])return U1MAIN[v.main][k]}
  const h=heating(r);if(h)return h;if(!r)return '';
  if(r.status==='paused')return w.paused;
  if(r.status==='printing'){if(Number.isInteger(r.layer)&&r.layer>0&&Number.isInteger(r.layers)&&r.layers>0)return fmt(w.print,r.layer,r.layers);return (r.progress>0)?w.printing:w.prep}
  if(['completed','complete'].includes(r.status))return w.done;
  if(['idle','ready','standby'].includes(r.status))return w.idle;return ''}
 function wrapPhase(){if(typeof MachinePhase==='undefined'||!MachinePhase.describe)return false;if(MachinePhase.describe.imaquina059)return true;
  const describe=MachinePhase.describe;
  MachinePhase.describe=function(r,o={}){const base=describe.apply(this,arguments);try{const id=o?.printer?.id,t=id?liveText(id,r):'';
   if(t){const v=id&&fresh(id),own=v&&((Number.isInteger(v.action)&&U1ACT[v.action])||(Number.isInteger(v.main)&&U1MAIN[v.main]));
    return {...base,detail:t,title:own&&r?.status==='printing'?t:base.title,source:base.source==='native-status'?'imaquina-live':base.source}}}catch(e){}return base};
  MachinePhase.describe.imaquina059=true;return true}
 if(!wrapPhase()){let n=0;const t=setInterval(()=>{if(wrapPhase()||++n>80)clearInterval(t)},250)}
 const sticky={};
 function stableSlot(id,r){const v=fresh(id),m=/^extruder(\d*)$/.exec(v?.extruder||'');let now=m?(m[1]?Number(m[1]):0)+1:reportedSlot(r);
  const s=sticky[id]||(sticky[id]={slot:null,cand:null,n:0,seen:''});
  const seen=(r?.timestamp||'')+'|'+(v?.at||'');if(seen===s.seen)return s.slot;s.seen=seen;  // una lectura nueva, no cada repintado
  if(!['printing','paused'].includes(r?.status)&&!m){s.slot=null;s.cand=null;return null}
  if(now&&now!==s.slot){if(s.cand===now)s.n++;else{s.cand=now;s.n=1}if(s.n>=2||s.slot==null){s.slot=now;s.cand=null;s.n=0}}else if(now===s.slot){s.cand=null;s.n=0}
  return s.slot}
 const NOTE=['La impresora no reporta un slot seleccionado.','The printer does not report a selected slot.','L’imprimante ne rapporte aucun emplacement sélectionné.'];
 let busy=false;
 function fix(){if(busy)return;busy=true;try{let all;try{all=state.readings}catch(e){return}if(!all)return;
  for(const box of document.querySelectorAll('[data-machine-data]')){const id=box.dataset.machineData,r=all[id],s=stableSlot(id,r);
   for(const dt of box.querySelectorAll('.station-metrics dt')){if(!['Slot reportado','Reported slot','Emplacement signalé'].includes(dt.textContent.trim()))continue;const dd=dt.nextElementSibling;const want=s?'Slot '+s:'—';if(dd&&dd.textContent.trim()!==want&&(dd.textContent.trim()==='—'||/^Slot \d+$/.test(dd.textContent.trim())))dd.textContent=want}
   for(const p of box.querySelectorAll('.slot-live-note')){const t=p.textContent.trim();if(!NOTE.some(n=>t.startsWith(n)))continue;if(s){const w=TXT[L()]||TXT.es;p.textContent=fmt(w.slot,s,'');p.hidden=false}else p.hidden=true}
   if(s)for(const chip of box.querySelectorAll('.material-rail .material-chip')){const on=chip.querySelector('b')?.textContent.trim()===String(s);if(on!==chip.classList.contains('reported-active'))chip.classList.toggle('reported-active',on)}}
 }finally{busy=false}}
 new MutationObserver(()=>fix()).observe(document.documentElement,{childList:true,subtree:true,characterData:true});
 setInterval(fix,800);

 // 059 (render O aprobado): barra con lo que hace la impresora ahora, encima de la animación, y el cambio
 // «Vista de máquina / Vista libre» en la vista normal (antes era un texto pequeño arriba, fácil de pasar por alto).
 // Usa la misma lectura del Monitor y, en la U1, su propio estado; el botón original del Monitor sigue haciendo el cambio.
 const BAR={
  es:{wait:'Esperando datos de la impresora',off:'Sin conexión con la impresora',steps:{home:'Homing',level:'Detectar y nivelar',bed:'Calentar cama',nozzle:'Calentar boquilla',print:'Imprimir'},bed:'cama',nozzle:'boquilla',layer:'capa {a}/{b}',machine:'Vista de máquina',free:'Vista libre',heatBed:'Calentando la cama',heatNozzle:'Calentando la boquilla'},
  en:{wait:'Waiting for printer data',off:'No connection to the printer',steps:{home:'Homing',level:'Detect and level',bed:'Heat bed',nozzle:'Heat nozzle',print:'Print'},bed:'bed',nozzle:'nozzle',layer:'layer {a}/{b}',machine:'Machine view',free:'Free view',heatBed:'Heating the bed',heatNozzle:'Heating the nozzle'},
  fr:{wait:'En attente des données de l’imprimante',off:'Pas de connexion avec l’imprimante',steps:{home:'Origine',level:'Détecter et niveler',bed:'Chauffer le plateau',nozzle:'Chauffer la buse',print:'Imprimer'},bed:'plateau',nozzle:'buse',layer:'couche {a}/{b}',machine:'Vue machine',free:'Vue libre',heatBed:'Chauffe du plateau',heatNozzle:'Chauffe de la buse'}};
 const isBed=n=>/cama|bed|plateau|heater_bed/i.test(String(n||'')),isChamber=n=>/c[aá]mara|chamber|chambre/i.test(String(n||''));
 const heats=r=>(r?.thermals||[]).filter(v=>Number.isFinite(v.actual)&&Number.isFinite(v.target)&&v.target>40&&!isChamber(v.name));
 function phase(id,r){const v=fresh(id),a=v?.action,m=v?.main;
  if(a===1||a===832)return 'home';
  if([2,136,256,258].includes(a)||m===3)return 'level';
  if(a===257)return 'bed';
  if((a>=192&&a<=201)||[132,133,134,769,770].includes(a))return 'nozzle';
  const cold=heats(r).filter(v=>v.actual<v.target-3);
  if(cold.some(v=>isBed(v.name)))return 'bed';if(cold.length)return 'nozzle';
  if(r?.status==='printing'&&Number(r.layer)>0)return 'print';
  return null}
 const reach={};
 function barState(id,r){const lang=L(),B=BAR[lang]||BAR.es,v=fresh(id),u1=!!v;
  if(!r)return {title:B.wait,tone:'idle',steps:[]};
  if(r.ok===false)return {title:B.off,tone:'err',steps:[]};
  const active=['printing','paused','pausing','heating','preparing','starting','busy','resuming'].includes(r.status)||!!(v&&(U1ACT[v.action]||U1MAIN[v.main]));
  const ph=phase(id,r),order=u1?['home','level','bed','nozzle','print']:['bed','nozzle','print'];
  let title=liveText(id,r)||'';
  if(/^(Calentando|Heating|Chauffe) /.test(title)&&ph)title=ph==='bed'?B.heatBed:B.heatNozzle;
  const temps=heats(r).map(v=>(isBed(v.name)?B.bed:B.nozzle+(/T?\d/.test(String(v.name))?' '+String(v.name).replace(/^.*?(T?\d+)\s*$/,'$1').replace(/^(\d)/,'T$1'):''))+' '+Math.round(v.actual)+' → '+Math.round(v.target)+' °C');
  const parts=[];if(ph&&ph!=='print'&&temps.length)parts.push(...temps.slice(0,3));
  if(r.status==='printing'&&Number(r.layer)>0&&Number(r.layers)>0&&!/\d+\/\d+/.test(title))parts.push(fmt(B.layer,r.layer,r.layers));
  if(Number.isFinite(r.progress)&&r.progress>0&&r.status==='printing')parts.push(Math.round(r.progress<=1?r.progress*100:r.progress)+' %');
  const s=reach[id]||(reach[id]={i:-1});if(!active){s.i=-1}else{const i=order.indexOf(ph);if(i>s.i)s.i=i}
  const steps=active?order.map((k,i)=>({k,label:B.steps[k],st:i<s.i?'ok':i===s.i?'now':''})):[];
  if(active&&s.i<0&&steps.length)steps[0].st='';
  const tone=r.status==='paused'||r.status==='pausing'?'pause':ph&&ph!=='print'?'heat':r.status==='printing'?'run':active?'heat':'idle';
  return {title:title||B.wait,detail:parts.join(' · '),steps,tone}}
 const barCss=`
.imq-live{position:absolute;left:12px;right:12px;top:10px;z-index:6;display:flex;align-items:center;gap:12px;flex-wrap:wrap;background:rgba(8,21,31,.9);border:1px solid rgba(60,207,142,.4);border-radius:12px;padding:8px 14px;box-shadow:0 10px 24px rgba(0,0,0,.5);pointer-events:none;font-family:inherit;color:#eef3f8}
.imq-live .dot{width:12px;height:12px;border-radius:50%;flex:none;background:#7b8794;box-shadow:0 0 0 5px rgba(123,135,148,.2)}
.imq-live[data-tone=heat] .dot{background:#e69c26;box-shadow:0 0 0 5px rgba(230,156,38,.22)}
.imq-live[data-tone=run] .dot{background:#3ccf8e;box-shadow:0 0 0 5px rgba(60,207,142,.22)}
.imq-live[data-tone=pause] .dot{background:#fde047;box-shadow:0 0 0 5px rgba(253,224,71,.2)}
.imq-live[data-tone=err]{border-color:rgba(255,120,120,.55)}.imq-live[data-tone=err] .dot{background:#ff7a7a;box-shadow:0 0 0 5px rgba(255,122,122,.2)}
.imq-live .txt{display:flex;flex-direction:column;min-width:0;flex:1 1 260px}
.imq-live .txt b{font-size:17px;line-height:1.2}.imq-live .txt small{font-size:12.5px;color:#b9c7d4}
.imq-live .steps{display:flex;gap:6px;flex-wrap:wrap}
.imq-live .steps span{white-space:nowrap;padding:4px 9px;border-radius:99px;background:#16222d;color:#9fb0c3;border:1px solid #2a3949;font-size:12px}
.imq-live .steps span.ok{color:#bff5dc;border-color:rgba(60,207,142,.55)}.imq-live .steps span.ok::before{content:'✓ '}
.imq-live .steps span.now{background:#e69c26;color:#1a1204;font-weight:700;border-color:#e69c26}
.imq-live[data-tone=run] .steps span.now{background:#3ccf8e;border-color:#3ccf8e;color:#06231a}
.imq-views{position:absolute;right:64px;bottom:12px;z-index:6;display:inline-flex;gap:4px;background:rgba(16,26,36,.92);border:1px solid #2a3949;border-radius:10px;padding:3px}
.imq-views button{all:unset;cursor:pointer;padding:7px 12px;border-radius:7px;font-size:13px;font-weight:600;color:#b9c7d4}
.imq-views button:hover{color:#fff}.imq-views button[aria-pressed=true]{background:#223142;color:#fff;box-shadow:0 2px 8px rgba(0,0,0,.4)}
.imq-views button:focus-visible{outline:2px solid #70ecff;outline-offset:1px}
[data-model-panel] .model-top [data-reference-style]{display:none!important}
[data-model-panel] .model-surface{position:relative}`;
 function barStyles(){if(document.getElementById('imaquina-seguimiento-059'))return;const s=document.createElement('style');s.id='imaquina-seguimiento-059';s.textContent=barCss;document.head.append(s)}
 const esc2=t=>String(t??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
 function presentation(){try{return typeof creatorPresentationMode!=='undefined'?creatorPresentationMode:null}catch(e){return null}}
 function bars(){let all;try{all=state.readings}catch(e){return}barStyles();const B=BAR[L()]||BAR.es,mode=presentation();
  for(const panel of document.querySelectorAll('[data-model-panel]')){const surf=panel.querySelector('.model-surface');if(!surf)continue;const id=panel.dataset.modelPanel;
   let el=surf.querySelector(':scope>.imq-live');if(!el){el=document.createElement('div');el.className='imq-live';el.setAttribute('role','status');el.setAttribute('aria-live','polite');surf.prepend(el)}
   const st=barState(id,all?.[id]),html=`<span class="dot"></span><span class="txt"><b>${esc2(st.title)}</b>${st.detail?`<small>${esc2(st.detail)}</small>`:''}</span>${st.steps.length?`<span class="steps">${st.steps.map(s=>`<span class="${s.st}">${esc2(s.label)}</span>`).join('')}</span>`:''}`;
   if(el._html!==html){el.innerHTML=html;el._html=html}if(el.dataset.tone!==st.tone)el.dataset.tone=st.tone;
   const orig=panel.querySelector('[data-reference-style]');let tg=surf.querySelector(':scope>.imq-views');
   if(!orig||!mode){if(tg)tg.remove();continue}
   if(!tg){tg=document.createElement('div');tg.className='imq-views';tg.setAttribute('role','group');tg.innerHTML='<button type="button" data-imq-view="machine"></button><button type="button" data-imq-view="orbit"></button>';surf.append(tg);
    tg.addEventListener('click',e=>{const b=e.target.closest('[data-imq-view]');if(!b||b.getAttribute('aria-pressed')==='true')return;const o=panel.querySelector('[data-reference-style]');if(o)o.click();setTimeout(bars,0)})}
   tg.setAttribute('aria-label',B.machine+' / '+B.free);
   for(const b of tg.querySelectorAll('[data-imq-view]')){const k=b.dataset.imqView,t=k==='machine'?B.machine:B.free,on=String(mode===k);if(b.textContent!==t)b.textContent=t;if(b.getAttribute('aria-pressed')!==on)b.setAttribute('aria-pressed',on)}}}
 setInterval(()=>{try{bars()}catch(e){}},1000);
 window.ImaquinaSeguimiento={label,wrap,reportedSlot,liveText,stableSlot,barState,bars,_live:()=>live,_setLive:v=>{live=v;liveAt=Date.now()}};
})();
