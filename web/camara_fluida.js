/* 050: la cámara se dibuja fuera del hilo de la página, para todas las impresoras con cámara.
   Sustituye en tiempo de ejecución openCameraWorker del Monitor (sin modificar monitor_core): la misma conexión única
   /api/camera-live, pero el lector la decodifica y la dibuja él mismo en un OffscreenCanvas. Así la animación del G-code,
   la vista 3D o el resto de la página ya no retrasan cada imagen. Si el navegador no lo admite se usa el lector original. */
(function(){
 'use strict';
 if(window.ImaquinaCamaraFluida)return;
 const supported=()=>typeof OffscreenCanvas==='function'&&typeof HTMLCanvasElement!=='undefined'&&typeof HTMLCanvasElement.prototype.transferControlToOffscreen==='function'&&typeof Worker==='function';
 function install(){
  if(typeof openCameraWorker!=='function'||typeof cameras==='undefined')return false;
  if(openCameraWorker.imaquina050)return true;
  const original=openCameraWorker;
  const replacement=function(task){
   if(!supported())return original(task);
   const image=task.el.querySelector('img'),placeholder=task.el.querySelector('.camera-placeholder');
   task.worker?.terminate();
   // Un lienzo cedido al lector no se puede volver a usar: uno nuevo en cada apertura.
   const old=task.canvas,canvas=document.createElement('canvas');canvas.className='camera-stream-surface';canvas.style.width='100%';canvas.style.height='100%';canvas.style.objectFit='contain';canvas.hidden=true;
   if(old?.isConnected)old.replaceWith(canvas);else image.before(canvas);task.canvas=canvas;
   let offscreen;try{offscreen=canvas.transferControlToOffscreen()}catch(e){canvas.remove();task.canvas=null;return original(task)}
   const worker=new Worker('/slicer/camara_fluida_worker.js');task.worker=worker;
   image.onload=null;image.onerror=null;image.removeAttribute('src');image.hidden=true;task.streaming=true;task.failed=false;task.firstImage=false;task.streamStarted=Date.now();task.drawCount=0;task.surfaceMetrics=null;
   worker.onmessage=event=>{
    const data=event.data;if(task.worker!==worker||cameras.get(task.pid)!==task||task.el.dataset.cameraPanel!==task.pid)return;
    if(data.type==='drawn'){
     canvas.hidden=false;placeholder.hidden=true;task.firstImage=true;task.failed=false;task.drawCount=data.drawn;
     task.surfaceMetrics={received:data.received,dropped:data.dropped,drawn:data.drawn,lastStamp:data.stamp,lastDraw:Date.now(),frameAgeMs:Math.max(0,Date.now()-(typeof serverOffset==='number'?serverOffset:0)-data.stamp),transport:'worker-offscreen-latest-frame'};
    }else if(data.error){if(typeof cameraWorkerUnavailable==='function')cameraWorkerUnavailable(task,worker,data.error)}
    else if(data.ended){task.failed=true;task.streamError='El flujo de cámara terminó'}
   };
   worker.onerror=()=>{if(typeof cameraWorkerUnavailable==='function')cameraWorkerUnavailable(task,worker,'No se pudo iniciar el lector continuo de cámara')};
   worker.postMessage({type:'start',canvas:offscreen,url:'/api/camera-live?id='+encodeURIComponent(task.pid),pid:task.pid,serverOffset:typeof serverOffset==='number'?serverOffset:0},[offscreen]);
  };
  replacement.imaquina050=true;openCameraWorker=replacement;return true;
 }
 if(!install()){let n=0;const t=setInterval(()=>{if(install()||++n>40)clearInterval(t)},250)}
 window.ImaquinaCamaraFluida={install,supported};
})();
