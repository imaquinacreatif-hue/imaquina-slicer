'use strict';
function nativeCheckLabel(p,v){
 if(!p.visionEnabled)return 'Espagueti: vigilancia desactivada';
 const fresh=v?.timestamp&&Date.now()-(typeof serverOffset==='number'?serverOffset:0)-v.timestamp<10000;
 if(v?.status==='monitoring'&&fresh)return 'Espagueti: IA analizando imágenes';
 return 'Espagueti: sin análisis reciente'+(v?.message?' · '+v.message:'');
}
function renderCreatorChecks(){
 for(const p of state.printers||[]){
  const camera=machineHasCamera(p)?diagnosticTarget(p.id,'checks'):null;if(!camera)continue;
  let block=camera.querySelector('.native-check-status');if(!block){block=document.createElement('section');block.className='native-check-status';camera.append(block);}
  const v=state.vision?.[p.id],r=state.readings?.[p.id]||{},label=nativeCheckLabel(p,v);
  const score=typeof v?.confidence==='number'?`Última confianza: ${(v.confidence*100).toFixed(1)} % · umbral: ${((v.threshold??.08)*100).toFixed(1)} %`:'';
  const speed=r.speedReported!==undefined?`<p>Velocidad reportada por la impresora: ${r.speed==null?'sin dato confirmado':esc(r.speedReported)+' mm/s'}${r.speedAdjustmentPercent!==undefined?' · ajuste de velocidad '+esc(r.speedAdjustmentPercent)+' %':''}</p>`:'';
  const signature=JSON.stringify([label,score,speed]);if(block.dataset.checkSignature===signature)continue;
  block.dataset.checkSignature=signature;block.innerHTML=`<strong>${esc(label)}</strong><p>${esc(score)}</p>${speed}<button class="small-btn" data-check-live-vision="${p.id}">Comprobar IA con la cámara</button>`;
 }
}
function confidenceCheckReport(result){
 const percent=n=>typeof n==='number'?(n*100).toFixed(1)+' %':'sin dato';
 return `Imagen original: ${percent(result.rawConfidence)}\nCon exclusiones manuales: ${percent(result.manualExclusionsConfidence)}\nCon exclusiones efectivas: ${percent(result.effectiveExclusionsConfidence)}\nUmbral: ${percent(result.threshold)}\nVigilancia activada: ${result.visionEnabled?'sí':'no'}\nTrabajo activo: ${result.activeJob?'sí':'no'}\nEstado de vigilancia: ${result.visionState?.status||'sin estado'}\n${result.visionState?.message||''}\n\nLa prueba analiza una imagen real. No genera incidentes ni envía órdenes a la impresora.`;
}
async function runCreatorCheck(pid){
 const result=await api('check-live-vision',{id:pid});
 let dialog=$('#native-check-dialog');
 if(!dialog){
  dialog=document.createElement('dialog');dialog.id='native-check-dialog';dialog.className='viewer-dialog';dialog.innerHTML='<div class="dialog-head"><h2>Comprobación de IA</h2><button class="close" data-close="native-check-dialog">×</button></div><pre id="native-check-report" style="white-space:pre-wrap"></pre><img id="native-check-image" alt="Imagen real analizada" style="max-width:100%"><button class="small-btn" id="native-check-download">Descargar resultado e imagen</button>';document.body.append(dialog);
  $('#native-check-download').addEventListener('click',()=>{
   const data=dialog.checkResult;if(!data)return;const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download='comprobacion-ia-camara.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  });
 }
 dialog.checkResult=result;$('#native-check-report').textContent=confidenceCheckReport(result);
 const image=$('#native-check-image');if(typeof result.capture==='string'&&/^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(result.capture)){image.src=result.capture;image.hidden=false;}else{image.removeAttribute('src');image.hidden=true;}
 if(!dialog.open)dialog.showModal();
}
document.addEventListener('click',async event=>{
 const button=event.target.closest('[data-check-live-vision]');if(!button)return;button.disabled=true;
 try{await runCreatorCheck(button.dataset.checkLiveVision);}catch(error){toast(error.message);}finally{button.disabled=false;}
});
if(typeof setInterval==='function')setInterval(renderCreatorChecks,1000);
