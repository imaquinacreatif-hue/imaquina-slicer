'use strict';
// Read the multipart connection outside the UI thread. Keep one newest JPEG,
// and transfer at most one bitmap until the surface acknowledges its draw.
let controller=null,reader=null,latest=null,decoding=false,credit=true,generation=0;
let received=0,dropped=0,firstStamp=0,lastStamp=0,serverOffset=0;
const decoder=new TextDecoder(),limit=4000000;
function status(extra={}){postMessage({type:'status',received,dropped,lastStamp,sourceAgeMs:lastStamp?Math.max(0,Date.now()-serverOffset-lastStamp):null,...extra});}
async function deliver(){
 if(!credit||decoding||!latest)return;
 const current=latest,g= generation;latest=null;decoding=true;
 try{
  const bitmap=await createImageBitmap(new Blob([current.jpeg],{type:'image/jpeg'}));
  if(g!==generation){bitmap.close();return;}
  credit=false;postMessage({type:'frame',bitmap,stamp:current.stamp,received,dropped},[bitmap]);
 }catch(e){if(g===generation)status({error:'No se pudo decodificar el JPEG recibido'});}
 finally{if(g===generation){decoding=false;if(credit&&latest)deliver();}}
}
function headerEnd(bytes){for(let i=0;i+3<bytes.length;i++)if(bytes[i]===13&&bytes[i+1]===10&&bytes[i+2]===13&&bytes[i+3]===10)return i;return -1;}
async function start(pid){
 generation++;const g=generation;controller?.abort();reader?.cancel().catch(()=>{});
 controller=new AbortController();latest=null;credit=true;decoding=false;received=0;dropped=0;
 let buffer=new Uint8Array(0),length=null,stamp=0;
 try{
  const response=await fetch('/api/camera-live?id='+encodeURIComponent(pid),{cache:'no-store',credentials:'same-origin',signal:controller.signal});
  if(!response.ok)throw Error('La conexión de cámara respondió '+response.status);
  if(response.headers.get('X-Camera-Printer')!==pid)throw Error('La cámara no corresponde a esta impresora');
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
    received++;lastStamp=stamp;if(!firstStamp)firstStamp=stamp;
    if(latest)dropped++;latest={jpeg,stamp};deliver();
    if(received%20===0)status();
   }
   if(buffer.length>limit+8192)throw Error('Se excedió el tamaño de fotograma');
  }
  if(g===generation)status({ended:true});
 }catch(e){if(g===generation&&e.name!=='AbortError')status({error:e.message});}
}
onmessage=event=>{
 const data=event.data||{};
 if(data.type==='start'){serverOffset=Number(data.serverOffset)||0;start(data.pid);}
 if(data.type==='drawn'){credit=true;deliver();}
 if(data.type==='status'){serverOffset=Number(data.serverOffset)||0;status();}
 if(data.type==='stop'){generation++;controller?.abort();reader?.cancel().catch(()=>{});latest=null;close();}
};
