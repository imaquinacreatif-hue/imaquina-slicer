/* Estimated animation pacing from observed native layer transitions.
 * No printer speed is manufactured. G-code geometry and native telemetry stay intact.
 */
'use strict';
function layerPlaybackTime(task,r,start,end,modelDuration,now,fixedTiming=[],paceKey=null,tick=now){
 if(!task||!Number.isFinite(start)||!Number.isFinite(end)||end<start)return start;
 const fixedSeconds=(a,b)=>fixedTiming.reduce((n,v)=>n+Math.max(0,Math.min(b,v.end)-Math.max(a,v.start)),0);
 const advance=(a,b,wall,rate)=>{let t=a;for(const v of fixedTiming){if(v.end<=t||v.start>=b)continue;const boundary=Math.max(t,Math.min(b,v.start)),travel=(boundary-t)/rate;if(wall<=travel)return Math.min(b,t+wall*rate);wall-=travel;t=boundary;const wait=Math.min(b,v.end)-t;if(wall<=wait)return t+wall;wall-=wait;t+=wait;}return Math.min(b,t+wall*rate);};
 const duration=end-start,key=r.filename||'',fresh=!Number.isFinite(r.timestamp)||now-r.timestamp<=15000&&now>=r.timestamp-1000;
 let c=task.layerClock;
 const etaRate=()=>Number.isFinite(r.remaining)&&r.remaining>0&&modelDuration>start?Math.min(paceKey==null?1:4,Math.max(.000001,modelDuration-start-fixedSeconds(start,modelDuration))/Math.max(.000001,r.remaining-fixedSeconds(start,modelDuration))):1;
 const median=values=>{const a=values.slice().sort((x,y)=>x-y);return a[Math.floor(a.length/2)];};
 if(!c||c.key!==key){c={key,layer:r.layer,start,end,time:start,when:tick,active:0,fixed:fixedSeconds(start,end),complete:false,rates:[],ratesByPattern:{},paceKey,rate:etaRate(),running:r.status==='printing'&&fresh,lastStamp:r.timestamp,lastElapsed:r.elapsed};task.layerClock=c;}
 const resetElapsed=Number.isFinite(r.elapsed)&&Number.isFinite(c.lastElapsed)&&r.elapsed+5<c.lastElapsed;
 // Regressing or skipped telemetry is not evidence for the duration of a layer.
 const forward=r.layer>c.layer,regressed=r.layer<c.layer,consecutive=r.layer===c.layer+1;
 const gap=tick-c.when,continuous=gap>=0&&gap<=15000&&fresh&&c.running&&r.status==='printing';
 if(continuous){c.active+=gap/1000;if(!forward&&!regressed&&!resetElapsed)c.time=advance(c.time,c.end,gap/1000,c.rate);}
 else if(gap>15000||!fresh)c.complete=false;
 if(forward||regressed||resetElapsed){
  if(forward&&r.layer===c.layer+1&&!resetElapsed&&c.complete&&continuous&&c.active>=(paceKey==null?9:1)&&c.end>c.start){
   const rate=(c.end-c.start-c.fixed)/(c.active-c.fixed);
   if(Number.isFinite(rate)&&rate>0&&rate<=4){
    if(c.paceKey==null)c.rates=[...c.rates,rate].slice(-5);
    else c.ratesByPattern[c.paceKey]=[...(c.ratesByPattern[c.paceKey]||[]),rate].slice(-5);
   }
  }
  if(regressed||resetElapsed||r.layer!==c.layer+1){c.rates=[];c.ratesByPattern={};}
  if(paceKey!=null)c.rates=c.ratesByPattern[paceKey]||[];
  c.paceKey=paceKey;
  c.layer=r.layer;c.start=start;c.end=end;c.fixed=fixedSeconds(start,end);c.time=start;c.active=0;c.complete=forward&&!resetElapsed&&continuous&&consecutive;
  c.rate=c.rates.length?median(c.rates):etaRate();
 }
 c.when=tick;c.running=r.status==='printing'&&fresh;c.lastStamp=r.timestamp;c.lastElapsed=r.elapsed;
 task.followLayer=r.layer;task.layerEstimate=Math.max(start,Math.min(end,c.time));
 return task.layerEstimate;
}
// Joining a running Creator job has no trustworthy intra-layer start point.
// Observe a fresh native boundary before starting the approved layer clock.
// tick measures browser elapsed time; now is server-corrected only for freshness.
// Server-offset updates may move now backwards without a disconnect or job reset.
function layerPlaybackAnchor(task,r,totalLayers,now,jobKey='',tick=now){
 if(!task)return false;
 const key=jobKey+'|'+(r?.filename||''),stamp=r?.timestamp;
 const fresh=Number.isFinite(stamp)&&now-stamp<=15000&&now>=stamp-1000;
 const valid=Number.isInteger(r?.layer)&&r.layer>=1&&r.layer<=totalLayers&&r.layers===totalLayers;
 const preparation=fresh&&['printing','heating'].includes(r?.status)&&(r?.layer===0||r?.elapsed===0);
 let a=task.playbackAnchor;
 const hardReason=!a?'initial':a.key!==key?'job-change':tick<a.when?'monotonic-reset':tick-a.when>15000?'render-gap':!fresh?'stale-reading':!a.fresh?'freshness-recovered':null;
 const record=reason=>{const event={reason,from:a?.layer,layer:r?.layer,elapsed:r?.elapsed,stamp,tick};const events=a?.events||[];if(!events.length||events.at(-1).reason!==reason||events.at(-1).stamp!==stamp)events.push(event);return events.slice(-24);};
 const reset=reason=>{const events=record(reason),started=['initial','job-change'].includes(reason)?false:!!a?.started,sawPreparation=preparation&&!started;a=task.playbackAnchor={key,layer:r?.layer,when:tick,stamp,elapsed:r?.elapsed,fresh,preparing:preparation,started,sawPreparation,phase:sawPreparation?'preparing':'waiting-boundary',ready:false,boundaryStarted:false,lastReset:reason,events};delete task.layerClock;};
 if(hardReason)reset(hardReason);
 else if(preparation&&a.started){reset('elapsed-regression');}
 else if(preparation){
  if(!a.sawPreparation||a.ready){a.events=record('preparation');delete task.layerClock;}
  a.sawPreparation=true;a.ready=false;a.boundaryStarted=false;a.phase='preparing';
 }else if(a.sawPreparation&&valid&&r.status==='printing'&&Number.isFinite(r.elapsed)&&r.elapsed>0){
  // Preparation may report preliminary/stale layer indices. The observed
  // transition to positive print time is the start signal, even if layer2
  // follows a higher preparation counter. No global-time replay is used.
  delete task.layerClock;a.ready=true;a.started=true;a.sawPreparation=false;
  a.boundaryStarted=r.layer===1&&r.elapsed<=3;
  a.phase='tracking';a.lastBoundary='print-start-after-preparation';a.events=record(a.lastBoundary);
 }else{
  const elapsedReset=Number.isFinite(r?.elapsed)&&Number.isFinite(a.elapsed)&&r.elapsed+5<a.elapsed;
  const regressed=Number.isInteger(r?.layer)&&Number.isInteger(a.layer)&&r.layer<a.layer;
  if(elapsedReset||regressed)reset(elapsedReset?'elapsed-regression':'layer-regression');
  else{
   const boundary=fresh&&stamp>a.stamp&&valid&&r.status==='printing'&&Number.isInteger(a.layer)&&a.layer>=1&&r.layer>a.layer;
   if(!valid)a.ready=false;
   if(boundary){const consecutive=r.layer===a.layer+1;if(!a.ready){delete task.layerClock;a.boundaryStarted=consecutive;}a.ready=true;a.started=true;a.lastBoundary=consecutive?'consecutive':'forward-skip';a.phase='tracking';a.events=record(a.lastBoundary);}
  }
 }
 a.layer=r?.layer;a.when=tick;a.stamp=stamp;a.elapsed=r?.elapsed;a.fresh=fresh;a.preparing=preparation;
 return a.ready&&valid&&fresh;
}
// Validate only animation's layer input. Raw native readings remain untouched.
function creatorAnimationReading(task,model,r,now,jobKey=''){
 if(!task||!model?.scene?.creator||!r)return r;
 const key=jobKey+'|'+(r.filename||''),stamp=r.timestamp;
 let c=task.layerValidation;
 if(c&&c.key===key&&Number.isFinite(c.lastStamp)&&stamp<c.lastStamp)return {...r,layer:c.layer,elapsed:c.elapsed,timestamp:c.lastStamp};
 const fresh=Number.isFinite(r.timestamp)&&now-r.timestamp<=15000&&now>=r.timestamp-1000;
 if(!fresh||r.layers!==model.layers.length||!['printing','heating','paused'].includes(r.status))return r;
 if(!c||c.key!==key||Number.isFinite(r.elapsed)&&Number.isFinite(c.elapsed)&&r.elapsed+5<c.elapsed)c=task.layerValidation={key,layer:null,prepared:false,lastStamp:null,elapsed:r.elapsed,pending:null,events:[]};
 if(stamp<c.lastStamp)return {...r,layer:c.layer};
 if(stamp===c.lastStamp)return {...r,layer:c.layer};
 c.lastStamp=stamp;c.elapsed=r.elapsed;c.rawLayer=r.layer;
 const record=reason=>{c.reason=reason;c.events=[...c.events,{stamp,elapsed:r.elapsed,rawLayer:r.layer,nativeDetailLayer:r.nativeNotices?.detail?.printLayer??null,source:r.creatorProgressSource||r.layerSource||'connector',layer:c.layer,reason}].slice(-32);return {...r,layer:c.layer};};
 if(Number.isInteger(r.nativeNotices?.detail?.printLayer)&&r.nativeNotices.detail.printLayer!==r.layer)return record('native-normalized-layer-conflict');
 if(r.layer===0||r.elapsed===0){c.layer=0;c.prepared=true;c.pending=null;return record('observed-preparation');}
 const n=r.layer;
 if(!Number.isInteger(n)||n<1||n>model.layers.length)return record('invalid-native-layer');
 if(n===c.layer){c.pending=null;if(c.backward)delete c.backward;
  const f=c.forwardProgress;
  if(c.counterConflict&&f?.layer===n&&stamp>f.stamp&&r.elapsed>f.elapsed){f.count++;f.stamp=stamp;f.elapsed=r.elapsed;if(f.count>=3){c.counterBoundaryConfirmed=true;return record('confirmed-consecutive-layer-after-conflict');}}
  return record('matching-trusted-layer');}
 if(c.layer!=null&&c.layer>=1&&n<c.layer){
  c.pending=null;const b=c.backward;
  c.backward=b&&n===b.layer&&stamp-b.stamp<=15000?{layer:n,count:b.count+1,stamp,first:b.first}:{layer:n,count:1,stamp,first:stamp};
  if(c.backward.count>=3&&stamp-c.backward.first>=2500){c.layer=n;c.prepared=false;c.counterConflict=true;delete c.backward;return record('reconciled-repeated-native-layer');}
  return record('ignored-backward-layer');
 }
 if(c.backward)delete c.backward;
 const accept=reason=>{if(reason==='consecutive-forward'&&c.counterConflict)c.forwardProgress={layer:n,stamp,elapsed:r.elapsed,count:1};c.layer=n;c.pending=null;c.prepared=false;return record(reason);};
 // A job observed preparing may start on native layer1 or2. Large initial
 // counters must also be physically plausible against the file timeline.
 if(c.prepared&&n<=2)return accept('first-layer-after-preparation');
 if(c.layer>=1&&n===c.layer+1)return accept('consecutive-forward');
 if(c.layer==null||c.layer===0){
  const first=model.layerRanges?.[0]?.start,range=model.layerRanges?.[n-1];
  if(n>2&&Number.isFinite(first)&&Number.isFinite(range?.start)&&Number.isFinite(r.elapsed)){
   const a=first,b=range.start,fixed=(model.fixedTiming||[]).reduce((sum,v)=>sum+Math.max(0,Math.min(b,v.end)-Math.max(a,v.start)),0),earliest=Math.max(0,b-a-fixed)/4+fixed;
   if(earliest>r.elapsed+30){c.pending=null;return record('implausible-initial-layer');}
  }
  if(!c.prepared)return accept('initial-plausible-layer');
 }
 const pending=c.pending;
 if(c.counterConflict){
  const coherent=pending&&n>=pending.layer&&n<=pending.layer+1&&stamp-pending.stamp<=15000;
  const seen=coherent?pending.seen+1:1,first=coherent?pending.stamp:stamp,origin=coherent?pending.origin:n;
  if(seen>=3&&n>origin&&stamp-first>=2500)return accept('confirmed-progressing-layer-after-conflict');
  c.pending={layer:n,origin,stamp:first,lastStamp:stamp,seen};return record('unconfirmed-forward-layer');
 }
 if(pending&&stamp-pending.stamp>=2500&&(n===pending.layer||n===pending.layer+1))return accept('confirmed-forward-layer');
 c.pending={layer:n,stamp};return record('unconfirmed-forward-layer');
}

