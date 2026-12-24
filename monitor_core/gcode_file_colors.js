/* File colours are a visual description of logical T0..Tn, never telemetry or
   proof of a physical tool/slot mapping. One cached metadata read per job. */
'use strict';
const GcodeFileColors=(()=>{
 const cache=new WeakMap();let pending=false;
 const valid=c=>typeof c==='string'&&/^#[0-9a-f]{6}$/i.test(c);
 function context(canvas,model){
  if(typeof models==='undefined'||typeof state==='undefined')return null;
  let id=canvas.closest?.('[data-model-panel]')?.dataset.modelPanel||(canvas.id==='gcode-canvas'&&typeof viewerPrinter!=='undefined'?viewerPrinter:null);
  if(!id){const matches=[...models].filter(([,t])=>t.model===model);if(matches.length!==1)return null;id=matches[0][0];}
  const task=models.get(id);if(task?.model!==model)return null;return {id,task,printer:state.printers?.find(p=>p.id===id),meta:state.models?.[id]};
 }
 function notify(){if(pending)return;pending=true;setTimeout(()=>{pending=false;if(typeof window!=='undefined')window.dispatchEvent(new Event('imaquina-reference-ready'));},16);}
 function read(canvas,model){
  // Explicit file metadata is supplied only by isolated tests/previews. Runtime
  // colour reads use the same registered file/version as the current task.
  if(model?.visualFileColors?.source?.startsWith('gcode-'))return model.visualFileColors;
  const c=context(canvas,model);if(!c||c.task.updated==null||c.meta?.updated!==c.task.updated)return {colors:[],source:'gcode-pending'};
  let records=cache.get(model);if(!records){records=new Map();cache.set(model,records);}const key=JSON.stringify([c.id,c.task.updated,c.meta.jobId]);let record=records.get(key);
  if(record)return record;
  record={colors:[],source:'gcode-pending'};records.set(key,record);while(records.size>32)records.delete(records.keys().next().value);
  if(typeof fetch==='function')fetch('/api/gcode-file-colors?id='+encodeURIComponent(c.id)+'&version='+encodeURIComponent(c.task.updated),{credentials:'same-origin',cache:'no-store'}).then(r=>{if(!r.ok)throw Error('file-colour-unavailable');return r.json();}).then(data=>{
   if(models.get(c.id)!==c.task||c.task.model!==model||state.models?.[c.id]?.updated!==c.task.updated||String(data.version)!==String(c.task.updated)||!data.available)return;
   record.colors=Array.isArray(data.colors)?data.colors.slice(0,16).map(v=>valid(v)?v.toUpperCase():null):[];record.source=typeof data.source==='string'?data.source:'gcode-no-colour';record.ambiguous=!!data.ambiguous;notify();
  }).catch(()=>{record.source='gcode-unavailable';notify();});return record;
 }
 function boundReading(canvas,model){
  const c=context(canvas,model),r=c&&state.readings?.[c.id];
  const now=Date.now()-(typeof serverOffset==='number'?serverOffset:0);
  if(!c||!r?.ok||!['printing','paused','heating','completed'].includes(r.status)||!Number.isFinite(r.timestamp)||now-r.timestamp>15000||now<r.timestamp-1000||c.meta?.activeBinding!==true||c.meta?.updated!==c.task.updated||!c.meta.jobId||c.meta.jobFilename!==r.filename)return null;
  return {...c,reading:r};
 }
 function visual(canvas,model,fallback){
  const record=read(canvas,model),filePalette=record.colors.some(valid)?Array.from({length:Math.max(4,fallback.length,record.colors.length)},(_,t)=>valid(record.colors[t])?record.colors[t]:'#7B8794'):fallback;
  const result={palette:filePalette,rollColors:record.colors,source:'gcode',activeColor:null};
  const c=boundReading(canvas,model);
  // Only the AD5X exposes this native file-tool -> material-slot assignment.
  // Physical hotend T0 and current slot are not a logical file-tool map.
  if(!c||c.printer?.protocol!=='flashforge'||!(c.printer.catalogId?c.printer.catalogId==='flashforge-ad5x':/^AD5X$/i.test(c.reading.machineModel||'')))return result;
  const r=c.reading,slots=r.slots||[],rollColors=Array.from({length:4},(_,i)=>{const rows=slots.filter(s=>s.slot===i+1);return rows.length===1&&valid(rows[0].color)?rows[0].color.toUpperCase():null;});
  if(!rollColors.some(valid))return result;
  const nativePalette=Array.from({length:Math.max(4,filePalette.length,...(model.tools||[]).map(t=>t+1))},()=> '#7B8794');
  for(const tool of model.tools||[]){const mappings=(r.planned||[]).filter(v=>v.tool===tool),slot=mappings.length===1?mappings[0].slot:null;if(Number.isInteger(slot)&&slot>=1&&slot<=4&&valid(rollColors[slot-1]))nativePalette[tool]=rollColors[slot-1];}
  const slot=r.slotChanging?null:r.displaySlot??r.reportedSlot;
  return {palette:nativePalette,rollColors,source:'printer-mapped-colours',activeColor:Number.isInteger(slot)&&slot>=1&&slot<=4?rollColors[slot-1]:null};
 }
 function palette(canvas,model,fallback){return visual(canvas,model,fallback).palette;}
 function rows(canvas,model){const record=read(canvas,model);return Array.from({length:4},(_,head)=>({head,color:valid(record.colors[head])?record.colors[head]:'#7B8794',status:valid(record.colors[head])?'reported':'unknown',source:record.source}));}
 return {read,rows,palette,context,visual,boundReading};
})();
if(typeof window!=='undefined'&&typeof paintPrintModel==='function'){
 const original=paintPrintModel;
 paintPrintModel=function(canvas,model,layerCount,palette,...rest){
  const c=GcodeFileColors.context(canvas,model),p=c?.printer,isC5P=p?.catalogId==='flashforge-creator-5-pro'||/^flashforge$/i.test(p?.brand||'')&&/creator[ -]?5[ -]?pro/i.test(p?.model||'');
  if(!model||!isC5P)return original(canvas,model,layerCount,palette,...rest);
  const prior=canvas._creatorSpools;canvas._creatorSpools=GcodeFileColors.rows(canvas,model);
  let displayPalette=GcodeFileColors.palette(canvas,model,palette);const playback=rest[2],map=typeof printVisualToolMap==='function'?printVisualToolMap(model,playback):null;
  // Original C5P painter expects a physical palette for its unverified
  // single-tool display map. Convert only that visual input, not the file/map.
  if(map&&!playback?.headAssignmentVerified&&GcodeFileColors.read(canvas,model).colors.some(v=>typeof v==='string')){const physical=[...displayPalette];for(const [logical,head] of Object.entries(map))physical[head]=displayPalette[+logical];displayPalette=physical;}

  try{const result=original(canvas,model,layerCount,displayPalette,...rest);const ctx=canvas.getContext('2d');ctx.save();ctx.fillStyle='#a4bdcc';ctx.font='10px Consolas, monospace';ctx.fillText(typeof I18n==='undefined'?'Colores del G-code':I18n.t('Colores del G-code'),18,canvas.height-53);ctx.restore();return result;}finally{canvas._creatorSpools=prior;}
 };
}
