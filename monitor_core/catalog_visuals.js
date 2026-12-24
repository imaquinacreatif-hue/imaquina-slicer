/* Catalogue identity artwork inside every G-code viewer. No geometry, clocks,
   capabilities, printer configuration or network control is changed here. */
'use strict';
const CatalogVisuals=(()=>{
 const images=new Map(),maxImages=64;let notificationPending=false;
 function notify(){if(notificationPending)return;notificationPending=true;setTimeout(()=>{notificationPending=false;if(typeof window!=='undefined')window.dispatchEvent(new Event('imaquina-reference-ready'));},16);}
 const normalized=v=>String(v||'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
 function entry(printer,catalog){
  if(!printer)return null;
  const byId=catalog.find(p=>p.id===printer.catalogId);if(byId)return byId;
  const brand=normalized(printer.brand),model=normalized(printer.model);
  const found=catalog.filter(p=>normalized(p.brand)===brand&&normalized(p.model)===model);
  return found.length===1?found[0]:null;
 }
 function resolve(canvas,model){
  if(typeof models==='undefined'||typeof state==='undefined')return null;
  const explicit=canvas.closest?.('[data-model-panel]')?.dataset.modelPanel||(canvas.id==='gcode-canvas'&&typeof viewerPrinter!=='undefined'?viewerPrinter:null);
  let binding=explicit?{id:explicit}:null;
  if(!binding){const candidates=[...models].filter(([,task])=>task.model===model);if(candidates.length!==1)return null;binding={id:candidates[0][0]};}
  if(models.get(binding.id)?.model!==model)return null;
  return entry(state.printers?.find(p=>p.id===binding.id),state.printerCatalog||[]);
 }
 function hasScene(profile){return ['flashforge-creator-5','flashforge-creator-5-pro','snapmaker-u1'].includes(profile.id);}
 function asset(profile){
  const source=profile.gcodeImage||profile.image;
  if(!/^\/assets\/printers\/[a-z0-9.-]+\.(?:webp|png|svg)$/.test(source||''))return null;
  let record=images.get(source);
  if(record){images.delete(source);images.set(source,record);return record;}
  if(typeof Image==='undefined')return null;
  const image=new Image();record={image,ready:false,failed:false};images.set(source,record);
  image.onload=()=>{record.ready=true;notify();};
  image.onerror=()=>{record.failed=true;};image.src=source;
  while(images.size>maxImages){const [key,old]=images.entries().next().value;old.image.onload=null;old.image.onerror=null;images.delete(key);}
  return record;
 }
 function caption(profile){
  const language=typeof I18n==='undefined'?'es':I18n.language;
  const kind=profile.gcodeVisualKind||((profile.gcodeImage||profile.image)?.endsWith('generic.svg')?'generic':'model');
  const labels={model:{es:'Imagen del modelo',en:'Model image',fr:'Image du modèle'},family:{es:'Imagen de la familia',en:'Family reference image',fr:'Image de la famille'},generic:{es:'Perfil genérico · sin máquina definida',en:'Generic profile · machine unspecified',fr:'Profil générique · machine non définie'}};
  return (labels[kind]||labels.generic)[language]||labels.generic.es;
 }
 function paint(canvas,model){
  const profile=resolve(canvas,model);if(!profile||hasScene(profile))return false;
  const record=asset(profile),ctx=canvas.getContext('2d'),w=canvas.width,h=canvas.height;
  const size=Math.max(58,Math.min(w*.22,h*.30,240)),x=w-size-16,y=48;
  ctx.save();ctx.globalAlpha=1;ctx.fillStyle='#101d2b';ctx.fillRect(x-7,y-7,size+14,size+60);ctx.strokeStyle='#36556c';ctx.lineWidth=1;ctx.strokeRect(x-7,y-7,size+14,size+60);
  if(record?.ready){const image=record.image,iw=image.naturalWidth||image.width,ih=image.naturalHeight||image.height,scale=Math.min(size/iw,size/ih);if(iw&&ih)ctx.drawImage(image,x+(size-iw*scale)/2,y+(size-ih*scale)/2,iw*scale,ih*scale);}
  ctx.fillStyle='#d6e6ef';ctx.font=Math.max(10,Math.min(14,size*.075))+'px Consolas, monospace';
  const words=(profile.brand+' '+profile.model).split(' ');let row='',line=0;
  for(const word of words){const next=(row?row+' ':'')+word;if(row&&ctx.measureText(next).width>size&&line<1){ctx.fillText(row,x,y+size+16);row=word;line++;}else row=next;}
  const fit=text=>{while(text.length>1&&ctx.measureText(text).width>size)text=text.slice(0,-2)+'…';return text;};
  ctx.fillText(fit(row),x,y+size+16+line*15);ctx.fillStyle='#91afc2';ctx.font='10px Consolas, monospace';ctx.fillText(fit(caption(profile)),x,y+size+48);ctx.restore();return true;
 }
 return {entry,resolve,hasScene,paint,caption,stats:()=>({decodedImages:images.size,readyImages:[...images.values()].filter(v=>v.ready).length,failedImages:[...images.values()].filter(v=>v.failed).length,maxImages})};
})();
if(typeof window!=='undefined'&&typeof paintPrintModel==='function'){
 const original=paintPrintModel;
 paintPrintModel=function(...args){const result=original(...args);CatalogVisuals.paint(args[0],args[1]);return result;};
}
