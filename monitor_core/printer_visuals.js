/* Model-specific artwork only. The approved parser, clocks, pose and surface
   painters remain authoritative. No printer commands or telemetry writes. */
'use strict';
const PrinterVisuals=(()=>{
 const skins=new Map(),bindings=new WeakMap();
 function identify(printer){
  if(printer?.catalogId==='snapmaker-u1')return 'snapmaker-u1';
  return /^snapmaker$/i.test((printer?.brand||'').trim())&&/^(?:snapmaker[ -]+)?u1$/i.test((printer?.model||'').trim())?'snapmaker-u1':null;
 }
 function skinFor(model){
  if(typeof models==='undefined'||typeof state==='undefined')return null;
  let binding=bindings.get(model);
  if(!binding||models.get(binding.id)?.model!==model){const entry=[...models].find(([,task])=>task.model===model);if(!entry)return null;binding={id:entry[0]};bindings.set(model,binding);}
  return skins.get(identify(state.printers?.find(p=>p.id===binding.id)))||null;
 }
 function register(id,skin){skins.set(id,skin);}
 const image=typeof Image==='undefined'?null:new Image();let ready=false;
 if(image){image.onload=()=>{ready=true;if(typeof window!=='undefined')window.dispatchEvent(new Event('imaquina-reference-ready'));};image.src='/assets/printers/snapmaker-u1-scene.png';}
 function frame(w,h,zoom){const size=Math.min(w,h)*.94*zoom;return {size,x:(w-size)/2,y:(h-size)/2};}
 function projection(model,f){
  const b=model.scene.bed;
  return (x,y,z)=>{const u=(x-b.minX)/(b.maxX-b.minX),v=(y-b.minY)/(b.maxY-b.minY);
   return [f.x+((1-v)*(.313+.367*u)+v*(.334+.32*u))*f.size,f.y+((1-v)*.837+v*.696-z*.00115)*f.size];};
 }
 function paint(canvas,model,layerCount,palette,angle,zoom,playback){
  const skin=skinFor(model);
  if(!skin||!ready||!model.scene?.creator||model.scene.physicalHeads!==4||creatorPresentationMode!=='machine')return false;
  const ctx=canvas.getContext('2d'),w=canvas.width,h=canvas.height,f=frame(w,h,zoom),project=projection(model,f),light=document.body.classList.contains('light');
  const unconfirmed=!!playback?.toolLabelUnconfirmed;
  const estimated=unconfirmed&&playback?.estimatedHeadMap?printVisualToolMap(model,{headAssignmentVerified:true,toolMap:playback.estimatedHeadMap}):null;
  const headPlayback=estimated?{...playback,headAssignmentVerified:true,toolMap:estimated}:playback;
  const toolMap=printVisualToolMap(model,playback),layerPalette=toolMap&&!playback?.headAssignmentVerified?palette.map((v,t)=>palette[toolMap[t]??t]||v):palette;
  const headPalette=playback?.headAssignmentVerified?playback.headPalette||palette:palette;
  const limit=Math.min(model.layers.length,Math.max(0,layerCount)),target=playback?Math.max(0,limit-1):limit;
  const key=JSON.stringify([skin.id,w,h,zoom,light,layerPalette,canvas._creatorSpools]);
  canvas._surfaceProjectionKey=key;
  let cache=canvas._geometryCache;
  if(!cache||cache.model!==model||cache.key!==key||cache.completed>target){
   const background=document.createElement('canvas');background.width=w;background.height=h;background._buildingGeometry=true;
   const c=background.getContext('2d');c.fillStyle=light?'#e8f0f6':'#080f18';c.fillRect(0,0,w,h);c.drawImage(image,f.x,f.y,f.size,f.size);
   cache={model,key,image:background,completed:0};canvas._geometryCache=cache;
  }
  // Same cooperative completed-layer builder and same current-layer cache as
  // 4.2.20. Never redo all completed geometry on each animation frame.
  if(canvas.isConnected===true||canvas._incrementalGeometry)prepareSolidGeometry(canvas,cache,model,target,layerPalette,project);
  else if(cache.completed<target){paintDepositedSurfaces(cache.image.getContext('2d'),model,cache.completed,target,layerPalette,project);cache.completed=target;}
  ctx.drawImage(cache.image,0,0);
  if(playback)paintDepositedSurfaces(ctx,model,Math.max(0,limit-1),limit,layerPalette,project,playback);
  const pose=playback&&!playback.hideHead&&model.moves.length?printPlaybackPose(model,headPlayback):null;
  // Rack positions are visual anchors, not measured XYZ or a tool mapping.
  for(let t=0;t<4;t++)if(!pose||pose.tool!==t){const q=[f.x+(.36+t*.0933)*f.size,f.y+.371*f.size];drawCreatorHead(ctx,q,headPalette[t]||'#8294a2',false,printToolLabel(t),0,f.size/1000);}
  if(pose){const q=project(pose.x,pose.y,pose.z);drawCreatorHead(ctx,q,unconfirmed?'#8294a2':headPalette[pose.tool]||'#8294a2',true,unconfirmed?'T?':printToolLabel(pose.tool),Number.isFinite(playback.fanPhase)?playback.fanPhase:0,f.size/1000);}
  ctx.globalAlpha=1;ctx.fillStyle=light?'#486276':'#a8bfce';ctx.font='12px Consolas, monospace';
  const tr=text=>{const lang=typeof I18n==='undefined'?'es':I18n.language;const labels={'Asignación física pendiente':{en:'Physical tool assignment pending',fr:'Correspondance physique à confirmer'},'ESPERANDO TEMPERATURA':{en:'WAITING FOR TEMPERATURE',fr:'ATTENTE DE TEMPÉRATURE'},'BOQUILLA REPORTADA':{en:'REPORTED NOZZLE',fr:'BUSE RAPPORTÉE'},'BOQUILLA SIMULADA':{en:'SIMULATED NOZZLE',fr:'BUSE SIMULÉE'},'Vista del G-code':{en:'G-code view',fr:'Vue du G-code'},'Estaciones traseras · disposición esquemática':{en:'Rear docks · schematic layout',fr:'Stations arrière · disposition schématique'},'ALTURA ESTIMADA ':{en:'ESTIMATED HEIGHT ',fr:'HAUTEUR ESTIMÉE '}};return labels[text]?.[lang]||text;};
  const status=unconfirmed?'Asignación física pendiente':pose?.waitingTemperature?'ESPERANDO TEMPERATURA':pose?.measured?'BOQUILLA REPORTADA':pose?'BOQUILLA SIMULADA':'Vista del G-code';
  ctx.fillText('Snapmaker U1 · '+tr(status)+(pose&&!unconfirmed?' · '+printToolLabel(pose.tool):''),18,24);
  ctx.font='11px Consolas, monospace';ctx.fillText(tr('Estaciones traseras · disposición esquemática'),18,h-35);
  ctx.fillText((playback?.hideHead?tr('ALTURA ESTIMADA '):'Z ')+(playback?printPlaybackPose(model,playback).z:limit?model.layers[limit-1].z:0).toFixed(2)+' mm',18,h-18);
  return true;
 }
 register('snapmaker-u1',{id:'snapmaker-u1'});
 return {identify,skinFor,paint,ready:()=>ready};
})();
if(typeof window!=='undefined'&&typeof paintPrintModel==='function'){
 const original=paintPrintModel;
 paintPrintModel=function(canvas,model,layerCount,palette,angle=-.7,zoom=1,playback=null){
  if(!model||!PrinterVisuals.paint(canvas,model,layerCount,palette,angle,zoom,playback))return original(canvas,model,layerCount,palette,angle,zoom,playback);
 };
}
