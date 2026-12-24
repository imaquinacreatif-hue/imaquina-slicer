/* U1-only view adapter. Approved shared renderer, parser and other clocks stay exact.
   Live XYZ are matched in the reported tool origin; interpreter targets remain an explicitly weaker fallback. No claim of exact physical synchronization. */
'use strict';
const SnapmakerU1Live=(()=>{
 const sessions=new WeakMap();let installed=false;
 function selected(p,model){return p?.protocol==='moonraker'&&model?.scene?.nativePositionMode==='moonraker-live-position'&&model.scene.physicalHeads===4&&!model.scene.creatorProfile&&(p.catalogId==='snapmaker-u1'||/^snapmaker\s+u1$/i.test(p.model||'')||/^u1$/i.test(p.model||'')&&(!p.brand||/^snapmaker$/i.test(p.brand)));}
 function reference(raw){
  const live=raw.position,origin=raw.gcodeOriginShift;
  const xyz=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite);
  // gcodeOriginShift comes from the same native query and includes the active
  // tool origin. commandTransformDelta is NOT a frame correction: the report
  // shows a queued target over80mm away from live motion. Never subtract it.
  if(raw.positionSource==='motion_report.live_position'&&xyz(live)&&xyz(origin))return {xyz:live.map((v,i)=>v-origin[i]),source:'u1-live-xyz-origin-corrected',physicalTool:raw.activeTool};
  if(raw.commandedPositionSource==='gcode_move.gcode_position'&&raw.commandedPositionFrame==='gcode'&&raw.commandedPositionFilename===raw.filename&&xyz(raw.commandedPosition))return {xyz:raw.commandedPosition,source:'u1-interpreter-target-estimate',physicalTool:raw.activeTool};
  return null;
 }
 function boundLine(raw,meta){
  const c=raw?.u1FileCursor;
  return meta?.activeBinding===true&&c?.source==='byte-counted-bound-file'&&c.filename===raw.filename&&meta.jobFilename===raw.filename&&c.version===meta.updated&&Number.isInteger(c.lineUpperBound)&&c.lineUpperBound>=0?c.lineUpperBound:null;
 }
 function moveAt(model,time){let lo=0,hi=model.moves.length-1;while(lo<hi){const m=(lo+hi)>>1;if(model.moves[m].end<time)lo=m+1;else hi=m;}return model.moves[lo];}
 function match(model,raw,predicted,meta){
  const ref=reference(raw),u=raw.u1Native,xyz=ref?.xyz;
  if(!u?.hardwareValidated||u.changing||raw.toolHeadMapSource!=='snapmaker-u1-native-extruder-index'||raw.activeTool!==u.activePhysical||!Number.isInteger(raw.activeTool)||!ref)return null;
  const bed=model.scene.bed;if(!bed||xyz[0]<bed.minX||xyz[0]>bed.maxX||xyz[1]<bed.minY||xyz[1]>bed.maxY||xyz[2]<0)return null;
  const pose={x:xyz[0],y:xyz[1],z:xyz[2],tool:raw.activeTool,logicalTool:raw.activeTool,toolConfirmed:true};
  const upperLine=boundLine(raw,meta),layer=Number.isInteger(raw.layer)&&raw.layers===model.layers.length&&raw.layer>=1&&raw.layer<=model.layers.length?raw.layer-1:null;
  let scope='height-layer',searchPose=pose,layerZ=null;
  if(layer!==null&&upperLine!==null){
   let lo=0,hi=model.moves.length;while(lo<hi){const mid=(lo+hi)>>1;if(model.moves[mid].lineIndex<=upperLine)lo=mid+1;else hi=mid;}
   const last=lo-1,range=model.layerRanges[layer];layerZ=model.layers[layer]?.z;
   // Native Z can differ from sliced Z. Use the reported layer only as an
   // additional search constraint; retain measured Z for head/bed drawing.
   if(!range||last<0||model.moves[last].end<range.start||!Number.isFinite(layerZ)||Math.abs(xyz[2]-layerZ)>.15)return null;
   scope={from:range.start,to:Math.min(range.end,model.moves[last].end),toMove:last};searchPose={...pose,z:layerZ};
  }
  const found=ad5xPathMatch(model,searchPose,predicted,scope);
  if(found.status!=='matched')return null;
  const move=model.moves[found.index],role=model.phasePlan?.roles?.[found.index];
  const upper=boundLine(raw,meta);if(upper!==null&&Number.isInteger(move.lineIndex)&&move.lineIndex>upper)return null;
  if(move.changing||move.timingKind==='macro'||role===1||found.time<(model.phasePlan?.objectStart??0))return null;
  return {...found,...pose,stamp:raw.timestamp,source:ref.source,matchMode:layerZ===null?'height-layer':'reported-layer-xy',zResidual:layerZ===null?null:xyz[2]-layerZ};
 }
 function cursorTarget(model,raw,meta){
  const c=raw.u1FileCursor;
  if(c?.source!=='byte-counted-bound-file'||c.filename!==raw.filename||c.version!==meta?.updated||!Number.isInteger(c.lineUpperBound))return null;
  let lo=0,hi=model.moves.length;
  while(lo<hi){const mid=(lo+hi)>>1;if(model.moves[mid].lineIndex<=c.lineUpperBound)lo=mid+1;else hi=mid;}
  const index=lo-1,m=model.moves[index];
  if(!m||m.changing||m.timingKind==='macro'||model.phasePlan?.roles?.[index]===1)return null;
  return {time:Math.max(model.phasePlan?.objectStart||0,m.end-2),line:m.lineIndex,source:'u1-file-parser-estimate'};
 }
 function update(task,model,raw,meta,now,tick){
  const key=(meta?.jobId||'')+'|'+meta?.jobFilename+'|'+meta?.updated;
  let s=sessions.get(task);if(!s||s.model!==model||s.key!==key){s={key,model,time:0,target:0,stamp:null,pair:null,started:false,rate:0,tick,reason:'waiting-u1-reference',events:[]};sessions.set(task,s);}
  const dt=Math.max(0,Math.min(.25,(tick-s.tick)/1000));s.tick=tick;
  const bound=meta?.activeBinding===true&&raw?.filename&&meta.jobFilename===raw.filename&&task.updated===meta.updated;
  const fresh=raw?.ok&&Number.isFinite(raw.timestamp)&&now-raw.timestamp>=-1000&&now-raw.timestamp<=6000;
  const valid=bound&&fresh&&raw.status==='printing'&&raw.u1Native?.hardwareValidated&&!raw.u1Native.changing&&raw.elapsed>0&&raw.progress>0;
  if(!valid){s.rate=0;s.pair=null;s.parserSample=null;s.reason=!bound?'unbound':!fresh?'stale':raw.status!=='printing'?'paused-or-idle':raw.u1Native?.changing?'tool-change':'waiting-u1-reference';}
  else if(s.stamp==null||raw.timestamp>s.stamp){
   const prevStamp=s.stamp;s.stamp=raw.timestamp;
   if(prevStamp!=null&&raw.timestamp-prevStamp>15000){s.pair=null;s.rate=0;}
   let found=match(model,raw,s.started?s.target:Math.max(0,model.duration*(raw.progress||0)/100),meta);
   if(s.referenceSource==='u1-live-xyz-origin-corrected'&&found?.source!==s.referenceSource)found=null;
   const prev=s.pair,seconds=prev?(found?.stamp-prev.stamp)/1000:0,advance=prev&&found?found.time-prev.time:0;
   const moving=prev&&found&&Math.hypot(found.x-prev.x,found.y-prev.y,found.z-prev.z)>.02;
   const upper=boundLine(raw,meta),oldMove=s.started?moveAt(model,s.target):null;
   const disproved=upper!==null&&Number.isInteger(oldMove?.lineIndex)&&oldMove.lineIndex>upper&&found&&model.moves[found.index]?.lineIndex<=upper;
   const coherent=found&&prev&&found.source===prev.source&&found.tool===prev.tool&&seconds>0&&seconds<=15&&moving&&advance>0&&advance<=Math.max(30,seconds*8)&&(!s.started||found.time>=s.target-.05||disproved);
   if(coherent){
    if(!s.started||disproved||found.time-s.time>Math.max(30,seconds*8)){s.time=prev.time;s.events=[...s.events,{stamp:raw.timestamp,reason:disproved?'discarded-reference-beyond-verified-file-cursor':s.started?'rejoined-u1-reference':'joined-u1-reference',time:s.time}].slice(-24);}
    s.started=true;s.referenceSource=found.source;s.target=found.time;s.rate=Math.max(.01,(s.target-s.time)/seconds);s.acceptedAt=raw.timestamp;s.reason=found.source==='u1-live-xyz-origin-corrected'?'u1-native-path-estimate':'u1-commanded-estimate';
   }else if(!found){s.rate=0;s.reason='waiting-unambiguous-u1-reference';}
   else if(prev&&advance<-.05){s.rate=0;s.reason='u1-out-of-order-reference';}
   const parser=cursorTarget(model,raw,meta);
   if(!coherent&&parser&&parser.time>=s.target&&Number.isFinite(raw.cumulativeMeters)){
    const prior=s.parserSample,seconds=prior?(raw.timestamp-prior.stamp)/1000:0;
    const advancing=prior&&seconds>0&&seconds<=15&&raw.cumulativeMeters>prior.meters&&parser.line>prior.line;
    if(advancing){
     if(!s.started||parser.time-s.time>30)s.time=Math.max(0,Math.min(parser.time,prior.time));
     s.started=true;s.target=parser.time;s.rate=Math.max(.01,(s.target-s.time)/seconds);s.acceptedAt=raw.timestamp;s.referenceSource=parser.source;s.reason='u1-parser-bound-estimate';
    }
    s.parserSample={stamp:raw.timestamp,meters:raw.cumulativeMeters,line:parser.line,time:parser.time};
   }
   s.observations=[...(s.observations||[]),{stamp:raw.timestamp,source:reference(raw)?.source||null,xyz:reference(raw)?.xyz||null,tool:raw.activeTool,matched:!!found,time:found?.time??null,matchMode:found?.matchMode??null,zResidual:found?.zResidual??null}].slice(-24);s.pair=found;
  }
  if(valid&&s.started&&s.rate>0&&now-(s.acceptedAt??0)<=6000)s.time=Math.min(s.target,s.time+dt*s.rate);
  const moving=valid&&s.started&&s.rate>0&&now-(s.acceptedAt??0)<=6000;
  // Keep the standard diagnostic fields and head map for the original renderer.
  task.commandClock={key:(meta?.jobId||'')+'|'+raw?.filename,time:s.time,playbackTime:s.time,when:tick,started:s.started,waiting:!s.started,running:moving,suspended:!valid,reason:s.reason,stamp:raw?.timestamp,physicalSynchronizationVerified:false};
  const verified=!!(fresh&&raw.u1Native?.hardwareValidated);
  task.headAssignment={model,key:task.commandClock.key,map:verified?{...raw.toolHeadMap}:{},phase:verified?'native-tool-map':'stale',verified,logical:verified?raw.activeTool:null,observed:verified?raw.u1Native.activePhysical:null,revision:0,events:[],physicalColors:null,physicalSynchronizationVerified:false};
  task.u1Playback={key,reason:s.reason,time:s.time,target:s.target,acceptedAt:s.acceptedAt??null,events:s.events,parserCursor:raw?.u1FileCursor||null,source:s.referenceSource||reference(raw||{})?.source||'u1-reference-pending',observations:s.observations||[],physicalSynchronizationVerified:false};
  task.u1MotionPresentation=task.u1MotionPresentation||{source:'not-yet-painted',interpolated:false};
  task.u1MotionPresentation.installed=typeof window!=='undefined'&&window.ImaquinaU1Motion?.installed===true;
  const count=s.started?commandPlaybackCount(model,s.time):0;
  const view={count,nativeFeedbackApplied:true,playback:{time:s.time,hideHead:!s.started||!fresh,estimated:true,observationSource:s.referenceSource||reference(raw||{})?.source||'u1-reference-pending',telemetryHeld:!valid},label:s.started?'U1 · pieza y recorrido estimados con referencias G-code · capa simulada '+count+' / '+model.layers.length:'U1 · esperando dos referencias G-code coherentes para sincronizar'};
  if(valid&&s.started&&(!moving||s.time>=s.target-.000001))view.label='U1 · último avance conservado · esperando una referencia de movimiento';
  if(!valid&&s.started)view.label='U1 · último avance conservado · '+(s.reason==='stale'?'esperando lectura reciente':s.reason==='tool-change'?'cambio de cabezal':s.reason==='unbound'?'esperando vinculación del archivo':'máquina en pausa o sin movimiento confirmado');
  task.synchronizationHealth={key:task.commandClock.key,status:s.started?'commanded-path-estimate':'waiting',reason:s.reason,time:s.time,stamp:raw?.timestamp,parserCursor:raw?.u1FileCursor||null,source:s.referenceSource||reference(raw||{})?.source||'u1-reference-pending',observations:s.observations||[],physicalSynchronizationVerified:false};
  if(s.referenceSource==='u1-file-parser-estimate')view.label='U1 · simulación estimada por lectura del archivo · posición física mostrada por separado';
  if(fresh&&bound&&Array.isArray(raw.position)&&raw.position.length===3&&raw.position.every(Number.isFinite)){view.playback.u1BedZ=raw.position[2];view.playback.u1BedZSource='motion_report.live_position';const cursor=commandPlaybackCursor(model,s.time),ref=reference(raw);if(ref&&(!moving||s.referenceSource==='u1-file-parser-estimate'||raw.u1Native?.changing||cursor?.tool!==raw.activeTool))view.playback.pose={x:ref.xyz[0],y:ref.xyz[1],z:raw.position[2],tool:raw.activeTool,measured:true,extruding:false,source:'motion_report.live_position'};}
  return view;
 }
 function install(){if(installed)return;installed=true;const original=modelProgress,snapshot=typeof modelAnimationSnapshot==='function'?modelAnimationSnapshot:null;
  if(snapshot)modelAnimationSnapshot=function(pid){const result=snapshot(pid),p=state.printers.find(p=>p.id===pid),task=models.get(pid);return selected(p,task?.model)?{...result,uiRuntimeVersion:'0.1.0-alpha.16',u1MotionPresentation:{...(task?.u1MotionPresentation||{}),installed:typeof window!=='undefined'&&window.ImaquinaU1Motion?.installed===true,phase:typeof window!=='undefined'?window.ImaquinaU1Motion?.phase||'not-loaded':'no-window'},u1FileMaterials:typeof window!=='undefined'?window.ImaquinaU1Materials?.diagnostic(pid)||null:null,u1Playback:task?.u1Playback||null,commandCursorSource:task?.u1Playback?.source||'u1-reference-pending'}:result;};
  modelProgress=function(pid,model){const p=state.printers.find(p=>p.id===pid),raw=reading(pid);if(!selected(p,model))return original(pid,model);const task=models.get(pid);if(!task)return original(pid,model);const result=update(task,model,raw,state.models?.[pid],Date.now()-serverOffset,performance.now());if(typeof recordModelSynchronization==='function')recordModelSynchronization(pid,model,result);return result;};
 }
 if(typeof document!=='undefined'){if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',install);else install();}
 return {selected,reference,match,boundLine,cursorTarget,update,install};
})();
if(typeof module!=='undefined')module.exports=SnapmakerU1Live;

