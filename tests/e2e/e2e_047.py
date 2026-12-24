"""047: Laminar desde la vista ampliada del editor; módulo G-code sin «vista libre» (la máquina ocupa la tarjeta), barra sin
«Abrir vista»/«Restablecer vista», vuelve «Vista libre / Vista de máquina» del Monitor, y la animación se adelanta si va por detrás
de la capa que dice la impresora. Sandbox, impresoras de prueba: no se envía ninguna orden."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from comun import abrir, cargar, errores, OUT
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

GC = Path(__file__).resolve().parents[3] / 'pruebas/salida/oficial/hf3_Snapmaker_U1HighFlow1/wf/laminados/67414898ee314e3eae3adc6b047651ed/plate_1.gcode'
PID = 'printer-test-u1'

with sync_playwright() as p:
    # 1) Laminar en la vista ampliada del editor (mismo camino que el botón principal).
    b, page = abrir(p, viewport=(1700, 950))
    cargar(page, 'Letter_and_Name.3mf', placa='1')
    ok('fuera de la vista ampliada no hay botón extra', page.locator('.rail-slice').count() == 0)
    page.locator('[data-action="stage-full"]').first.click(); page.wait_for_timeout(800)
    rs = page.locator('.viewport-rail .rail-slice')
    ok('vista ampliada: botón «Laminar» visible y activo', rs.count() == 1 and rs.is_visible() and rs.is_enabled(), texto=rs.inner_text() if rs.count() else None)
    rv = page.locator('#reviewed-profiles')
    if rv.count() and not rv.is_checked():
        page.evaluate("() => { const r = document.querySelector('#reviewed-profiles'); r.checked = true; r.dispatchEvent(new Event('change', {bubbles: true})) }")
    antes = set(page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)"))
    page.locator('.viewport-rail .rail-slice').click()
    page.wait_for_function("() => state.preparing || state.prepareError || document.querySelector('#notice-dialog[open]')", timeout=30000, polling=200)
    durante = page.evaluate("() => ({full: state.stageFull, txt: document.querySelector('.rail-slice')?.textContent, dis: document.querySelector('.rail-slice')?.disabled})")
    ok('mientras lamina sigue en la vista ampliada y el botón dice que lamina', durante['full'] and durante['dis'] and 'Laminando' in (durante['txt'] or ''), **durante)
    page.wait_for_function("""ids => !state.preparing && (state.prepareError || document.querySelector('#notice-dialog[open][data-level="error"]') || (state.slicer.jobs||[]).some(j => !ids.includes(j.id)))""", arg=list(antes), timeout=600000, polling=500)
    nuevos = [j for j in page.evaluate("() => (state.slicer.jobs||[]).map(j => ({id: j.id, status: j.status}))") if j['id'] not in antes]
    estado = None
    for _ in range(600):
        if not nuevos: break
        estado = page.evaluate("async id => { await refreshSlicerJobs(); return state.slicer.jobs.find(j => j.id === id)?.status }", nuevos[0]['id'])
        if estado != 'running': break
        time.sleep(1)
    page.wait_for_timeout(1500)
    fin = page.evaluate("() => ({full: state.stageFull, err: state.prepareError, view: state.view, btn: document.querySelector('.rail-slice')?.textContent})")
    ok('lamina desde la vista ampliada y se queda en ella', nuevos and estado == 'completed' and fin['full'] and not fin['err'], estado=estado, **fin)
    ok('sin errores en la consola (editor)', not errores(page), e=errores(page)[:5])
    b.close()

    # 2) Módulo G-code: la máquina ocupa la tarjeta, sin vista libre; barra sin botones muertos; vuelve «Vista libre» del Monitor.
    b, page = abrir(p, viewport=(1900, 1000), limpio=False)
    page.evaluate("() => go('monitor', 'gcodes')")
    page.wait_for_function("() => { const f = document.querySelector('.monitor-frame iframe'); return f && f.contentWindow && f.contentWindow.ImaquinaGcodeRitmo && f.contentDocument.querySelector('[data-model-panel]') }", timeout=60000)
    f = next(x for x in page.frames if 'panel' in x.url)
    ok('ya no se carga la vista libre de 044', f.evaluate("() => !window.ImaquinaGcodeLibre && !document.querySelector('.imq-free') && ![...document.scripts].some(s => /gcode_libre/.test(s.src))"))
    f.evaluate("pid => { viewerPrinter = pid }", PID)
    before = f.evaluate("pid => state.models?.[pid]?.updated || 0", PID)
    f.set_input_files('#gcode-file', str(GC))
    f.wait_for_function("([pid, b]) => (state.models?.[pid]?.updated || 0) > b", arg=[PID, before], timeout=300000, polling=1000)
    # En el sandbox la impresora de prueba no imprime: solo para ver la tarjeta se desbloquea el dibujo (no se toca ninguna impresora).
    f.evaluate("pid => { modelBlocked = () => false; ensureModel(pid, true) }", PID)
    f.wait_for_function("pid => models.get(pid)?.model && !models.get(pid)?.loading", arg=PID, timeout=300000, polling=1000)
    page.keyboard.press('Escape'); page.wait_for_timeout(2500)
    t = f.evaluate("""pid => { const el = document.querySelector(`#gcodes-view [data-model-panel="${pid}"]`), s = el.querySelector('.model-surface'), c = s.querySelector('canvas'), r = s.getBoundingClientRect();
      const vis = x => x && getComputedStyle(x).display !== 'none' && x.offsetParent !== null;
      return { w: Math.round(r.width), h: Math.round(r.height), px: [c.width, c.height], dpr: devicePixelRatio, top: [...el.querySelectorAll('.model-top button')].filter(vis).map(x => x.textContent.trim()), vistas: [...el.querySelectorAll('.imq-views button')].filter(vis).map(x => x.textContent.trim()), enlarge: vis(el.querySelector('.model-enlarge')) } }""", PID)
    ok('la máquina ocupa la tarjeta (más alta que antes: 242 px) y el lienzo es nítido', t['h'] >= 320 and abs(t['h'] - t['w']) <= 2 and abs(t['px'][0] - round(t['w'] * min(t['dpr'], 2))) <= 3, **t)
    ok('barra: sin «Abrir vista» ni «Restablecer vista»; «Vista de máquina / Vista libre» sobre la animación (059); botón de ampliar visible', 'Abrir vista' not in t['top'] and 'Restablecer vista' not in t['top'] and t.get('vistas') == ['Vista de máquina', 'Vista libre'] and t['enlarge'], top=t['top'], vistas=t.get('vistas'))
    vacio = f.evaluate("() => [...document.querySelectorAll('.model-empty [data-viewer]')].length")
    ok('«Cargar G-code» del panel vacío se conserva', vacio >= 1, n=vacio)
    el = f.locator(f'#gcodes-view [data-model-panel="{PID}"]').first
    el.locator('.model-enlarge').click(); page.wait_for_timeout(1500)
    a = f.evaluate("() => { const el = document.querySelector('.model-expanded'); return el && [...el.querySelectorAll('.model-top button')].filter(x => getComputedStyle(x).display !== 'none').map(x => x.textContent.trim()) }")
    # 059 (render O): «Vista libre / Vista de máquina» pasa abajo a la derecha de la animación (.imq-views).
    f.wait_for_selector('.model-expanded .imq-views [data-imq-view="orbit"]', timeout=10000)
    vistas = f.evaluate("() => [...document.querySelectorAll('.model-expanded .imq-views button')].map(b => b.textContent.trim())")
    ok('ampliada: «Explorar capas» arriba y «Vista de máquina / Vista libre» sobre la animación', a is not None and 'Abrir vista' not in a and 'Restablecer vista' not in a and 'Explorar capas' in a and vistas == ['Vista de máquina', 'Vista libre'], top=a, vistas=vistas)
    f.locator('.model-expanded .imq-views [data-imq-view="orbit"]').click(); page.wait_for_timeout(1200)
    modo = f.evaluate("() => ({mode: creatorPresentationMode, txt: document.querySelector('.model-expanded .imq-views [aria-pressed=true]')?.textContent})")
    ok('«Vista libre» cambia a la vista de la pieza', modo['mode'] == 'orbit', **modo)
    f.locator('.model-expanded .imq-views [data-imq-view="machine"]').click(); page.wait_for_timeout(600)
    f.locator('.model-expanded .model-restore').first.click(); page.wait_for_timeout(1500)
    t2 = f.evaluate("pid => { const s = document.querySelector(`#gcodes-view [data-model-panel=\"${pid}\"] .model-surface`), r = s.getBoundingClientRect(), c = s.querySelector('canvas'); return { w: Math.round(r.width), h: Math.round(r.height), px: [c.width, c.height] } }", PID)
    ok('al volver, la tarjeta recupera su tamaño', t2['h'] >= 320 and abs(t2['h'] - t2['w']) <= 2, **t2)
    # 3) Ritmo: si la impresora va por delante, la animación se adelanta hasta el inicio de su capa (nunca hacia atrás).
    r = f.evaluate("""async () => { const R = window.ImaquinaGcodeRitmo, L = [], now = Date.now() - (typeof serverOffset === 'number' ? serverOffset : 0);
      for (let i = 0; i < 20; i++) L.push({ segments: [{ start: i * 100, end: i * 100 + 90, z: .2 * (i + 1) }] });
      const model = { layers: L }, rd = { status: 'printing', layer: 12, layers: 20, timestamp: now }, out = [];
      for (let k = 0; k < 40; k++) { const p = { playback: { time: 850 }, count: 9 }; R.catchUp('prueba-ritmo', model, p, rd); out.push(p.playback.time); await new Promise(z => setTimeout(z, 100)) }
      const back = { playback: { time: 1500 }, count: 15 }; R.catchUp('prueba-ritmo', model, back, rd);
      return { times: out, never_back: back.playback.time } }""")
    # 061 (render V aprobado): tampoco por delante; si pasa del final de la capa de la impresora (12), espera ahí (1200).
    ok('la animación atrasada (capa 9) avanza hasta la capa de la impresora (12) y la adelantada espera al final de esa capa', r['times'][-1] >= 1100 - 1 and all(x >= 850 for x in r['times']) and r['never_back'] == 1200, **r)
    ok('sin errores en la consola (Monitor)', not errores(page), e=errores(page)[:5])
    b.close()

ok_all = all(x['ok'] for x in R)
(OUT / 'e2e_047.json').write_text(json.dumps(dict(ok=ok_all, resultados=R), ensure_ascii=False, indent=2), encoding='utf8')
print(f"{sum(x['ok'] for x in R)}/{len(R)}")
sys.exit(0 if ok_all else 1)
