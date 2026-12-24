/* Presentation acceleration only. Original G-code model, painter source,
   coordinates, timing fractions and clock remain intact. */
'use strict';
const SurfacePathCache=(()=>{
 const caches=new WeakMap();let hits=0,builds=0,appended=0;
 const maxSegments=100000;
 function signature(canvas,model,palette){return JSON.stringify([canvas.width,canvas.height,canvas._surfaceProjectionKey,canvas._geometryCache?.key,palette,model.bounds,model.scene?.bed]);}
 function add(group,segment,f,layer,bottom,project){
  const x=segment.x0+(segment.x1-segment.x0)*f,y=segment.y0+(segment.y1-segment.y0)*f;
  const a=project(segment.x0,segment.y0,bottom),b=project(x,y,bottom),c=project(x,y,layer.z),d=project(segment.x0,segment.y0,layer.z);
  group.side.moveTo(...a);group.side.lineTo(...b);group.side.lineTo(...c);group.side.lineTo(...d);group.side.closePath();
  group.top.moveTo(...project(segment.x0,segment.y0,layer.z));group.top.lineTo(...project(x,y,layer.z));
 }
 function paint(original,ctx,model,first,last,palette,project,playback){
  if(!playback||!Number.isFinite(playback.time)||last-first!==1||!ctx.canvas||typeof Path2D!=='function'||ctx.canvas._surfaceProjectionKey==null)return original(ctx,model,first,last,palette,project,playback);
  const layer=model.layers[first];if(!layer||layer.segments.length>maxSegments)return original(ctx,model,first,last,palette,project,playback);
  const key=signature(ctx.canvas,model,palette);let cache=caches.get(ctx.canvas);
  if(!cache||cache.model!==model||cache.layer!==layer||cache.key!==key||playback.time<cache.time){
   // Parser order must be demonstrably monotonic. Unusual inputs use the
   // unchanged painter rather than applying an assumption to their geometry.
   let previous=-Infinity;for(const s of layer.segments){if(!Number.isFinite(s.start)||s.start<previous)return original(ctx,model,first,last,palette,project,playback);previous=s.start;}
   cache={model,layer,key,index:0,time:-Infinity,groups:new Map()};caches.set(ctx.canvas,cache);builds++;
  }else hits++;
  const below=first?model.layers[first-1].z:0,bottom=Math.min(layer.z,Math.max(below,layer.z-.6));
  const fraction=s=>model.commandTiming?(typeof printTimingFraction==='function'?printTimingFraction:require('./gcode_timing.js').printTimingFraction)(model,s,playback.time):s.end>playback.time?Math.max(0,(playback.time-s.start)/(s.end-s.start)):1;
  function group(groups,tool){if(!groups.has(tool))groups.set(tool,{side:new Path2D(),top:new Path2D()});return groups.get(tool);}
  while(cache.index<layer.segments.length){const s=layer.segments[cache.index];if(s.start>=playback.time||s.end>playback.time)break;const f=fraction(s);if(f>0)add(group(cache.groups,s.tool),s,f,layer,bottom,project);cache.index++;appended++;}
  // Clone only native paths for tools with a partial segment. No trajectory
  // point is discarded and no unexecuted material enters the cached prefix.
  const groups=new Map(cache.groups),cloned=new Set();
  for(let i=cache.index;i<layer.segments.length;i++){
   const s=layer.segments[i];if(s.start>=playback.time)break;const f=fraction(s);if(f<=0)continue;
   if(!cloned.has(s.tool)){const old=groups.get(s.tool);groups.set(s.tool,{side:old?new Path2D(old.side):new Path2D(),top:old?new Path2D(old.top):new Path2D()});cloned.add(s.tool);}
   add(group(groups,s.tool),s,f,layer,bottom,project);
  }
  ctx.globalAlpha=1;
  for(const [tool,paths] of groups){
   const color=palette[tool]||'#5ABCF5',shade=/^#[0-9a-f]{6}$/i.test(color)?'#'+color.slice(1).match(/../g).map(v=>Math.round(parseInt(v,16)*.72).toString(16).padStart(2,'0')).join(''):color;
   ctx.fillStyle=ctx.strokeStyle=shade;ctx.lineWidth=1.3;ctx.lineJoin='round';ctx.lineCap='round';ctx.fill(paths.side);ctx.stroke(paths.side);ctx.strokeStyle=color;ctx.stroke(paths.top);
  }
  // The enclosing original painter starts a new path for its head/labels.
  ctx.beginPath();
  cache.time=playback.time;
 }
 return {paint,stats:()=>({hits,builds,appended,maxSegments})};
})();
if(typeof module!=='undefined')module.exports=SurfacePathCache;
if(typeof window!=='undefined'&&typeof paintDepositedSurfaces==='function'){
 const originalSurfacePainter=paintDepositedSurfaces,originalPrintPainter=paintPrintModel;
 // Dense native paths can otherwise monopolize a software GPU/compositor.
 // Request a CPU-backed 2D surface only for simulation canvases. This is a
 // rendering hint, not a change to coordinates, clocks, cameras or controls.
 if(typeof HTMLCanvasElement!=='undefined'){
  const originalContext=HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext=function(kind,options,...rest){
   const simulation=this._buildingGeometry===true||this.id==='gcode-canvas'||!!this.closest?.('[data-model-panel]');
   return originalContext.call(this,kind,kind==='2d'&&simulation?{...options,willReadFrequently:true}:options,...rest);
  };
 }

 paintDepositedSurfaces=function(...args){return SurfacePathCache.paint(originalSurfacePainter,...args);};
 paintPrintModel=function(canvas,model,layerCount,palette,angle=-.7,zoom=1,playback=null){
  canvas._surfaceProjectionKey=JSON.stringify([angle,zoom,typeof creatorPresentationMode==='undefined'?null:creatorPresentationMode,document.body.classList.contains('light')]);
  return originalPrintPainter(canvas,model,layerCount,palette,angle,zoom,playback);
 };
}
