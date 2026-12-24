'use strict';
const nativeMotionHealth=new Map();const nativeMotionFrames=new Map();let nativeMotionEvents=null;
function acceptNativeMotion(data){
 if(!data||!Number.isFinite(data.serverTime)||!data.printers||typeof data.printers!=='object')return;
 const seen=new Set();
 for(const [pid,h] of Object.entries(data.diagnostics||{})){if(state.printers?.some(p=>p.id===pid&&p.protocol==='moonraker')&&h&&typeof h.phase==='string')nativeMotionHealth.set(pid,{phase:h.phase.slice(0,80),errorType:typeof h.errorType==='string'?h.errorType.slice(0,80):null,httpStatus:Number.isInteger(h.httpStatus)?h.httpStatus:null,lastMessageMs:Number.isFinite(h.lastMessageMs)?h.lastMessageMs:null,sequence:Number.isInteger(h.sequence)?h.sequence:null});}
 for(const [pid,row] of Object.entries(data.printers)){
  const p=state.printers?.find(p=>p.id===pid),old=nativeMotionFrames.get(pid)?.row;
  if(p?.protocol!=='moonraker'||p.ip!==row.ip||Number(p.port)!==Number(row.port)||row.source!=='motion_report.live_position'||!Array.isArray(row.position)||row.position.length!==3||!row.position.every(Number.isFinite)||!Number.isInteger(row.activeTool)||!Number.isFinite(row.timestamp)||!Number.isInteger(row.sequence)||typeof row.session!=='string')continue;
  const age=data.serverTime-row.timestamp;if(age<0||age>1250)continue;
  seen.add(pid);
  if(old?.session===row.session&&old.sequence>=row.sequence)continue;
  nativeMotionFrames.set(pid,{row,age,received:performance.now()});
 }
 for(const pid of nativeMotionFrames.keys())if(!seen.has(pid))nativeMotionFrames.delete(pid);
}
function nativeLivePlayback(pid,task,playback,r){
 const p=state.printers?.find(p=>p.id===pid),sample=nativeMotionFrames.get(pid),model=task?.model,meta=state.models?.[pid];
 if(!playback||playback.demo||p?.protocol!=='moonraker'||model?.scene?.nativePositionMode!=='moonraker-live-position'||!sample||!r?.ok||!['printing','paused','heating'].includes(r.status)||!meta?.activeBinding)return playback;
 const row=sample.row,age=sample.age+performance.now()-sample.received,bed=model.scene.bed,xyz=row.position;
 const u1=typeof SnapmakerU1Live!=='undefined'&&SnapmakerU1Live.selected(p,model),profile=u1&&typeof machineRuntimeProfile==='function'?machineRuntimeProfile(p):null;
 const envelope=profile?.bedSize,limitX=Array.isArray(envelope)&&Number.isFinite(envelope[0])&&envelope[0]>=bed?.maxX?envelope[0]:bed?.maxX,limitY=Array.isArray(envelope)&&Number.isFinite(envelope[1])&&envelope[1]>=bed?.maxY?envelope[1]:bed?.maxY;
 if(age<0||age>1250||row.filename!==r.filename||row.filename!==meta.jobFilename||row.ip!==p.ip||Number(row.port)!==Number(p.port)||!['printing','paused'].includes(row.status)||row.activeTool<0||row.activeTool>=model.scene.physicalHeads||!bed||xyz[0]<bed.minX-40||xyz[0]>limitX+40||xyz[1]<bed.minY-40||xyz[1]>limitY+40||xyz[2]<-5||xyz[2]>2000)return playback;
 return {...playback,hideHead:false,toolLabelUnconfirmed:false,pose:{x:xyz[0],y:xyz[1],z:xyz[2],tool:row.activeTool,toolConfirmed:true,extruding:false,measured:true,liveStream:true,source:row.source,timestamp:row.timestamp,ageMs:Math.round(age)}};
}
function startNativeMotion(){
 const wanted=state.mode==='local'&&state.printers?.some(p=>p.protocol==='moonraker');
 if(!wanted){nativeMotionEvents?.close();nativeMotionEvents=null;nativeMotionFrames.clear();return;}
 if(nativeMotionEvents||typeof EventSource==='undefined')return;
 nativeMotionEvents=new EventSource('/api/motion-live');
 nativeMotionEvents.addEventListener('motion',event=>{try{acceptNativeMotion(JSON.parse(event.data));}catch{nativeMotionFrames.clear();}});
 nativeMotionEvents.onerror=()=>nativeMotionFrames.clear();
}
document.addEventListener('imaquina-panels-ready',startNativeMotion);
window.addEventListener('pagehide',()=>{nativeMotionEvents?.close();nativeMotionEvents=null;nativeMotionFrames.clear();});