/* BUNDLED_U1_PRESENTATION_V16: single script load; keep sources below byte-identical. */
if(typeof window!=='undefined'&&typeof nativeLivePlayback==='function'&&typeof printPlaybackPose==='function'){
try{
/* U1 display interpolation only. The native stream, file cursor, deposited
 * geometry and bed Z remain independent. Never extrapolate unobserved motion. */
'use strict';
if(typeof window!=='undefined'&&!window.ImaquinaU1Motion)window.ImaquinaU1Motion={revision:16,installed:false,phase:'initializing'};
const U1MotionPresentation=(()=>{
 if(typeof window!=='undefined'&&window.ImaquinaU1Motion?.revision===16&&window.ImaquinaU1Motion.installed)return window.ImaquinaU1Motion;
 const sessions=new Map(),tag=Symbol('u1-observed-interval');
 const DELAY=300,MAX_GAP=500;
 function selected(pid,task){return typeof SnapmakerU1Live!=='undefined'&&SnapmakerU1Live.selected(state.printers?.find(p=>p.id===pid),task?.model);}
 const transfers=new WeakMap();
 function transfer(pid,task,playback,r,now){
  const meta=state.models?.[pid],line=SnapmakerU1Live.boundLine?.(r,meta)??null,key=JSON.stringify([meta?.jobId,meta?.updated,r?.filename]);
  let s=transfers.get(task);if(!s||s.key!==key){s={key,tool:r?.u1Native?.activePhysical,line,change:null};transfers.set(task,s);}
  if(task.updated!==meta?.updated||!meta?.activeBinding||r?.filename!==meta.jobFilename||!r?.ok||r.status!=='printing'||!Number.isFinite(r.timestamp)||Date.now()-(typeof serverOffset==='number'?serverOffset:0)-r.timestamp>6000||Date.now()-(typeof serverOffset==='number'?serverOffset:0)-r.timestamp < -1000){s.change=null;return null;}
  if(r.u1Native?.changing&&line!==null&&!s.change&&Number.isInteger(s.tool)&&s.line!==null){
   const changes=(task.model.toolChanges||[]).filter(c=>c.from===s.tool&&c.lineIndex>s.line&&c.lineIndex<=line);
   if(changes.length===1){const c=changes[0];s.change={...c,when:now};}
  }
  if(!r.u1Native?.changing&&r.u1Native?.hardwareValidated){s.tool=r.u1Native.activePhysical;const pending=line===null?null:(task.model.toolChanges||[]).find(c=>c.from===s.tool&&c.lineIndex>(s.line??-1)&&c.lineIndex<=line);s.line=pending?pending.lineIndex-1:line;s.change=null;}
  const c=s.change;if(!c)return null;
  const time=Math.min(c.end-.000001,c.start+Math.max(0,(now-c.when)/1000));
  return {...printHeadAt(task.model,time),measured:false,interpolated:false,u1Transfer:true,headTime:time,source:'u1-observed-change-profile-estimate'};
 }
 const original=nativeLivePlayback,originalPose=printPlaybackPose;
 nativeLivePlayback=function(pid,task,playback,r){
  if(state.mode==='local'&&selected(pid,task)&&typeof startNativeMotion==='function')startNativeMotion();
  const out=original(pid,task,playback,r);
  if(!selected(pid,task))return out;
  const sample=nativeMotionFrames.get(pid),pose=out?.pose,meta=state.models?.[pid],now=performance.now();
  const change=transfer(pid,task,playback,r,now);
  const coherent=task.updated===meta?.updated&&meta?.activeBinding&&meta.jobFilename===r.filename&&task?.commandClock?.key===(meta.jobId||'')+'|'+r.filename&&task.commandClock.running&&r.status==='printing'&&task?.u1Playback?.source==='u1-live-xyz-origin-corrected';
  function fallback(reason){

   const estimated=change||(coherent&&typeof printHeadAt==='function'?{...printHeadAt(task.model,out.time),measured:false,source:'u1-anchored-file-path-estimate'}:null);
   task.u1MotionPresentation={installed:true,reason,source:estimated?.source||pose?.source||'native-stream-unavailable',interpolated:false,streamState:typeof nativeMotionEvents==='undefined'?null:nativeMotionEvents?.readyState??null,transport:typeof nativeMotionHealth==='undefined'?null:nativeMotionHealth.get(pid)||null,referenceAgeMs:r?.timestamp?Date.now()-(typeof serverOffset==='number'?serverOffset:0)-r.timestamp:null,transfer:change?{from:change.fromTool,to:change.toTool,time:change.headTime}:null};
   if(estimated){Object.defineProperty(estimated,tag,{value:task.model});return {...out,hideHead:false,...(change?{toolLabelUnconfirmed:false}:{}),pose:estimated};}
   return out;
  }

  if(out===playback||!pose?.liveStream||r?.status!=='printing'||sample?.row.status!=='printing'){sessions.delete(pid);return fallback('native-stream-unavailable');}
  const row=sample.row,key=JSON.stringify([row.session,row.ip,row.port,row.filename,row.activeTool,meta?.jobId,meta?.updated]);
  let s=sessions.get(pid);const t=sample.received-sample.age;
  if(!s||s.key!==key||s.model!==task.model){s={key,model:task.model,points:[],sequence:-1};sessions.set(pid,s);}
  if(row.sequence!==s.sequence){
   const last=s.points.at(-1);
   if(last&&(t<=last.t||t-last.t>MAX_GAP))s.points=[];
   s.points.push({t,pose:{...pose}});s.sequence=row.sequence;
   if(s.points.length>8)s.points.shift();
  }
  const target=now-DELAY;while(s.points.length>2&&s.points[1].t<=target)s.points.shift();
  const a=s.points[0],b=s.points[1];
  const bed=task.model.scene?.bed;
  if(!b&&coherent&&bed&&row.position[0]>=bed.minX&&row.position[0]<=bed.maxX&&row.position[1]>=bed.minY&&row.position[1]<=bed.maxY&&!r.u1Native?.changing)return fallback('awaiting-native-sample-pair');
  // On startup, gaps or an exhausted buffer, hold an observed endpoint.
  // Paused, invalid, stale and tool/session transitions never interpolate.
  if(!b||target<a.t||target>=b.t){
   const held=target<a.t?a:s.points.at(-1);
   task.u1MotionPresentation={source:'motion_report.live_position',interpolated:false,bufferMs:DELAY,sequence:row.sequence};
   return {...out,pose:{...held.pose,ageMs:Math.round(now-held.t)}};
  }
  const f=(target-a.t)/(b.t-a.t),p={...b.pose,measured:false,interpolated:true,source:'u1-display-interpolation',timestamp:row.timestamp,ageMs:Math.round(now-t),bufferMs:DELAY};
  for(const axis of ['x','y','z'])p[axis]=a.pose[axis]+(b.pose[axis]-a.pose[axis])*f;
  Object.defineProperty(p,tag,{value:task.model});
  task.u1MotionPresentation={source:p.source,interpolated:true,bufferMs:DELAY,intervalMs:b.t-a.t,nativePosition:row.position.slice(),sequence:row.sequence};
  return {...out,pose:p};
 };
 printPlaybackPose=function(model,playback){
  const p=playback?.pose;
  if(p?.[tag]!==model)return originalPose(model,playback);
  if(p.u1Transfer)return p;
  if(!p.liveStream)return p;
  // Reuse the approved physical-head selection; only its display position is
  // interpolated. The renderer's existing "simulated nozzle" label is truthful.
  return {...originalPose(model,{...playback,pose:{...p,measured:true}}),measured:false,interpolated:true,source:p.source};
 };
 if(typeof modelAnimationSnapshot==='function'){
  const snapshot=modelAnimationSnapshot;
  modelAnimationSnapshot=function(pid){const result=snapshot(pid),task=models.get(pid);return selected(pid,task)?{...result,u1MotionPresentation:task?.u1MotionPresentation||null}:result;};
 }
 // Both the published 100ms timer and RAF use one budget per U1.
 // Never add a second independent stream of expensive scene repaints.
 const paints=new Map();
 const animated=(pid,task)=>sessions.has(pid)||['u1-anchored-file-path-estimate','u1-observed-change-profile-estimate'].includes(task?.u1MotionPresentation?.source);
 if(typeof paintModel==='function'){
  const originalPaint=paintModel;
  paintModel=function(pid){
   const task=models.get(pid);
   if(!selected(pid,task)||!animated(pid,task))return originalPaint(pid);
   const now=performance.now(),previous=paints.get(pid);
   if(previous&&previous.model===task.model&&now-previous.when<previous.budget)return;
   const result=originalPaint(pid),cost=performance.now()-now;
   paints.set(pid,{model:task.model,when:now,budget:Math.max(1000/30,Math.min(250,2*cost))});
   return result;
  };
 }
 let last=0;
 function frame(now){
  requestAnimationFrame(frame);
  if(document.hidden||now-last<1000/30)return;last=now;
  for(const [pid,task] of models){
   if(!selected(pid,task)||!animated(pid,task))continue;
   const el=document.querySelector('[data-model-panel="'+pid+'"]'),rect=el?.getBoundingClientRect();
   if(rect&&rect.bottom>0&&rect.top<window.innerHeight&&!el.closest?.('[hidden]'))paintModel(pid);
   // The approved viewer follow timer already draws every100ms. Do not add
   // another unbudgeted full viewer repaint here.
  }
 }
 if(typeof requestAnimationFrame==='function')requestAnimationFrame(frame);
 document.addEventListener('DOMContentLoaded',()=>{if(typeof startNativeMotion==='function')startNativeMotion();});
 window.addEventListener('pagehide',()=>{sessions.clear();paints.clear();});
 const api={revision:16,installed:true,phase:'initialized',delayMs:DELAY,maxGapMs:MAX_GAP,present:nativeLivePlayback,pose:printPlaybackPose};
 if(typeof window!=='undefined')window.ImaquinaU1Motion=api;
 return api;
})();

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

}catch(error){window.ImaquinaU1Motion={revision:16,installed:false,phase:'initialization-error',errorType:error?.name||'Error'};}
}
