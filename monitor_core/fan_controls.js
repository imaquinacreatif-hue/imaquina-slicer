/* Common native-channel UI. No tool is guessed from material slots. */
let fanSending=false;
function fanControls(p,r){
 const nativeCaps=state.fanControls?.[p.id],caps=typeof window!=='undefined'&&window.ImaquinaU1Materials?.selected(p)?window.ImaquinaU1Materials.fans(nativeCaps):nativeCaps;
 if(!caps?.fans?.length)return '<p class="thermal-edit-hint">Ventilación: sin canal compatible reportado.</p>';
 const fresh=r?.ok&&Number.isFinite(r.timestamp)&&Date.now()+serverOffset-r.timestamp<=15000&&['printing','paused'].includes(r.status);
 return `<div class="fan-controls"><strong>${caps?.presentationTitle||'Ventilación de capa'}</strong>${caps.fans.map(f=>`<div class="fan-control-row"><span>${esc(f.label)}</span>${fresh?`<button type="button" class="thermal-reading fan-edit" data-fan-edit="${esc(p.id)}" data-fan-channel="${esc(f.channel)}" aria-label="Editar ${esc(f.label)}">${numberText(f.percent,' %')} ✎</button>`:`<span>${numberText(f.percent,' %')} · lectura anterior</span>`}</div>`).join('')}<p class="thermal-edit-hint">Porcentaje reportado; haz clic para editar. El G-code puede volver a cambiarlo.${caps.presentationHint|| (caps.perHeadReported?'':' La máquina no reporta valores independientes para cada cabezal.')}</p></div>`;
}
function openFanTarget(pid,channel){
 if(fanSending)return;
 const p=state.printers.find(p=>p.id===pid),caps=state.fanControls?.[pid],fan=caps?.fans.find(f=>f.channel===channel);
 if(!p||!fan)throw Error('El ventilador ya no está disponible.');
 let dialog=document.getElementById('fan-target-dialog');
 if(!dialog){
  dialog=document.createElement('dialog');dialog.id='fan-target-dialog';dialog.innerHTML='<form><div class="dialog-head"><h2>Editar ventilación de capa</h2></div><p class="fan-machine"></p><label>Porcentaje (0–100)<input type="number" min="0" max="100" step="1" required></label><p class="muted">0 apaga la ventilación de capa. El G-code puede cambiar este ajuste.</p><p role="alert"></p><div class="dialog-actions"><button type="button" class="small-btn fan-cancel">Cancelar</button><button type="submit" class="primary">Aceptar</button></div></form>';document.body.append(dialog);
  dialog.querySelector('.fan-cancel').addEventListener('click',()=>{if(!fanSending)dialog.close();});dialog.addEventListener('cancel',e=>{if(fanSending)e.preventDefault();});
  dialog.querySelector('form').addEventListener('submit',async e=>{
   e.preventDefault();if(fanSending||!e.currentTarget.reportValidity())return;
   const percent=dialog.querySelector('input').valueAsNumber,edit=dialog.fanEdit;
   if(!Number.isInteger(percent)||percent<0||percent>100){dialog.querySelector('[role="alert"]').textContent='Introduce un entero de 0 a 100.';return;}
   fanSending=true;dialog.querySelectorAll('button,input').forEach(b=>b.disabled=true);
   try{const result=await api('set-fan',{id:edit.pid,channel:edit.channel,percent,signature:edit.signature});dialog.close();toast(result.message);await load();}
   catch(error){dialog.querySelector('[role="alert"]').textContent=error.message;}
   finally{fanSending=false;dialog.querySelectorAll('button,input').forEach(b=>b.disabled=false);}
  });
 }
 dialog.fanEdit={pid,channel,signature:caps.signature};dialog.querySelector('.fan-machine').textContent=p.name+' · '+fan.label;
 dialog.querySelector('[role="alert"]').textContent='';const input=dialog.querySelector('input');input.value=fan.percent;if(!dialog.open)dialog.showModal();input.focus();input.select();
}
document.addEventListener('click',e=>{const b=e.target.closest('[data-fan-edit]');if(!b)return;e.preventDefault();try{openFanTarget(b.dataset.fanEdit,b.dataset.fanChannel);}catch(error){toast(error.message);}});
