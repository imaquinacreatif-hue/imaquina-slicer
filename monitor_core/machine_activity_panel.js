/* Read-only activity beside every G-code canvas. No clocks, file loads,
   renderer replacements, printer commands or polling requests. */
'use strict';
const MachineActivityPanel=(()=>{
 const views=new WeakMap();
 const text={
  es:{title:'ACTIVIDAD EN TIEMPO REAL',state:'Situación de la máquina',observed:'Actividad observada',process:'Proceso / mensaje de la máquina',notice:'Observación del monitor',progress:'Avance',layerPending:'Capa {n} · total no reportado',temps:'Temperaturas · actual / objetivo',last:'Última lectura',fresh:'Lectura reciente',stale:'Sin datos recientes',none:'Sin lectura',missing:'La impresora no reporta el proceso exacto.',simulation:'Animación',waiting:'Esperando una referencia para sincronizar el recorrido; no es una pausa confirmada de la máquina.',material:'Cambio de material reportado',preview:'El archivo del visor no está vinculado al trabajo actual.'},
  en:{title:'LIVE PRINTER ACTIVITY',state:'Machine situation',observed:'Observed activity',process:'Machine process / message',notice:'Monitor observation',progress:'Progress',layerPending:'Layer {n} · total not reported',temps:'Temperatures · actual / target',last:'Last reading',fresh:'Recent reading',stale:'No recent data',none:'No reading',missing:'The printer does not report the exact process.',simulation:'Animation',waiting:'Waiting for a reference to synchronize the path; this is not a confirmed machine pause.',material:'Reported material change',preview:'The viewer file is not bound to the current job.'},
  fr:{title:'ACTIVITÉ EN DIRECT',state:'Situation de la machine',observed:'Activité observée',process:'Processus / message de la machine',notice:'Observation du moniteur',progress:'Progression',layerPending:'Couche {n} · total non signalé',temps:'Températures · actuelle / cible',last:'Dernière lecture',fresh:'Lecture récente',stale:'Aucune donnée récente',none:'Aucune lecture',missing:'L’imprimante ne signale pas le processus exact.',simulation:'Animation',waiting:'En attente d’une référence pour synchroniser le parcours ; aucune pause de la machine n’est confirmée.',material:'Changement de matériau signalé',preview:'Le fichier affiché n’est pas associé au travail actuel.'}
 };
 function words(){return text[typeof I18n==='undefined'?'es':I18n.language]||text.es;}
 const clean=v=>typeof v==='string'?v.replace(/[\u0000-\u001f\u007f]/g,' ').trim().slice(0,4000):'';
 function snapshot(id){
  const w=words(),data=MachineScreen.resolve(id),r=state.readings?.[id],p=state.printers?.find(v=>v.id===id),task=typeof models==='undefined'?null:models.get(id);
  let process=data.source==='unreported'?w.missing:data.process,observation=data.notice,processLabel=data.phase&&data.phase.source!=='native-status'&&data.source!=='native'?w.observed:w.process;
  const record=state.machineNotices?.[id],now=Date.now()-(typeof serverOffset==='number'?serverOffset:0),freshNotices=data.fresh&&Number.isFinite(record?.timestamp)&&now-record.timestamp>=-1000&&now-record.timestamp<=15000;
  if(freshNotices){const f=record.fields||{},d=r?.nativeNotices?.detail||{},error=f.webhooks&&['shutdown','error'].includes(f.webhooks.state)?f.webhooks.state_message:'',native=(record.events||[]).filter(v=>v.active&&v.source==='native'&&Number.isFinite(v.lastSeen)&&now-v.lastSeen>=-1000&&now-v.lastSeen<=15000).slice(-8).reverse().map(v=>v.message);
   const observed=(record.events||[]).filter(v=>v.active&&v.source==='inferred'&&Number.isFinite(v.lastSeen)&&now-v.lastSeen>=-1000&&now-v.lastSeen<=15000).slice(-4).reverse().map(v=>clean(v.message)).filter(Boolean);if(observed.length)observation=[...new Set(observed)].join('\n\n').slice(0,12000);
   const lines=[error,...native,f.display_status?.message,f.print_stats?.message,f.process,f.currentProcess,f.status_message,d.process,d.currentProcess,d.status_message].map(clean).filter(v=>v&&!/^(success|ok|ready|none|null)$/i.test(v));if(lines.length){process=[...new Set(lines)].join('\n\n').slice(0,12000);processLabel=w.process;}
  }
  if(data.fresh&&r?.slotChanging===true&&data.source==='unreported')process=w.material;
  const thermals=data.fresh?(r.thermals||[]).filter(v=>Number.isFinite(v.actual)&&Number.isFinite(v.target)&&!(v.actual===0&&v.target===0)).slice(0,16).map(v=>[clean(v.name),v.actual.toFixed(1)+' / '+v.target.toFixed(1)+' °C']):[];
  const stamp=Number.isFinite(r?.timestamp)?new Date(r.timestamp).toLocaleTimeString():w.none;
  const waiting=task?.commandClock?.waiting===true||['waiting-boundary','waiting-native-layer'].includes(task?.synchronizationHealth?.reason);
  return {name:clean(p?.name||p?.model||''),state:data.state,fresh:data.fresh,connection:data.fresh?w.fresh:r?w.stale:w.none,process:data.fresh?process:data.state,processLabel,notice:data.fresh?observation:'',progress:data.progress||'—',layer:data.layer||(data.fresh&&Number.isInteger(r.layer)&&r.layer>=0?w.layerPending.replace('{n}',String(r.layer)):'—'),thermals,stamp,simulation:waiting?(data.phase?.preparing?data.phase.wait:w.waiting):''};
 }
 function element(tag,cls,value){const e=document.createElement(tag);if(cls)e.className=cls;if(value)e.textContent=value;return e;}
 function put(node,value){if(node.textContent!==value)node.textContent=value;}
 function mount(root,stage){
  const previous=views.get(root);if(previous&&previous.layout.parentElement===root)return previous;
  const layout=element('div','machine-activity-layout'),aside=element('aside','machine-activity-panel');aside.setAttribute('aria-label',words().title);
  root.insertBefore(layout,stage);layout.appendChild(stage);layout.appendChild(aside);root.classList.add('has-machine-activity');
  const title=element('h3','machine-activity-title'),name=element('p','machine-activity-name'),connection=element('p','machine-activity-connection');aside.appendChild(title);aside.appendChild(name);aside.appendChild(connection);
  const label=element('p','machine-activity-label'),status=element('p','machine-activity-state');status.setAttribute('aria-live','polite');aside.appendChild(label);aside.appendChild(status);
  function section(cls){const box=element('section',cls),heading=element('h4'),body=element('p');box.appendChild(heading);box.appendChild(body);aside.appendChild(box);return {box,heading,body};}
  const progress=section('machine-activity-progress'),process=section('machine-activity-process'),notice=section('machine-activity-notice'),simulation=section('machine-activity-simulation'),temps=element('section','machine-activity-temperatures'),tempHeading=element('h4'),tempRows=element('div');temps.appendChild(tempHeading);temps.appendChild(tempRows);aside.appendChild(temps);
  const last=element('p','machine-activity-last');aside.appendChild(last);const v={layout,aside,title,name,connection,label,status,progress,process,notice,simulation,temps,tempHeading,tempRows,last,signature:null,tempNodes:[]};views.set(root,v);return v;
 }
 function update(root,id,stage){
  const v=mount(root,stage),data=snapshot(id),w=words(),key=JSON.stringify([w,data]);if(v.signature===key)return;const savedScroll=v.aside.dataset.printer===id?v.aside.scrollTop:0;v.signature=key;v.aside.dataset.printer=id;v.aside.dataset.fresh=String(data.fresh);
  put(v.title,w.title);put(v.name,data.name);v.name.hidden=!data.name;put(v.connection,data.connection);put(v.label,w.state);put(v.status,data.state);
  put(v.progress.heading,w.progress);put(v.progress.body,data.progress+' · '+data.layer);put(v.process.heading,data.processLabel);put(v.process.body,data.process);
  put(v.notice.heading,w.notice);put(v.notice.body,data.notice);v.notice.box.hidden=!data.notice;
  put(v.simulation.heading,w.simulation);put(v.simulation.body,data.simulation);v.simulation.box.hidden=!data.simulation;
  put(v.tempHeading,w.temps);
  // Keep existing rows/text nodes while temperatures change. Removing all rows
  // momentarily shrinks the scroll range and makes browsers clamp scrollTop.
  while(v.tempNodes.length<data.thermals.length){const row=element('p','machine-activity-temperature'),name=element('span'),reading=element('strong');row.appendChild(name);row.appendChild(reading);v.tempRows.appendChild(row);v.tempNodes.push({row,name,reading});}
  for(let i=0;i<v.tempNodes.length;i++){const item=v.tempNodes[i],pair=data.thermals[i];item.row.hidden=!pair;if(pair){put(item.name,pair[0]);put(item.reading,pair[1]);}else{put(item.name,'');put(item.reading,'—');}}
  v.temps.hidden=!data.thermals.length;
  put(v.last,w.last+': '+data.stamp);
  if(Number.isFinite(savedScroll)&&v.aside.scrollTop!==savedScroll)v.aside.scrollTop=savedScroll;
 }
 function refresh(){
  if(typeof state==='undefined'||typeof MachineScreen==='undefined')return;
  for(const root of document.querySelectorAll('[data-model-panel]')){const stage=root.querySelector('.model-surface');if(stage)update(root,root.dataset.modelPanel,stage);}
  const dialog=document.getElementById('viewer-dialog'),canvas=document.getElementById('gcode-canvas');
  if(dialog?.open&&canvas&&typeof viewerPrinter!=='undefined'&&viewerPrinter){let stage=dialog.querySelector('.machine-activity-viewer-stage');if(!stage){stage=element('div','machine-activity-viewer-stage');canvas.parentElement.insertBefore(stage,canvas);stage.appendChild(canvas);}update(dialog,viewerPrinter,stage);}
 }
 function install(){
  if(document.getElementById('machine-activity-styles'))return;
  const style=element('style');style.id='machine-activity-styles';style.textContent=`
.has-machine-activity{container-type:inline-size}
.machine-activity-layout{display:grid;grid-template-columns:minmax(0,1fr) minmax(240px,280px);gap:12px;align-items:stretch;min-width:0;width:100%}
.machine-activity-layout>.model-surface,.machine-activity-viewer-stage{min-width:0}
.machine-activity-panel{box-sizing:border-box;padding:16px;background:#0b202d;color:#d6e8f1;border:1px solid #34728a;border-radius:8px;font:16px/1.45 sans-serif;overflow-wrap:anywhere;min-width:0;max-height:540px;overflow-y:auto;overflow-anchor:none;overscroll-behavior:contain;scrollbar-gutter:stable;scroll-behavior:auto}
.machine-activity-panel h3{font:700 12px/1.4 sans-serif;letter-spacing:1px;color:#75def5;margin:0 0 8px}.machine-activity-panel h4,.machine-activity-label{font:600 13px/1.4 sans-serif;color:#a6c6d6;margin:0 0 6px}
.machine-activity-name{font-size:16px;font-weight:700;margin:0 0 6px}.machine-activity-connection,.machine-activity-last{font-size:12px;color:#aac2cf;margin:0 0 12px}.machine-activity-panel[data-fresh=false] .machine-activity-connection{color:#f3c87c}
.machine-activity-state{font-size:23px;font-weight:700;line-height:1.3;color:#6de3f7;margin:0 0 16px}.machine-activity-panel section{border-top:1px solid #284b5d;padding-top:12px;margin-top:12px}.machine-activity-panel section>p{margin:0;font-size:16px;line-height:1.5}
.machine-activity-process>p{white-space:pre-line}.machine-activity-notice>p,.machine-activity-simulation>p{color:#f0d294}.machine-activity-temperature{display:flex;justify-content:space-between;gap:8px;font-size:13px;line-height:1.6;margin:6px 0}.machine-activity-temperature strong{font-size:13px;white-space:nowrap}.machine-activity-last{margin-top:14px;margin-bottom:0}
.has-machine-activity .machine-screen-transcript{display:none!important}.machine-activity-viewer-stage>canvas{display:block;width:100%;height:auto}.model-expanded .machine-activity-layout{flex:1;min-height:0}.model-expanded .machine-activity-panel{max-height:calc(100dvh - 170px)}
body.light .machine-activity-panel{background:#f2f8fb;color:#19384b;border-color:#7aa8bb}body.light .machine-activity-state{color:#076c86}body.light .machine-activity-panel h4,body.light .machine-activity-label,body.light .machine-activity-connection,body.light .machine-activity-last{color:#456475}body.light .machine-activity-title{color:#086e8b}body.light .machine-activity-notice>p,body.light .machine-activity-simulation>p{color:#77501d}
@container(max-width:650px){.machine-activity-layout{grid-template-columns:minmax(0,1fr)}.machine-activity-panel{max-height:none}.model-expanded .machine-activity-panel{max-height:45dvh}}
@media(max-width:650px){.machine-activity-layout{grid-template-columns:minmax(0,1fr)}}
`;document.head.appendChild(style);refresh();
 }
 if(typeof window!=='undefined'){document.addEventListener?.('imaquina-panels-ready',refresh);window.addEventListener('imaquina-reference-ready',refresh);window.addEventListener('DOMContentLoaded',install);if(typeof setInterval==='function')setInterval(refresh,1000);install();}
 function scrollKey(root){const scope=root.id==='viewer-dialog'?'viewer':root.closest?.('#gcodes-view')?'gcodes':root.closest?.('#floor-view')?'floor':'panel';return scope+'|'+(root.dataset?.modelPanel||root.querySelector('.machine-activity-panel')?.dataset.printer||((typeof viewerPrinter!=='undefined'&&viewerPrinter)||''));}
 function captureScroll(){const saved=new Map();for(const root of [...document.querySelectorAll('[data-model-panel]'),document.getElementById('viewer-dialog')].filter(Boolean)){const aside=root.querySelector('.machine-activity-panel');if(aside)saved.set(scrollKey(root),{top:aside.scrollTop,left:aside.scrollLeft});}return saved;}
 function restoreScroll(saved){refresh();for(const root of [...document.querySelectorAll('[data-model-panel]'),document.getElementById('viewer-dialog')].filter(Boolean)){const position=saved.get(scrollKey(root)),aside=root.querySelector('.machine-activity-panel');if(position&&aside){aside.scrollTop=position.top;aside.scrollLeft=position.left;}}}
 return {refresh,snapshot,captureScroll,restoreScroll};
})();
if(typeof module!=='undefined')module.exports=MachineActivityPanel;

// The existing render can detach/reinsert retained model panels. Preserve the
// reader's scroll through that synchronous UI operation, without owning clocks.
if(typeof render==='function'){
 const approvedActivityRender=render;
 render=function(...args){const scroll=MachineActivityPanel.captureScroll();try{return approvedActivityRender.apply(this,args);}finally{MachineActivityPanel.restoreScroll(scroll);}};
}
if(typeof updateLayerWaitNotice==='function'){
 const approvedActivityWaitNotice=updateLayerWaitNotice;
 updateLayerWaitNotice=function(el,task,progress,r){const result=approvedActivityWaitNotice(el,task,progress,r);const phase=MachineScreen.resolve(el.dataset.modelPanel).phase,notice=el.querySelector('.model-layer-wait');if(phase?.preparing&&notice&&!notice.hidden)notice.textContent=phase.wait;return result;};
}
