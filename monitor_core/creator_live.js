'use strict';
// Native multipart JPEG is the camera transport. No WebRTC encoder or snapshot loop.
async function stopCreatorLive(task,preserveImage=false){
 task.cameraTickGeneration=(task.cameraTickGeneration||0)+1;
 task.liveGeneration=(task.liveGeneration||0)+1;task.controller?.abort();clearTimeout(task.timer);
 task.worker?.terminate();task.worker=null;task.peer?.close();task.peer=null;
 if(task.canvas&&!preserveImage)task.canvas.hidden=true;
 if(task.video){task.video.pause();task.video.srcObject=null;task.video.hidden=true;}
 if(task.liveSession){const session=task.liveSession;task.liveSession=null;api('creator-video-close',{id:task.pid,session}).catch(()=>{});}
 const image=task.el?.querySelector('img');
 if(image&&!preserveImage){image.onload=null;image.onerror=null;image.removeAttribute('src');image.hidden=true;}
 for(const name of ['latestUrl','url'])if(task[name]&&!preserveImage){URL.revokeObjectURL(task[name]);task[name]=null;}
 task.streaming=false;task.liveActive=false;
}
function preferNativeCamera(){
 if(typeof navigator==='undefined')return false;
 return /iPhone|iPad|iPod/i.test(navigator.userAgent||'')||navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1;
}
function cameraWorkerUnavailable(task,worker,message){
 if(task.worker!==worker||cameras.get(task.pid)!==task)return;
 task.nativeCameraOnly=true;task.streamError=message;openCameraStream(task);
}
function openCameraWorker(task){
 const image=task.el.querySelector('img'),placeholder=task.el.querySelector('.camera-placeholder');
 task.worker?.terminate();const worker=new Worker('/camera_stream_worker.js');task.worker=worker;
 const canvas=task.canvas||document.createElement('canvas');task.canvas=canvas;
 if(!canvas.isConnected){canvas.className='camera-stream-surface';image.before(canvas);canvas.style.width='100%';canvas.style.height='100%';canvas.style.objectFit='contain';}
 canvas.hidden=true;image.onload=null;image.onerror=null;image.removeAttribute('src');image.hidden=true;task.streaming=true;task.failed=false;task.firstImage=false;task.streamStarted=Date.now();task.drawCount=0;task.surfaceMetrics=null;
 worker.onmessage=event=>{
  const data=event.data;
  if(task.worker!==worker||cameras.get(task.pid)!==task||task.el.dataset.cameraPanel!==task.pid){data.bitmap?.close();return;}
  if(data.type==='frame'){
   try{
    if(!document.hidden&&['floor','cameras'].includes(view)&&task.el.isConnected&&task.el.getClientRects().length){
     if(canvas.width!==data.bitmap.width||canvas.height!==data.bitmap.height){canvas.width=data.bitmap.width;canvas.height=data.bitmap.height;}
     canvas.getContext('2d',{alpha:false}).drawImage(data.bitmap,0,0);canvas.hidden=false;placeholder.hidden=true;task.firstImage=true;task.failed=false;task.drawCount++;
     task.surfaceMetrics={received:data.received,dropped:data.dropped,drawn:task.drawCount,lastStamp:data.stamp,lastDraw:Date.now(),frameAgeMs:Math.max(0,Date.now()-(typeof serverOffset==='number'?serverOffset:0)-data.stamp),transport:'worker-multipart-latest-frame'};
    }
   }catch(e){cameraWorkerUnavailable(task,worker,'No se pudo dibujar el video en este navegador');}
   finally{data.bitmap.close();if(task.worker===worker)worker.postMessage({type:'drawn'});}
  }else if(data.error){cameraWorkerUnavailable(task,worker,data.error);}
  else if(data.ended){task.failed=true;task.streamError='El flujo de cámara terminó';}
 };
 worker.onerror=()=>cameraWorkerUnavailable(task,worker,'No se pudo iniciar el lector continuo de cámara');
 worker.postMessage({type:'start',pid:task.pid,serverOffset:typeof serverOffset==='number'?serverOffset:0});
}
function openCameraStream(task){
 if(!task.nativeCameraOnly&&typeof Worker==='function'&&(!preferNativeCamera()||typeof createImageBitmap==='function')){try{openCameraWorker(task);return;}catch(e){task.nativeCameraOnly=true;task.streamError='Lector de cámara en segundo plano no disponible';}}
 task.worker?.terminate();task.worker=null;if(task.canvas)task.canvas.hidden=true;task.surfaceMetrics=null;
 task.liveGeneration=(task.liveGeneration||0)+1;
 const image=task.el.querySelector('img'),generation=task.liveGeneration;
 task.streaming=true;task.streamStarted=Date.now();task.failed=false;task.firstImage=false;image.hidden=false;
 image.onload=()=>{if(cameras.get(task.pid)!==task||generation!==(task.liveGeneration||0))return;task.firstImage=true;task.failed=false;image.hidden=false;task.el.querySelector('.camera-placeholder').hidden=true;};
 image.onerror=()=>{if(cameras.get(task.pid)===task&&generation===(task.liveGeneration||0))task.failed=true;};
 image.src='/api/camera-live?id='+encodeURIComponent(task.pid)+'&stream='+Date.now();
}
async function creatorLiveTick(task){
 if(cameras.get(task.pid)!==task||task.el.dataset?.cameraPanel&&task.el.dataset.cameraPanel!==task.pid)return;
 const cameraTickGeneration=(task.cameraTickGeneration||0)+1;task.cameraTickGeneration=cameraTickGeneration;clearTimeout(task.timer);task.controller?.abort();
 const image=task.el.querySelector('img'),placeholder=task.el.querySelector('.camera-placeholder'),message=task.el.querySelector('.camera-message');
 const visible=['floor','cameras'].includes(view)&&task.el.isConnected&&task.el.getClientRects().length&&!document.hidden;
 if(!visible){if(task.streaming||task.peer)await stopCreatorLive(task);task.timer=setTimeout(()=>creatorLiveTick(task),500);return;}
 task.liveActive=true;message.hidden=false;
 if(!task.streaming)openCameraStream(task);
 if(!task.worker&&image.naturalWidth>0){image.hidden=false;placeholder.hidden=true;task.firstImage=true;}
 task.controller=new AbortController();const timeout=setTimeout(()=>task.controller.abort(),3000);
 try{
  const response=await fetch('/api/camera-check?id='+encodeURIComponent(task.pid),{cache:'no-store',signal:task.controller.signal});
  const data=await response.json();
  if(cameras.get(task.pid)!==task||task.cameraTickGeneration!==cameraTickGeneration)return;task.cameraDiagnostics=data;
  const age=data.ageSeconds;task.worker?.postMessage({type:'status',serverOffset:typeof serverOffset==='number'?serverOffset:0});
  const fps=Number.isFinite(data.framesPerSecond)?' · cámara '+data.framesPerSecond.toFixed(1)+' imágenes/s':'';
  if(response.ok&&data.ok){
   const metrics=task.surfaceMetrics;const display=metrics?' · recepción → pantalla '+(metrics.frameAgeMs/1000).toFixed(2)+' s':'';
   message.textContent=age>2?'La cámara no envía una imagen nueva desde hace '+age.toFixed(1)+' s':(data.lowSourceRate?'La fuente de cámara entrega pocas imágenes'+fps+display+' · el retraso dentro de la impresora no está medido':(data.transport==='periodic-jpeg-fallback'?'Imágenes JPEG periódicas':'Flujo JPEG continuo')+fps+display);
   if(task.worker&&!task.firstImage&&Date.now()-task.streamStarted>10000)cameraWorkerUnavailable(task,task.worker,'El lector no entregó video visible');
   else if(task.failed||!task.firstImage&&Date.now()-task.streamStarted>10000){openCameraStream(task);}
  }else{
   message.textContent=data.error||data.message||'Esperando imágenes de la cámara';
   if(task.failed||Date.now()-task.streamStarted>10000)openCameraStream(task);
   if(!task.firstImage){placeholder.hidden=false;placeholder.textContent='Esperando el flujo de cámara…';}
  }
 }catch(e){if(task.cameraTickGeneration!==cameraTickGeneration)return;message.textContent='No se pudo comprobar la cámara · reconectando';if(task.failed&&Date.now()-task.streamStarted>3000)openCameraStream(task);}
 finally{clearTimeout(timeout);if(cameras.get(task.pid)===task&&task.cameraTickGeneration===cameraTickGeneration)task.timer=setTimeout(()=>creatorLiveTick(task),3000);}
}
function suspendCreatorVideo(){for(const task of cameras.values())if(task.creator){clearTimeout(task.timer);stopCreatorLive(task);}}
document.addEventListener('visibilitychange',()=>{if(document.hidden)suspendCreatorVideo();else for(const task of cameras.values())if(task.creator){clearTimeout(task.timer);creatorLiveTick(task);}});
if(typeof window!=='undefined')window.addEventListener?.('pagehide',suspendCreatorVideo);
