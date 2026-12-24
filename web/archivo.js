// 044: «Guardar como…» e «Importar…» del proyecto abierto. El archivo original nunca se modifica.
// - Guardar como: crea un 3MF nuevo con todos los cambios (colores, tamaño, posiciones, copias, placas) y lo abre.
//   En la aplicación de escritorio, además, permite guardar una copia donde el usuario elija.
// - Importar: añade las piezas de otro archivo al proyecto abierto (a la placa actual o a una placa nueva).
(() => {
 'use strict';
 const T = s => (window.ImaquinaI18n?.t ? window.ImaquinaI18n.t(s) : s);
 const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
 async function post(url, body) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok || d.error) throw new Error(d.error || T('No se pudo completar la operación'));
  return d;
 }
 async function follow(d, onStep) {
  if (!d.operation) return d.project;
  for (;;) {
   const r = await fetch('/slicer-api/operation?id=' + encodeURIComponent(d.operation)); const op = (await r.json()).operation;
   onStep?.(op);
   if (op.state === 'failed') throw new Error(op.message);
   if (op.state === 'completed') return op.project;
   await new Promise(r => setTimeout(r, 400));
  }
 }
 function stem(name) { return String(name || 'proyecto').replace(/\.(3mf|stl|obj)$/i, '') }

 // ---------- Guardar como ----------
 // 051: en la aplicación de escritorio, «Guardar como» abre primero la ventana de Windows (nombre y carpeta).
 // El archivo nuevo se crea igual que antes (queda en Proyectos recientes) y se copia en la carpeta elegida.
 async function saveAsWindows(ctx, choose, suggested) {
  const st = ctx.state; let chosen;
  try { chosen = await choose(suggested) } catch (e) { return ctx.toast(e.message || String(e)) }
  if (!chosen?.ok || !chosen.path) return;
  ctx.modal(`<h2>${T('Guardar como')}</h2><p><span>${T('Guardando en')}</span> <b data-user-content>${esc(chosen.path)}</b></p><p id="save-as-step" class="muted small">${T('Guardando…')}</p>`);
  const step = document.getElementById('save-as-step');
  try {
   const snapshot = JSON.parse(JSON.stringify({ project: st.project.path, printer: st.selected, name: chosen.name, workspace: { form: st.form, plate: st.plate, plateDimensions: st.plateDimensions, syncPalette: st.syncPalette } }));
   try { await post('/slicer-api/workspace', { project: snapshot.project, printer: snapshot.printer, workspace: snapshot.workspace }) } catch {}
   const d = await post('/slicer-api/save-as', snapshot);
   const project = await follow(d, op => { if (step) step.textContent = T('Guardando…') + ' ' + Math.round(op.percent || 0) + ' %' });
   const copy = await window.pywebview.api.guardar_copia(project.path, chosen.path);
   // 059: como en Windows, guardar no deja ventana de confirmación: se cierra sola y se sigue trabajando en el archivo nuevo.
   document.getElementById('modal').close();
   await ctx.openProject(project);
  } catch (e) {
   ctx.modal(`<h2>${T('No se pudo guardar')}</h2><p class="error">${esc(e.message || String(e))}</p><div class="buttons"><button class="primary" type="button" data-close>${T('Cerrar')}</button></div>`);
   document.getElementById('modal-body').querySelector('[data-close]').onclick = () => document.getElementById('modal').close();
  }
 }
 function saveAsDialog(ctx) {
  const st = ctx.state; if (!st.project) return ctx.toast(T('Abre un proyecto primero'));
  if (!st.selected || !st.form) return ctx.toast(T('Elige la impresora antes de guardar'));
  const suggested = stem(st.project.name) + '_modificado';
  const choose = window.pywebview?.api?.elegir_guardar;
  if (choose) return saveAsWindows(ctx, choose, suggested);
  ctx.modal(`<h2>${T('Guardar como')}</h2><p class="muted small">${T('Se crea un archivo 3MF nuevo con todos tus cambios (colores, tamaño, posición, copias y placas). El archivo original no se modifica.')}</p>
   <form id="save-as-form" class="save-as-form"><label>${T('Nombre del archivo nuevo')}<input name="name" required maxlength="120" value="${esc(suggested)}" autocomplete="off"></label>
   <p class="muted small"><span>${T('Original')}</span>: <b data-user-content>${esc(st.project.name)}</b></p><div id="save-as-error" class="error small"></div>
   <div class="buttons"><button type="button" data-close>${T('Cancelar')}</button><button class="primary" type="submit">${T('Guardar')}</button></div></form>`);
  const form = document.getElementById('save-as-form'), input = form.elements.name;
  input.focus(); input.select();
  form.querySelector('[data-close]').onclick = () => document.getElementById('modal').close();
  form.onsubmit = async ev => {
   ev.preventDefault(); const btn = form.querySelector('button[type=submit]'); btn.disabled = true; btn.textContent = T('Guardando…');
   try {
    const snapshot = JSON.parse(JSON.stringify({ project: st.project.path, printer: st.selected, name: input.value, workspace: { form: st.form, plate: st.plate, plateDimensions: st.plateDimensions, syncPalette: st.syncPalette } }));
    // Que el estado del original también quede guardado tal cual estaba.
    try { await post('/slicer-api/workspace', { project: snapshot.project, printer: snapshot.printer, workspace: snapshot.workspace }) } catch {}
    const d = await post('/slicer-api/save-as', snapshot);
    const project = await follow(d, op => { btn.textContent = T('Guardando…') + ' ' + Math.round(op.percent || 0) + ' %' });
    document.getElementById('modal').close();
    await ctx.openProject(project);   // 059: sin ventana «Archivo guardado»
    // Solo en el navegador (sin la aplicación de escritorio): el archivo se descarga directamente, como «Guardar» de un navegador.
    if (!window.pywebview?.api?.guardar_copia && project?.path) { const a = document.createElement('a'); a.download = d.saved?.name || ''; a.href = '/slicer-api/project-download?path=' + encodeURIComponent(project.path); a.hidden = true; document.body.append(a); a.click(); a.remove() }
   } catch (e) { form.querySelector('#save-as-error').textContent = e.message; btn.disabled = false; btn.textContent = T('Guardar') }
  };
 }

 // ---------- Importar ----------
 function upload(file, onStep) {
  return new Promise((resolve, reject) => {
   const xhr = new XMLHttpRequest(); xhr.open('POST', '/slicer-api/project');
   xhr.setRequestHeader('X-Filename', encodeURIComponent(file.name)); xhr.setRequestHeader('Content-Type', 'application/octet-stream');
   xhr.upload.onprogress = p => onStep?.({ percent: p.lengthComputable ? p.loaded * 100 / p.total : 0, message: T('Subiendo archivo') });
   xhr.onload = () => { try { const d = JSON.parse(xhr.responseText); if (xhr.status < 200 || xhr.status >= 300) throw new Error(d.error); resolve(d) } catch (e) { reject(e) } };
   xhr.onerror = () => reject(new Error(T('No se pudo transferir el archivo al servicio local'))); xhr.send(file);
  });
 }
 function importDialog(ctx) {
  const st = ctx.state; if (!st.project) return ctx.toast(T('Abre un proyecto primero'));
  if (!st.selected || !st.form) return ctx.toast(T('Elige la impresora antes de importar'));
  ctx.modal(`<h2>${T('Importar')}</h2><p class="muted small">${T('Añade las piezas de otro archivo (3MF, STL u OBJ) a este proyecto sin cerrarlo. Ningún archivo original se modifica: el resultado se guarda como un proyecto nuevo.')}</p>
   <form id="import-form" class="save-as-form"><label>${T('Archivo a importar')}<input name="file" type="file" accept=".stl,.3mf,.obj" required></label>
   <fieldset class="import-target"><legend>${T('¿Dónde van las piezas?')}</legend>
    <label><input type="radio" name="target" value="current" checked> <span>${T('En la placa actual')}</span></label>
    <label><input type="radio" name="target" value="new"> ${T('En una placa nueva')}</label></fieldset>
   <div id="import-error" class="error small"></div>
   <div class="buttons"><button type="button" data-close>${T('Cancelar')}</button><button class="primary" type="submit">${T('Importar')}</button></div></form>`);
  const form = document.getElementById('import-form');
  form.querySelector('[data-close]').onclick = () => document.getElementById('modal').close();
  form.onsubmit = async ev => {
   ev.preventDefault(); const btn = form.querySelector('button[type=submit]'), file = form.elements.file.files[0];
   if (!file) return; btn.disabled = true;
   const show = op => { btn.textContent = (op?.message || T('Importando…')) + ' ' + Math.round(op?.percent || 0) + ' %' };
   try {
    const workspace = JSON.parse(JSON.stringify({ form: st.form, plate: st.plate, plateDimensions: st.plateDimensions, syncPalette: st.syncPalette }));
    try { await post('/slicer-api/workspace', { project: st.project.path, printer: st.selected, workspace }) } catch {}
    const up = await upload(file, show); const imported = await follow(up, show);
    const d = await post('/slicer-api/import-into', { project: st.project.path, printer: st.selected, imported: imported.path, target: form.elements.target.value, workspace });
    const project = await follow(d, show);
    document.getElementById('modal').close();
    await ctx.openProject(project);
    const m = d.merged || {};
    
   } catch (e) { form.querySelector('#import-error').textContent = e.message; btn.disabled = false; btn.textContent = T('Importar') }
  };
 }

 window.ImaquinaArchivo = { saveAsDialog, importDialog, post, follow };
})();
