'use strict';
// 047: módulo G-code del Monitor (todas las impresoras). Se inyecta en el iframe del Monitor; monitor_core no se modifica.
// - Sustituye a la «vista libre» de 044 (gcode_libre.js), que el usuario pidió quitar: dibujaba otra vez todo el G-code en cada
//   repintado (la animación de la máquina se volvía a trompicones) e iba capas por detrás de la impresora. La vista de la máquina
//   vuelve a ocupar todo el panel y vuelve el botón propio del Monitor «Vista libre / Vista de máquina» y el de ampliar.
// - Quita de la barra «Abrir vista» y «Restablecer vista» (no hacían nada visible en la vista de la máquina). «Cargar G-code»,
//   dentro del panel vacío, se conserva.
// - En la tarjeta de cada impresora la vista de la máquina ocupa todo el sitio que dejaba la vista libre (más alta, nítida: el lienzo
//   toma el tamaño real del hueco en vez de 700×380 estirado).
// - Conserva el ritmo de 044: si la animación va por detrás de la capa que dice la impresora, se adelanta hasta el inicio de esa capa.
(() => {
 if (window.ImaquinaGcodeRitmo) return;
 const style = document.createElement('style');
 style.textContent = `
 [data-model-panel] .model-top>[data-viewer],[data-model-panel] .model-top>[data-reset-model-view]{display:none!important}
 #gcodes-view .model-panel:not(.model-expanded) .model-surface{aspect-ratio:1/1;min-height:320px;max-height:78vh;height:auto}
 #gcodes-view .model-panel:not(.model-expanded) .model-surface>canvas{position:absolute;inset:0;width:100%!important;height:100%!important;max-height:none!important;max-width:none!important;aspect-ratio:auto!important;object-fit:contain}
 `;
 document.head.append(style);
 // ---- Ritmo: la animación no se queda atrás de la impresora ----
 // Datos reales (animation_audit): en la AD5X la simulación iba 3–8 capas detrás y crecía; en la U1 se quedaba «held» en cada cambio
 // de cabezal (purga) y luego seguía una capa detrás. La impresora dice en qué capa está: si la simulación va por detrás, se la
 // adelanta en ~1 s hasta el inicio de esa capa (nunca hacia atrás, nunca por delante de la impresora). Para todas las impresoras.
 const pace = new Map();
 function layerStart(model, i) { const r = model.layerRanges?.[i]; if (Number.isFinite(r?.start)) return r.start; const s = model.layers[i]?.segments?.[0]; return Number.isFinite(s?.start) ? s.start : null }
 function catchUp(pid, model, p, given) {
  const pb = p?.playback; if (!pb || pb.demo || !Number.isFinite(pb.time) || !model?.layers?.length) return p;
  const r = given !== undefined ? given : typeof reading === 'function' ? reading(pid) : null, now = Date.now() - (typeof serverOffset === 'number' ? serverOffset : 0);
  // 061: mientras el Monitor espera para situar la boquilla (cabezal oculto) se enseñaba la cama vacía aunque la impresora fuera
  // por la capa 36. Ahora se ven ya las capas terminadas según la impresora; la boquilla aparece cuando el Monitor la sitúa.
  if (pb.hideHead) {
   const N = Number(r?.layer), total = Number(r?.layers), ok = r && r.status === 'printing' && Number.isFinite(r.timestamp) && now - r.timestamp < 15000;
   let c = pace.get(pid); if (!c || c.model !== model) { c = { model, floor: 0, shown: 0, at: performance.now() }; pace.set(pid, c) }
   c.sync = null;
   if (ok && Number.isInteger(N) && N >= 1 && N <= model.layers.length && (!total || total === model.layers.length)) {
    const s = layerStart(model, N - 1); if (s != null && s > pb.time) pb.time = s;
    p.count = Math.max(Number(p.count) || 0, N - 1);
    c.sync = { layer: N, layers: model.layers.length, at: Date.now(), waitingHead: true };
   }
   return p;
  }
  let c = pace.get(pid); if (!c || c.model !== model) { c = { model, floor: 0, shown: 0, at: performance.now() }; pace.set(pid, c) }
  const fresh = r && r.status === 'printing' && Number.isFinite(r.timestamp) && now - r.timestamp < 15000;
  const N = Number(r?.layer), total = Number(r?.layers);
  // Solo si el contador de la impresora cuadra con el G-code (mismo número de capas) y es creíble.
  if (fresh && Number.isInteger(N) && N >= 2 && N <= model.layers.length && (!total || total === model.layers.length)) {
   const s = layerStart(model, N - 1); if (s != null && s > c.floor) c.floor = s;
  }
  const t = performance.now(), dt = Math.min(1, (t - c.at) / 1000); c.at = t;
  if (c.shown < c.floor) c.shown = Math.min(c.floor, c.shown + Math.max(1, (c.floor - c.shown) * Math.min(1, dt * 2.5)));
  // 061: tampoco por delante. Si la animación pasa del final de la capa que informa la impresora, espera ahí (la boquilla todavía
  // está en esa capa). Así lo que se ve es la capa real de la impresora, en todas las marcas.
  c.sync = null;
  // El tope se mantiene aunque la siguiente lectura tarde (hasta 1 min): si no, la animación se escapaba hacia delante y al volver
  // atrás el Monitor tenía que dibujar todo otra vez.
  const held = r && r.status === 'printing' && Number.isFinite(r.timestamp) && now - r.timestamp < 60000;
  if (held && Number.isInteger(N) && N >= 1 && N <= model.layers.length && (!total || total === model.layers.length)) {
   const end = N < model.layers.length ? layerStart(model, N) : null;
   if (end != null && pb.time > end) { pb.time = end; pb.heldAtLayer = N; c.shown = Math.min(c.shown, end) }
   if (Number.isFinite(p.count) && p.count > N) p.count = N;
   c.sync = { layer: N, layers: model.layers.length, at: Date.now(), catching: c.shown > pb.time + .5 || pb.time < (layerStart(model, N - 1) ?? 0) - .5 };
  }
  if (fresh && c.shown > pb.time + .5) {
   const was = pb.time; pb.time = c.shown; pb.caughtUp = Math.round(c.shown - was);
   try { if (typeof commandPlaybackCount === 'function') p.count = Math.max(p.count || 0, commandPlaybackCount(model, pb.time)) } catch {}
   c.last = { at: Date.now(), from: was, to: pb.time, layer: N };
  }
  return p;
 }
 function hookPace() {
  if (typeof modelScene !== 'function' || modelScene.__imqPace) return;
  const original = modelScene;
  const wrapped = function (pid, model) { const p = original.apply(this, arguments); try { return catchUp(pid, model, p) } catch { return p } };
  wrapped.__imqPace = true;
  try { modelScene = wrapped } catch {}   // eslint-disable-line no-func-assign
 }
 // El lienzo de la tarjeta toma el tamaño real del hueco (lo mismo que hace el Monitor al ampliar). Solo en el módulo G-code y sin ampliar.
 function fit(panel) {
  if (!panel?.closest?.('#gcodes-view') || panel.classList.contains('model-expanded')) return;
  const surface = panel.querySelector('.model-surface'), canvas = surface?.querySelector('canvas'); if (!canvas) return;
  const r = surface.getBoundingClientRect(); if (r.width < 50 || r.height < 50) return;
  const k = Math.min(window.devicePixelRatio || 1, 2), w = Math.min(1800, Math.round(r.width * k)), h = Math.min(1800, Math.round(r.height * k));
  if (Math.abs(canvas.width - w) < 3 && Math.abs(canvas.height - h) < 3) return;
  canvas.width = w; canvas.height = h; delete canvas._geometryCache;
  const task = typeof models !== 'undefined' ? models.get(panel.dataset.modelPanel) : null; if (task) delete task.paintKey;
 }
 function hookFit() {
  if (typeof resizeModelCanvas !== 'function' || resizeModelCanvas.__imqFit) return;
  const original = resizeModelCanvas;
  const wrapped = function (panel) { const r = original.apply(this, arguments); try { fit(panel) } catch {} return r };
  wrapped.__imqFit = true;
  try { resizeModelCanvas = wrapped } catch {}   // eslint-disable-line no-func-assign
 }
 // 061: girar o acercar la vista volvía a dibujar todo el G-code en cada movimiento (el Monitor guarda la imagen por ángulo y zoom).
 // Mientras la persona mueve la vista se enseña la última imagen y se dibuja de nuevo una sola vez, 0,25 s después de soltar.
 const QUIET = 250;
 function hookPaint() {
  if (typeof paintPrintModel !== 'function' || paintPrintModel.__imqQuiet) return;
  const original = paintPrintModel;
  // Solo se aplaza cuando volver a dibujar esa vista resultó caro (más de 120 ms); si el Monitor reutiliza su imagen, se deja igual.
  const wrapped = function (canvas, model, layerCount, palette, angle = -.7, zoom = 1, playback = null) {
   const real = playback && canvas && !canvas._buildingGeometry, now = performance.now(); let changed = false;
   try {
    if (real) {
     const v = canvas._imqView; changed = !!v && (v.angle !== angle || v.zoom !== zoom);
     if (changed && canvas._imqSlow && canvas._geometryCache?.model === model && now - (v.at || 0) < 2000) {
      canvas._imqView = { angle, zoom, at: now };
      canvas.getContext('2d').drawImage(canvas._geometryCache.image, 0, 0); ROUGH.count++;
      clearTimeout(canvas._imqLater); canvas._imqLater = setTimeout(() => { try { const w = canvas._imqView; if (w.angle !== angle || w.zoom !== zoom) return; const t0 = performance.now(); original.call(this, canvas, model, layerCount, palette, angle, zoom, playback); ROUGH.finals++; ROUGH.lastFull = performance.now() - t0 } catch {} }, QUIET);
      return;
     }
    }
   } catch {}
   const out = original.apply(this, arguments);
   try { if (real) { const ms = performance.now() - now; if (changed) canvas._imqSlow = ms > 120; canvas._imqView = { angle, zoom, at: performance.now() } } } catch {}
   return out;
  };
  wrapped.__imqQuiet = true;
  try { paintPrintModel = wrapped } catch {}   // eslint-disable-line no-func-assign
 }
 const ROUGH = { count: 0, finals: 0, lastFull: null };
 // Etiqueta sobre la vista: si la animación va a la par de la impresora y en qué capa.
 const badgeStyle = document.createElement('style');
 badgeStyle.textContent = `.imq-sync{position:absolute;left:12px;bottom:58px;max-width:calc(100% - 24px);z-index:6;pointer-events:none;display:flex;align-items:center;gap:8px;background:rgba(8,21,31,.88);border:1px solid rgba(60,207,142,.45);border-radius:999px;padding:5px 12px;font:600 12.5px/1.3 system-ui,Segoe UI,sans-serif;color:#d8f5e8}
 .imq-sync i{width:9px;height:9px;border-radius:50%;background:#3ccf8e;box-shadow:0 0 0 4px rgba(60,207,142,.2)}
 .imq-sync[data-tone=wait]{border-color:rgba(230,156,38,.5);color:#ffe2a8}.imq-sync[data-tone=wait] i{background:#e69c26;box-shadow:0 0 0 4px rgba(230,156,38,.2)}`;
 document.head.append(badgeStyle);
 const tr = s => { try { return typeof window.ImaquinaI18n?.t === 'function' ? window.ImaquinaI18n.t(s) : (window.parent?.ImaquinaI18n?.t?.(s) ?? s) } catch { return s } };
 function badges() {
  for (const panel of document.querySelectorAll('[data-model-panel]')) {
   const pid = panel.dataset.modelPanel, surface = panel.querySelector('.model-surface'); if (!surface) continue;
   const c = pace.get(pid), r = typeof reading === 'function' ? reading(pid) : null, printing = r && r.status === 'printing';
   let el = surface.querySelector('.imq-sync');
   if (!printing || !c?.model) { el?.remove(); continue }
   const s = c.sync && Date.now() - c.sync.at < 5000 ? c.sync : null;
   const text = s ? (s.waitingHead ? tr('Capas terminadas según la impresora; situando la boquilla') : s.catching ? tr('Ajustando a la capa de la impresora') : tr('En vivo · sincronizado con la impresora')) + ' · ' + tr('capa') + ' ' + s.layer + '/' + s.layers : tr('Posición estimada: la impresora no informa una capa que coincida con el G-code');
   if (!el) { el = document.createElement('div'); el.className = 'imq-sync'; el.setAttribute('data-no-translate', ''); surface.append(el) }
   const tone = s && !s.catching && !s.waitingHead ? 'live' : 'wait';
   if (el._t !== text || el.dataset.tone !== tone) { el._t = text; el.dataset.tone = tone; el.innerHTML = '<i></i><span></span>'; el.lastChild.textContent = text }
  }
 }
 function tick() { hookPace(); hookFit(); hookPaint(); try { badges() } catch {} for (const panel of document.querySelectorAll('#gcodes-view [data-model-panel]')) { try { const before = panel.querySelector('canvas')?.width; fit(panel); if (panel.querySelector('canvas')?.width !== before && typeof paintModel === 'function') paintModel(panel.dataset.modelPanel) } catch {} } }
 tick(); setInterval(tick, 700);
 window.ImaquinaGcodeRitmo = { pace, catchUp, fit, rough: ROUGH, quiet: QUIET };
})();
