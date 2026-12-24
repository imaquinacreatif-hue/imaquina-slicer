"""Integrado 038: colores por color del modelo (Starship y los spools reales del usuario), bobinas con marca y tipo, calibrar cámara.
No se envía nada a ninguna impresora."""
import json, sys
import comun
from comun import *
from e2e_motor import laminar
R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra)); print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


LEE = """(t3) => { syncPrinterPalette = async () => {}; state.palettePrinter = state.selected; state.palette = {available: true, timestamp: Date.now(), source: 'prueba', slots: [
  {slot: 1, color: '#1B5E20', material: 'PLA', present: true, selectable: true}, {slot: 2, color: '#BCBCBC', material: 'PLA', present: true, selectable: true},
  t3 ? {slot: 3, color: '#161616', material: 'PLA', present: true, selectable: true} : {slot: 3, color: null, present: null, selectable: false, state: 'unknown'}, {slot: 4, color: '#BCBCBC', material: 'PLA', present: true, selectable: true}]};
  applyPhysicalPalette(state.palette); refreshColorRows(); drawPreview() }"""
with sync_playwright() as p:
    b, page = abrir(p, viewport=(1500, 950))
    cargar(page, 'Starship.3mf', placa='1')
    page.select_option('#destination', 'printer-test-u1')
    page.wait_for_function("state.selected === 'printer-test-u1' && state.form && state.options?.machine && !state.loading", timeout=60000)
    page.evaluate("() => { state.form.colorChoice = {}; for (const k in state.form.mapping) state.form.mapping[k] = 0; for (const z of Object.values(state.form.paintMapping)) for (const k in z) z[k] = 0 }")
    page.evaluate(LEE, False); m = lambda: page.evaluate("() => ({m: state.form.mapping, z: state.form.paintMapping, pend: pendingItems()})")
    v = m(); ok('blanco y gris se asignan solos al spool gris claro', v['z']['0']['1'] == 2 and v['z']['0']['3'] == 2 and v['z']['21']['1'] == 2, v=v['z'])
    # El usuario había elegido T3 antes de que la impresora lo perdiera y lo volviera a leer.
    page.evaluate("() => { state.form.paintMapping['0'][2] = 3; markChoice('0', 2) }"); page.evaluate(LEE, False); ok('sin filamento en T3 queda pendiente', m()['z']['0']['2'] == 0)
    page.evaluate(LEE, True); v = m(); ok('al cargar el negro en T3 se asigna solo en todas las piezas', all(v['z'][i]['2'] == 3 for i in ('0', '20', '21')), v=v['z'])
    ok('solo falta el verde del modelo', [x.get('zone') for x in v['pend']] == [4], pend=v['pend'])
    page.evaluate("() => { selectPiece('0'); state.selection = null; refreshInspection() }"); page.wait_for_timeout(1500)  # 064: sin pieza elegida se ven los colores del modelo
    filas = page.locator('#inspection-slots .color-map .color-map-row'); ok('una fila por color del modelo', filas.count() == 4, n=filas.count())
    page.screenshot(path=str(OUT / '038_colores.png'))
    page.locator('[data-map-nearest]').click(); page.wait_for_timeout(700); v = m(); ok('los más parecidos completan lo que falta', not v['pend'] and v['z']['0'] == {'1': 2, '2': 3, '3': 2, '4': 1}, v=v)
    ok('el color base de la pieza no bloquea', page.evaluate("() => { state.form.mapping['0'] = 0; state.form.mapping['20'] = 0; return !pendingSlots() && state.form.mapping['0'] === 2 }"))
    page.locator('#inspection-slots .color-map [data-map-color="#000000"][data-slot="1"]').click(); page.wait_for_timeout(500); v = m()
    ok('cambiar un color del modelo cambia todas las piezas y conserva los demás', all(v['z'][i]['2'] == 1 for i in ('0', '20', '21')) and v['z']['0']['1'] == 2 and v['z']['0']['3'] == 2, v=v['z'])
    page.locator('#inspection-slots .color-map [data-map-color="#000000"][data-slot="3"]').click(); page.wait_for_timeout(500)
    page.locator('#inspection-parts [data-inspect-part="0"]:not([data-inspect-zone])').click(); page.wait_for_timeout(600)
    ok('elegir una pieza pintada no ofrece a primera vista borrar sus colores', not page.locator('#one-color [data-choose-slot="1"]').is_visible())
    page.locator('#piece-slot-picker [data-zone-slot="2"][data-slot="4"]').click(); page.wait_for_timeout(500); v = m(); ok('una zona se cambia solo en esa pieza', v['z']['0']['2'] == 4 and v['z']['20']['2'] == 3 and v['z']['0']['1'] == 2, v=v['z'])
    page.locator('#piece-slot-picker [data-zone-slot="2"][data-slot="3"]').click(); page.wait_for_timeout(500)
    page.locator('#inspection-parts [data-inspect-part="20"][data-inspect-zone="2"]').click(); page.wait_for_timeout(1300); page.screenshot(path=str(OUT / '038_zona.png'))
    page.locator('#close-inspection').click(); page.wait_for_timeout(500)
    laminar(page); page.evaluate("async () => { await refreshSlicerJobs() }"); page.wait_for_timeout(500)
    j = page.evaluate("state.slicer.jobs.filter(j => j.printer === 'printer-test-u1').sort((a, b) => (a.created || 0) - (b.created || 0)).slice(-1)[0]")
    ok('lamina con los tres filamentos', j and j['status'] == 'completed' and [i + 1 for i, g in enumerate((j.get('stats') or {}).get('filamentG') or []) if g > .004] == [1, 2, 3], j={k: j.get(k) for k in ('status', 'error', 'stats')} if j else None)
    # Bobinas: marca y tipo, lista cerrada, clonar y no repetir.
    api = lambda d: page.evaluate("d => fetch('/slicer-api/spools', d ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(d)} : {}).then(r => r.json())", d)
    for x in api(None)['spools']:
        api(dict(action='archive', id=x['id']))
    sid = api(dict(action='save', material='PLA', finish='Matte', brand='Generic', color='#161616', separate=True))['id']; api(dict(action='load', printer='printer-test-u1', slot=3, spool=sid))
    page.locator('#nav button[data-page="bobinas"]').click(); page.wait_for_timeout(1500); comun.bobinas_pestana(page, 'imp')
    ok('la ranura dice marca, tipo y color', 'Generic · PLA Mate · Negro' in page.locator('[data-place="printer-test-u1|3"]').inner_text(), t=page.locator('[data-place="printer-test-u1|3"]').inner_text())
    page.locator('[data-spool-new]').click(); page.wait_for_selector('[data-spool-clone]'); page.wait_for_timeout(300); page.screenshot(path=str(OUT / '038_igual.png'))
    page.locator('[data-spool-clone="%s"]' % sid).click(); page.wait_for_selector('#spool-form'); val = lambda n: page.locator('#spool-form [name=%s]' % n).input_value()
    ok('si es igual se copian los datos', (val('material'), val('finish'), val('brand'), val('color')) == ('PLA', 'Matte', 'Generic', '#161616'))
    ok('hay tipos de material', page.locator('#spool-form [name=finish] option').count() >= 15 and page.locator('#spool-form [name=color]').bounding_box()['height'] > 30); page.screenshot(path=str(OUT / '038_formulario.png'))
    page.locator('#spool-form button.primary.full').click(); page.wait_for_selector('[data-dup=new]'); ok('avisa que ya existe y no la repite', len([x for x in api(None)['spools'] if not x['archived']]) == 1)
    page.locator('[data-dup=new]').click(); page.wait_for_timeout(1500); ok('si es otra bobina más, se agrega', len([x for x in api(None)['spools'] if not x['archived']]) == 2)
    page.locator('[data-spool-new]').click(); page.locator('[data-spool-blank]').click(); page.wait_for_selector('#spool-form'); page.select_option('#spool-form [name=finish]', 'CF'); page.locator('#spool-form button.primary.full').click(); page.wait_for_timeout(1200)
    comun.bobinas_pestana(page, 'inv'); ok('con fibra de carbono tiene su grupo', any(g.endswith(' CF') for g in comun.bobinas_grupos(page)), grupos=comun.bobinas_grupos(page))  # 055: categoría = material + tipo
    page.locator('#nav button[data-monitor-view="dashboard"]').click(); page.wait_for_timeout(2500); t = page.locator('.calib-bar').inner_text(); ok('el botón dice calibrar la cámara', 'alibrar la cámara' in t and page.locator('.calib-bar button.primary').first.is_visible(), t=t); page.screenshot(path=str(OUT / '038_calibrar.png'))
    for x in api(None)['spools']:
        api(dict(action='archive', id=x['id']))
    ok('sin errores de consola', not [l for l in page.logs if l.startswith('pageerror')], l=[l for l in page.logs if l.startswith('pageerror')][:3])
    b.close()
(OUT / 'e2e_038.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf8')
n = sum(r['ok'] for r in R); print(f'{n}/{len(R)}'); sys.exit(n != len(R))
