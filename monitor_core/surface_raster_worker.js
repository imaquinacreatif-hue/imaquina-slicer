/* Rasterize only projected deposited ribbons. No parser, clock, telemetry,
   printer access or head selection runs in this worker. */
'use strict';
const surfaces=new Map();
self.onmessage=({data:d})=>{
 try{
  if(d.op==='begin'){surfaces.set(d.id,{width:d.width,height:d.height,palette:d.palette,groups:new Map()});return;}
  if(d.op==='drop'){surfaces.delete(d.id);return;}
  const s=surfaces.get(d.id);if(!s)return;
  if(d.op==='points'){
   const a=new Float64Array(d.points);
   for(let i=0;i<a.length;i+=13){const tool=a[i];let g=s.groups.get(tool);if(!g){g={side:new Path2D(),top:new Path2D()};s.groups.set(tool,g);}
    g.side.moveTo(a[i+1],a[i+2]);g.side.lineTo(a[i+3],a[i+4]);g.side.lineTo(a[i+5],a[i+6]);g.side.lineTo(a[i+7],a[i+8]);g.side.closePath();
    g.top.moveTo(a[i+9],a[i+10]);g.top.lineTo(a[i+11],a[i+12]);
   }return;
  }
  if(d.op==='end'){
   const canvas=new OffscreenCanvas(s.width,s.height),ctx=canvas.getContext('2d',{willReadFrequently:true});
   for(const [tool,g] of s.groups){const color=s.palette[tool]||'#5ABCF5',shade=/^#[0-9a-f]{6}$/i.test(color)?'#'+color.slice(1).match(/../g).map(v=>Math.round(parseInt(v,16)*.72).toString(16).padStart(2,'0')).join(''):color;
    ctx.globalAlpha=1;ctx.fillStyle=ctx.strokeStyle=shade;ctx.lineWidth=1.3;ctx.lineJoin='round';ctx.lineCap='round';ctx.fill(g.side);ctx.stroke(g.side);ctx.strokeStyle=color;ctx.stroke(g.top);
   }
   surfaces.delete(d.id);const bitmap=canvas.transferToImageBitmap();self.postMessage({id:d.id,bitmap},[bitmap]);
  }
 }catch(error){surfaces.delete(d.id);self.postMessage({id:d.id,error:String(error?.message||error).slice(0,240)});}
};
