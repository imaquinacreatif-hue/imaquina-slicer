"""050: color base de piezas pintadas en parte («Resto sin pintar»), torre con la huella real (paridad editor ↔ laminado),
«Enviar a impresora» en la vista Laminado, pantalla de seguimiento (animación a todo el ancho, actividad debajo, pantalla
legible) y cámara dibujada fuera del hilo de la página. Sandbox e impresoras de prueba: no se envía ninguna orden
(el diálogo de envío se abre y se cierra sin confirmar)."""
import json, os, re, sys, time, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import comun
from comun import abrir, cargar, errores, OUT
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import tower_layout as tl

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:500], flush=True)

DEV = Path(__file__).resolve().parents[3]
USUARIO = DEV / 'pruebas/salida/e050/U1_Starship.3mf'  # copia local del proyecto del usuario (no va en el repositorio)
GC = DEV / 'pruebas/salida/oficial/hf3_Snapmaker_U1HighFlow1/wf/laminados/67414898ee314e3eae3adc6b047651ed/plate_1.gcode'
PID = 'printer-test-u1'

def laminar(page):
    page.evaluate("() => { state.form.reviewed = true; const r = document.querySelector('#reviewed-profiles'); if (r) r.checked = true }")
    antes = set(page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)"))
    page.locator('[data-action="stage-full"]').first.click(); page.wait_for_timeout(600)
    page.locator('.viewport-rail .rail-slice').click()
    page.wait_for_function("""ids => !state.preparing && (state.prepareError || document.querySelector('#notice-dialog[open][data-level="error"]') || (state.slicer.jobs||[]).some(j => !ids.includes(j.id)))""", arg=list(antes), timeout=600000, polling=500)
    nuevos = [j['id'] for j in page.evaluate("() => (state.slicer.jobs||[]).map(j => ({id: j.id}))") if j['id'] not in antes]
    estado = None
    for _ in range(900):
        if not nuevos: break
        estado = page.evaluate("async id => { await refreshSlicerJobs(); return state.slicer.jobs.find(j => j.id === id)?.status }", nuevos[0])
        if estado != 'running': break
        time.sleep(1)
    return (nuevos[0] if nuevos else None), estado, page.evaluate("() => state.prepareError")

def herramientas_por_objeto(texto):
    tool = None; obj = None; z = 0.; S = {}; top = {}
    for line in texto.splitlines():
        if line.startswith('; printing object'): m = re.search(r'id:(\d+)', line); obj = m and m.group(1); continue
        if line.startswith('; stop printing object'): obj = None; continue
        if line.startswith(';Z:'): z = float(line[3:]); continue
        m = re.match(r'T(\d+)\s*$', line)
        if m: tool = int(m.group(1)); continue
        if obj and line.startswith('G1') and ' E' in line:
            e = re.search(r' E([\d.]+)', line)
            if e and z < 12: S.setdefault(obj, {}); S[obj][tool] = S[obj].get(tool, 0) + float(e.group(1))
            top[obj] = max(top.get(obj, 0), z)
    return S, top

