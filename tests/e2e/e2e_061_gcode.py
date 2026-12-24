"""061 (render V aprobado), punto 4: el G-code va a la par de la impresora (ni atrás ni adelante de su capa), etiqueta «En vivo»
y girar o acercar la vista no vuelve a dibujar todo el G-code en cada movimiento. Mide el tiempo de dibujo antes y después.
Solo Monitor del sandbox con un G-code real cargado a mano; no se envía nada a impresoras (la lectura se simula)."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from comun import abrir, errores, OUT
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:500], flush=True)

GC = Path(__file__).resolve().parents[3] / 'pruebas/salida/oficial/hf3_Snapmaker_U1HighFlow1/wf/laminados/67414898ee314e3eae3adc6b047651ed/plate_1.gcode'
PID = 'printer-test-u1'

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1900, 1000), limpio=False)
    page.evaluate("() => go('monitor', 'gcodes')")
    page.wait_for_function("() => { const f = document.querySelector('.monitor-frame iframe'); return f && f.contentWindow && f.contentWindow.ImaquinaGcodeRitmo && f.contentDocument.querySelector('[data-model-panel]') }", timeout=60000)
    f = next(x for x in page.frames if 'panel' in x.url)
    f.evaluate("pid => { viewerPrinter = pid }", PID)
    before = f.evaluate("pid => state.models?.[pid]?.updated || 0", PID)
    f.set_input_files('#gcode-file', str(GC))
    f.wait_for_function("([pid, b]) => (state.models?.[pid]?.updated || 0) > b", arg=[PID, before], timeout=300000, polling=1000)
    f.evaluate("pid => { modelBlocked = () => false; ensureModel(pid, true) }", PID)
    f.wait_for_function("pid => models.get(pid)?.model && !models.get(pid)?.loading", arg=PID, timeout=300000, polling=1000)
    page.wait_for_timeout(1500)
    # 1) Ni atrás ni adelante: con la impresora en la capa N, la animación queda dentro de la capa N.
    r = f.evaluate("""async (pid) => { const R = window.ImaquinaGcodeRitmo, model = models.get(pid).model, n = model.layers.length, now = Date.now() - (typeof serverOffset === 'number' ? serverOffset : 0);
      const st = i => model.layerRanges?.[i]?.start ?? model.layers[i].segments[0].start, N = Math.round(n * .4), rd = {status: 'printing', layer: N, layers: n, timestamp: now};
      const ahead = {playback: {time: st(N + 5)}, count: N + 5}; R.catchUp('g061a', model, ahead, rd);
      const behind = []; for (let k = 0; k < 30; k++) { const q = {playback: {time: st(N - 6)}, count: N - 6}; R.catchUp('g061b', model, q, rd); behind.push(q.playback.time); await new Promise(z => setTimeout(z, 100)) }
      return {n, N, start: st(N - 1), end: st(N), ahead: ahead.playback.time, aheadCount: ahead.count, behind: behind.at(-1), sync: R.pace.get('g061a').sync} }""", PID)
    ok('adelantada: espera al final de la capa de la impresora', abs(r['ahead'] - r['end']) < 1e-6 and r['aheadCount'] == r['N'], **{k: r[k] for k in ('n', 'N', 'end', 'ahead', 'aheadCount')})
    ok('atrasada: llega al inicio de la capa de la impresora', r['behind'] >= r['start'] - 1e-6 and r['behind'] <= r['end'], start=r['start'], behind=r['behind'])
    # 2) Etiqueta «En vivo» sobre la animación mientras la impresora imprime (lectura simulada solo en el navegador).
    f.evaluate("""(pid) => { const n = models.get(pid).model.layers.length, now = () => Date.now() - (typeof serverOffset === 'number' ? serverOffset : 0);
      const put = () => { state.readings[pid] = {...(state.readings[pid] || {}), ok: true, status: 'printing', layer: Math.round(n * .4), layers: n, timestamp: now(), filename: state.models?.[pid]?.name}; try { paintModel(pid) } catch {} };
      put(); window.__fake = setInterval(put, 200) }""", PID)
    page.wait_for_timeout(1500)
    print('DEBUG', f.evaluate("pid => { const m = models.get(pid).model, p = modelScene(pid, m); return JSON.stringify({label: p.label, count: p.count, pb: p.playback && {t: p.playback.time, demo: p.playback.demo, hide: p.playback.hideHead}, rd: reading(pid), name: state.models?.[pid]?.name, timing: !!m.commandTiming}).slice(0, 900) }", PID))
    f.wait_for_function("pid => window.ImaquinaGcodeRitmo.pace.get(pid)?.sync && document.querySelector(`#gcodes-view [data-model-panel=\"${pid}\"] .imq-sync`)", arg=PID, timeout=20000)
    page.wait_for_timeout(1600)
    lab = f.evaluate("pid => document.querySelector(`#gcodes-view [data-model-panel=\"${pid}\"] .imq-sync`)?.innerText || ''", PID)
    cnt = f.evaluate("pid => modelScene(pid, models.get(pid).model).count", PID)
    ok('con la boquilla aún sin situar ya se ven las capas terminadas (antes: cama vacía)', cnt >= 35, capas=cnt)
    dif = f.evaluate("""pid => { const task = models.get(pid), model = task.model, pal = modelColors(state.printers.find(p => p.id === pid), model), n = model.layers.length, N = Math.round(n * .4);
      const draw = (count, time) => { const c = document.createElement('canvas'); c.width = 600; c.height = 600; c._incrementalGeometry = false; paintPrintModel(c, model, count, pal, task.angle, task.zoom, {time, hideHead: true}); return c.getContext('2d').getImageData(0, 0, 600, 600).data };
      const st = model.layerRanges?.[N - 2]?.start ?? 0, a = draw(0, 0), b = draw(N - 1, st); let d = 0; for (let i = 0; i < a.length; i += 4) if (Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]) > 30) d++; return d }""", PID)
    ok('las capas terminadas se dibujan (píxeles distintos de la cama vacía)', dif > 500, pixeles=dif)
    ok('etiqueta «En vivo · sincronizado con la impresora · capa N/M»', ('sincronizado' in lab or 'Ajustando' in lab or 'situando' in lab) and '/90' in lab, etiqueta=lab)
    page.wait_for_timeout(4000); f.locator(f'#gcodes-view [data-model-panel="{PID}"]').first.screenshot(path=str(OUT / 'e2e_061_gcode.png'))
    # 3) Girar la vista: antes cada movimiento volvía a dibujar todo el G-code; ahora se enseña la última imagen y se dibuja una vez al soltar.
    m = f.evaluate("""async (pid) => { const task = models.get(pid), model = task.model, c = document.createElement('canvas'); c.width = 900; c.height = 900;
      const pal = modelColors(state.printers.find(p => p.id === pid), model), count = Math.round(model.layers.length * .6), pb = {time: model.layerRanges?.[count - 1]?.start ?? 0};
      paintPrintModel(c, model, count, pal, -.7, 1, pb);
      const full = []; for (let k = 0; k < 3; k++) { const t0 = performance.now(); delete c._geometryCache; paintPrintModel(c, model, count, pal, -.7 + k * .01, 1, pb); full.push(performance.now() - t0) }
      const R = window.ImaquinaGcodeRitmo, before = R.rough.count, finals = R.rough.finals, drag = []; let a = -.7;
      for (let k = 0; k < 20; k++) { a += .02; delete c._geometryCache?.key; const t0 = performance.now(); paintPrintModel(c, model, count, pal, a, 1, pb); drag.push(performance.now() - t0); await new Promise(z => setTimeout(z, 16)) }
      await new Promise(z => setTimeout(z, R.quiet + 300));
      return {full_ms: full.map(Math.round), drag_ms: drag.map(Math.round), rough: R.rough.count - before, finals: R.rough.finals - finals, last_full_ms: Math.round(R.rough.lastFull || 0), segments: model.layers.reduce((s, l) => s + l.segments.length, 0)} }""", PID)
    ok('mientras se gira la vista no se vuelve a dibujar todo; al soltar se dibuja una vez', m['rough'] >= 17 and m['finals'] == 1 and max(m['drag_ms'][2:]) < 40, **m)
    (OUT / 'e2e_061_gcode_tiempos.json').write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding='utf-8')
    e = errores(page)
    ok('sin errores de JavaScript', not e, errores=e[:5])
    b.close()

(OUT / 'e2e_061_gcode.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
fallas = [r for r in R if not r['ok']]
print(f'\n{len(R) - len(fallas)}/{len(R)} correctas')
sys.exit(1 if fallas else 0)
