'use strict';
function visualMotionFeedback(task,model,observation,raw,time,now){
 if(!observation||observation.status!=='observed-body-feature'||observation.job!==task.commandJob||!Number.isFinite(time))return null;
 const key=observation.job+'|'+observation.calibrationId;let s=task.visualMotion;
 if(!s||s.key!==key)s=task.visualMotion={key,samples:[],status:'collecting',lastStamp:null};
 if(s.lastStamp===observation.timestamp)return null;
 const fresh=now-observation.timestamp>=0&&now-observation.timestamp<=2000;
 if(!fresh||raw.status!=='printing'||task.commandClock?.thermalHeld||task.commandClock?.suspended){s.samples=[];s.status='held';return null;}
 if(s.lastStamp&&observation.timestamp-s.lastStamp>2000)s.samples=[];
 s.lastStamp=observation.timestamp;s.samples.push({stamp:observation.timestamp,point:observation.point,time});s.samples=s.samples.slice(-6);
 if(s.samples.length<5)return null;
 const first=s.samples[0],last=s.samples.at(-1),span=Math.hypot(last.point[0]-first.point[0],last.point[1]-first.point[1]);
 if(span<.025){s.status='insufficient-motion';return null;}
 const H=observation.bedHomography,range=model.layerRanges?.[raw.layer-1];if(!H||!range)return null;
 const pointAt=t=>{let lo=0,hi=model.moves.length-1;while(lo<hi){const mid=(lo+hi)>>1;if(model.moves[mid].end<t)lo=mid+1;else hi=mid;}const m=model.moves[lo];if(!m||m.timingKind==='macro'||t<m.start||t>m.end)return null;const f=printTimingFraction(model,m,t),x=m.x0+(m.x1-m.x0)*f,y=m.y0+(m.y1-m.y0)*f,q=H[2][0]*x+H[2][1]*y+H[2][2];return [(H[0][0]*x+H[0][1]*y+H[0][2])/q,(H[1][0]*x+H[1][1]*y+H[1][2])/q];};
 const scores=[];
 for(let offset=-20;offset<=20;offset+=.25){
  const ps=s.samples.map(v=>pointAt(v.time+offset));if(ps.some(v=>!v)||s.samples.some(v=>v.time+offset<range.start||v.time+offset>range.end))continue;
  const a=ps.map(v=>[v[0]-ps[0][0],v[1]-ps[0][1]]),b=s.samples.map(v=>[v.point[0]-first.point[0],v.point[1]-first.point[1]]);
  const den=a.reduce((v,p)=>v+p[0]**2+p[1]**2,0);if(den<.0001)continue;
  const scale=a.reduce((v,p,i)=>v+p[0]*b[i][0]+p[1]*b[i][1],0)/den;if(scale<.7||scale>1.4)continue;
  const error=Math.sqrt(a.reduce((v,p,i)=>v+(p[0]*scale-b[i][0])**2+(p[1]*scale-b[i][1])**2,0)/a.length);scores.push({offset,error});
 }
 scores.sort((a,b)=>a.error-b.error);const best=scores[0],other=scores.find(v=>best&&Math.abs(v.offset-best.offset)>=2);
 if(!best||best.error>.006||other&&other.error<best.error*1.5+.002){s.status='ambiguous';return null;}
 s.matchOffset=best.offset;s.error=best.error;s.sourceDelayKnown=observation.sourceDelayKnown===true;s.status=s.sourceDelayKnown?'correlated-estimate':'correlated-unknown-source-delay';
 // A matched body is still not a calibrated nozzle or physical timestamp.
 if(!s.sourceDelayKnown)return null;
 return {time:Math.max(range.start,Math.min(range.end,time+best.offset+observation.sourceDelayMs/1000)),source:'camera-relative-motion-estimate',physicalSynchronizationVerified:false};
}
if(typeof module!=='undefined')module.exports={visualMotionFeedback};
