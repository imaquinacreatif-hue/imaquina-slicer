/* Empty-machine artwork + exact approved G-code geometry and pose.
   This module only projects presentation coordinates; it never writes model,
   telemetry, tool mapping, timing, calibration, printer settings or commands. */
'use strict';
const MachineScenes=(()=>{
 const profiles={
  'flashforge-ad5x':{id:'flashforge-ad5x',name:'FlashForge AD5X',heads:1,image:'/assets/printers/flashforge-ad5x-scene-4223.png',quad:[[.1882,.7656],[.6228,.768],[.6571,.650],[.2887,.6451]],zScale:.00115,headScale:1/900,docks:[]},
  'snapmaker-u1':{id:'snapmaker-u1',name:'Snapmaker U1',heads:4,image:'/assets/printers/snapmaker-u1-frontal-4223.png',quad:[[.2727,.8086],[.7241,.8086],[.7105,.8006],[.2847,.8006]],zScale:.00105,headScale:1/1000,docks:[[.307,.281],[.427,.281],[.552,.281],[.678,.281]]}
 };
 const bedLayerCache=new Map();
 const images=new Map(),spoolOverlays=new Map();let notifyPending=false;
 const winding={
  'flashforge-ad5x':[{cx:966,cy:468,rx:35,ry:126},{cx:1091,cy:414,rx:17,ry:119},{cx:965,cy:822,rx:35,ry:135},{cx:1092,cy:791,rx:17,ry:127}],
  'snapmaker-u1':[{cx:171,cy:485,rx:30,ry:123},{cx:1083,cy:485,rx:30,ry:123},{cx:171,cy:840,rx:30,ry:131},{cx:1083,cy:840,rx:30,ry:131}]
 };
 function windingMask(mask,x,y,r,g,b){
  const distance=((x-mask.cx)/mask.rx)**4+((y-mask.cy)/mask.ry)**10;
  if(distance>=1||Math.max(r,g,b)<40||Math.max(r,g,b)-Math.min(r,g,b)>85)return 0;
  return Math.min(1,(1-distance)*14);
 }
 function spoolOverlay(profile,colors){
  const key=JSON.stringify([profile.id,colors]);if(spoolOverlays.has(key))return spoolOverlays.get(key);
  const image=images.get(profile.id).image,canvas=document.createElement('canvas');canvas.width=image.naturalWidth||image.width;canvas.height=image.naturalHeight||image.height;canvas._buildingGeometry=true;
  const ctx=canvas.getContext('2d');ctx.drawImage(image,0,0);const original=ctx.getImageData(0,0,canvas.width,canvas.height),result=ctx.createImageData(canvas.width,canvas.height);
  for(let t=0;t<4;t++){const color=colors[t];if(!/^#[0-9a-f]{6}$/i.test(color||''))continue;const rgb=color.slice(1).match(/../g).map(v=>parseInt(v,16)),mask=winding[profile.id][t];
   for(let y=Math.max(0,Math.floor(mask.cy-mask.ry));y<Math.min(canvas.height,mask.cy+mask.ry);y++)for(let x=Math.max(0,Math.floor(mask.cx-mask.rx));x<Math.min(canvas.width,mask.cx+mask.rx);x++){
    const i=(y*canvas.width+x)*4,[r,g,b]=original.data.subarray(i,i+3),alpha=windingMask(mask,x,y,r,g,b);if(!alpha)continue;
    const shade=Math.max(.18,Math.min(1.35,(.2126*r+.7152*g+.0722*b)/145)),shine=Math.max(0,shade-1)*40;
    for(let c=0;c<3;c++)result.data[i+c]=Math.min(255,Math.max(7,rgb[c])*Math.min(1,shade)+shine);result.data[i+3]=Math.round(alpha*255);
   }
  }
  ctx.clearRect(0,0,canvas.width,canvas.height);ctx.putImageData(result,0,0);spoolOverlays.set(key,canvas);while(spoolOverlays.size>4)spoolOverlays.delete(spoolOverlays.keys().next().value);return canvas;
 }
 function notify(){if(notifyPending)return;notifyPending=true;setTimeout(()=>{notifyPending=false;if(typeof window!=='undefined')window.dispatchEvent(new Event('imaquina-reference-ready'));},16);}
 function identify(printer){
  if(profiles[printer?.catalogId])return printer.catalogId;
  const brand=String(printer?.brand||'').trim(),model=String(printer?.model||'').trim();
  if(/^flashforge$/i.test(brand)&&/^(?:flashforge\s+)?ad5x$/i.test(model))return 'flashforge-ad5x';
  if(/^snapmaker$/i.test(brand)&&/^(?:snapmaker\s+)?u1$/i.test(model))return 'snapmaker-u1';
  return null;
 }
 function resolve(canvas,model){
  if(typeof models==='undefined'||typeof state==='undefined')return null;
  let id=canvas.closest?.('[data-model-panel]')?.dataset.modelPanel||(canvas.id==='gcode-canvas'&&typeof viewerPrinter!=='undefined'?viewerPrinter:null);
  if(!id){const matches=[...models].filter(([,task])=>task.model===model);if(matches.length!==1)return null;id=matches[0][0];}
  if(models.get(id)?.model!==model)return null;
  return profiles[identify(state.printers?.find(p=>p.id===id))]||null;
 }
 function ready(id){
  const profile=profiles[id];if(!profile||typeof Image==='undefined')return false;
  let record=images.get(id);if(!record){const image=new Image();record={image,ready:false,failed:false};images.set(id,record);image.onload=()=>{record.ready=true;notify();};image.onerror=()=>{record.failed=true;notify();};image.src=profile.image;}
  return record.ready;
 }
 function frame(w,h,zoom=1){const size=Math.min(w,h)*.97*zoom;return {size,x:(w-size)/2,y:(h-size)/2};}
 function homography(quad){
  const rows=[];for(const [i,uv] of [[0,[0,0]],[1,[1,0]],[2,[1,1]],[3,[0,1]]]){const [u,v]=uv,[x,y]=quad[i];rows.push([u,v,1,0,0,0,-x*u,-x*v,x],[0,0,0,u,v,1,-y*u,-y*v,y]);}
  for(let c=0;c<8;c++){let pivot=c;for(let r=c+1;r<8;r++)if(Math.abs(rows[r][c])>Math.abs(rows[pivot][c]))pivot=r;[rows[c],rows[pivot]]=[rows[pivot],rows[c]];const p=rows[c][c];if(Math.abs(p)<1e-12)throw Error('Invalid machine artwork bed quadrilateral');for(let k=c;k<=8;k++)rows[c][k]/=p;for(let r=0;r<8;r++)if(r!==c){const f=rows[r][c];for(let k=c;k<=8;k++)rows[r][k]-=f*rows[c][k];}}
  return rows.map(row=>row[8]);
 }
 for(const p of Object.values(profiles))p.homography=homography(p.quad);
 function projection(profile,model,f){
  const b=model.scene.bed,a=profile.homography;
  return (x,y,z)=>{const u=(x-b.minX)/(b.maxX-b.minX),v=(y-b.minY)/(b.maxY-b.minY),den=a[6]*u+a[7]*v+1;return [f.x+(a[0]*u+a[1]*v+a[2])/den*f.size,f.y+((a[3]*u+a[4]*v+a[5])/den-z*profile.zScale)*f.size];};
 }
 // AD5X Z is the distance below the fixed XY carriage: the bed and the
 // deposited material descend together. Keep cached paths in a fixed frame;
 // translate their bitmap at display time instead of rebuilding all layers.
 function bedMotion(canvas,model,profile,playback,pose,limit,f){
  if(profile.id==='snapmaker-u1'){
   const bound=typeof GcodeFileColors==='undefined'?null:GcodeFileColors.boundReading(canvas,model),r=bound?.reading;
   const native=r?.positionSource==='motion_report.live_position'&&Array.isArray(r.position)&&Number.isFinite(r.position[2])?r.position[2]:null;
   const z=native??(Number.isFinite(playback?.u1BedZ)?playback.u1BedZ:Number.isFinite(pose?.z)?pose.z:limit?model.layers[limit-1].z:0),value=Math.max(0,Math.min(270,z));
   return {z:value,lift:(270-value)*profile.zScale*f.size,source:native!=null?'printer-z':'gcode-estimate'};
  }
  if(profile.id!=='flashforge-ad5x')return null;
  const height=220,c=typeof GcodeFileColors==='undefined'?null:GcodeFileColors.boundReading(canvas,model),coordinate=c?.reading.nativeNotices?.detail?.coordinate;
  const reported=playback&&!playback.demo&&Array.isArray(coordinate)&&coordinate.length===3&&Number.isFinite(coordinate[2])&&coordinate[2]>=0&&coordinate[2]<=height;
  const z=reported?coordinate[2]:Number.isFinite(pose?.z)?pose.z:limit?model.layers[limit-1].z:0;
  const value=Math.max(0,Math.min(height,z));return {z:value,lift:(height-value)*profile.zScale*f.size,source:reported?'printer-z':'gcode-estimate'};
 }
 function bedLayers(profile){
  if(bedLayerCache.has(profile.id))return bedLayerCache.get(profile.id);
  const image=images.get(profile.id).image,w=image.naturalWidth||image.width,h=image.naturalHeight||image.height;
  const frame=document.createElement('canvas'),bed=document.createElement('canvas');for(const c of [frame,bed]){c.width=w;c.height=h;c._buildingGeometry=true;}
  if(profile.id==='snapmaker-u1'){
   const polygon=[[337,1002],[359,994],[890,994],[913,1016],[913,1058],[337,1058]];
   const clip=ctx=>{ctx.beginPath();polygon.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.clip();};
   const bg=frame.getContext('2d');bg.drawImage(image,0,0);bg.save();clip(bg);bg.drawImage(image,337,930,576,60,337,994,576,64);bg.restore();
   const ctx=bed.getContext('2d');ctx.save();clip(ctx);ctx.drawImage(image,0,0);ctx.restore();const result={frame,bed};bedLayerCache.set(profile.id,result);return result;
  }
  // Separate the approved artwork at runtime; original PNG bytes stay exact.
  // Include the rim and moving supports, excluding the fixed uprights/base.
  const polygon=[[205,974],[348,797],[834,805],[797,997],[778,1035],[256,1035],[244,997],[205,990]];
  const clip=(ctx,points=polygon)=>{ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.clip();};
  const bg=frame.getContext('2d');bg.drawImage(image,0,0);bg.save();clip(bg,[[196,978],[338,795],[837,802],[801,1001],[781,1036],[250,1036],[237,1000],[196,994]]);bg.drawImage(image,196,697,641,102,196,795,641,242);bg.restore();bg.drawImage(image,135,395,74,641,135,395,74,641);
  const ctx=bed.getContext('2d');ctx.save();clip(ctx);ctx.drawImage(image,0,0);ctx.restore();
  const result={frame,bed};bedLayerCache.set(profile.id,result);return result;
 }
 function timeLayerLimit(model,time,requested){
  if(!Number.isFinite(time))return requested;
  // Presentation must not fill future layers just because a native counter is
  // ahead of the accepted playback clock. No clock/counter is corrected here.
  let lo=0,hi=model.layers.length;
  while(lo<hi){const mid=(lo+hi)>>1,start=model.layers[mid].segments[0]?.start??Infinity;if(start<time)lo=mid+1;else hi=mid;}
  return Math.min(requested,lo);
 }
 function dock(profile,tool,f){const p=profile.docks[tool];return p?[f.x+p[0]*f.size,f.y+p[1]*f.size]:null;}
 function nozzle(profile,model,pose,playback,project,f){
  const headTime=profile.id==='snapmaker-u1'&&pose.u1Transfer&&Number.isFinite(pose.headTime)?pose.headTime:playback?.time;
  if(profile.heads===4&&pose.changing&&pose.schematic&&!pose.measured&&Number.isFinite(headTime)){
   let lo=0,hi=model.moves.length-1;while(lo<hi){const mid=(lo+hi)>>1;if(model.moves[mid].end<headTime)lo=mid+1;else hi=mid;}const m=model.moves[lo];
   if(m?.timingKind==='macro'){
    const map=printVisualToolMap(model,playback);
    const point=(x,y,z)=>{for(const t of [m.fromTool,m.toTool]){const d=model.scene.docks?.[t];if(d&&Math.abs(x-d[0])<1e-7&&Math.abs(y-d[1])<1e-7){const q=dock(profile,map?.[t]??t,f);if(q)return q;}}return project(x,y,z);};
    const a=point(m.x0,m.y0,m.z0),b=point(m.x1,m.y1,m.z1),fraction=model.commandTiming?(typeof printTimingFraction==='function'?printTimingFraction:require('./gcode_timing.js').printTimingFraction)(model,m,headTime):Math.max(0,Math.min(1,(headTime-m.start)/(m.end-m.start||1)));
    return [a[0]+(b[0]-a[0])*fraction,a[1]+(b[1]-a[1])*fraction];
   }
  }
  return project(pose.x,pose.y,pose.z);
 }
 function gantry(ctx,profile,model,pose,q,project,f){
  if(pose.changing&&pose.schematic)return;
  const b=model.scene.bed,a=project(b.minX,pose.y,pose.z),z=project(b.maxX,pose.y,pose.z),offset=63*f.size*profile.headScale;
  // Moving carriage crossbeam belongs to the scene, never the background.
  const shift=q[1]-project(pose.x,pose.y,pose.z)[1];
  ctx.save();ctx.lineCap='round';ctx.strokeStyle='#172c3a';ctx.lineWidth=Math.max(3,f.size*.013);ctx.beginPath();ctx.moveTo(a[0],a[1]-offset+shift);ctx.lineTo(z[0],z[1]-offset+shift);ctx.stroke();ctx.strokeStyle='#658da7';ctx.lineWidth=Math.max(1,f.size*.003);ctx.stroke();ctx.restore();
 }
 function text(ctx,profile,pose,playback,limit,model,h,uncertain){
  const lang=typeof I18n==='undefined'?'es':I18n.language;
  const tr=(es,en,fr)=>({es,en,fr}[lang]||es);
  const state=uncertain?tr('Cabezal físico por confirmar','Physical tool unconfirmed','Tête physique à confirmer'):pose?.waitingTemperature?tr('Esperando temperatura','Waiting for temperature','Attente de température'):pose?.filamentChange?tr('Cambio de material','Material change','Changement de matériau'):pose?.changing?tr('Cambio de cabezal simulado','Simulated tool change','Changement de tête simulé'):pose?.purge?tr('Purga · trayectoria del archivo','Purge · file toolpath','Purge · trajectoire du fichier'):pose?.measured?tr('Boquilla reportada','Reported nozzle','Buse rapportée'):pose?tr('Boquilla simulada','Simulated nozzle','Buse simulée'):tr('Vista del G-code','G-code view','Vue du G-code');
  ctx.fillStyle='#bad2e1';ctx.font='12px Consolas, monospace';ctx.fillText(profile.name+' · '+state+(pose&&!uncertain?' · '+printToolLabel(profile.heads===1?0:pose.tool):''),18,24);
  const layer=limit?model.layers[limit-1].z:0,z=pose?.z??layer;ctx.font='11px Consolas, monospace';ctx.fillText((playback?.hideHead?tr('ALTURA ESTIMADA ','ESTIMATED HEIGHT ','HAUTEUR ESTIMÉE '):'Z ')+z.toFixed(2)+' mm',18,h-18);
 }
 function paint(canvas,model,layerCount,palette,angle,zoom,playback){
  const profile=resolve(canvas,model);
  if(!profile||!model?.scene?.creator||creatorPresentationMode!=='machine')return false;
  if(!ready(profile.id))return false;
  const ctx=canvas.getContext('2d'),w=canvas.width,h=canvas.height,f=frame(w,h,zoom),baseProject=projection(profile,model,f),light=document.body.classList.contains('light');
  const uncertain=profile.heads>1&&(!!playback?.toolLabelUnconfirmed||model.scene.physicalHeads!==profile.heads);
  const estimated=uncertain&&playback?.estimatedHeadMap?printVisualToolMap(model,{headAssignmentVerified:true,toolMap:playback.estimatedHeadMap}):null,headPlayback=estimated?{...playback,headAssignmentVerified:true,toolMap:estimated}:playback;
  const material=typeof GcodeFileColors==='undefined'?{palette,rollColors:[],source:'gcode',activeColor:null}:GcodeFileColors.visual(canvas,model,palette),visualPalette=material.palette,fileColors=material.rollColors;
  const toolMap=printVisualToolMap(model,playback),hasFilePalette=fileColors.some(c=>/^#[0-9a-f]{6}$/i.test(c||'')),layerPalette=hasFilePalette?visualPalette:toolMap&&!playback?.headAssignmentVerified?visualPalette.map((v,t)=>visualPalette[toolMap[t]??t]||v):visualPalette,headPalette=playback?.headAssignmentVerified?playback.headPalette||visualPalette:visualPalette;
  const requested=Math.min(model.layers.length,Math.max(0,layerCount)),limit=playback?timeLayerLimit(model,playback.time,requested):requested,target=playback?Math.max(0,limit-1):limit;
  const pose=playback&&!playback.hideHead&&model.moves.length?(profile.id==='snapmaker-u1'&&typeof window!=='undefined'&&window.ImaquinaU1Motion?.pose?window.ImaquinaU1Motion.pose(model,headPlayback):printPlaybackPose(model,headPlayback)):null;
  const motion=bedMotion(canvas,model,profile,playback,pose,limit,f),project=motion?(x,y,z)=>{const q=baseProject(x,y,z);return [q[0],q[1]-motion.lift];}:baseProject;
  const key=JSON.stringify([motion?'machine-scene-4225':'machine-scene-4223',profile.id,w,h,zoom,light,layerPalette]);canvas._surfaceProjectionKey=key;
  let cache=canvas._geometryCache;
  if(!cache||cache.model!==model||cache.key!==key||cache.completed>target){const image=document.createElement('canvas');image.width=w;image.height=h;image._buildingGeometry=true;const c=image.getContext('2d');if(!motion){c.fillStyle=light?'#e8f0f6':'#080f18';c.fillRect(0,0,w,h);c.drawImage(images.get(profile.id).image,f.x,f.y,f.size,f.size);}cache={model,key,image,completed:0};canvas._geometryCache=cache;}
  if(canvas.isConnected===true||canvas._incrementalGeometry)prepareSolidGeometry(canvas,cache,model,target,layerPalette,baseProject);
  else if(cache.completed<target){paintDepositedSurfaces(cache.image.getContext('2d'),model,cache.completed,target,layerPalette,baseProject);cache.completed=target;}
  if(motion){const layers=bedLayers(profile);ctx.fillStyle=light?'#e8f0f6':'#080f18';ctx.fillRect(0,0,w,h);ctx.drawImage(layers.frame,f.x,f.y,f.size,f.size);ctx.save();ctx.translate(0,-motion.lift);ctx.drawImage(layers.bed,f.x,f.y,f.size,f.size);}
  ctx.drawImage(cache.image,0,0);
  if(playback&&limit)paintDepositedSurfaces(ctx,model,limit-1,limit,layerPalette,baseProject,playback);
  if(motion)ctx.restore();
  if(fileColors.some(c=>/^#[0-9a-f]{6}$/i.test(c||''))){const overlay=spoolOverlay(profile,fileColors),scale=f.size/overlay.width;for(const mask of winding[profile.id]){const x=Math.floor(mask.cx-mask.rx)-1,y=Math.floor(mask.cy-mask.ry)-1,w=Math.ceil(mask.rx*2)+2,h=Math.ceil(mask.ry*2)+2;ctx.drawImage(overlay,x,y,w,h,f.x+x*scale,f.y+y*scale,w*scale,h*scale);}}
  const active=pose?(profile.heads===1?0:Number.isInteger(pose.tool)&&pose.tool>=0&&pose.tool<profile.heads?pose.tool:0):null;
  if(profile.heads>1)for(let t=0;t<profile.heads;t++)if(t!==active)drawCreatorHead(ctx,dock(profile,t,f),headPalette[t]||'#8294a2',false,printToolLabel(t),0,f.size*profile.headScale);
  let q=null;if(pose){const headProject=motion?(x,y,z)=>project(x,y,motion.z):project;q=nozzle(profile,model,pose,headPlayback,headProject,f);gantry(ctx,profile,model,pose,q,headProject,f);drawCreatorHead(ctx,q,uncertain?'#8294a2':material.activeColor||headPalette[pose.tool]||'#8294a2',true,uncertain?'T?':printToolLabel(active),Number.isFinite(playback.fanPhase)?playback.fanPhase:0,f.size*profile.headScale);}
  ctx.globalAlpha=1;text(ctx,profile,pose,playback,limit,model,h,uncertain);
  if(fileColors.some(c=>/^#[0-9a-f]{6}$/i.test(c||''))){ctx.font='10px Consolas, monospace';ctx.fillStyle='#a4bdcc';const label=material.source==='printer-mapped-colours'?'Colores según asignación de la impresora':'Colores del G-code';ctx.fillText(typeof I18n!=='undefined'?I18n.t(label):label,18,h-35);}
  canvas._machineScene={profile:profile.id,limit,time:playback?.time??null,nozzle:q,physicalHeads:profile.heads,project,bedMotion:motion,materialSource:material.source,materialPalette:layerPalette,rollColors:fileColors};
  return true;
 }
 return {identify,resolve,ready,frame,projection,bedMotion,bedLayers,timeLayerLimit,nozzle,paint,windingMask,spoolOverlay,profile:id=>profiles[id],stats:()=>({images:images.size,ready:[...images.values()].filter(v=>v.ready).length,spoolOverlays:spoolOverlays.size})};
})();
if(typeof window!=='undefined'&&typeof paintPrintModel==='function'){
 const original=paintPrintModel;
 paintPrintModel=function(canvas,model,layerCount,palette,angle=-.7,zoom=1,playback=null){if(!model||!MachineScenes.paint(canvas,model,layerCount,palette,angle,zoom,playback))return original(canvas,model,layerCount,palette,angle,zoom,playback);};
}
