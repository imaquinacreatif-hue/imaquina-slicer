"""060 (renders S y T aprobados): una mesa de trabajo por impresora sin perder laminados, slots por color en la franja
(menú que no se cierra solo) y ventana de colores desde la franja. Solo navegador de pruebas y servidor de sandbox; no se
envía nada a impresoras."""
import json, sys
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
    page.wait_for_function("() => !state.loading && (!state.project || (state.geometry && state.form))", timeout=180000); page.wait_for_timeout(1500)

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1700, 1000))
    cargar(page, 'Starship.3mf', placa='1'); esperar(page)
    vista0 = page.evaluate("() => state.overview ? 'miniaturas' : state.soloPlate ? 'placa' : 'todas'")
    u1 = page.evaluate("() => state.selected")
    pids = page.evaluate("() => printers().map(p => p.id)")
    tabs = page.evaluate("() => [...document.querySelectorAll('#mesas [data-mesa]')].map(b => ({id: b.dataset.mesa, on: b.classList.contains('on'), txt: b.innerText.replace(/\\s+/g, ' ')}))")
    ok('una pestaña por impresora registrada, la elegida marcada con su archivo', len(tabs) == len(pids) and any(t['on'] and t['id'] == u1 and 'Starship' in t['txt'] for t in tabs), tabs=tabs[:3])
    # Laminar la placa 1 en la primera impresora.
    job, err = e2e_motor.laminar(page)
    ok('se lamina la placa 1 en la primera impresora', job and job['status'] == 'completed', error=err)
    page.wait_for_timeout(2500)
    est = page.evaluate("u => document.querySelector(`#mesas [data-mesa=\"${u}\"] .mesa-st`)?.innerText", u1)
    ok('la pestaña dice que está laminada', est and 'laminad' in est, estado=est)
    page.locator('#mesas').screenshot(path=str(OUT / 'e2e_060_mesas.png'))
    page.locator('.lam-plates [data-plate="1"]').first.click(); page.wait_for_timeout(1500)
    vista0 = page.evaluate("() => state.overview ? 'miniaturas' : state.soloPlate ? 'placa' : 'todas'")
    # Otra impresora: mesa vacía, se abre otro archivo y se lamina.
    otra = next(i for i in pids if i != u1 and 'ad5x' in i) if any('ad5x' in i for i in pids) else next(i for i in pids if i != u1)
    page.locator(f'#mesas [data-mesa="{otra}"]').click(); esperar(page)
    v = page.evaluate("() => ({sel: state.selected, project: state.project?.name || null})")
    ok('al cambiar a otra impresora sin archivo, su mesa está vacía', v['sel'] == otra and v['project'] is None, **v)
    cargar(page, 'Tres_cuerpos_028.stl'); esperar(page)
    ok('la otra impresora abre su propio archivo', page.evaluate("() => state.selected") == otra and 'Tres_cuerpos' in page.evaluate("() => state.project.name"))
    job2, err2 = e2e_motor.laminar(page)
    ok('se lamina en la otra impresora', job2 and job2['status'] == 'completed', error=err2)
    # Volver a la primera: mismo archivo, misma placa y el laminado sigue vigente.
    page.locator(f'#mesas [data-mesa="{u1}"]').click(); esperar(page)
    page.wait_for_function(VIGENTE, timeout=60000)
    page.wait_for_timeout(1500)
    v1 = page.evaluate("() => ({sel: state.selected, project: state.project?.name, plate: state.plate, vista: state.overview ? 'miniaturas' : state.soloPlate ? 'placa' : 'todas'})")
    vig = page.evaluate(VIGENTE)
    ok('al volver a la primera impresora sigue su archivo, su placa y su laminado', v1['sel'] == u1 and 'Starship' in (v1['project'] or '') and v1['plate'] == '1' and v1['vista'] == vista0 and vig is not None, antes=vista0, **v1, vigente=vig)
    capas = page.evaluate("id => !!document.querySelector(`[data-layers=\"${id}\"]:not(:disabled)`)", job['id'])
    ok('su laminado se puede ver por capas sin laminar otra vez', capas)
    page.locator(f'#mesas [data-mesa="{otra}"]').click(); esperar(page)
    page.wait_for_function(VIGENTE, timeout=60000)
    v2 = page.evaluate("() => ({sel: state.selected, project: state.project?.name})"); vig2 = page.evaluate(VIGENTE)
    ok('y la otra impresora conserva el suyo', 'Tres_cuerpos' in (v2['project'] or '') and vig2 is not None, **v2, vigente=vig2)
    # «＋ Otra impresora» lleva el archivo abierto a otra impresora (lo mismo que elegirla en el panel).
    page.locator('#mesas [data-mesa-add]').click(); page.wait_for_selector('.mesa-menu')
    destino = page.evaluate("u => [...document.querySelectorAll('.mesa-menu [data-mesa-copy]')].map(b => b.dataset.mesaCopy).find(i => i !== u)", u1)
    page.locator(f'.mesa-menu [data-mesa-copy="{destino}"]').click(); esperar(page)
    ok('«＋ Otra impresora» lleva el archivo a la impresora elegida', page.evaluate("() => state.selected") == destino and 'Tres_cuerpos' in page.evaluate("() => state.project.name"), destino=destino)
    # Franja: slots por color, sin códigos, menú estable y ventana de colores.
    page.locator(f'#mesas [data-mesa="{u1}"]').click(); esperar(page)
    page.evaluate("() => { state.pieceStripFolded = false; refreshPieceStrip() }"); page.wait_for_timeout(1500)
    f = page.evaluate("""() => { const s = document.querySelector('#piece-strip'); return {picks: s.querySelectorAll('.slot-pick').length, sel: s.querySelectorAll('select[data-paint-part],select[data-part]').length,
        hex: (s.innerText.match(/.{0,30}#[0-9A-F]{6}.{0,10}/i) || [null])[0], zona: /Zona \\d/.test(s.innerText), abrir: s.querySelectorAll('[data-ps-open]').length} }""")
    ok('la franja elige slot con botones de color (uno por selector) y sin códigos #', f['picks'] == f['sel'] and f['picks'] > 0 and f['hex'] is None and f['zona'] and f['abrir'] > 0, **f)
    btn = page.locator('#piece-strip .slot-pick').first; btn.click(); page.wait_for_selector('.slot-menu')
    nombres = page.evaluate("() => [...document.querySelectorAll('.slot-menu .slot-opt')].map(b => b.innerText.replace(/\\s+/g, ' '))")
    page.wait_for_timeout(5000)
    ok('el menú de slots sigue abierto a los 5 s (antes se cerraba solo)', page.locator('.slot-menu').count() == 1)
    ok('el menú muestra cada bobina con su color y nombre, sin códigos', nombres and not any('#' in n for n in nombres), opciones=nombres)
    page.screenshot(path=str(OUT / 'e2e_060_menu.png'))
    antes = page.evaluate("() => JSON.stringify([state.form.paintMapping, state.form.mapping])")
    page.locator('.slot-menu .slot-opt:not(.on)').first.click(); page.wait_for_timeout(800)
    ok('elegir en el menú cambia el slot', page.evaluate("() => JSON.stringify([state.form.paintMapping, state.form.mapping])") != antes and page.locator('.slot-menu').count() == 0)
    page.locator('#piece-strip [data-ps-open]').first.click(); page.wait_for_timeout(1500)
    vent = page.evaluate("() => ({open: !!document.querySelector('#piece-inspection')?.open || !!document.querySelector('#piece-inspection:not([hidden])'), part: state.selection?.part})")
    ok('«Abrir colores» abre la ventana de colores con esa pieza elegida', vent['open'] and vent['part'] is not None, **vent)
    page.screenshot(path=str(OUT / 'e2e_060_ventana.png'))
    ok('sin errores en la consola', not errores(page), errores=errores(page)[:5])
    b.close()

(OUT / 'e2e_060.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
print(sum(r['ok'] for r in R), '/', len(R))