// An observed new job starts at the file origin, not at a provisional native
// counter. This is a local animation index; raw telemetry is never rewritten.
function creatorFileOriginReading(task,model,raw,r,now,jobKey='',tick=now){
 if(!task||!model?.scene?.creator||!raw||!r)return r;
 const key=jobKey+'|'+(raw.filename||''),fresh=Number.isFinite(raw.timestamp)&&now-raw.timestamp<=15000&&now>=raw.timestamp-1000;
 let s=task.fileOrigin;
 if(!s||s.key!==key)s=task.fileOrigin={key,observedPreparation:false,active:false,abandoned:false,offset:null,when:tick,lastElapsed:raw.elapsed};
 if(!fresh||raw.layers!==model.layers.length||!['printing','heating','paused'].includes(raw.status)){if(s.active){s.active=false;s.abandoned=true;s.reason='invalid-reading';}return r;}
 if(s.abandoned)return r;
 if(s.active&&raw.timestamp<r.timestamp)return {...r,layer:s.animationLayer||1};
 if(tick<s.when||tick-s.when>15000||s.active&&raw.elapsed===0||Number.isFinite(raw.elapsed)&&Number.isFinite(s.lastElapsed)&&raw.elapsed+5<s.lastElapsed){s.abandoned=true;s.active=false;s.reason='interrupted';delete task.layerClock;return r;}
 s.when=tick;s.lastElapsed=raw.elapsed;s.rawLayer=raw.layer;s.validatedLayer=r.layer;
 const prep=['printing','heating'].includes(raw.status)&&(raw.layer===0||raw.elapsed===0);
 if(prep&&!s.active){s.observedPreparation=true;s.lastPrepStamp=raw.timestamp;s.reason='observed-preparation';return {...r,layer:0};}
 if(!s.active){
  if(!s.observedPreparation||raw.status!=='printing'||!Number.isFinite(raw.elapsed)||raw.elapsed<=0)return r;
  s.active=true;s.reason='file-origin';s.startedStamp=raw.timestamp;
  s.seedSeconds=Math.min(raw.elapsed,Math.max(0,(raw.timestamp-s.lastPrepStamp)/1000),3);
  const prelude=model.layerRanges?.[0]?.start||0,intervals=[...(model.fixedTiming||[]),...(prelude>0?[{start:0,end:prelude}]:[])].sort((a,b)=>a.start-b.start);
  s.preludeEnd=prelude;s.fixedTiming=[];
  for(const v of intervals){const last=s.fixedTiming.at(-1);if(last&&v.start<=last.end)last.end=Math.max(last.end,v.end);else s.fixedTiming.push({...v});}
  delete task.layerClock;delete task.playbackAnchor;
  task.playbackAnchor={key,layer:0,when:tick,stamp:raw.timestamp-1,elapsed:0,fresh:true,preparing:true,started:false,sawPreparation:true,phase:'preparing',ready:false,boundaryStarted:false,events:[]};
 }
 if(s.offset==null&&Number.isInteger(r.layer)&&r.layer>=1&&r.layer<=2){s.offset=r.layer-1;s.nativeBase=r.layer;s.calibratedStamp=raw.timestamp;}
 let layer=s.offset==null?1:Math.max(1,Math.min(model.layers.length,(Number.isInteger(r.layer)?r.layer:1)-s.offset));
 // Startup counters may advance1->2 while the first purge is still running.
 // Never turn that counter into a completed layer by skipping pending paths.
 // This is local sequence protection, not a measured physical layer boundary.
 if(!s.firstPathComplete){
  const c=task.layerClock;
  if(c?.layer===1&&c.time>=c.end-1e-6)s.firstPathComplete=true;
  if(layer>1&&!s.firstPathComplete){
   s.pendingFirstBoundary=layer;s.reason='first-layer-path-pending';
   if(!s.earlyFirstBoundary)s.earlyFirstBoundary={stamp:raw.timestamp,elapsed:raw.elapsed,rawLayer:raw.layer,time:c?.time??0,end:c?.end??model.layerRanges?.[0]?.end};
   if(c)c.complete=false; // A deferred local boundary is not a measured layer.
   layer=1;
  }else if(s.firstPathComplete&&s.pendingFirstBoundary){
   if(c)c.complete=false;
   s.pendingFirstBoundary=null;s.reason='first-layer-path-complete';
  }
 }
 // If the physical counter is capped at totalLayers with a one-count startup
 // offset, the remaining final path is played rather than silently omitted.
 const n=model.layers.length,c=task.layerClock,last=model.layerRanges?.[n-1];
 if(raw.status==='printing'&&s.offset===1&&r.layer===n&&c?.layer===n-1&&c.time>=c.end-1e-6&&last&&Number.isFinite(raw.remaining)&&raw.remaining>=0){
  const fixed=(model.fixedTiming||[]).reduce((sum,v)=>sum+Math.max(0,Math.min(last.end,v.end)-Math.max(last.start,v.start)),0),wall=fixed+Math.max(0,last.end-last.start-fixed)/Math.max(.000001,c.rate);
  if(raw.remaining<=wall+3)s.estimatedFinalLayer=true;
 }
 if(s.estimatedFinalLayer)layer=n;
 s.animationLayer=layer;
 return {...r,layer};
}

