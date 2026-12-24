/* Move deposited-surface rasterization off the UI thread. The original model,
   projection, timing fraction, layer order and head/bed renderer stay intact. */
'use strict';
const SurfaceRaster=(()=>{
 const available=typeof Worker==='function'&&typeof OffscreenCanvas==='function';
 const records=new WeakMap(),staticRecords=new WeakMap(),pending=new Map();let worker=null,serial=0;
 const stats={available,submitted:0,completed:0,discarded:0,failed:0,maxProjectionTurnMs:0,maxProjectionSegments:0,lastError:null};
 const clock=()=>performance.now(),schedule=fn=>setTimeout(fn,0);
 function client(){
  if(worker)return worker;worker=new Worker('/surface_raster_worker.js');
  worker.onmessage=({data})=>{const finish=pending.get(data.id);if(!finish){data.bitmap?.close?.();return;}pending.delete(data.id);finish(data);};
  worker.onerror=event=>{stats.lastError=String(event.message||'surface-worker-error').slice(0,240);stats.failed++;const jobs=[...pending];pending.clear();worker.terminate();worker=null;for(const [id,finish] of jobs)finish({id,error:stats.lastError});};
  return worker;
 }
 function raster(canvas,model,first,last,palette,project,playback,done){
  const id=++serial,time=playback?.time;let transport;
  try{transport=client();}catch(error){stats.failed++;stats.lastError=String(error?.message||error).slice(0,240);schedule(()=>done({id,error:stats.lastError}));return;}
  stats.submitted++;
  pending.set(id,result=>{if(result.error){stats.failed++;stats.lastError=result.error;}else stats.completed++;done(result);});
  transport.postMessage({op:'begin',id,width:canvas.width,height:canvas.height,palette});
  let layerIndex=first,index=0;
  function turn(){
   if(!pending.has(id))return;
   const start=clock();let count=0,used=0;const points=new Float64Array(256*13);
   try{
    while(layerIndex<last&&count<256&&clock()-start<4){
     const layer=model.layers[layerIndex];if(!layer||index>=layer.segments.length){layerIndex++;index=0;continue;}
     const s=layer.segments[index++];count++;
     if(playback&&s.start>=time)continue;
     const f=playback&&model.commandTiming?printTimingFraction(model,s,time):playback&&s.end>time?Math.max(0,(time-s.start)/(s.end-s.start)):1;if(f<=0)continue;
     const below=layerIndex?model.layers[layerIndex-1].z:0,bottom=Math.min(layer.z,Math.max(below,layer.z-.6));
     const x=s.x0+(s.x1-s.x0)*f,y=s.y0+(s.y1-s.y0)*f;
     const a=project(s.x0,s.y0,bottom),b=project(x,y,bottom),c=project(x,y,layer.z),d=project(s.x0,s.y0,layer.z),top=project(s.x0,s.y0,layer.z),end=project(x,y,layer.z);
     points.set([s.tool,...a,...b,...c,...d,...top,...end],used);used+=13;
    }
    stats.maxProjectionSegments=Math.max(stats.maxProjectionSegments,count);stats.maxProjectionTurnMs=Math.max(stats.maxProjectionTurnMs,clock()-start);
    if(used){const values=points.slice(0,used);transport.postMessage({op:'points',id,points:values.buffer},[values.buffer]);}
    if(layerIndex<last)schedule(turn);else transport.postMessage({op:'end',id});
   }catch(error){transport.postMessage({op:'drop',id});const finish=pending.get(id);pending.delete(id);finish?.({id,error:String(error?.message||error).slice(0,240)});}
  }
  schedule(turn);
 }
 function signature(canvas,model,first,last,palette){return JSON.stringify([canvas.width,canvas.height,canvas._surfaceProjectionKey,first,last,palette]);}
 function paint(original,ctx,model,first,last,palette,project,playback){
  if(!available||!playback||last-first!==1||!Number.isFinite(playback.time)||!ctx.canvas||!model.scene?.creator)return original(ctx,model,first,last,palette,project,playback);
  const canvas=ctx.canvas,key=signature(canvas,model,first,last,palette);let r=records.get(canvas);
  if(!r){r={};records.set(canvas,r);}
  if(r.model!==model||r.key!==key||playback.time<(r.time??-Infinity)){r.bitmap?.close?.();r.bitmap=null;r.model=model;r.key=key;r.time=-Infinity;r.error=null;}
  r.wanted={model,key,time:playback.time};
  if(!r.busy&&!r.error&&r.time!==playback.time){
   r.busy=true;const wanted=r.wanted;
   raster(canvas,model,first,last,palette,project,playback,result=>{
    r.busy=false;
    if(!result.error&&r.model===model&&r.key===wanted.key&&r.wanted.time>=wanted.time){r.bitmap?.close?.();r.bitmap=result.bitmap;r.time=wanted.time;canvas._geometryProgress?.();}
    else{result.bitmap?.close?.();stats.discarded++;if(result.error&&r.model===model&&r.key===wanted.key)r.error=result.error;}
   });
  }
  ctx.globalAlpha=1;if(r.bitmap)ctx.drawImage(r.bitmap,0,0);ctx.beginPath();
 }
 function prepare(original,canvas,cache,model,target,palette,project){
  if(!available)return original(canvas,cache,model,target,palette,project);
  cache.target=target;if(cache.completed>=target||cache.scheduled||cache.rasterError)return;
  if(canvas._geometryCache!==cache||canvas.isConnected===false||document.hidden||canvas.closest?.('[hidden]'))return;
  let guard=staticRecords.get(canvas);if(!guard){guard={busy:false};staticRecords.set(canvas,guard);}if(guard.busy)return;
  guard.busy=true;cache.scheduled=true;const layer=cache.completed;
  raster(cache.image,model,layer,layer+1,palette,project,null,result=>{
   guard.busy=false;cache.scheduled=false;
   if(result.error){cache.rasterError=result.error;return;}
   if(canvas._geometryCache!==cache||cache.completed!==layer||cache.target<=layer){result.bitmap?.close?.();stats.discarded++;return;}
   cache.image.getContext('2d').drawImage(result.bitmap,0,0);result.bitmap.close?.();cache.completed++;canvas._geometryProgress?.();
   if(cache.completed<cache.target)schedule(()=>prepare(original,canvas,cache,model,cache.target,palette,project));
  });
 }
 if(typeof paintDepositedSurfaces==='function'){const original=paintDepositedSurfaces;paintDepositedSurfaces=(...args)=>paint(original,...args);}
 if(typeof prepareSolidGeometry==='function'){const original=prepareSolidGeometry;prepareSolidGeometry=(...args)=>prepare(original,...args);}
 if(typeof modelAnimationSnapshot==='function'){const original=modelAnimationSnapshot;modelAnimationSnapshot=pid=>({...original(pid),surfaceRaster:{...stats,pending:pending.size}});}
 if(typeof window!=='undefined')window.addEventListener('pagehide',event=>{if(event?.persisted)return;worker?.terminate();worker=null;pending.clear();});
 return {stats:()=>({...stats,pending:pending.size}),raster,paint,prepare};
})();
