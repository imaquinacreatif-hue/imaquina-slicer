/* One bounded parser queue for the fleet; failures are visible and retry-limited. */
'use strict';
let modelQueue=Promise.resolve();
const pipelineStages=new Map(),pipelineSent=new Map();
const pipelineViewerId=globalThis.crypto?.randomUUID?.()||('viewer-'+Math.random().toString(36).slice(2));
function pipelineEvent(pid,meta,phase,extra={}){
 const row={viewerId:pipelineViewerId,id:pid,job:meta?.jobId,updated:meta?.updated,phase,...extra};pipelineStages.set(pid,{...row,at:performance.now()});
 const previous=pipelineSent.get(pid),now=performance.now();if(previous?.phase===phase&&now-previous.at<1000&&!extra.finalStatus)return;pipelineSent.set(pid,{phase,at:now});
 if(typeof api==='function')api('supervisor-report',row).catch(()=>{});
}
function queuedModelParse(text,options,progress=()=>{}){
 let cacheKey=null;
 const source=typeof text==='object'&&text?.url?text:null;let compactMode=!!source||text.length>32000000;
 const work=()=>new Promise((resolve,reject)=>{
  const superseded=()=>options.monitorId&&typeof state!=='undefined'&&state.models?.[options.monitorId]?.updated!==options.monitorUpdated;
  if(superseded()){reject(Error('parser-superseded'));return;}
  const worker=new Worker('/parse_worker.js');let timer,watch;
  const finish=(error,value)=>{clearTimeout(timer);clearInterval(watch);worker.terminate();error?reject(error):resolve(value);};
  const touch=()=>{clearTimeout(timer);timer=setTimeout(()=>finish(Error('parser-timeout')),180000);};touch();watch=setInterval(()=>{if(superseded())finish(Error('parser-superseded'));},1000);
  worker.onmessage=e=>{
   if(e.data.progress){touch();progress(e.data.progress);return;}
   if(e.data.error){if(!compactMode&&/supera la capacidad de esta vista|millón de segmentos|Archivo demasiado grande para animar/.test(e.data.error)){clearTimeout(timer);clearInterval(watch);worker.terminate();compactMode=true;progress({phase:'compact-retry'});work().then(resolve,reject);return;}finish(Error(e.data.error));return;}
   if(source&&cacheKey&&typeof saveLargeParsedCache==='function'){const payload={...e.data.model,layers:e.data.model.layers.map(layer=>({...layer}))};saveLargeParsedCache(cacheKey,payload).catch(()=>{});}
   if(!source&&cacheKey&&typeof structuredClone==='function'){const payload={...e.data.model,layers:e.data.model.layers.map(layer=>({...layer}))};saveParsedCache(cacheKey,payload).catch(()=>{});}
   const m=typeof hydratePrintModel==='function'?hydratePrintModel(e.data.model):e.data.model;
   if(m.packedVersion&&typeof hydratePrintModel!=='function'){finish(Error('parser-protocol-mismatch'));return;}
   if(options.shared&&(!machineModelProtocolValid(m,options)||m.phasePlan?.schema!==1)){finish(Error('parser-protocol-mismatch'));return;}
   finish(null,m);
  };
  worker.onerror=()=>finish(Error('parser-worker-error'));
  worker.postMessage({...(source?{source}:{gcode:text}),toolChange:compactMode?{...options,compact:true,maxSegments:(source?.bytes||text.length)>100000000?20000000:8000000,maxMoves:(source?.bytes||text.length)>100000000?24000000:10000000}:options});
 });
 const cachedWork=async()=>{
  if(source){
   if(typeof largeCacheProfile==='function')cacheKey=largeCacheProfile(source,options);
   if(cacheKey&&typeof readLargeParsedCache==='function'){const stored=await readLargeParsedCache(cacheKey);if(stored){if(options.monitorId&&typeof state!=='undefined'&&state.models?.[options.monitorId]?.updated!==options.monitorUpdated)throw Error('parser-superseded');const model=hydratePrintModel(stored);if(machineModelProtocolValid(model,options)&&model.phasePlan?.schema===1){progress({phase:'cached'});return model;}}}
   return work();
  }
  try{cacheKey=await parsedCacheKey(text,options);const stored=await readParsedCache(cacheKey);if(stored){if(options.monitorId&&typeof state!=='undefined'&&state.models?.[options.monitorId]?.updated!==options.monitorUpdated)throw Error('parser-superseded');const model=hydratePrintModel(stored);if(!options.shared||machineModelProtocolValid(model,options)&&model.phasePlan?.schema===1){progress({phase:'cached'});return model;}}}catch(_){cacheKey=null;}
  return work();
 };
 const result=modelQueue.then(cachedWork,cachedWork);modelQueue=result.catch(()=>{});return result;
}
if(typeof module!=='undefined')module.exports={queuedModelParse};

