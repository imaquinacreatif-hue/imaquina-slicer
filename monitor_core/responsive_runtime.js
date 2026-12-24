/* One progress evaluation per model/telemetry/frame. No clock formula changes. */
'use strict';
const ResponsiveRuntime=(()=>{
 const memo=new WeakMap(),counts=new WeakMap();let installed=false;
 function copy(v){return {...v,...(v.playback?{playback:{...v.playback,...(v.playback.pose?{pose:{...v.playback.pose}}:{})}}:{})};}
 function preserveAfterUiGap(task,raw,meta,now,tick){
  const c=task?.commandClock;
  if(!raw?.ok||raw.status!=='printing'||!meta?.activeBinding||meta.jobFilename!==raw.filename||task.updated!==meta.updated||!Number.isFinite(raw.timestamp)||now-raw.timestamp>6000||now<raw.timestamp-1000)return false;
  if(c&&c.key!==(meta.jobId||'')+'|'+raw.filename)return false;
  if(c&&Number.isFinite(c.lastElapsed)&&Number.isFinite(raw.elapsed)&&raw.elapsed<c.lastElapsed)return false;
  const jobKey=(meta.jobId||'')+'|'+raw.filename;let kept=false;for(const [clock,key] of [[c,jobKey],[task.layerClock,raw.filename],[task.playbackAnchor,jobKey],[task.fileOrigin,jobKey]])if(clock&&clock.key===key&&(!Number.isFinite(clock.lastElapsed)||!Number.isFinite(raw.elapsed)||raw.elapsed>=clock.lastElapsed)&&Number.isFinite(clock.when)&&tick-clock.when>15000){clock.when=tick;kept=true;}
  if(kept)task.uiResumePreserved={timestamp:raw.timestamp,source:'fresh-same-job-after-ui-gap',advancedSeconds:0};return kept;
 }
 let pending=null,scheduled=false,lastApplied=-Infinity;
 function queueState(data,apply,schedule=fn=>setTimeout(fn,40)){
  if(Number.isFinite(data.serverTime)&&data.serverTime<lastApplied)return;
  if(!pending||!Number.isFinite(pending.data.serverTime)||data.serverTime>=pending.data.serverTime)pending={data,apply};
  if(scheduled)return;scheduled=true;schedule(()=>{scheduled=false;const next=pending;pending=null;if(next){if(Number.isFinite(next.data.serverTime))lastApplied=next.data.serverTime;next.apply(next.data);}});
 }
 function wrap(original,clock=()=>performance.now()){
  return function(pid,model){const task=models.get(pid);if(!task)return original(pid,model);const count=counts.get(task)||{evaluations:0,reused:0};counts.set(task,count);const raw=reading(pid),meta=state.models?.[pid],epoch=Math.floor(clock()/(1000/60)),old=memo.get(task);
   if(old&&old.model===model&&old.raw===raw&&old.meta===meta&&old.epoch===epoch&&old.clock===task.commandClock&&old.demo===task.demoStarted){count.reused++;return copy(old.result);}
   preserveAfterUiGap(task,raw,meta,Date.now()-(typeof serverOffset==='number'?serverOffset:0),clock());count.evaluations++;const result=original(pid,model);memo.set(task,{model,raw,meta,epoch,clock:task.commandClock,demo:task.demoStarted,result:copy(result)});return copy(result);
  };
 }
 function keepCanvasSize(original){const sizes=new WeakMap();return function(panel){const canvas=panel.querySelector('.model-surface canvas'),task=models.get(panel.dataset.modelPanel),saved=canvas&&sizes.get(canvas);if(saved&&saved.model===task?.model&&saved.updated===task?.updated)return;const result=original(panel);if(canvas&&task?.model)sizes.set(canvas,{model:task.model,updated:task.updated});return result;};}
 function install(){if(installed)return;installed=true;resizeModelCanvas=keepCanvasSize(resizeModelCanvas);modelProgress=wrap(modelProgress);const style=document.createElement('style');style.textContent='.model-surface canvas{object-fit:contain}';document.head.appendChild(style);const snapshot=modelAnimationSnapshot;modelAnimationSnapshot=function(pid){const result=snapshot(pid),task=models.get(pid),camera=typeof cameras==='undefined'?null:cameras.get(pid);return {...result,progressEvaluations:task?counts.get(task)||null:null,uiResumePreserved:task?.uiResumePreserved||null,cameraDiagnostics:camera?.cameraDiagnostics||null};};}
 if(typeof document!=='undefined'){if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',install);else install();}
 return {wrap,keepCanvasSize,preserveAfterUiGap,queueState,install};
})();
if(typeof module!=='undefined')module.exports=ResponsiveRuntime;