// Display-only compensation for the user's measured constant3.5s delay.
// Never changes the learned clock, crosses its current layer, or fabricates XY.
function creatorPlaybackLeadTime(task,model,time,wallSeconds=3.5){
 const c=task?.layerClock;
 if(!model?.scene?.creator||!c||!Number.isFinite(time)||time<c.start||time>c.end||!Number.isFinite(c.rate)||c.rate<=0||!Number.isFinite(wallSeconds)||wallSeconds<=0)return time;
 const fixed=task.fileOrigin?.active?task.fileOrigin.fixedTiming||[]:model.fixedTiming||[];
 let t=time,wall=wallSeconds;
 for(const v of fixed){
  if(v.end<=t||v.start>=c.end)continue;
  const boundary=Math.max(t,Math.min(c.end,v.start)),travel=(boundary-t)/c.rate;
  if(wall<=travel)return Math.min(c.end,t+wall*c.rate);
  wall-=travel;t=boundary;
  const wait=Math.min(c.end,v.end)-t;
  if(wall<=wait)return t+wall;
  wall-=wait;t+=wait;
 }
 return Math.min(c.end,t+wall*c.rate);
}

// Estimate only from complete layers with the same ordered tool sequence.
// Alternating color layers can have different thermal/purge overheads; a common
// median must not make one finish early and the next lose its final trajectories.
function creatorLayerPaceKey(model,index){
 if(!model?.scene?.creator)return null;
 const layer=model.layers?.[index];if(!layer)return null;
 const changes=(model.toolChanges||[]).filter(v=>v.layerIndex===index);
 const first=changes.length?changes[0].from:layer.segments[0]?.tool;
 return JSON.stringify([first,...changes.map(v=>[v.from,v.to])]);
}
if(typeof module!=='undefined')module.exports={layerPlaybackTime,layerPlaybackAnchor,creatorLayerPaceKey,creatorAnimationReading,creatorFileOriginReading,creatorPlaybackLeadTime};
