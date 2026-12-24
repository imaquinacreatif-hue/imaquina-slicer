/* Feedback only from fresh native observations. Never claim camera alignment
   from an uncalibrated head box, and never turn a layer boundary into exact XYZ. */
'use strict';
function supervisedPlayback(task,model,raw,validated,result,now,job){
 if(model.scene?.shared&&model.scene.physicalHeads>1&&model.scene.nativePositionMode!=='moonraker-live-position')return multiheadLayerRecovery(task,model,raw,validated,result,now,job);
 const d=raw?.nativeNotices?.detail,xyz=Array.isArray(raw?.position)?raw.position:d?.coordinate;
 const fresh=raw?.ok&&Number.isFinite(raw.timestamp)&&now>=raw.timestamp-1000&&now-raw.timestamp<=6000;
 const position=Array.isArray(xyz)&&xyz.length===3&&xyz.every(v=>Number.isFinite(v)&&Math.abs(v)<2000);
 if(position&&fresh&&model.scene?.nativePositionMode!=='ad5x-detail-coordinate'&&(model.scene?.physicalHeads===1||model.scene?.nativePositionMode==='moonraker-live-position')){
  const reading={...raw,position:xyz};return nativePathPlaybackView(task,model,reading,validated,result,now);
 }
 const key=job+'|'+raw?.filename,layer=validated?.layer,clock=task.commandClock;
 let s=task.supervisedBoundary;
 if(!s||s.key!==key)s=task.supervisedBoundary={key,stamp:null,layer:null,samples:0,offset:0,events:[]};
 // A layer counter bounds context, not the executed command or XYZ.
 // Retire the parallel display offset; keep the command clock authoritative.
 s.offset=0;
 const eligible=fresh&&raw.status==='printing'&&Number.isInteger(layer)&&layer>=2&&layer<=model.layers.length&&clock?.started&&!clock.thermalHeld&&!clock.suspended&&!clock.waiting&&!task.materialPlayback?.held&&!task.thermalExecution?.uncertain;
 if(raw?.timestamp!==s.stamp){
  const coherent=eligible&&s.stamp!=null&&raw.timestamp>s.stamp&&raw.timestamp-s.stamp<=15000&&raw.elapsed>s.elapsed&&layer>=s.layer&&layer<=s.layer+1;
  s.samples=coherent?s.samples+1:0;s.stamp=raw?.timestamp;s.elapsed=raw?.elapsed;s.layer=layer;
  const range=model.layerRanges?.[layer-1];
  if(coherent&&s.samples>=2&&range&&Number.isFinite(range.start)&&Number.isFinite(range.end)&&range.end>range.start){
   const time=result.time;
   if(time<range.start-.5||time>range.end+.5){
    s.events=s.events.concat({stamp:raw.timestamp,layer,reason:'native-layer-envelope-disagreement',fileTimeBefore:time,fileTimeAfter:time,adjustmentApplied:false,physicalSynchronizationVerified:false}).slice(-24);
   }
  }
 }
 return {time:result.time,hideHead:result.hideHead,estimated:true,source:'gcode-clock',events:s.events};
}
// Coarse layer-envelope recovery for shared multihead profiles. Never physical XYZ.
// Only a fresh, independently repeated native counter, advancing elapsed time,
// corroborated head and a barrier-free interval can reposition the one clock.
function multiheadLayerRecovery(task,model,raw,validated,result,now,job){
 const key=job+'|'+raw?.filename,c=task.commandClock;
 let s=task.multiheadRecovery;
 if(!s||s.key!==key||s.model!==model)s=task.multiheadRecovery={key,model,stamp:null,layer:null,samples:0,events:[]};
 const report=()=>({time:result.time,hideHead:result.hideHead,estimated:true,source:'gcode-clock',events:s.events});
 const layer=validated?.layer,detail=raw?.nativeNotices?.detail;
 const fresh=raw?.ok&&Number.isFinite(raw.timestamp)&&now>=raw.timestamp-1000&&now-raw.timestamp<=6000;
 const phase=model.phasePlan?.thermalOperations,thermal=task.thermalExecution,a=task.headAssignment;
 const eligible=fresh&&raw.status==='printing'&&c?.key===key&&c.started&&c.running&&!c.waiting&&!c.suspended&&!c.prepared&&!c.thermalHeld&&!task.materialPlayback?.held&&raw.slotChanging!==true&&!thermal?.active&&Number.isInteger(layer)&&layer>=2&&layer<=model.layers.length&&raw.layer===layer&&raw.layers===model.layers.length&&raw.progress>0&&raw.progress<100&&Number.isFinite(raw.elapsed)&&(!detail||detail.printLayer==null||detail.printLayer===layer)&&(!detail||detail.targetPrintLayer==null||detail.targetPrintLayer===model.layers.length)&&a?.model===model&&a.verified&&phase;
 // Once the estimated layer ends, hold its end instead of replaying it.
 // This is released by an observed native layer change, never by a timer.
 if(s.hold&&c?.key===key&&fresh&&raw.status==='printing'&&c.started&&!c.waiting&&!c.suspended&&!c.prepared&&!c.thermalHeld&&!thermal?.active){
  if(raw.layer===s.hold.layer&&validated?.layer===s.hold.layer&&raw.layers===model.layers.length&&(!detail||detail.printLayer==null||detail.printLayer===raw.layer)){
   c.time=s.hold.time;c.reason='waiting-confirmed-layer-boundary';c.running=false;
   return {time:c.time,hideHead:result.hideHead,estimated:true,source:'waiting-confirmed-layer-boundary',events:s.events};
  }
  if(raw.layer===validated?.layer&&raw.layer>s.hold.layer&&raw.layers===model.layers.length){delete s.hold;c.running=true;s.samples=0;}
 }
 if(!eligible){s.samples=0;return report();}
 if(s.stamp!=null&&raw.timestamp<=s.stamp)return report();
 const coherent=s.stamp!=null&&raw.timestamp-s.stamp<=15000&&raw.elapsed>s.elapsed&&layer>=s.layer&&layer<=s.layer+1;
 if(!coherent){s.samples=1;s.originStamp=raw.timestamp;s.originElapsed=raw.elapsed;}
 else if(layer!==s.layer){s.samples=1;s.originStamp=raw.timestamp;s.originElapsed=raw.elapsed;}
 else s.samples++;
 s.stamp=raw.timestamp;s.elapsed=raw.elapsed;s.layer=layer;
 const range=model.layerRanges?.[layer-1],time=result.time;
 if(s.samples<3||!range||!Number.isFinite(range.start)||!Number.isFinite(range.end)||range.end<=range.start||time>=range.start-.5&&time<=range.end+.5)return report();
 // First observation can be mid-layer. Only claim a coarse start, not the
 // within-layer seconds or the executed line. Further native boundaries can
 // correct accumulated drift without changing speed/duration formulas.
 const target=time<range.start?range.start:Math.max(range.start,range.end-.000001),lo=Math.min(time,target),hi=Math.max(time,target);
 const overlaps=(start,end)=>Number.isFinite(start)&&Number.isFinite(end)&&end>=lo-.000001&&start<=hi+.000001;
 const barrier=(phase.waits||[]).some(w=>overlaps(w.time,w.time))||(phase.operations||[]).some(o=>overlaps(o.start,Math.max(o.end,o.purgeEnd??o.end)))||(model.fixedTiming||[]).some(o=>overlaps(o.start,o.end));
 const unobservedBefore=(phase.waits||[]).some((w,i)=>i>=(thermal?.index??0)&&w.time<=target)||(phase.operations||[]).some((o,i)=>i>=(thermal?.next??0)&&o.start<=target);
 if(barrier||unobservedBefore){
  if(s.blockedLayer!==layer){s.events=s.events.concat({stamp:raw.timestamp,layer,reason:'layer-recovery-blocked-by-command-barrier',fileTimeBefore:time,adjustmentApplied:false,physicalSynchronizationVerified:false}).slice(-24);s.blockedLayer=layer;}
  return report();
 }
 const event={stamp:raw.timestamp,layer,reason:'corroborated-native-layer-envelope-estimate',fileTimeBefore:time,fileTimeAfter:target,adjustmentApplied:true,physicalSynchronizationVerified:false};
 c.time=target;c.reason='native-layer-envelope-estimate';
 if(time>range.end){s.hold={layer,time:target};c.running=false;c.reason='waiting-confirmed-layer-boundary';}
 if(thermal){thermal.uncertain=false;thermal.phaseUnconfirmed=false;}
 s.events=s.events.concat(event).slice(-24);s.samples=0;
 if(task.synchronizationHealth){const cursor=typeof commandPlaybackCursor==='function'?commandPlaybackCursor(model,target):typeof require==='function'?require('./gcode_timing.js').commandPlaybackCursor(model,target):null;task.synchronizationHealth={...task.synchronizationHealth,status:'estimated',reason:'native-layer-envelope-estimate',label:'Estimación reajustada a la capa nativa; posición exacta sin verificar',time:target,baseClockTime:target,cursor,physicalSynchronizationVerified:false};}
 return {time:target,hideHead:result.hideHead,estimated:true,source:'native-layer-envelope-estimate',events:s.events};
}

if(typeof module!=='undefined')module.exports={supervisedPlayback};
