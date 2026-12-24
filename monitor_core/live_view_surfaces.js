/* View ownership only: reuse live canvases and camera elements in large views.
   No clocks, geometry, file bindings, native controls or camera connections. */
'use strict';
const LiveViewSurfaces=(()=>{
 const locks=new WeakMap();let modelView=null,cameraView=null,installed=false,baseViewer;
 const tr=(es,en,fr)=>({es,en,fr}[typeof I18n==='undefined'?'es':I18n.language]||es);
 function stage(node){const marker=document.createComment('imaquina-live-view');node.parentNode?.insertBefore(marker,node);return {node,marker,temporary:!node.parentNode};}
 function home(record){if(record?.marker.parentNode)record.marker.parentNode.insertBefore(record.node,record.marker);}
 function undock(record,parent=document.body){if(!record)return;const home=record.node.parentNode;if(home&&home!==parent&&record.marker.parentNode!==home){record.marker.remove();home.insertBefore(record.marker,record.node);}parent.appendChild(record.node);}
 function finish(record){if(!record)return;if(record.marker.parentNode){record.marker.replaceWith(record.node);}else record.node.remove();}
 function pin(panel){const c=panel.querySelector('.model-surface canvas'),t=models.get(panel.dataset.modelPanel);if(c&&t?.model)locks.set(c,{model:t.model,updated:t.updated,width:c.width,height:c.height});}
 function refreshWall(){
  const root=document.getElementById('camera-grid');if(!root)return;
  root.dataset.cameraCount=String(root.querySelectorAll('[data-camera-card]').length);
  for(const el of root.querySelectorAll('.camera-frame')){
   el.setAttribute('role','button');el.tabIndex=0;el.setAttribute('aria-label',tr('Ampliar cámara','Enlarge camera','Agrandir la caméra'));
   if(!el.querySelector('.camera-expand-action')){const b=document.createElement('button');b.type='button';b.className='camera-expand-action small-btn';b.textContent=tr('Pantalla completa','Full screen','Plein écran');el.appendChild(b);}
  }
 }
 function explore(pid){
  // Explicit manual inspection stays separate from the live trajectory. Disable
  // follow before the original async viewer reaches its first draw.
  const task=models.get(pid),time=task?.commandClock?.playbackTime??task?.commandClock?.time;
  const count=task?.model&&Number.isFinite(time)&&typeof commandPlaybackCount==='function'?commandPlaybackCount(task.model,time):Math.max(1,reading(pid)?.layer||1);
  const promise=baseViewer(pid);viewerFollow=false;
  return Promise.resolve(promise).then(()=>{if(viewerPrinter!==pid)return;const model=models.get(pid)?.model;if(model){document.getElementById('layer-slider').max=model.layers.length-1;document.getElementById('layer-slider').value=Math.max(0,Math.min(model.layers.length-1,count-1));drawLayer();}});
 }
 function openLive(pid){
  const task=models.get(pid);if(!task?.model||modelBlocked(pid)||state.models?.[pid]?.activeBinding!==true)return false;
  let panel=document.querySelector('[data-model-panel="'+pid+'"]');
  if(!panel){const printer=state.printers.find(p=>p.id===pid);if(!printer)return false;const box=document.createElement('div');box.innerHTML=modelPanel(printer);panel=box.firstElementChild;panel.dataset.temporaryLiveView='true';document.body.appendChild(panel);}
  enlargeModelPanel(panel);return true;
 }
 function closeCamera(){
  const r=cameraView;if(!r)return;cameraView=null;
  if(document.fullscreenElement===r.root)document.exitFullscreen?.().catch(()=>{});
  finish(r);r.root.remove();document.body.classList.remove('camera-focus-open');r.focus?.focus?.();
 }
 function openCamera(panel){
  if(!panel||cameraView?.node===panel)return;
  closeCamera();if(modelView)restoreModelPanel();
  const r=stage(panel),root=document.createElement('section'),head=document.createElement('header'),title=document.createElement('h2'),close=document.createElement('button'),content=document.createElement('div');
  root.className='camera-focus';root.setAttribute('role','dialog');root.setAttribute('aria-modal','true');title.id='camera-focus-title';root.setAttribute('aria-labelledby',title.id);
  title.textContent=state.printers.find(p=>p.id===panel.dataset.cameraPanel)?.name||tr('Cámara','Camera','Caméra');close.type='button';close.className='small-btn';close.textContent=tr('Cerrar','Close','Fermer');close.setAttribute('aria-label',close.textContent);close.addEventListener('click',closeCamera);head.append(title,close);content.className='camera-focus-content';head.className='camera-focus-header';root.append(head,content);document.body.appendChild(root);
  Object.assign(r,{root,content,focus:document.activeElement});cameraView=r;content.appendChild(panel);document.body.classList.add('camera-focus-open');close.focus();
  // Browser full screen where available; full-window CSS remains the fallback.
  const request=root.requestFullscreen?.();request?.catch(()=>{});
 }
 function install(){
  if(installed)return;installed=true;
  const resize=resizeModelCanvas,enlarge=enlargeModelPanel,restore=restoreModelPanel,renderBase=render;
  baseViewer=openViewer;
  resizeModelCanvas=function(panel){
   const canvas=panel.querySelector('.model-surface canvas'),saved=canvas&&locks.get(canvas),task=models.get(panel.dataset.modelPanel);
   // Retain the original logical bitmap through expand/restore and window
   // resizing. CSS scales the SAME live surface; no geometry prefix is lost.
   if(saved&&saved.model===task?.model&&saved.updated===task?.updated)return;
   if(saved)locks.delete(canvas);return resize(panel);
  };
  restoreModelPanel=function(){const r=modelView;try{return restore();}finally{modelView=null;if(r){finish(r);if(r.node.dataset.temporaryLiveView==='true')r.node.remove();}}};
  enlargeModelPanel=function(panel){
   if(!panel||modelView?.node===panel)return;restoreModelPanel();closeCamera();pin(panel);
   const r=stage(panel);undock(r);
   // The original enlargement may call restoreModelPanel; publish the ownership
   // record afterward so it cannot restore the newly staged view prematurely.
   enlarge(panel);modelView=r;
   const top=panel.querySelector('.model-top');
   if(top&&!top.querySelector('.live-explore-layers')){const b=document.createElement('button');b.type='button';b.className='text-btn live-explore-layers';b.textContent=tr('Explorar capas','Explore layers','Explorer les couches');b.addEventListener('click',()=>explore(panel.dataset.modelPanel));top.appendChild(b);}
   if(typeof MachineActivityPanel!=='undefined')MachineActivityPanel.refresh();
  };
  openViewer=async function(pid){
   if(openLive(pid))return;
   await baseViewer(pid);
   if(viewerFollow&&document.getElementById('viewer-dialog').open&&models.get(pid)?.model&&state.models?.[pid]?.activeBinding===true){document.getElementById('viewer-dialog').close();openLive(pid);}
  };
  document.getElementById('follow-live')?.addEventListener('click',event=>{
   const pid=viewerPrinter;
   if(!models.get(pid)?.model||state.models?.[pid]?.activeBinding!==true)return;
   event.preventDefault();event.stopImmediatePropagation();
   document.getElementById('viewer-dialog').close();openLive(pid);
  },true);
  render=function(...args){
   // Dock before the existing keyed render. It must see the retained elements,
   // otherwise it creates duplicates and replaces the live canvas/camera owner.
   const m=modelView,c=cameraView;home(m);home(c);
   try{return renderBase.apply(this,args);}finally{
    if(m&&modelView===m){undock(m);m.node.classList.add('model-expanded');}
    if(c&&cameraView===c)undock(c,c.content);
    refreshWall();
   }
  };
  document.addEventListener('click',event=>{const frame=event.target.closest?.('#camera-grid .camera-frame');if(frame)openCamera(frame.closest('[data-camera-panel]'));});
  document.addEventListener('keydown',event=>{
   if(event.key==='Escape'&&!document.querySelector('dialog[open]')){if(cameraView){event.preventDefault();closeCamera();}else if(modelView){event.preventDefault();restoreModelPanel();}}
   if((event.key==='Enter'||event.key===' ')&&event.target.matches?.('#camera-grid .camera-frame')){event.preventDefault();openCamera(event.target.closest('[data-camera-panel]'));}
  });
  document.addEventListener('fullscreenchange',()=>{if(cameraView){if(document.fullscreenElement===cameraView.root)cameraView.nativeFullScreen=true;else if(cameraView.nativeFullScreen)closeCamera();}});
  refreshWall();
 }
 if(typeof document!=='undefined'){
  const style=document.createElement('style');style.id='live-view-surface-styles';style.textContent=`
 #camera-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;align-items:start}
 #camera-grid[data-camera-count="1"]{grid-template-columns:1fr}
 #camera-grid[data-camera-count="3"],#camera-grid[data-camera-count="4"]{grid-template-columns:repeat(2,minmax(0,1fr))}
 #camera-grid .camera-only-card{min-width:0;padding:14px}#camera-grid .camera-panel{width:100%}
 #camera-grid .camera-frame{position:relative;width:100%;height:clamp(250px,42dvh,560px);min-height:250px;aspect-ratio:auto;cursor:zoom-in}
 #camera-grid[data-camera-count="1"] .camera-frame{height:65dvh;min-height:300px}
 #camera-grid[data-camera-count="3"] .camera-frame,#camera-grid[data-camera-count="4"] .camera-frame{height:clamp(220px,calc((100dvh - 360px)/2),420px);min-height:220px}
 #camera-grid .camera-frame img{width:100%;height:100%;object-fit:contain}
 .camera-expand-action{position:absolute;right:12px;bottom:12px;z-index:2;background:#082331e8}
 .camera-focus{position:fixed;inset:0;z-index:2000;display:flex;flex-direction:column;padding:16px;background:#04101a;color:#dbeaf3;box-sizing:border-box}
 .camera-focus-header{display:flex;align-items:center;justify-content:space-between;gap:14px;flex:0 0 auto;height:auto;min-height:48px;padding:0 0 12px;background:transparent;border:0}
 .camera-focus-header h2{margin:0;font:600 20px/1.3 sans-serif}.camera-focus-content{flex:1;min-height:0}
 .camera-focus .camera-panel{height:100%;display:flex;flex-direction:column}.camera-focus .camera-frame{flex:1;min-height:0!important;height:auto!important;max-height:none!important;width:100%;aspect-ratio:auto}
 .camera-focus .camera-frame img{width:100%;height:100%;object-fit:contain}.camera-focus .camera-expand-action{display:none}.camera-focus .camera-bottom{flex:0 0 auto}
 .camera-focus-open{overflow:hidden}.live-explore-layers{display:none!important}.model-expanded .live-explore-layers{display:inline-block!important}
 .model-panel.model-expanded{z-index:1500}.model-expanded .model-surface canvas{object-fit:contain!important;width:100%!important;height:100%!important}
 @media(max-width:850px){#camera-grid,#camera-grid[data-camera-count="3"],#camera-grid[data-camera-count="4"]{grid-template-columns:1fr}#camera-grid .camera-frame{height:45dvh;min-height:250px}.camera-focus{padding:10px}}
 `;document.head.appendChild(style);
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',install);else install();
 }
 return {install,openLive,openCamera,closeCamera,explore,refreshWall};
})();
if(typeof module!=='undefined')module.exports=LiveViewSurfaces;
