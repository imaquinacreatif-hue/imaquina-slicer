'use strict';
// Execute a single server-authorized retry only for the exact failed viewer.
const recoveryViewerAttempts=new Set();
function recoveryDetail(s,lang){
 const r=s?.recovery,viewer=r?.viewers?.[typeof pipelineViewerId==='string'?pipelineViewerId:'legacy']||r?.viewer;if(!r?.phase&&!viewer?.phase)return '';
 const words={
  es:{title:'Diagnóstico y reparación',diagnosing:'Analizando evidencia',repairing:'Ejecutando recuperación','file-verified':'Archivo vinculado y contenido verificado','waiting-evidence':'No resuelto; esperando nueva evidencia',superseded:'Trabajo o conexión cambiaron','parsed-verified':'Procesamiento confirmado por el visor','retry-requested':'Reintentando el visor','manual-review-required':'El visor sigue fallando; requiere revisión',action:'Acción','acquire-verified-file':'Recuperar por las vías verificadas','acquire-verified-file-after-refresh':'Verificar de nuevo las copias actualizadas','request-native-file':'Solicitar descarga anunciada por la impresora','refresh-slicer-copies':'Actualizar copias del laminador'},
  en:{title:'Diagnosis and repair',diagnosing:'Analyzing evidence',repairing:'Running recovery','file-verified':'File linked and contents verified','waiting-evidence':'Unresolved; waiting for new evidence',superseded:'Job or connection changed','parsed-verified':'Processing confirmed by the viewer','retry-requested':'Retrying the viewer','manual-review-required':'Viewer still failing; review required',action:'Action','acquire-verified-file':'Recover using verified sources','acquire-verified-file-after-refresh':'Recheck refreshed copies','request-native-file':'Request the download advertised by the printer','refresh-slicer-copies':'Refresh slicer copies'},
  fr:{title:'Diagnostic et réparation',diagnosing:'Analyse des preuves',repairing:'Récupération en cours','file-verified':'Fichier associé et contenu vérifié','waiting-evidence':'Non résolu ; nouvelles preuves requises',superseded:'Travail ou connexion modifiés','parsed-verified':'Traitement confirmé par la vue','retry-requested':'Nouvelle tentative de la vue','manual-review-required':'La vue échoue encore ; vérification requise',action:'Action','acquire-verified-file':'Récupérer par les sources vérifiées','acquire-verified-file-after-refresh':'Vérifier les copies actualisées','request-native-file':'Demander le téléchargement annoncé par l’imprimante','refresh-slicer-copies':'Actualiser les copies du trancheur'}
 };
 const t=words[lang]||words.en,phase=viewer?.phase==='parsed-verified'?'parsed-verified':r.phase||viewer?.phase;
 return `<p><strong>${t.title}</strong>: ${esc(t[phase]||t.diagnosing)}</p>${r.action?`<p>${t.action}: ${esc(t[r.action]||t['acquire-verified-file'])}</p>`:''}`;
}
function applyRecoveryRequests(){
 if(typeof state==='undefined'||state.mode!=='local')return;
 for(const p of state.printers||[]){
  const recovery=state.supervisor?.[p.id]?.recovery,request=recovery?.viewers?.[typeof pipelineViewerId==='string'?pipelineViewerId:'legacy']||recovery?.viewer,meta=state.models?.[p.id],task=models.get(p.id);
  if(request?.phase!=='retry-requested'||!request.token||recoveryViewerAttempts.has(request.token))continue;
  if(!meta?.activeBinding||request.job!==meta.jobId||request.updated!==meta.updated||task?.updated!==meta.updated||!task.error||task.loading||task.model)continue;
  recoveryViewerAttempts.add(request.token);
  // The existing parser and clock initialization remain the same; retry an
  // unsuccessful view, never restart a healthy/printing animation.
  ensureModel(p.id,true);
 }
}
setInterval(applyRecoveryRequests,1500);
