/* Data-driven bed-Y / head-XZ scene. File XYZ and all clocks are read-only. */
'use strict';
const CartesianMachineScene=(()=>{
 const pictures=new Map(),layers=new Map();let pending=false;
 const valid=c=>typeof c==='string'&&/^#[0-9a-f]{6}$/i.test(c);
 function notify(){if(pending)return;pending=true;setTimeout(()=>{pending=false;window.dispatchEvent(new Event('imaquina-reference-ready'));},16);}
 function context(canvas,model){const c=typeof GcodeFileColors==='undefined'?null:GcodeFileColors.context(canvas,model);const profile=c&&state.machineProfiles?.[c.id]?.profile;return profile?.renderer==='cartesian-bed-y'&&profile.scene?{...c,profile}:null;}
 function ready(profile){const url=profile.scene.image;let record=pictures.get(url);if(!record){const image=new Image();record={image,ready:false};pictures.set(url,record);image.onload=()=>{record.ready=true;notify();};image.onerror=()=>{record.failed=true;notify();};image.src=url;}return record.ready?record.image:null;}
 function art(profile,image,colour){const key=JSON.stringify([profile.id,profile.revision,colour]);if(layers.has(key))return layers.get(key);const w=image.naturalWidth||image.width,h=image.naturalHeight||image.height;
  const frame=document.createElement('canvas'),bed=document.createElement('canvas');for(const c of [frame,bed]){c.width=w;c.height=h;c._buildingGeometry=true;}
  const clip=(ctx,polygon)=>{ctx.beginPath();polygon.forEach(([x,y],i)=>i?ctx.lineTo(x*w,y*h):ctx.moveTo(x*w,y*h));ctx.closePath();ctx.clip();};
  const bg=frame.getContext('2d');bg.drawImage(image,0,0);bg.save();clip(bg,profile.scene.clearBedMask);const g=bg.createLinearGradient(0,.7*h,0,.84*h);g.addColorStop(0,'#080e16');g.addColorStop(1,'#15202a');bg.fillStyle=g;bg.fillRect(0,0,w,h);bg.restore();
  const ctx=bed.getContext('2d');ctx.save();clip(ctx,profile.scene.bedMask);ctx.drawImage(image,0,0);ctx.restore();
  if(valid(colour)){const pixels=bg.getImageData(0,0,w,h),mask=profile.scene.spool,rgb=colour.slice(1).match(/../g).map(v=>parseInt(v,16));for(let y=Math.floor((mask.cy-mask.ry)*h);y<(mask.cy+mask.ry)*h;y++)for(let x=Math.floor((mask.cx-mask.rx)*w);x<(mask.cx+mask.rx)*w;x++){const d=((x/w-mask.cx)/mask.rx)**2+((y/h-mask.cy)/mask.ry)**2;if(d<.74||d>1)continue;const i=(y*w+x)*4,[r,g,b]=pixels.data.subarray(i,i+3),lum=(r+g+b)/3;if(lum<60||Math.max(r,g,b)-Math.min(r,g,b)>55)continue;const shade=Math.min(1.2,lum/170);for(let j=0;j<3;j++)pixels.data[i+j]=Math.min(255,Math.max(8,rgb[j])*Math.min(1,shade)+Math.max(0,shade-1)*30);}bg.putImageData(pixels,0,0);}
  const result={frame,bed};layers.set(key,result);while(layers.size>3)layers.delete(layers.keys().next().value);return result;
 }
 function paint(canvas,model,count,palette,angle=-.7,zoom=1,playback=null){
  const c=context(canvas,model);if(!c||!model?.scene?.shared||creatorPresentationMode!=='machine')return false;const profile=c.profile,image=ready(profile);if(!image)return false;
  const w=canvas.width,h=canvas.height,size=Math.min(w,h)*.97*zoom,f={size,x:(w-size)/2,y:(h-size)/2},ctx=canvas.getContext('2d'),bed=model.scene.bed,q=profile.scene.bedQuad;
  const raw=GcodeFileColors.boundReading(canvas,model)?.reading,now=Date.now()-(typeof serverOffset==='number'?serverOffset:0),xyz=raw?.position;
  const stamp=raw?.positionSource==='creality.curPosition'?raw.positionObservedAt:raw?.positionSource==='motion_report.live_position'?raw.timestamp:null;
  const native=playback&&!playback.demo&&Number.isFinite(stamp)&&now-stamp>=-1000&&now-stamp<=1500&&Array.isArray(xyz)&&xyz.length===3&&xyz.every(Number.isFinite)&&xyz[0]>=bed.minX-20&&xyz[0]<=bed.maxX+20&&xyz[1]>=bed.minY-20&&xyz[1]<=bed.maxY+20&&xyz[2]>=-5&&xyz[2]<=(profile.bedSize?.[2]||2000)+5;
  let pose=playback&&!playback.hideHead?printPlaybackPose(model,playback):null;if(native)pose={...pose,x:xyz[0],y:xyz[1],z:xyz[2],tool:0,measured:true};
  const y=pose?.y??(bed.minY+bed.maxY)/2,shift=(Math.max(0,Math.min(1,(y-bed.minY)/(bed.maxY-bed.minY)))-.5)*(q[0][1]-q[3][1])*size;
  const baseProject=(x,y,z)=>{const u=(x-bed.minX)/(bed.maxX-bed.minX),v=(y-bed.minY)/(bed.maxY-bed.minY),left=[q[0][0]*(1-v)+q[3][0]*v,q[0][1]*(1-v)+q[3][1]*v],right=[q[1][0]*(1-v)+q[2][0]*v,q[1][1]*(1-v)+q[2][1]*v];return [f.x+(left[0]*(1-u)+right[0]*u)*size,f.y+(left[1]*(1-u)+right[1]*u-z*profile.scene.zScale)*size];};
  const project=(x,y,z)=>{const p=baseProject(x,y,z);return [p[0],p[1]+shift];};
  const file=GcodeFileColors.read(canvas,model),configured=c.printer.machineProfile?.overrides?.filamentColor,manual=valid(configured)&&model.tools.length===1;
  const colours=manual?palette.map(()=>configured):file.colors.some(valid)?Array.from({length:Math.max(palette.length,file.colors.length,1)},(_,i)=>valid(file.colors[i])?file.colors[i]:'#7B8794'):palette;
  const spool=manual?configured:file.colors.filter(valid).length===1?file.colors.find(valid):null,background=art(profile,image,spool);
  const requested=Math.min(model.layers.length,Math.max(0,count)),limit=playback?MachineScenes.timeLayerLimit(model,playback.time,requested):requested,target=playback?Math.max(0,limit-1):limit;
  const key=JSON.stringify(['cartesian-alfa1',profile.id,profile.revision,w,h,zoom,colours,bed]);canvas._surfaceProjectionKey=key;let cache=canvas._geometryCache;
  if(!cache||cache.model!==model||cache.key!==key||cache.completed>target){const image=document.createElement('canvas');image.width=w;image.height=h;image._buildingGeometry=true;cache={model,key,image,completed:0};canvas._geometryCache=cache;}
  if(canvas.isConnected===true||canvas._incrementalGeometry)prepareSolidGeometry(canvas,cache,model,target,colours,baseProject);else if(cache.completed<target){paintDepositedSurfaces(cache.image.getContext('2d'),model,cache.completed,target,colours,baseProject);cache.completed=target;}
  ctx.fillStyle='#080f18';ctx.fillRect(0,0,w,h);ctx.drawImage(background.frame,f.x,f.y,size,size);ctx.save();ctx.translate(0,shift);ctx.drawImage(background.bed,f.x,f.y,size,size);ctx.drawImage(cache.image,0,0);if(playback&&limit)paintDepositedSurfaces(ctx,model,limit-1,limit,colours,baseProject,playback);ctx.restore();
  let nozzle=null;if(pose){nozzle=project(pose.x,pose.y,pose.z);const top=nozzle[1]-62*size/1000;ctx.save();ctx.lineCap='round';ctx.lineWidth=size*.019;ctx.strokeStyle='#111e2a';ctx.beginPath();ctx.moveTo(f.x+profile.scene.gantryX[0]*size,top);ctx.lineTo(f.x+profile.scene.gantryX[1]*size,top);ctx.stroke();ctx.lineWidth=size*.004;ctx.strokeStyle='#779cb4';ctx.stroke();ctx.restore();drawCreatorHead(ctx,nozzle,colours[pose.tool]||colours[0]||'#7B8794',true,'T0',Number.isFinite(playback?.fanPhase)?playback.fanPhase:0,size/1000);}
  const tr=t=>typeof I18n==='undefined'?t:I18n.t(t);ctx.fillStyle='#bad2e1';ctx.font='12px Consolas, monospace';ctx.fillText(profile.name+' · '+tr(native||pose?.measured?'Boquilla reportada':'Boquilla simulada')+' · T0',18,24);ctx.font='10px Consolas, monospace';ctx.fillText(tr(manual?'Color de filamento declarado':'Color del archivo · filamento físico sin confirmar'),18,h-35);ctx.fillText('Z '+Number(pose?.z??0).toFixed(2)+' mm',18,h-18);
  canvas._cartesianScene={profile:profile.id,limit,nozzle,bedShift:shift,positionSource:native?raw.positionSource:pose?.measured?pose.source||'validated-native-pose':'gcode-estimate',colourSource:manual?'declared':'gcode',project};return true;
 }
 return {context,ready,paint,stats:()=>({images:pictures.size,artLayers:layers.size})};
})();
if(typeof window!=='undefined'&&typeof paintPrintModel==='function'){const original=paintPrintModel;paintPrintModel=function(canvas,model,count,palette,angle=-.7,zoom=1,playback=null){if(!model||!CartesianMachineScene.paint(canvas,model,count,palette,angle,zoom,playback))return original(canvas,model,count,palette,angle,zoom,playback);};}
