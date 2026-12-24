/* AD5X only: reconcile observed material waits and current-colour return
   paths. Preserve telemetry, file geometry/timing and all printer controls. */
'use strict';
const AD5XMaterialRecovery=(()=>{
 const api=typeof singleNozzleChanges==='function'?{singleNozzleChanges,ad5xPathMatch,ad5xNativeHead,commandPlaybackCount,filePlaybackPhase}:require('./gcode_timing.js');
 const plans=new WeakMap();
 function context(model,raw,now){
  if(model?.scene?.nativePositionMode!=='ad5x-detail-coordinate'||model.scene.creatorProfile||model.scene.physicalHeads!==1||!raw?.ok||raw.status!=='printing'||!Number.isFinite(raw.timestamp)||now-raw.timestamp>15000||now<raw.timestamp-1000||raw.slotChanging===true||!Number.isInteger(raw.loadedSlot)||raw.loadedSlot!==raw.displaySlot)return null;
  const rows=(raw.planned||[]).filter(v=>v.slot===raw.loadedSlot&&Number.isInteger(v.tool));
  if(rows.length!==1||(raw.planned||[]).filter(v=>v.tool===rows[0].tool).length!==1)return null;
  // Matcher-only view: retain every original move/index, enable its existing
  // logical-tool predicate. No physical-head metadata leaves this call.
  return {model,logical:rows[0].tool,matcherModel:{...model,scene:{...model.scene,physicalHeads:2}}};
 }
 function match(original,model,pose,predicted,scope,reading){
  return reading?.model===model&&!pose?.commanded?original(reading.matcherModel,{...pose,tool:reading.logical,toolConfirmed:true},predicted,scope):original(model,pose,predicted,scope);
 }
 function returnMatch(model,raw,g,pose){
  // A physical nozzle index is not a logical material. Accept only a unique
  // explicit current-slot -> file-tool binding from this job's native plan.
  const slot=raw.loadedSlot,selected=raw.displaySlot;
  if(!Number.isInteger(slot)||slot!==selected||raw.slotChanging===true)return null;
  const rows=(raw.planned||[]).filter(v=>v.slot===slot&&Number.isInteger(v.tool));
  if(rows.length!==1||(raw.planned||[]).filter(v=>v.tool===rows[0].tool).length!==1)return null;
  const tool=rows[0].tool,z=model.layers.map(v=>Math.abs(v.z-pose.z)),nearest=Math.min(...z);
  if(nearest>.08)return null;
  let plan=plans.get(model);if(!plan){const changes=api.singleNozzleChanges(model),blocks=[];let start=0,logical=model.moves[0]?.tool;
   for(const c of changes){blocks.push({from:start,to:c.time,tool:logical});start=c.time;logical=c.to;}blocks.push({from:start,to:model.duration,tool:logical});plans.set(model,plan={blocks});}
  const matches=[];
  for(let i=0;i<z.length;i++){if(z[i]>nearest+.015)continue;const range=model.layerRanges[i];if(!range)continue;
   for(const block of plan.blocks){if(block.tool!==tool)continue;const from=Math.max(g.time,range.start,block.from),to=Math.min(range.end,block.to-.00001);if(to<=from)continue;
    const match=api.ad5xPathMatch(model,pose,from,{from,to,depositionOnly:true});if(match.status==='ambiguous-path')return null;
    if(match.status==='matched'&&model.moves[match.index].lineIndex>(g.change?.line??-1))matches.push({...match,tool,slot,from,to});
   }
  }
  if(matches.length!==1)return null;return matches[0];
 }
 function recover(task,model,raw,view,now){
  const g=task.materialClock?.pending,c=task.commandClock;
  if(!g||!task.materialPlayback?.held||!(g.sawOutside||g.sawSlotChange))return false;
  let recovery=task.materialReturnRecovery;
  if(!recovery||recovery.key!==c.key||recovery.started!==g.started)recovery=task.materialReturnRecovery={key:c.key,started:g.started,stamp:null,pair:null};
  if(recovery.stamp!=null&&raw.timestamp<=recovery.stamp)return false;recovery.stamp=raw.timestamp;
  const pose=api.ad5xNativeHead(model,raw,now),b=model.scene.bed;
  const error=raw.nativeNotices?.detail?.errorCode;
  if(error!=null&&String(error)!==''&&String(error)!=='0'){recovery.pair=null;return false;}
  const thermal=(raw.thermals||[]).filter(v=>/cabezal|nozzle|extrud/i.test(v.name||'')&&v.target>=150);
  if(!pose||!b||pose.x<b.minX||pose.x>b.maxX||pose.y<b.minY||pose.y>b.maxY||thermal.some(v=>!Number.isFinite(v.actual)||Math.abs(v.actual-v.target)>2)){recovery.pair=null;return false;}
  const match=returnMatch(model,raw,g,pose),pair=recovery.pair,dt=pair?(raw.timestamp-pair.stamp)/1000:0;
  const coherent=match&&pair&&match.slot===pair.slot&&match.tool===pair.tool&&match.from===pair.from&&match.to===pair.to&&dt>0&&dt<=15&&match.time-pair.time>=.02&&match.time-pair.time<=dt*1.75+2;
  recovery.pair=match?{...match,stamp:raw.timestamp}:null;
  if(!coherent)return false;
  const time=Math.min(match.to,match.time+Math.max(0,Math.min(.5,(now-raw.timestamp)/1000))),material=task.materialClock;
  const event={reason:'confirmed-current-slot-and-deposition-return',startStamp:g.started,endStamp:raw.timestamp,line:g.change?.line??null,from:g.change?.from??null,to:match.tool,slot:match.slot,fileTimeBefore:g.time,fileTimeAfter:time,physicalSynchronizationVerified:false};
  material.events=material.events.concat(event).slice(-32);material.done=[...new Set(material.done.concat(material.changes.map((v,i)=>v.line<=model.moves[match.index].lineIndex?i:null).filter(v=>v!=null)))];material.pending=null;material.lastTime=time;material.stamp=raw.timestamp;
  task.materialPlayback={time,held:false,released:true,match,event,events:[...material.events]};
  const smooth=task.ad5xSmooth;smooth.matchStatus='reanchored';smooth.stamp=raw.timestamp;smooth.pose=pose;smooth.anchorTime=match.time;smooth.anchorStamp=raw.timestamp;smooth.lastMatchedStamp=raw.timestamp;smooth.recovery=null;smooth.events=(smooth.events||[]).concat({...event,stamp:raw.timestamp}).slice(-24);
  view.count=api.commandPlaybackCount(model,time);view.playback={...view.playback,time,hideHead:false};delete view.playback.pose;
  view.label='AD5X · recorrido retomado con dos posiciones y material reportados · sincronización estimada';
  c.playbackTime=time;c.playbackHeld=false;c.playbackPhase=typeof filePlaybackPhase==='function'?api.filePlaybackPhase(model,time):'object';
  if(task.ad5xNativeHead){task.ad5xNativeHead.displaySource='gcode-between-native-observations';task.ad5xNativeHead.motionPhase={...task.ad5xNativeHead.motionPhase,status:'reanchored',lastMatchedStamp:raw.timestamp};}
  return true;
 }
 function reconcile(task,model,raw,view,now){
  const c=task?.commandClock,s=task?.ad5xSmooth,m=task?.materialPlayback;
  if(model?.scene?.nativePositionMode!=='ad5x-detail-coordinate'||model.scene.creatorProfile||model.scene.physicalHeads!==1||!c?.started||!c.running||c.waiting||c.suspended||!s||s.key!==c.key||!m||!(m.held||m.released)||!Number.isFinite(m.time)||!raw?.ok||raw.status!=='printing'||!Number.isFinite(raw.timestamp)||now-raw.timestamp>15000||now<raw.timestamp-1000){if(task?.materialReturnRecovery)task.materialReturnRecovery.pair=null;return view;}
  recover(task,model,raw,view,now);
  const current=task.materialPlayback;const time=Math.max(0,Math.min(model.duration,current.time));
  // Original release or the two-sample current-material recovery above;
  // no timer bypasses native motion, material, freshness or thermal guards.
  const prior=c.time;c.time=time;s.offset=0;s.target=0;s.lastBase=time;s.lastTime=time;
  task.materialRecovery={key:c.key,phase:current.held?'material-wait':'confirmed-return',stamp:raw.timestamp,fileTime:time,discardedWaitSeconds:(task.materialRecovery?.key===c.key?task.materialRecovery.discardedWaitSeconds:0)+Math.max(0,prior-time),physicalSynchronizationVerified:false};
  return view;
 }
 return {reconcile,returnMatch,context,match};
})();
if(typeof ad5xPlaybackView==='function'){
 const approvedAD5XPlaybackView=ad5xPlaybackView,approvedAD5XMatch=ad5xPathMatch;let currentMaterial=null;
 ad5xPathMatch=function(model,pose,predicted,scope='local'){return AD5XMaterialRecovery.match(approvedAD5XMatch,model,pose,predicted,scope,currentMaterial);};
 ad5xPlaybackView=function(task,model,raw,r,result,now){const prior=currentMaterial;currentMaterial=(!model.phasePlan||task?.startupClock?.objectStarted||task?.startupPlayback?.objectStarted||task?.commandClock?.objectStarted)?AD5XMaterialRecovery.context(model,raw,now):null;try{return AD5XMaterialRecovery.reconcile(task,model,raw,approvedAD5XPlaybackView(task,model,raw,r,result,now),now);}finally{currentMaterial=prior;}};
}
if(typeof module!=='undefined')module.exports=AD5XMaterialRecovery;
