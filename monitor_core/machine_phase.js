/* Observed job phase for presentation only. Native status and all controls,
   clocks and file bindings are read-only. Firmware flags are not guessed. */
'use strict';
const MachinePhase=(()=>{
 const labels={
  es:{preparing:'Preparando trabajo',unconfirmed:'Trabajo activo · fase sin confirmar',preparation:'La máquina comunica un trabajo activo, pero aún no reporta el inicio de la impresión.',unknown:'El estado genérico no permite confirmar la fase actual.',printing:'Imprimiendo',material:'Cambio de material',materialDetail:'Los slots seleccionado y cargado todavía no coinciden; la subfase exacta no está reportada.',outside:'Cabezal fuera de la cama',outsideDetail:'Posible purga o espera de material; la subfase exacta no está confirmada.',above:'por encima del objetivo',below:'por debajo del objetivo',target:'objetivo',wait:'Esperando confirmación del inicio de impresión'},
  en:{preparing:'Preparing job',unconfirmed:'Active job · phase unconfirmed',preparation:'The machine reports an active job, but has not yet reported that printing has started.',unknown:'The generic state does not confirm the current phase.',printing:'Printing',material:'Material change',materialDetail:'Selected and loaded slots do not yet match; the exact subphase is not reported.',outside:'Nozzle outside the bed',outsideDetail:'Possible purge or material wait; the exact subphase is unconfirmed.',above:'above target',below:'below target',target:'target',wait:'Waiting for confirmation that printing has started'},
  fr:{preparing:'Préparation du travail',unconfirmed:'Travail actif · phase non confirmée',preparation:'La machine signale un travail actif, mais ne signale pas encore le début de l’impression.',unknown:'L’état générique ne confirme pas la phase actuelle.',printing:'Impression',material:'Changement de matériau',materialDetail:'Les emplacements sélectionné et chargé ne correspondent pas encore ; la sous-phase exacte n’est pas signalée.',outside:'Buse hors du plateau',outsideDetail:'Purge ou attente de matériau possible ; la sous-phase exacte n’est pas confirmée.',above:'au-dessus de la cible',below:'sous la cible',target:'cible',wait:'En attente de confirmation du début de l’impression'}
 };
 function describe(r,{printer={},lang='es'}={}){
  const w=labels[lang]||labels.es,base={kind:'native',title:null,detail:'',preparing:false,source:'native-status',wait:w.wait};
  if(!r||r.status!=='printing')return base;
  const progress=typeof r.progress==='number'&&Number.isFinite(r.progress)?r.progress:null,layer=Number.isInteger(r.layer)?r.layer:null,elapsed=typeof r.elapsed==='number'&&Number.isFinite(r.elapsed)?r.elapsed:null;
  const zeroProgress=progress===0,noLayer=layer==null||layer<=0,zeroTime=elapsed===0;
  const active=typeof r.filename==='string'&&r.filename.trim().length>0;
  const identity=[printer.catalogId,printer.model,r.machineModel].filter(Boolean).join(' '),ad5x=/ad5x/i.test(identity)&&!/creator.?5/i.test(identity);
  const point=r.nativeNotices?.detail?.coordinate,outside=ad5x&&Array.isArray(point)&&point.length===3&&point.every(Number.isFinite)&&(point[0]<-1||point[0]>221||point[1]<-1||point[1]>221);
  const thermal=(r.thermals||[]).filter(v=>Number.isFinite(v.actual)&&Number.isFinite(v.target)&&v.target>0&&Math.abs(v.actual-v.target)>2).slice(0,4).map(v=>String(v.name||'').slice(0,80)+': '+v.actual.toFixed(1)+' °C, '+w.target+' '+v.target.toFixed(1)+' °C ('+(v.actual>v.target?w.above:w.below)+').').join(' ');
  if(active&&(zeroProgress&&noLayer||zeroTime&&zeroProgress))return {...base,kind:'preparing',title:w.preparing,detail:w.preparation+(thermal?' '+thermal:''),preparing:true,source:'observed-counters'};
  if(r.slotChanging===true)return {...base,kind:'material',title:w.material,detail:w.materialDetail+(thermal?' '+thermal:''),source:'observed-material-slots'};
  if(outside)return {...base,kind:'outside-bed',title:w.outside,detail:w.outsideDetail+(thermal?' '+thermal:''),source:'reported-position'};
  if(progress>0||layer>0&&elapsed>0)return {...base,kind:'printing',title:w.printing,source:'reported-progress'};
  return {...base,kind:'unconfirmed',title:w.unconfirmed,detail:w.unknown+(thermal?' '+thermal:''),source:'unconfirmed'};
 }
 return {describe};
})();
if(typeof module!=='undefined')module.exports=MachinePhase;
