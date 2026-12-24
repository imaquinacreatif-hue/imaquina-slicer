'use strict';
// 050: lector de la cámara que también dibuja, fuera del hilo de la página (OffscreenCanvas).
// Antes cada imagen se dibujaba en el hilo principal: mientras la animación del G-code o la vista 3D trabajaban, la imagen
// esperaba y la cámara se veía ralentizada. Misma única conexión que el lector original (/api/camera-live), solo la imagen
// más nueva, sin cola.
let canvas=null,ctx=null,controller=null,reader=null,latest=null,decoding=false,generation=0,received=0,dropped=0,drawn=0,lastStamp=0,serverOffset=0,lastReport=0;
const decoder=new TextDecoder(),limit=4000000;
function report(extra={}){postMessage({type:'status',received,dropped,drawn,lastStamp,...extra});}
async function paint(){
 if(decoding||!latest)return;
 const current=latest,g=generation;latest=null;decoding=true;
 try{
  const bitmap=await createImageBitmap(new Blob([current.jpeg],{type:'image/jpeg'}));
  if(g!==generation){bitmap.close();return;}
  if(canvas.width!==bitmap.width||canvas.height!==bitmap.height){canvas.width=bitmap.width;canvas.height=bitmap.height;ctx=canvas.getContext('2d',{alpha:false});}
  ctx.drawImage(bitmap,0,0);bitmap.close();drawn++;
  const now=Date.now();if(drawn===1||now-lastReport>=500){lastReport=now;postMessage({type:'drawn',received,dropped,drawn,stamp:current.stamp,width:canvas.width,height:canvas.height});}
 }catch(e){if(g===generation)report({error:'No se pudo decodificar el JPEG recibido'});}
 finally{if(g===generation){decoding=false;if(latest)paint();}}
}
function headerEnd(b){for(let i=0;i+3<b.length;i++)if(b[i]===13&&b[i+1]===10&&b[i+2]===13&&b[i+3]===10)return i;return -1;}
async function start(url,pid){
 generation++;const g=generation;controller?.abort();reader?.cancel().catch(()=>{});
 controller=new AbortController();latest=null;decoding=false;received=0;dropped=0;drawn=0;
 let buffer=new Uint8Array(0),length=null,stamp=0;
 try{
  const response=await fetch(url,{cache:'no-store',credentials:'same-origin',signal:controller.signal});
  if(!response.ok)throw Error('La conexión de cámara respondió '+response.status);
  if(pid&&response.headers.get('X-Camera-Printer')!==pid)throw Error('La cámara no corresponde a esta impresora');
  if(!response.body?.getReader)throw Error('El visor no admite lectura continua de cámara');
  reader=response.body.getReader();postMessage({type:'connected'});
  while(g===generation){
   const packet=await reader.read();if(packet.done)break;
   const joined=new Uint8Array(buffer.length+packet.value.length);joined.set(buffer);joined.set(packet.value,buffer.length);buffer=joined;
   while(g===generation){
    if(length===null){
     const end=headerEnd(buffer);if(end<0){if(buffer.length>8192)throw Error('Cabecera JPEG no válida');break;}
     const headers=decoder.decode(buffer.subarray(0,end));
     length=Number(/Content-Length:\s*(\d+)/i.exec(headers)?.[1]);stamp=Number(/X-Camera-Timestamp:\s*(\d+)/i.exec(headers)?.[1]);
     if(!Number.isInteger(length)||length<4||length>limit||!stamp)throw Error('Fotograma JPEG no válido');
     buffer=buffer.subarray(end+4);
    }
    if(buffer.length<length)break;
    const jpeg=buffer.slice(0,length);buffer=buffer.subarray(length);length=null;
    received++;lastStamp=stamp;if(latest)dropped++;latest={jpeg,stamp};paint();
   }
   if(buffer.length>limit+8192)throw Error('Se excedió el tamaño de fotograma');
  }
  if(g===generation)report({ended:true});
 }catch(e){if(g===generation&&e.name!=='AbortError')report({error:e.message});}
}
onmessage=event=>{
 const data=event.data||{};
 if(data.type==='start'){canvas=data.canvas||canvas;ctx=canvas.getContext('2d',{alpha:false});serverOffset=Number(data.serverOffset)||0;start(data.url,data.pid);}
 if(data.type==='stop'){generation++;controller?.abort();reader?.cancel().catch(()=>{});latest=null;close();}
};
