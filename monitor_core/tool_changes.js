'use strict';
function renderToolChangeSettings(){
 for(const p of state.printers||[]){
  const panel=diagnosticTarget(p.id,'simulation');if(!panel||panel.querySelector('[data-tool-change-settings]'))continue;
  const button=document.createElement('button');button.className='small-btn';button.dataset.toolChangeSettings=p.id;button.textContent='Ajustar simulación';panel.append(button);
 }
}
function openToolChangeSettings(pid){
 const p=state.printers.find(v=>v.id===pid);if(!p)return;
 let dialog=document.querySelector('#tool-change-dialog');
 if(!dialog){
  dialog=document.createElement('dialog');dialog.id='tool-change-dialog';dialog.innerHTML='<div class="dialog-head"><h2>Simulación de cambios de cabezal</h2><button class="close" data-close="tool-change-dialog">×</button></div><form id="tool-change-form"><p id="tool-change-machine"></p><label>Tiempo adicional interno por cambio (segundos)<input name="seconds" type="number" min="0" max="600" step="0.1" placeholder="Automático: tiempo declarado por el archivo"></label><p>Si el archivo no declara tiempo, mide el cambio interno que no aparece como movimientos o esperas en el G-code. En Creator, la parada de recogida de 2 segundos se añade por separado; no la incluyas en ese valor. No incluyas recorridos ni G4 ya escritos: se simulan una sola vez. El primer T selecciona el cabezal inicial; no añade un cambio.</p><details><summary>Posiciones de los cabezales (opcionales)</summary><p>Coordenadas X/Y en mm del estacionamiento, según los ejes del G-code. Con ambas posiciones conocidas se simula depósito, traslado, recogida y regreso. Sin ellas se representa una espera; no se inventa el recorrido oculto del firmware.</p>'+Array.from({length:4},(_,t)=>`<div class="form-row"><label>${printToolLabel(t)} · X<input name="x${t}" type="number" step="0.1" min="-2000" max="2000"></label><label>${printToolLabel(t)} · Y<input name="y${t}" type="number" step="0.1" min="-2000" max="2000"></label></div>`).join('')+'</details><p id="tool-change-error" role="status"></p><button class="primary" type="submit">Guardar simulación</button></form>';document.body.append(dialog);
  document.querySelector('#tool-change-form').addEventListener('submit',async event=>{
   event.preventDefault();const f=event.currentTarget,button=f.querySelector('[type="submit"]');button.disabled=true;
   try{
    const docks={};for(let t=0;t<4;t++){const x=f.elements['x'+t].value,y=f.elements['y'+t].value;if((x==='')!==(y===''))throw Error('Completa X e Y para '+printToolLabel(t));if(x!=='')docks[t]=[Number(x),Number(y)];}
    await api('tool-change-simulation',{id:f.dataset.printer,seconds:f.elements.seconds.value===''?null:Number(f.elements.seconds.value),docks});
    dialog.close();await load();await ensureModel(f.dataset.printer,true);toast('Simulación guardada para esta máquina');
   }catch(error){document.querySelector('#tool-change-error').textContent=error.message;}finally{button.disabled=false;}
  });
 }
 const f=document.querySelector('#tool-change-form');f.reset();f.dataset.printer=pid;const physicalHeads=machineAnimationOptions(p).physicalHeads;dialog.querySelector('h2').textContent=physicalHeads===1?'Tiempo de cambio de material':'Simulación de cambios de cabezal';f.querySelector('details').hidden=physicalHeads===1;f.elements.seconds.value=p.toolChangeSimulation?.seconds??'';
 for(let t=0;t<4;t++){const xy=p.toolChangeSimulation?.docks?.[t];f.elements['x'+t].value=xy?.[0]??'';f.elements['y'+t].value=xy?.[1]??'';}
 document.querySelector('#tool-change-machine').textContent=p.name;document.querySelector('#tool-change-error').textContent='';if(!dialog.open)dialog.showModal();
}
document.addEventListener('click',e=>{const b=e.target.closest('[data-tool-change-settings]');if(b)openToolChangeSettings(b.dataset.toolChangeSettings);});
if(typeof setInterval==='function')setInterval(renderToolChangeSettings,1000);
