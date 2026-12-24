"""Integrado 032 (visor): todas las camas a la vez y laminado independiente, resto semitransparente, cama desde abajo
y limpieza del módulo Impresoras. Sin enviar nada a ninguna impresora."""
import json
from collections import Counter
from comun import *
from png_min import png_rgb

R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]))


CAMA = "id => { const E = ImaquinaEditor, c = ImaquinaModelViewer.camera(document.querySelector('#model-preview'), E.viewGeometry(), {yaw: state.angle, tilt: state.tilt, zoom: state.zoom, pan: state.pan, fitBed: state.fitBed}), B = state.options.machine.bed, o = E.plateOffsets().find(p => p.id === id).offset; return [.15, .5].map(k => { const q = c.project([o[0] + B[0] * k, o[1] + B[1] * k, 0]); return [c.rect.left + q[0], c.rect.top + q[1]] }) }"


def cerrar_aviso(page):
    d = page.locator('#dismiss-notice')
    if d.count() and d.is_visible(): d.click()


with sync_playwright() as p:
    b, page = abrir(p); cargar(page, 'Starship.3mf', placa='1')
    page.evaluate("() => { state.pieceStripFolded = true; refreshPieceStrip(); window.dispatchEvent(new Event('resize')) }"); page.wait_for_timeout(500)  # 059: estas pruebas miden el visor; la tira «Piezas y colores» se pliega
    page.wait_for_function('() => state.options?.machine?.bed', timeout=60000)
    n0 = page.evaluate("() => imaquinaPlates.list().length")
    page.locator('.plate-tabs [data-add-plate]').click(); page.wait_for_timeout(1200)
    e = page.evaluate("() => ({n: imaquinaPlates.list().length, dibujadas: document.querySelector('#model-preview').dataset.plates, actual: state.plate, vecinas: ImaquinaEditor.neighbors().map(v => [v.id, v.instances.length])})")
    ok('al añadir una cama siguen dibujadas las demás con sus piezas', e['n'] == n0 + 1 and int(e['dibujadas']) == e['n'] and dict(e['vecinas'])['1'] > 0, e=e)
    nueva = e['actual']
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e032_camas.png'))
    r = page.evaluate("() => { const q = document.querySelector('#model-preview').getBoundingClientRect(); return [q.left, q.top, q.right, q.bottom] }")
    c1 = page.evaluate(CAMA, '1')
    ok('la cama 1 se ve completa en pantalla tras añadir otra', r[0] < c1[1][0] < r[2] and r[1] < c1[1][1] < r[3], c1=c1, r=r)

    # pulsar la otra cama la activa y ninguna se mueve de sitio
    page.mouse.click(*c1[0]); page.wait_for_timeout(1000)
    d1 = page.evaluate(CAMA, '1'); e = page.evaluate("() => ({actual: state.plate, dibujadas: document.querySelector('#model-preview').dataset.plates})")
    ok('un clic sobre otra cama la activa sin que desaparezca ninguna', e['actual'] == '1' and int(e['dibujadas']) == n0 + 1, e=e)
    ok('y la cama no salta de sitio en pantalla', abs(d1[1][0] - c1[1][0]) < 3 and abs(d1[1][1] - c1[1][1]) < 3, antes=c1, despues=d1)

    # arrastrar una pieza a la otra cama
    page.add_style_tag(content='.stage>*:not(#model-preview){pointer-events:none!important}')
    page.evaluate("() => { ImaquinaEditor.view('top'); ImaquinaEditor.framePlates() }"); page.wait_for_timeout(500)
    k = page.evaluate("() => ImaquinaEditor.instanceList()[0].key")
    page.evaluate("k => { ImaquinaEditor.select([k]); ImaquinaEditor.setGizmo('select'); drawPreview() }", k); page.wait_for_timeout(400)
    cen = page.evaluate("k => { const b = ImaquinaEditor.worldBounds([k]); return ImaquinaEditor.screenOf([(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, b[1][2] * .9]) }", k)
    pos = [page.evaluate("k => { const b = ImaquinaEditor.worldBounds([k]); return ImaquinaEditor.screenOf([(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, 0]) }", k)]
    fin = page.evaluate(CAMA, nueva)[1]
    hit = page.evaluate("([x,y]) => ImaquinaModelViewer.pickGPU(document.querySelector('#model-preview'), x, y, {instances: ImaquinaEditor.scene()})?.instance", cen)
    page.mouse.move(*cen); page.mouse.down(); page.mouse.move(cen[0] + 30, cen[1] + 5, steps=4)
    page.mouse.move(cen[0] + fin[0] - pos[0][0], cen[1] + fin[1] - pos[0][1], steps=12); page.wait_for_timeout(200)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e032_arrastre.png')); page.mouse.up(); page.wait_for_timeout(1200)
    m = page.evaluate("k => ({actual: state.plate, objetos: ImaquinaEditor.instanceList().map(i => i.key), sel: ImaquinaEditor.selection(), b: ImaquinaEditor.worldBounds([k]), fuera: ImaquinaEditor.scene().some(i => i.outside)})", k)
    ok('arrastrar una pieza sobre otra cama la pasa a esa cama', hit == k and m['actual'] == nueva and m['objetos'] == [k] and not m['fuera'], hit=hit, k=k, m=m)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e032_pieza_movida.png'))

    # laminado independiente de cada cama
    def laminar():
        page.evaluate("() => { for (const p of printableParts()) { state.form.mapping[p.id] = 1; for (const z of p.paintZones || []) (state.form.paintMapping[p.id] ??= {})[z.slot] = 1 } state.form.reviewed = true; const E = ImaquinaEditor; if (E.plateIssues().length) E.action('arrange'); state.form.reviewed = true; drawPreview(); integratedAction('integrated-slice', document.querySelector('[data-action=\"integrated-slice\"]')) }")
        # El sandbox conserva laminados de pasadas anteriores: se espera a que termine el que se acaba de pedir.
        page.wait_for_timeout(1500); page.wait_for_function("() => !state.preparing && !state.slicer.jobs.some(j => ['running','preparing','queued'].includes(j.status))", timeout=300000); page.wait_for_timeout(1000)
        page.wait_for_function("() => !state.preparing && (state.prepareError || state.slicer.jobs.some(j => jobMatches(j) && jobCurrent(j) && ['completed','failed'].includes(j.status)))", timeout=300000)
        return page.evaluate("() => { const j = state.slicer.jobs.find(j => jobMatches(j) && jobCurrent(j)); return {id: j?.id, st: j?.status, placa: j?.report?.plate, msg: j?.message, err: state.prepareError} }")
    a = laminar(); page.wait_for_timeout(2500)
    page.locator('.plate-tabs [data-plate="1"]').click(); page.wait_for_timeout(1500)
    c = laminar(); page.wait_for_timeout(2500)
    ok('cada cama se lamina por su cuenta', a['st'] == 'completed' and a['placa'] == nueva and c['st'] == 'completed' and c['placa'] == '1' and a['id'] != c['id'], a=a, c=c)
    page.locator(f'.plate-tabs [data-plate="{nueva}"]').click(); page.wait_for_timeout(1200)
    v = page.evaluate("id => { const j = state.slicer.jobs.find(j => jobMatches(j) && jobCurrent(j)); return j?.id === id && !!document.querySelector('[data-layers=\"'+id+'\"]:not(:disabled)') }", a['id'])
    ok('al volver a una cama su laminado sigue vigente', v)

    # cama desde abajo: semitransparente
    page.evaluate("() => { ImaquinaEditor.clearSelection(); ImaquinaEditor.view('top'); ImaquinaEditor.framePlates(); state.tilt = -0.9; drawPreview() }"); page.wait_for_timeout(700)
    page.add_style_tag(content='.stage>*:not(#model-preview){visibility:hidden!important}'); page.wait_for_timeout(300)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e032_desde_abajo.png'))
    n = Counter(tuple(x) for x in png_rgb(page.locator('#model-preview').screenshot()))
    medio = sum(v for q, v in n.items() if 110 < min(q) and max(q) < 215 and max(q) - min(q) < 14)
    # 060: proporción del visor (la fila de mesas por impresora lo hace algo más bajo; antes se pedían 10000 píxeles fijos)
    ok('desde abajo la cama se ve semitransparente', medio / max(1, sum(n.values())) > 0.009, medio=medio, proporcion=round(medio / max(1, sum(n.values())), 4), comunes=n.most_common(4))
    ok('visor sin errores', not errores(page), err=errores(page)); b.close()

    # resto semitransparente al colorear
    b, page = abrir(p); cargar(page, 'Starship.3mf', placa='1')
    page.evaluate("() => { state.pieceStripFolded = true; refreshPieceStrip(); window.dispatchEvent(new Event('resize')) }"); page.wait_for_timeout(500)  # 059: estas pruebas miden el visor; la tira «Piezas y colores» se pliega
    page.wait_for_function('() => state.options?.machine?.bed', timeout=60000)
    z = page.evaluate("() => { const p = printableParts().find(p => p.paintZones?.length > 1); return [p.id, p.paintZones.at(-1).slot] }")
    page.evaluate("z => selectPiece(z[0], z[1])", z); page.wait_for_timeout(1500)
    g = page.evaluate("() => Number(document.querySelector('#inspection-canvas').dataset.ghosts)")
    ok('al elegir una zona el resto de la pieza se ve semitransparente', g > 0, g=g)
    page.locator('#piece-inspection').screenshot(path=str(OUT / 'e2e032_semitransparente.png')); page.locator('#close-inspection').click()

    # módulo Impresoras
    page.locator('#nav button[data-monitor-view="dashboard"]').click(); page.wait_for_timeout(2500)
    ok('Impresoras ya no tiene «Abrir proyecto»', page.locator('.home-bar [data-action="open-project"], .home-bar [data-action="recent-projects"], .home-bar label').count() == 0)
    f = page.frame_locator('#content ~ * iframe, iframe').first
    ok('Impresoras ya no muestra «Conexiones de tu granja»', not f.locator('#connections-view').is_visible())
    page.screenshot(path=str(OUT / 'e2e032_impresoras.png')); b.close()

print(f"{sum(r['ok'] for r in R)}/{len(R)}")
(OUT / 'e2e_032.json').write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding='utf8')
