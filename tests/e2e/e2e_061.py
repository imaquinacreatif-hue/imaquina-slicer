"""061 (renders U y V aprobados): hasta 3 camas por impresora, avisos de envío una sola vez, lectura estable (sin parpadeo de
«Enviar») y tiempos de la interfaz. Solo navegador de pruebas y servidor de sandbox; no se envía nada a impresoras: las
lecturas «imprimiendo» se simulan en el navegador."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import comun, e2e_motor
from comun import abrir, cargar, errores, OUT
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

VIGENTE = "() => { const j = state.slicer.jobs.find(j => j.printer === state.selected && jobMatches(j) && jobCurrent(j) && j.status === 'completed'); return j ? j.id : null }"
def esperar(page):
    page.wait_for_timeout(300); page.wait_for_function("() => !ImaquinaMesas.busy && !state.loading && (!state.project || (state.geometry && state.form))", timeout=180000); page.wait_for_timeout(1500)
def cama(page, n):
    page.locator(f'#camas [data-cama="{n}"]').click(); esperar(page)
def info(page):
    return page.evaluate("() => ({sel: state.selected, bed: state.bed, project: state.project?.name || null, plate: state.plate, cards: [...document.querySelectorAll('#camas [data-cama]')].map(c => c.dataset.cama), title: document.querySelector('.lam-title .cama-of')?.innerText || ''})")
def avisos(page):
    return page.evaluate("() => [...document.querySelectorAll('.floating-notice')].filter(n => n.offsetParent).length")

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1700, 1000))
    page.evaluate("() => { localStorage.removeItem('imaquina-camas'); localStorage.removeItem('imaquina-mesas') }")
    page.reload(); page.wait_for_function("() => typeof state !== 'undefined' && state.slicer", timeout=60000)
    cargar(page, 'Starship.3mf', placa='1'); esperar(page)
    u1 = page.evaluate("() => state.selected")
    i0 = info(page)
    ok('barra de camas con la Cama 1 y «＋ Nueva cama · 1 de 3 en uso»', i0['cards'] == ['1'] and '1 de 3' in page.locator('#camas [data-cama-add]').inner_text(), **i0)
    job1, err = e2e_motor.laminar(page)
    ok('se lamina la Cama 1', job1 and job1['status'] == 'completed', error=err)
    page.locator('.lam-plates [data-plate="1"]').first.click(); page.wait_for_timeout(1500)
    # Nueva cama: vacía, misma impresora; otro archivo y su propio laminado.
    page.locator('#camas [data-cama-add]').click(); esperar(page)
    i1 = info(page)
    ok('«Nueva cama» abre la Cama 2 vacía en la misma impresora', i1['sel'] == u1 and i1['bed'] == '2' and i1['project'] is None and i1['cards'] == ['1', '2'], **i1)
    cargar(page, 'Tres_cuerpos_028.stl'); esperar(page)
    i2 = info(page)
    ok('la Cama 2 abre su propio archivo y el título dice qué cama es', 'Tres_cuerpos' in (i2['project'] or '') and i2['bed'] == '2' and 'Cama 2' in i2['title'], **i2)
    job2, err2 = e2e_motor.laminar(page)
    ok('se lamina la Cama 2', job2 and job2['status'] == 'completed', error=err2)
    btn = page.evaluate("() => document.querySelector('.lam-panel [data-send]')?.innerText || ''")
    ok('con dos camas el botón dice «Enviar cama 2 · <impresora>»', 'cama' in btn.lower() and '2' in btn, boton=btn)
    page.locator('#camas').screenshot(path=str(OUT / 'e2e_061_camas.png'))
    # Volver a la Cama 1: su archivo, su placa y su laminado.
    cama(page, '1'); page.wait_for_function(VIGENTE, timeout=60000); page.wait_for_timeout(1500)
    i3 = info(page); vig = page.evaluate(VIGENTE)
    ok('al volver a la Cama 1 sigue Starship, placa 1 y su laminado vigente', 'Starship' in (i3['project'] or '') and i3['plate'] == '1' and vig is not None, vigente=vig, **i3)
    cama(page, '2'); page.wait_for_function(VIGENTE, timeout=60000)
    ok('y la Cama 2 conserva el suyo', page.evaluate(VIGENTE) is not None and 'Tres_cuerpos' in page.evaluate("() => state.project.name"))
    # Espacio de trabajo por cama en el servicio: la Cama 1 con la clave de siempre.
    k = page.evaluate("() => state.workspaceKey")
    ok('la clave del espacio de trabajo lleva la cama', k.endswith('|2'), clave=k)
    # Máximo 3.
    page.locator('#camas [data-cama-add]').click(); esperar(page)
    full = page.evaluate("() => ({cards: document.querySelectorAll('#camas [data-cama]').length, off: document.querySelector('#camas [data-cama-add]').disabled, txt: document.querySelector('#camas [data-cama-add]').innerText})")
    ok('con 3 camas «Nueva cama» queda deshabilitado (3 de 3)', full['cards'] == 3 and full['off'] and '3 de 3' in full['txt'], **full)
    # Menú ⋮: cambiar nombre y cerrar.
    page.locator('#camas [data-cama-menu="3"]').click(); page.wait_for_selector('.cama-menu')
    items = page.evaluate("() => [...document.querySelectorAll('.cama-menu [data-cama-act]')].map(b => b.innerText)")
    ok('el menú ⋮ tiene Cambiar nombre, Duplicar, Llevar a otra impresora y Cerrar cama', len(items) == 4, items=items)
    page.locator('.cama-menu [data-cama-act="close"]').click(); esperar(page)
    i4 = info(page)
    ok('«Cerrar cama» quita la Cama 3 sin preguntar y abre otra', i4['cards'] == ['1', '2'] and i4['bed'] in ('1', '2'), **i4)
    page.locator('#camas [data-cama-menu="1"]').click(); page.wait_for_selector('.cama-menu')
    page.locator('.cama-menu [data-cama-act="rename"]').click(); page.locator('.cama-menu input').fill('Pedido Ana'); page.keyboard.press('Enter'); page.wait_for_timeout(1800)
    ok('«Cambiar nombre» pone el nombre en la tarjeta', 'Pedido Ana' in page.locator('#camas [data-cama="1"]').inner_text())
    # La impresora imprime la Cama 1 y se trabaja en la Cama 2 (render U): botón «Impresora ocupada · Pedido Ana · 39 %» y aviso fijo.
    cama(page, '2'); page.wait_for_function(VIGENTE, timeout=60000)
    sim = page.evaluate("""([u, j1]) => { const job = state.slicer.jobs.find(j => j.id === j1); job.transfer = {status: 'started', requestedAt: Date.now() - 3600e3, message: 'Enviada'};
        ImaquinaMesas._camas()[u].beds['1'].sent = j1; const keep = v => { const x = v?.jobs?.find(j => j.id === j1); if (x && !x.transfer) x.transfer = job.transfer; return v }; let s = state.slicer;
        Object.defineProperty(state, 'slicer', {configurable: true, get: () => s, set: v => { s = keep(v) }}); state.deliverySeen = {first: false, map: {[j1]: 'started'}};
        state.fleet.readings[u] = (state.goodReadings ??= {})[u] = {ok: true, status: 'printing', progress: 39, layer: 64, layers: 175, remaining: 15120, timestamp: Date.now()};
        refreshSendLocks(); return true }""", [u1, job1['id']])
    page.wait_for_timeout(2000)
    v = page.evaluate("() => { const b = document.querySelector('.lam-panel [data-send]'); return {off: b?.disabled, txt: b?.innerText || '', wait: document.querySelector('.cama-wait')?.innerText || '', card: document.querySelector('#camas [data-cama=\"1\"]')?.innerText || '', tab: document.querySelector('#mesas .mesa.on')?.innerText || '', bed: state.bed, pr: JSON.stringify(ImaquinaMesas.printing(state.selected)?.bed), bt: ImaquinaMesas.busyText(state.selected), notes: document.querySelectorAll('.cama-wait').length, vis: [...document.querySelectorAll('.lam-panel [data-send]')].map(b => !!b.offsetParent + ':' + (b.closest('[id]')?.id || ''))} }")
    ok('Cama 2 con la impresora ocupada: «Impresora ocupada · Pedido Ana · 39 %»', v['off'] and 'ocupada' in v['txt'] and 'Pedido Ana' in v['txt'] and '39' in v['txt'], **v)
    ok('aviso fijo ámbar bajo el botón, sin ventana', 'Pedido Ana' in v['wait'] and 'podrás enviarla' in v['wait'].lower() and avisos(page) == 0, wait=v['wait'])
    ok('la tarjeta de la Cama 1 dice imprimiendo con capa y avance', 'imprimiendo' in v['card'].lower() and '64/175' in v['card'], card=v['card'])
    page.screenshot(path=str(OUT / 'e2e_061_ocupada.png'))
    # Lectura estable: una lectura fallida dentro de 1 minuto no cambia nada; el botón no parpadea.
    flick = page.evaluate("""(u) => new Promise(res => { const seen = new Set(); const look = () => { const b = [...document.querySelectorAll('.lam-panel [data-send]')].find(b => b.offsetParent); seen.add(b ? (b.disabled ? 'off' : 'ON') + ' | ' + b.innerText : 'sin botón') };
        const good = state.fleet.readings[u]; state.goodReadings = {[u]: good}; const probe = setInterval(look, 40);
        let i = 0; const t = setInterval(() => { state.fleet = steadyFleet({...state.fleet, readings: {...state.fleet.readings, [u]: i++ % 2 ? {...good, timestamp: Date.now()} : {ok: false, error: 'timeout', timestamp: Date.now()}}}); refreshSendLocks() }, 300);
        setTimeout(() => { clearInterval(t); clearInterval(probe); const r = state.fleet.readings[u]; res({seen: [...seen], fresh: fresh(printers().find(p => p.id === u))}) }, 4000) })""", u1)
    ok('lecturas fallidas alternas durante 4 s: el botón no cambia ni una vez y la impresora sigue «leída»', len(flick['seen']) == 1 and flick['seen'][0].startswith('off | Impresora ocupada') and flick['fresh'], **flick)
    old = page.evaluate("""(u) => { const g = state.fleet.readings[u]; state.goodReadings = {[u]: {...g, stale: false, timestamp: Date.now() - 61000}};
        state.fleet = steadyFleet({...state.fleet, readings: {...state.fleet.readings, [u]: {ok: false, timestamp: Date.now()}}}); return {ok: state.fleet.readings[u].ok, fresh: fresh(printers().find(p => p.id === u))} }""", u1)
    ok('tras 1 minuto sin lectura buena sí se dice «sin conexión»', not old['ok'] and not old['fresh'], **old)
    # El botón se dibuja ya bloqueado (antes salía activo y se bloqueaba al segundo siguiente).
    page.evaluate("(u) => { state.fleet.readings[u] = (state.goodReadings ??= {})[u] = {ok: true, status: 'printing', progress: 40, layer: 65, layers: 175, timestamp: Date.now()} }", u1)
    html = page.evaluate("(j) => sendButton(state.slicer.jobs.find(x => x.id === j))", job2['id'])
    ok('el botón «Enviar» sale ya bloqueado en su primer dibujo', 'disabled' in html and 'ocupada' in html, html=html[:200])
    # Avisos de envío: uno solo, al terminar el envío; cambiar de cama o de impresora no lo repite.
    page.evaluate("() => document.querySelectorAll('.floating-notice').forEach(n => n.remove())")
    n1 = page.evaluate("""(j) => { const job = state.slicer.jobs.find(x => x.id === j); job.transfer = {status: 'sending', requestedAt: Date.now(), message: 'Enviando'}; updateDeliverySummary();
        job.transfer = {status: 'started', requestedAt: Date.now(), message: 'Enviada a la impresora'}; updateDeliverySummary();
        return [...document.querySelectorAll('.floating-notice')].length }""", job2['id'])
    ok('al terminar un envío de esta sesión se avisa una vez', n1 == 1, avisos=n1)
    page.evaluate("() => document.querySelectorAll('.floating-notice').forEach(n => n.remove())")
    cama(page, '1'); page.evaluate("() => updateDeliverySummary()")
    otra = page.evaluate("(u) => printers().map(p => p.id).find(i => i !== u)", u1)
    page.locator(f'#mesas [data-mesa="{otra}"]').click(); esperar(page); page.evaluate("() => updateDeliverySummary()")
    page.locator(f'#mesas [data-mesa="{u1}"]').click(); esperar(page); page.evaluate("() => updateDeliverySummary()"); page.wait_for_timeout(1500)
    ok('cambiar de cama y de impresora no repite el aviso', avisos(page) == 0, avisos=avisos(page))
    # La impresora queda libre: vuelve «Enviar cama 2 · …».
    page.evaluate("() => { const s = state.slicer; delete state.slicer; state.slicer = s; s.jobs.forEach(j => { if (j.transfer?.message === 'Enviada') delete j.transfer }) }")
    page.evaluate("(u) => { state.fleet.readings[u] = (state.goodReadings ??= {})[u] = {ok: true, status: 'idle', timestamp: Date.now() + 9000}; ImaquinaMesas._camas()[u].beds['1'].sent = null; state.busySeen = {}; refreshSendLocks() }", u1)
    cama(page, '2'); page.wait_for_timeout(2000)
    libre = page.evaluate("() => { const b = document.querySelector('.lam-panel [data-send]'); return {off: b?.disabled, txt: b?.innerText || '', wait: !!document.querySelector('.cama-wait')} }")
    ok('impresora libre: «Enviar cama 2» activo y sin aviso de espera', not libre['off'] and 'cama' in libre['txt'].lower() and not libre['wait'], **libre)
    # Tiempos de la interfaz: el cambio de impresora queda anotado en registros\tiempos-interfaz.json.
    t = page.evaluate("async () => { try { await api('/slicer-api/frontend-report', {phase: 'tiempos', data: {que: 'prueba 061', ms: 1}}); return 'ok' } catch (e) { return e.message } }")
    ok('el servicio acepta los tiempos de la interfaz', t == 'ok', respuesta=t)
    e = errores(page)
    ok('sin errores de JavaScript', not e, errores=e[:5])
    b.close()

(OUT / 'e2e_061.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
fallas = [r for r in R if not r['ok']]
print(f'\n{len(R) - len(fallas)}/{len(R)} correctas')
sys.exit(1 if fallas else 0)