with sync_playwright() as p:
    # 1) Colores: la parte sin pintar de los Raptors se ve y se elige; el laminado la imprime con ese slot.
    if USUARIO.exists():
        comun.FIX = USUARIO.parent
        b, page = abrir(p, viewport=(1500, 950))
        cargar(page, USUARIO.name, placa='4')
        page.evaluate("() => { state.soloPlate = true; render(); drawPreview() }"); page.wait_for_timeout(1200)
        parts = page.evaluate("() => printableParts().filter(p => String(p.plate) === '4').map(p => ({id: p.id, name: p.name, slot: p.slot, zones: (p.paintZones||[]).map(z => z.slot), row: bareRow(p)}))")
        rap = next((x for x in parts if x['name'].startswith('33_Raptors')), None)
        ok('Raptors: pintada en parte y con caras sin pintar → fila «Resto sin pintar»', rap and rap['row'] and rap['zones'] == [3, 4], piezas=parts)
        page.evaluate("id => { state.selection = {part: id}; openPieceInspection() }", rap['id']); page.wait_for_timeout(1500)
        lista = page.evaluate("() => [...document.querySelectorAll('#piece-inspection .inspect-part button')].map(b => b.innerText.replace(/\\s+/g, ' ').trim())")
        ok('la lista de la pieza muestra «Resto sin pintar» con su slot', any('Resto sin pintar' in x for x in lista), lista=lista)
        page.locator('#piece-slot-picker [data-base-slot][data-slot="2"]').first.click(); page.wait_for_timeout(800)
        m = page.evaluate("id => ({base: state.form.mapping[id], zonas: state.form.paintMapping[id]})", rap['id'])
        ok('elegir T2 en «Resto sin pintar» cambia solo el color base (las zonas no)', m['base'] == 2 and m['zonas'] == {'3': 3, '4': 4}, **m)
        page.locator('#close-inspection').click(); page.wait_for_timeout(500)
        job, estado, err = laminar(page)
        ok('lamina la placa 4', job and estado == 'completed' and not err, estado=estado, err=err)
        if job and estado == 'completed':
            j = page.evaluate("id => { const j = state.slicer.jobs.find(j => j.id === id); return {active: j.report?.activeSlots, mapping: j.report?.mapping, paint: j.report?.paintMapping?.[%s]} }" % json.dumps(rap['id']), job)
            texto = page.evaluate("async id => (await fetch('/slicer-api/artifact?job=' + id + '&kind=gcode', {cache: 'no-store'})).text()", job)
            S, top = herramientas_por_objeto(texto)
            raptors = max(top, key=top.get) if top else None
            usado = S.get(raptors, {}); principal = max(usado, key=usado.get) if usado else None
            esperado = (j['active'] or []).index(2) if 2 in (j['active'] or []) else None
            ok('en el G-code el cuerpo de los Raptors (por debajo de 12 mm) se imprime con el slot elegido (T2)', principal is not None and principal == esperado,
               herramientas=usado, esperado=esperado, activos=j['active'], mapping=j['mapping'])
            # 2) «Enviar a impresora» en la vista Laminado (abre el diálogo; no se confirma nada).
            page.evaluate("async id => { await loadJobLayers(id) }", job); page.wait_for_timeout(2500)
            if not page.evaluate("() => state.stageFull"): page.locator('[data-action="stage-full"]').first.click(); page.wait_for_timeout(800)
            bt = page.locator('#result-live .rail-send')
            ok('vista Laminado: botón «Enviar a impresora» visible y activo', bt.count() == 1 and bt.is_visible() and bt.is_enabled(), view=page.evaluate("() => state.view"))
            if bt.count():
                bt.click(); page.wait_for_timeout(1500)
                dlg = page.evaluate("() => [...document.querySelectorAll('dialog[open]')].map(d => d.id || d.className)")
                ok('abre el diálogo de envío de siempre (sin enviar nada)', bool(dlg), dialogos=dlg)
                page.keyboard.press('Escape'); page.wait_for_timeout(500)
                trans = page.evaluate("id => state.slicer.jobs.find(j => j.id === id)?.transfer || null", job)
                ok('no se envió nada a la impresora', trans is None, transfer=trans)
        ok('sin errores en la consola (colores y envío)', not errores(page), e=errores(page)[:5])
        b.close()
    else:
        ok('copia del proyecto del usuario disponible para la prueba de colores', False, ruta=str(USUARIO))

    # 3) Torre: el editor reserva lo mismo que el laminado (Python) en cono, nervios y rectangular.
    b, page = abrir(p, viewport=(1500, 950), limpio=False)
    base = {'enable_prime_tower': '1', 'prime_tower_width': '40', 'prime_tower_brim_width': '14', 'wipe_tower_wall_type': 'cone', 'wipe_tower_cone_angle': '20',
            'wipe_tower_extra_rib_length': '8', 'prime_volume': '18', 'layer_height': '0.2', 'single_extruder_multi_material': '0', 'purge_in_prime_tower': '0'}
    difs = []
    for cambios in ({}, {'wipe_tower_cone_angle': '40', 'prime_tower_width': '30', 'prime_tower_brim_width': '5'}, {'wipe_tower_wall_type': 'rib', 'prime_tower_width': '30'},
                    {'wipe_tower_wall_type': 'rectangle'}, {'wipe_tower_wall_type': 'rib', 'wipe_tower_extra_rib_length': '15'}):
        s = dict(base, **cambios)
        for h, n in ((122.65, 2), (60, 4), (240, 3)):
            py = tl.reserve(s, h, n); js = page.evaluate("([ls, h, n]) => window.ImaquinaEditor.towerReserveFor ? window.ImaquinaEditor.towerReserveFor(ls, h, n) : null", [tl.layout(s), h, n])
            if not js: difs.append('sin towerReserveFor'); break
            for k in ('extent', 'depthExtent', 'pad', 'padY'):
                if abs(js[k] - py[k]) > 1e-6: difs.append((cambios, h, n, k, js[k], py[k]))
    ok('paridad editor ↔ laminado de la reserva de la torre (5 paredes × 3 alturas)', not difs, difs=difs[:5])
    b.close()

    # 4) Pantalla de seguimiento y cámara (Monitor › impresora de prueba).
    b, page = abrir(p, viewport=(1900, 1000), limpio=False)
    page.evaluate("() => go('monitor', 'gcodes')")
    page.wait_for_function("() => { const f = document.querySelector('.monitor-frame iframe'); return f && f.contentWindow && f.contentWindow.ImaquinaGcodeRitmo && f.contentDocument.querySelector('[data-model-panel]') }", timeout=60000)
    f = next(x for x in page.frames if 'panel' in x.url)
    f.evaluate("pid => { viewerPrinter = pid }", PID)
    before = f.evaluate("pid => state.models?.[pid]?.updated || 0", PID)
    f.set_input_files('#gcode-file', str(GC))
    f.wait_for_function("([pid, b]) => (state.models?.[pid]?.updated || 0) > b", arg=[PID, before], timeout=300000, polling=1000)
    page.keyboard.press('Escape'); page.wait_for_timeout(1000)
    page.evaluate("pid => openPrinterMonitor(pid)", PID); page.wait_for_timeout(4000)
    f = next(x for x in page.frames if 'panel' in x.url)
    f.evaluate("pid => { modelBlocked = () => false; ensureModel(pid, true) }", PID); page.wait_for_timeout(5000)
    g = f.evaluate("""pid => { const el = document.querySelector(`#floor-view [data-model-panel="${pid}"]`); if (!el) return null;
      const r = x => (q => q && [Math.round(q.x), Math.round(q.y), Math.round(q.width), Math.round(q.height)])(x?.getBoundingClientRect());
      const c = el.querySelector('.model-surface canvas'), a = el.querySelector('.machine-activity-panel');
      return {panel: r(el), canvas: r(c), aside: r(a), label: c?._machineScreenLabel || null, cam: !!window.ImaquinaCamaraFluida?.supported(), camInstalled: !!(typeof openCameraWorker === 'function' && openCameraWorker.imaquina050), draw: !!MachineScreen.draw.imaquina050} }""", PID)
    ok('la animación ocupa todo el ancho de la tarjeta', g and g['canvas'][2] >= g['panel'][2] - 4, **(g or {}))
    # 056 (render D aprobado): sin «Actividad en tiempo real» debajo; la animación ocupa ese espacio.
    ok('sin «Actividad en tiempo real» debajo: la animación ocupa todo el ancho', g and g['aside'][2] == 0 and g['aside'][3] == 0 and g['canvas'][2] >= g['panel'][2] - 4, aside=g and g['aside'], canvas=g and g['canvas'])
    ok('la pantalla de la impresora tiene su recuadro legible', g and g['label'] and g['label']['h'] > 20 and g['draw'], label=g and g['label'])
    ok('la cámara se dibuja fuera del hilo de la página (lector sustituido)', g and g['cam'] and g['camInstalled'], cam=g and g['cam'])
    w = f.evaluate("""async () => { const w = new Worker('/slicer/camara_fluida_worker.js'); const c = document.createElement('canvas').transferControlToOffscreen();
      const r = await new Promise(res => { w.onmessage = e => res(e.data); w.onerror = e => res({workerError: String(e.message || e)}); w.postMessage({type: 'start', canvas: c, url: '/api/camera-live?id=no-existe', pid: 'no-existe'}, [c]); setTimeout(() => res({timeout: true}), 5000) });
      w.terminate(); return r }""")
    ok('el lector de cámara nuevo se carga (con una cámara inexistente responde con un error controlado)', w and not w.get('workerError') and (w.get('error') or w.get('type') == 'status'), r=w)
    f.locator('.station-visual').first.screenshot(path=str(OUT / 'e2e_050_seguimiento.png'))
    ok('sin errores en la consola (Monitor)', not errores(page), e=errores(page)[:5])
    b.close()

ok_all = all(x['ok'] for x in R)
(OUT / 'e2e_050.json').write_text(json.dumps(dict(ok=ok_all, resultados=R), ensure_ascii=False, indent=2), encoding='utf8')
print(f"{sum(x['ok'] for x in R)}/{len(R)}")
sys.exit(0 if ok_all else 1)
