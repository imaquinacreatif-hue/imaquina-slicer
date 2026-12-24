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
