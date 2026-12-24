/* U1 material presentation only. Never changes telemetry, tool maps or controls. */
'use strict';
const U1FileMaterials=(()=>{
 const records=new Map();
 const selected=p=>p?.protocol==='moonraker'&&(p.catalogId==='snapmaker-u1'||/^(?:snapmaker\s+)?u1$/i.test(p.model||'')&&(!p.brand||/^snapmaker$/i.test(p.brand)));
 const escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const numeric=x=>typeof x==='number'&&Number.isFinite(x)&&x>=0;
 function current(pid,record){const m=state.models?.[pid],r=state.readings?.[pid];return m?.activeBinding===true&&m.jobId===record.job&&m.updated===record.version&&m.jobFilename===record.filename&&r?.filename===record.filename;}
 function get(p){const m=state.models?.[p?.id],r=state.readings?.[p?.id];
  if(!selected(p)||!m?.activeBinding||!m.jobId||!m.jobFilename||m.jobFilename!==r?.filename)return null;
  let record=records.get(p.id);
  if(record?.job===m.jobId&&record.version===m.updated&&record.filename===m.jobFilename)return record;
  record={job:m.jobId,version:m.updated,filename:m.jobFilename,status:'loading',data:null};records.set(p.id,record);while(records.size>32)records.delete(records.keys().next().value);
  fetch('/api/u1-file-materials?id='+encodeURIComponent(p.id)+'&version='+encodeURIComponent(m.updated),{cache:'no-store',credentials:'same-origin'}).then(r=>{if(!r.ok)throw Error('metadata-unavailable');return r.json();}).then(d=>{
   if(records.get(p.id)!==record||!current(p.id,record))return;
   if(!d.available||d.version!==record.version||d.jobId!==record.job||d.filename!==record.filename)throw Error('binding-unavailable');
   record.data=d;record.status='ready';update(p.id);
  }).catch(()=>{if(records.get(p.id)===record){record.status='unavailable';update(p.id);}});
  return record;
 }
 function rows(p,r){const record=get(p),data=record?.status==='ready'&&current(p.id,record)?record.data:null,byTool=new Map((r?.planned||[]).filter(v=>Number.isInteger(v.tool)).map(v=>[v.tool,v]));
  for(const v of data?.materials||[]){if(!Number.isInteger(v.tool)||v.tool<0||v.tool>15)continue;const native=byTool.get(v.tool)||{tool:v.tool};byTool.set(v.tool,{...native,color:/^#[0-9a-f]{6}$/i.test(native.color||'')?native.color:v.color,material:native.material||v.material,grams:numeric(native.grams)?native.grams:v.grams});}
  return {record,data,rows:[...byTool.values()].sort((a,b)=>a.tool-b.tool)};
 }
 function content(p,r){const info=rows(p,r),chips=info.rows.map(v=>{const color=/^#[0-9a-f]{6}$/i.test(v.color||'')?v.color:'#7B8794',grams=numeric(v.grams)?v.grams.toFixed(2)+' g previstos':'gramaje no disponible';return '<span class="material-chip" title="'+escape(grams)+'"><i style="--spool-color:'+color+'"></i><small>T'+v.tool+' (archivo) · '+escape(v.material||'material no disponible')+'<br>'+escape(grams)+'</small></span>';}).join('');
  const total=numeric(info.data?.totalGrams)?'<p class="measurement-note">Total previsto del archivo: '+info.data.totalGrams.toFixed(2)+' g</p>':'';
  return '<div class="rail-title">Materiales previstos en el archivo · colores físicos sin confirmar</div><div class="material-chips">'+chips+'</div>'+total+'<p class="measurement-note">'+(info.record?.status==='loading'?'Leyendo metadatos del archivo vinculado…':info.record?.status==='unavailable'?'Metadatos completos no disponibles; se conservan los datos publicados.':'Orden T del archivo; cantidades previstas, no consumo real por cabezal.')+'</p>';
 }
 function render(p,r){return '<section class="material-rail" data-u1-file-materials="'+escape(p.id)+'">'+content(p,r)+'</section>';}
 function update(pid){const p=state.printers?.find(v=>v.id===pid),r=state.readings?.[pid];if(!p)return;for(const el of document.querySelectorAll('[data-u1-file-materials]'))if(el.dataset.u1FileMaterials===pid)el.innerHTML=content(p,r);}
 function fans(caps){if(!caps)return caps;return {...caps,presentationTitle:'Ventilación · canales reportados',presentationHint:' Vinculación de estos canales con cada cabezal sin confirmar.',fans:(caps.fans||[]).map(f=>({...f,label:f.channel==='moon:fan_generic cavity_fan'?'Ventilador de cámara · cavity_fan':f.channel==='moon:fan'?'Ventilador principal · canal fan':f.nativeName?'Canal '+f.nativeName:f.label}))};}
 function diagnostic(pid){const v=records.get(pid);return v?{status:v.status,version:v.version,jobId:v.job,filename:v.filename,data:v.data}:null;}
 const api={selected,render,fans,diagnostic};if(typeof window!=='undefined')window.ImaquinaU1Materials=api;return api;
})();