// Cache only parsed file data. Job identity, live clocks and corrections never persist.
const parsedCacheSchema='imaquina-parsed-324';
function parsedCacheDatabase(){
 if(typeof indexedDB==='undefined')return Promise.resolve(null);
 return new Promise(resolve=>{try{const request=indexedDB.open(parsedCacheSchema,1);request.onupgradeneeded=()=>request.result.createObjectStore('models');request.onsuccess=()=>resolve(request.result);request.onerror=()=>resolve(null);request.onblocked=()=>resolve(null);}catch(_){resolve(null);}});
}
async function parsedCacheKey(text,options){
 if(!globalThis.crypto?.subtle)return null;
 const profile={...options};delete profile.monitorId;delete profile.monitorUpdated;
 const stable=value=>Array.isArray(value)?value.map(stable):value&&typeof value==='object'?Object.fromEntries(Object.keys(value).sort().map(k=>[k,stable(value[k])])):value;
 const bytes=new TextEncoder().encode(text),hash=await crypto.subtle.digest('SHA-256',bytes);
 return parsedCacheSchema+':'+Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('')+':'+JSON.stringify(stable(profile));
}
async function readParsedCache(key){
 if(!key)return null;const db=await parsedCacheDatabase();if(!db)return null;
 return new Promise(resolve=>{try{const tx=db.transaction('models'),req=tx.objectStore('models').get(key);req.onsuccess=()=>resolve(req.result?.model||null);req.onerror=()=>resolve(null);tx.oncomplete=()=>db.close();tx.onabort=()=>{db.close();resolve(null);};}catch(_){db.close();resolve(null);}});
}
async function saveParsedCache(key,model){
 if(!key||!model.packedVersion)return;
 const buffers=typeof modelTransferBuffers==='function'?modelTransferBuffers(model):[];
 if(buffers.reduce((sum,b)=>sum+b.byteLength,0)>350*1024*1024)return;
 const db=await parsedCacheDatabase();if(!db)return;
 await new Promise(resolve=>{try{const tx=db.transaction('models','readwrite'),store=tx.objectStore('models');store.clear();store.put({model},key);tx.oncomplete=tx.onabort=tx.onerror=()=>{db.close();resolve();};}catch(_){db.close();resolve();}});
}

function uploadLargeGcode(file,pid,progress=()=>{}){
 if(!file||file.size<=0||file.size>512000000)return Promise.reject(Error('Usa un G-code de hasta 512 MB'));
 return new Promise((resolve,reject)=>{const xhr=new XMLHttpRequest();xhr.open('POST','/api/gcode-upload?id='+encodeURIComponent(pid)+'&name='+encodeURIComponent(file.name));xhr.setRequestHeader('Content-Type','application/octet-stream');xhr.upload.onprogress=e=>progress({phase:'uploading',current:e.loaded,total:e.total||file.size});xhr.onerror=()=>reject(Error('No se pudo enviar el G-code al monitor'));xhr.onabort=()=>reject(Error('El envío del G-code fue interrumpido'));xhr.onload=()=>{try{const data=JSON.parse(xhr.responseText);if(xhr.status<200||xhr.status>=300||data.error)throw Error(data.error||'No se pudo guardar el G-code');resolve(data);}catch(e){reject(e);}};xhr.send(file);});
}
