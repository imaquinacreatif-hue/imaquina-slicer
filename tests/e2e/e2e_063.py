"""063: selector de slot con el color de cada cabezal (render X), apertura de un 3MF grande (ARA) y alertas que se quitan al
empezar otra impresión. Solo navegador de pruebas y servidor de sandbox; la lectura de la impresora y los avisos se simulan
en el navegador. No se envía nada a ninguna impresora."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import comun
from comun import abrir, cargar, errores, OUT
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

PALETA = """() => { syncPrinterPalette = async () => {}; state.palettePrinter = state.selected; state.palette = {available: true, timestamp: Date.now(), source: 'prueba', slots: [
    {slot: 1, color: '#6C5BB1', material: 'PLA'}, {slot: 2, color: '#F5547C', material: 'PETG'}, {slot: 3, color: '#000000', material: 'PLA'},
    {slot: 4, state: 'empty', color: null, selectable: false, present: false}]}; applyPhysicalPalette(state.palette); refreshColorRows(); drawPreview() }"""

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1700, 1000))
    u1 = page.evaluate("() => printers().find(p => /u1/i.test(p.model||''))?.id")
    page.locator(f'#mesas [data-mesa="{u1}"]').click(); page.wait_for_function("d => state.selected === d", arg=u1)

    # 1) Abrir ARA.3mf (5 placas, ~330 MB de mallas) la primera vez.
    t = time.time(); cargar(page, 'ARA_063.3mf'); page.wait_for_function("() => !state.loading && state.geometry && state.form", timeout=600000)
    segundos = round(time.time() - t, 1)
    ok('ARA.3mf se abre (primera vez, sin caché) y se ven sus placas', page.evaluate("() => (state.geometry?.plates || []).length") >= 5, segundos=segundos)

    # 2) Selector de slot con color: pieza de otro archivo pequeño, lectura de la impresora simulada.
    cargar(page, 'Starship.3mf', placa='2'); page.wait_for_function("() => !state.loading && state.geometry && state.form", timeout=180000)
    page.evaluate(PALETA); page.wait_for_timeout(2000)
    comun.pestana(page, 'colores'); page.locator('.part-row').first.scroll_into_view_if_needed(); page.locator('.part-row').first.click(); page.wait_for_timeout(1000)
    page.locator('#inspection-parts [data-inspect-part]:not([data-inspect-zone])').first.click(); page.wait_for_timeout(500)
    # 064 (render AA aprobado): las fichas de la fila enseñan número y color montado; un clic aplica.
    fila = page.locator('#piece-slot-picker .active-row') if page.locator('#piece-slot-picker .active-row').count() else page.locator('#piece-slot-picker .color-map-row').first
    fichas = page.evaluate("k => [...document.querySelectorAll(`#piece-slot-picker [data-row-key=\"${k}\"] [data-slot]`)].map(b => ({t: b.innerText.replace(/\\s+/g, ' '), c: b.querySelector('i')?.style.background || '', d: b.disabled}))", fila.get_attribute('data-row-key'))
    ok('las fichas enseñan T1…T4 con el color montado en cada uno', len(fichas) >= 4 and all(f'T{n}' in fichas[n - 1]['t'] for n in (1, 2, 3, 4)) and 'rgb(245, 84, 124)' in fichas[1]['c'], fichas=fichas)
    fila.locator('[data-slot="2"]').click(); page.wait_for_timeout(500)
    ok('un clic en T2 la asigna y su filamento se elige debajo', page.evaluate("() => document.querySelector('#row-filament')?.dataset.rowSlot") == '2')
    page.screenshot(path=str(OUT / 'e2e_063_selector.png'))
    page.keyboard.press('Escape'); page.wait_for_timeout(300)


    # 3) Una impresión nueva quita las alertas que quedaban de la anterior en esa impresora.
    ahora = int(time.time() * 1000); n = {'k': 0}
    filas = [[dict(id='x1', at=ahora + 1, kind='ia', printer=u1, name='lava', text='Algo cambió en la impresión y sigue así', hasPhoto=False, pause=False)],
             [dict(id='x2', at=ahora + 2, kind='inicio', printer=u1, name='lava', text='Empezó la impresión', hasPhoto=False, pause=False)]]
    def responder(route):
        if n['k'] < 2:
            rows = filas[n['k']]; n['k'] += 1
            route.fulfill(status=200, content_type='application/json', body=json.dumps(dict(ok=True, now=ahora, rows=rows, alarms=[], asks=[], health={})))
        else:
            route.fallback()
    page.route('**/slicer-api/notices*', responder)
    page.wait_for_function("() => document.querySelectorAll('#printer-alerts .printer-alert').length >= 1", timeout=20000)
    page.wait_for_timeout(4500)
    ok('al empezar otra impresión se quita la alerta anterior de esa impresora', page.evaluate("() => document.querySelectorAll('#printer-alerts .printer-alert').length") == 0)

    # 4) «Es parte de la máquina» (render Y): zona pintada, confirmación y respuesta 'machine'. Todo simulado en el navegador.
    page.unroute('**/slicer-api/notices*'); enviado = []
    alerta = dict(id='g1', printer=u1, job='j', name='algo cambió en la impresión', why='Algo cambió junto a la cama y sigue así.', state='alert',
                  at=ahora, hasPhoto=True, ring=0, rings=5, reviewAt=0, deadline=0, zone=dict(x=.02, y=.28, w=.14, h=.34))
    vivas = {'lista': [alerta]}
    page.route('**/slicer-api/notices*', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps(dict(ok=True, now=ahora, rows=[], alarms=vivas['lista'], asks=[], health={}))))
    page.route('**/slicer-api/guard-photo*', lambda r: r.fulfill(status=200, content_type='image/svg+xml', body='<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360"><rect width="640" height="360" fill="#333"/></svg>'))
    def guardar(r):
        enviado.append(json.loads(r.request.post_data or '{}')); vivas['lista'] = []
        r.fulfill(status=200, content_type='application/json', body=json.dumps(dict(ok=True, machine=True, zone=alerta['zone'])))
    page.route('**/slicer-api/guard', guardar)
    page.wait_for_selector('#guard-alarm[open] [data-guard="machine"]', timeout=20000)
    ok('la alarma ofrece «Es parte de la máquina» con zona', page.locator('#guard-alarm .guard-zone').count() == 1 and page.evaluate("() => document.querySelector('#guard-alarm .guard-zone').hidden"))
    page.locator('#guard-alarm [data-guard="machine"]').click(); page.wait_for_timeout(400)
    caja = page.evaluate("""() => { const z = document.querySelector('#guard-alarm .guard-zone').getBoundingClientRect(), i = document.querySelector('#guard-alarm .notice-photo').getBoundingClientRect();
        return {visible: !document.querySelector('#guard-alarm .guard-zone').hidden, x: (z.left - i.left) / i.width, w: z.width / i.width, confirma: !!document.querySelector('#guard-alarm .guard-confirm'), nada: true} }""")
    ok('al pulsarlo se pinta la zona en la foto y se pide confirmar, sin enviar nada', caja['visible'] and abs(caja['x'] - .02) < .02 and abs(caja['w'] - .14) < .03 and caja['confirma'] and not enviado, caja=caja)
    page.screenshot(path=str(OUT / 'e2e_063_maquina.png'))
    page.locator('#guard-alarm [data-machine="no"]').click(); page.wait_for_timeout(300)
    ok('«Cancelar» quita la zona y la confirmación', page.evaluate("() => document.querySelector('#guard-alarm .guard-zone').hidden && !document.querySelector('#guard-alarm .guard-confirm')") and not enviado)
    page.locator('#guard-alarm [data-guard="machine"]').click(); page.locator('#guard-alarm [data-machine="yes"]').click(); page.wait_for_timeout(1500)
    ok('«Guardar como parte de la máquina» responde «machine» y cierra la alarma', enviado and enviado[-1].get('answer') == 'machine' and enviado[-1].get('id') == 'g1'
       and not page.evaluate("() => !!document.querySelector('#guard-alarm[open]')"), enviado=enviado)
    page.unroute('**/slicer-api/notices*'); page.unroute('**/slicer-api/guard'); page.unroute('**/slicer-api/guard-photo*')
    ok('sin errores de la página', not errores(page), errores=errores(page)[:5])
    b.close()

(OUT / 'e2e_063.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
fallas = [r for r in R if not r['ok']]
print(f'{len(R) - len(fallas)}/{len(R)} correctas'); sys.exit(1 if fallas else 0)
