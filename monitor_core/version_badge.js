'use strict';
// Get the version from the running backend, never infer it from the HTML label.
(async()=>{
 const badge=document.getElementById('app-version');if(!badge)return;
 try{
  const response=await fetch('/api/version',{cache:'no-store'});if(!response.ok)throw Error('Versión no disponible');
  const data=await response.json();if(typeof data.version!=='string'||data.version!=='V.Alfa'&&!/^\d+\.\d+\.\d+(?:-[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?$/.test(data.version))throw Error('Versión inválida');
  const ui=document.documentElement?.getAttribute?.('data-ui-version'),revision=/^0\.1\.0-alpha\.(\d+)$/.exec(ui||'')?.[1];
  badge.textContent=data.version==='V.Alfa'?data.version:'v'+data.version;
  if(revision)badge.textContent+=' · UI'+revision;
  badge.title=(ui?'Código de pantalla · '+ui+'\n':'')+'Programa en ejecución · '+data.build+(data.executable?'\n'+data.executable:'')+'\n'+(data.copyVerified?'Copia instalada verificada':'Copia instalada sin verificar');
  if(data.frozen&&!data.copyVerified)badge.textContent+=' · copia sin verificar';
 }catch(e){badge.textContent='Versión sin verificar';badge.title='No se pudo consultar la versión del programa en ejecución';}
})();
