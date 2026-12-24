/* Read-only native status on prepared machine displays, plus a readable
   transcript common to all profiles. No motion/capture/control ownership. */
'use strict';
const MachineScreen=(()=>{
 const cache=new Map(),signatures=new Map();
 const quads={
  'flashforge-ad5x':[[.503,.244],[.635,.246],[.635,.310],[.503,.308]],
  'snapmaker-u1':[[.609,.327],[.753,.327],[.753,.399],[.609,.399]],
  'creality-ender-3-v3-ke':[[.700,.830],[.756,.823],[.774,.915],[.713,.922]],
  'flashforge-creator-5-pro':[[.772,.330],[.827,.330],[.827,.354],[.772,.354]]
 };
 const words={
  es:{title:'Pantalla · estado reportado',unknown:'Estado no reportado',stale:'Sin datos recientes',offline:'Sin conexión',process:'Proceso no reportado',preview:'Archivo del visor sin vincular',layer:'Capa',native:'Mensaje nativo',inferred:'Aviso del monitor',printing:'Imprimiendo',paused:'En pausa',heating:'Calentando',completed:'Finalizado',complete:'Finalizado',idle:'En espera',ready:'Lista',error:'Error',failed:'Falló',cancelled:'Cancelada',canceled:'Cancelada'},
  en:{title:'Display · reported state',unknown:'State not reported',stale:'No recent data',offline:'Disconnected',process:'Process not reported',preview:'Viewer file not bound',layer:'Layer',native:'Native message',inferred:'Monitor notice',printing:'Printing',paused:'Paused',heating:'Heating',completed:'Completed',complete:'Completed',idle:'Idle',ready:'Ready',error:'Error',failed:'Failed',cancelled:'Cancelled',canceled:'Cancelled'},
  fr:{title:'Écran · état signalé',unknown:'État non signalé',stale:'Aucune donnée récente',offline:'Déconnectée',process:'Processus non signalé',preview:'Fichier affiché non associé',layer:'Couche',native:'Message natif',inferred:'Avis du moniteur',printing:'Impression',paused:'En pause',heating:'Chauffage',completed:'Terminée',complete:'Terminée',idle:'En attente',ready:'Prête',error:'Erreur',failed:'Échec',cancelled:'Annulée',canceled:'Annulée'}
 };
 const clean=v=>typeof v==='string'?v.replace(/[\u0000-\u001f\u007f]/g,' ').trim().slice(0,200):'';
 const message=v=>{const s=clean(v);return /^(success|ok|ready|none|null|printing|paused|idle|completed)$/i.test(s)?'':s;};
 function resolve(id,now=Date.now()-(typeof serverOffset==='number'?serverOffset:0)){
  const lang=typeof I18n!=='undefined'?I18n.language:'es',w=words[lang]||words.es,r=typeof state==='undefined'?null:state.readings?.[id];
  const fresh=Number.isFinite(r?.timestamp)&&now-r.timestamp<=15000&&now>=r.timestamp-1000,online=r?.ok===true;
  const data={title:w.title,state:!r?w.unknown:!online?w.offline:!fresh?w.stale:w[r.status]||w.unknown,process:w.process,progress:null,layer:null,notice:'',preview:false,source:'unreported',fresh:online&&fresh};
  if(!data.fresh)return data;
  const notice=state.machineNotices?.[id],noticeFresh=Number.isFinite(notice?.timestamp)&&now-notice.timestamp>=-1000&&now-notice.timestamp<=15000;
  const fields=noticeFresh?notice.fields||{}:{},detail=r.nativeNotices?.detail||{};
  const nativeError=fields.webhooks&&['error','shutdown'].includes(fields.webhooks.state)?message(fields.webhooks.state_message):'';
  const explicit=[nativeError,fields.display_status?.message,fields.print_stats?.message,fields.process,fields.currentProcess,fields.status_message,detail.process,detail.currentProcess,detail.status_message].map(message).find(Boolean);
  const events=noticeFresh?(notice.events||[]).filter(e=>e.active&&Number.isFinite(e.lastSeen)&&now-e.lastSeen>=-1000&&now-e.lastSeen<=15000):[];
  const native=events.find(e=>e.source==='native'&&message(e.message));
  const inferred=events.find(e=>e.source==='inferred'&&message(e.message));
  if(explicit||native){data.process=explicit||message(native.message);data.source='native';}
  else if(r.status==='heating'){data.process=w.heating;data.source='native-state';}
  if(nativeError)data.state=w.error;
  if(inferred)data.notice=w.inferred+': '+message(inferred.message);
  if(typeof r.progress==='number'&&Number.isFinite(r.progress)&&r.progress>=0&&r.progress<=100)data.progress=Math.round(r.progress)+'%';
  if(Number.isInteger(r.layer)&&r.layer>=0&&Number.isInteger(r.layers)&&r.layers>0&&r.layer<=r.layers)data.layer=w.layer+' '+r.layer+'/'+r.layers;
  if(typeof MachinePhase!=='undefined'&&!nativeError){
   const phase=MachinePhase.describe(r,{printer:state.printers?.find(v=>v.id===id)||{},lang});data.phase=phase;
   if(phase.title)data.state=phase.title;
   if(data.source==='unreported'&&phase.detail){data.process=phase.detail;data.source=phase.source;}
  }
  return data;
 }
 function bitmap(data){
  const lines=[data.state+(data.progress?' '+data.progress:''),data.process,data.layer||''],key=JSON.stringify(lines);if(cache.has(key))return cache.get(key);
  const c=document.createElement('canvas');c.width=320;c.height=160;c._buildingGeometry=true;const ctx=c.getContext('2d');ctx.fillStyle='#071820';ctx.fillRect(0,0,320,160);ctx.fillStyle=data.fresh?'#70ecff':'#e4c48b';ctx.font='bold 23px sans-serif';
  const fit=(text,y)=>{let s=text;while(s.length&&ctx.measureText(s).width>300)s=s.slice(0,-1);ctx.fillText(s===text?s:s.slice(0,-1)+'…',10,y);};
  fit(lines[0],34);ctx.font='21px sans-serif';fit(lines[1],77);ctx.fillStyle='#bed6e1';fit(lines[2],119);cache.set(key,c);while(cache.size>64)cache.delete(cache.keys().next().value);return c;
 }
 function profile(canvas,model,c){
  if(typeof creatorPresentationMode!=='undefined'&&creatorPresentationMode!=='machine')return null;
  const p=typeof MachineScenes!=='undefined'?MachineScenes.resolve(canvas,model):null;if(p&&MachineScenes.ready(p.id))return p.id;
  const cart=typeof CartesianMachineScene!=='undefined'?CartesianMachineScene.context(canvas,model):null;
  if(cart&&CartesianMachineScene.ready(cart.profile))return quads[cart.profile.id]?cart.profile.id:null;
  if(typeof creatorReferenceEligible==='function'&&creatorReferenceEligible(model)&&creatorReferenceReady())return 'flashforge-creator-5-pro';
  return null;
 }
 function draw(canvas,model,zoom=1){
  if(canvas._buildingGeometry||!model||typeof GcodeFileColors==='undefined')return;
  const c=GcodeFileColors.context(canvas,model);if(!c)return;
  const data=resolve(c.id),w=words[typeof I18n==='undefined'?'es':I18n.language]||words.es,r=state.readings?.[c.id];
  data.preview=!(c.meta?.activeBinding===true&&c.meta.updated===c.task.updated&&c.meta.jobFilename===r?.filename);
  const id=profile(canvas,model,c),ctx=canvas.getContext('2d');let bounds=null;
  if(id){
   const size=id==='flashforge-creator-5-pro'?Math.min(canvas.width,canvas.height/.94)*zoom:Math.min(canvas.width,canvas.height)*.97*zoom;
   const q=quads[id].map(([x,y])=>[(canvas.width-size)/2+x*size,(canvas.height-size)/2+y*size]);bounds=q;
   const b=bitmap(data);ctx.save();ctx.beginPath();q.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.clip();
   ctx.transform((q[1][0]-q[0][0])/b.width,(q[1][1]-q[0][1])/b.width,(q[3][0]-q[0][0])/b.height,(q[3][1]-q[0][1])/b.height,q[0][0],q[0][1]);ctx.drawImage(b,0,0);ctx.restore();
  }
  // All machines, including unknown models, expose a readable common display.
  // The physical screen is tiny at normal zoom; its transcript is selectable.
  const parent=canvas.closest?.('[data-model-panel]')||(canvas.id==='gcode-canvas'?canvas.parentElement:null);
  if(parent){let el=parent.querySelector?.('.machine-screen-transcript');if(!el){el=document.createElement('p');el.className='machine-screen-transcript';el.style.cssText='font:12px/1.5 sans-serif;color:var(--text,#bdd5e3);padding:8px 14px;margin:0;overflow-wrap:anywhere';parent.appendChild(el);}const text=[data.title+': '+data.state,data.progress,data.layer,data.process,data.notice,data.preview?w.preview:''].filter(Boolean).join(' · ');if(el.textContent!==text)el.textContent=text;}
  canvas._machineScreen={id:c.id,profile:id,bounds,data};
 }
 function refresh(){
  if(typeof models==='undefined')return;
  const alive=new Set();for(const [id,task] of models){alive.add(id);const signature=JSON.stringify(resolve(id));if(signatures.get(id)!==signature){signatures.set(id,signature);delete task.paintKey;}}
  for(const id of signatures.keys())if(!alive.has(id))signatures.delete(id);
 }
 if(typeof window!=='undefined'){window.addEventListener('imaquina-panels-ready',refresh);window.addEventListener('imaquina-reference-ready',refresh);if(typeof setInterval==='function')setInterval(refresh,1000);}
 return {resolve,draw,refresh,stats:()=>({bitmaps:cache.size,printers:signatures.size})};
})();
if(typeof paintPrintModel==='function'){
 const approvedMachineScreenPaint=paintPrintModel;
 paintPrintModel=function(canvas,model,count,palette,angle=-.7,zoom=1,playback=null){const result=approvedMachineScreenPaint(canvas,model,count,palette,angle,zoom,playback);MachineScreen.draw(canvas,model,zoom);return result;};
}
if(typeof module!=='undefined')module.exports=MachineScreen;
