'use strict';
let thermalSending=false;
function temperatureTargetBox(p,r,t,v){
 const cap=state.thermalControls?.[p.id],heater=cap?.heaters?.find(h=>h.name===t.name),fresh=r?.ok&&Number.isFinite(r.timestamp)&&Date.now()-serverOffset-r.timestamp<=15000;
 if(!heater||!fresh)return null;
 return `<button type="button" class="thermal-reading thermal-${v.state} thermal-target-edit" data-thermal-edit="${esc(p.id)}" data-thermal-heater="${esc(heater.heater)}" title="Editar objetivo · ${esc(heater.label)}" aria-label="Editar objetivo de ${esc(heater.label)}: ${numberText(t.target,' grados')}">${numberText(t.target,' °C')}<span class="thermal-edit-icon" aria-hidden="true">✎</span></button>`;
}
function openTemperatureTarget(pid,heaterId){
 if(thermalSending)return;
 const p=state.printers.find(p=>p.id===pid),caps=state.thermalControls?.[pid],heater=caps?.heaters?.find(h=>h.heater===heaterId),r=reading(pid);
 if(!p||!heater||!r?.ok)throw Error('No hay un objetivo editable para esta impresora.');
 let dialog=document.getElementById('thermal-target-dialog');
 if(!dialog){
  dialog=document.createElement('dialog');dialog.id='thermal-target-dialog';dialog.innerHTML='<form id="thermal-target-form"><div class="dialog-head"><h2>Editar temperatura objetivo</h2><button type="button" class="close" data-thermal-cancel aria-label="Cerrar">×</button></div><p id="thermal-target-machine"></p><label>Objetivo (°C)<input id="thermal-target-value" type="number" min="0" step="1" required></label><p id="thermal-target-range" class="muted"></p><p class="muted">0 apaga este calentador. El archivo de impresión puede volver a cambiar el objetivo.</p><p id="thermal-target-error" role="alert"></p><div class="dialog-actions"><button type="button" class="small-btn" data-thermal-cancel>Cancelar</button><button type="submit" class="primary">Aceptar</button></div></form>';document.body.append(dialog);
  dialog.querySelectorAll('[data-thermal-cancel]').forEach(b=>b.addEventListener('click',()=>{if(!thermalSending)dialog.close();}));
  dialog.addEventListener('cancel',e=>{if(thermalSending)e.preventDefault();});
  dialog.querySelector('form').addEventListener('submit',async e=>{
   e.preventDefault();if(thermalSending)return;
   const form=e.currentTarget;if(!form.reportValidity())return;
   const input=dialog.querySelector('input'),target=input.valueAsNumber,edit=dialog.thermalEdit;
   if(!Number.isInteger(target)||target<0||target>edit.maximum){dialog.querySelector('[role="alert"]').textContent='Introduce un valor entero dentro del intervalo indicado.';return;}
   thermalSending=true;dialog.querySelectorAll('button,input').forEach(b=>b.disabled=true);const submit=form.querySelector('[type="submit"]');submit.textContent='Enviando…';
   try{const result=await api('set-temperature',{id:edit.pid,heater:edit.heater,target,signature:edit.signature});dialog.close();toast(result.message);await load();}
   catch(error){dialog.querySelector('[role="alert"]').textContent=error.message;}
   finally{thermalSending=false;dialog.querySelectorAll('button,input').forEach(b=>b.disabled=false);submit.textContent='Aceptar';}
  });
 }
 dialog.thermalEdit={pid,heater:heater.heater,signature:caps.signature,maximum:heater.maximum};
 dialog.querySelector('#thermal-target-machine').textContent=p.name+' · '+heater.label;
 const input=dialog.querySelector('input');input.max=heater.maximum;input.value=(r.thermals||[]).find(t=>t.name===heater.name)?.target??0;
 dialog.querySelector('#thermal-target-range').textContent='De 0 a '+heater.maximum+' °C';dialog.querySelector('[role="alert"]').textContent='';
 if(!dialog.open)dialog.showModal();input.focus();input.select();
}
document.addEventListener('click',e=>{const b=e.target.closest('[data-thermal-edit]');if(!b)return;e.preventDefault();try{openTemperatureTarget(b.dataset.thermalEdit,b.dataset.thermalHeater);}catch(error){toast(error.message);}});
