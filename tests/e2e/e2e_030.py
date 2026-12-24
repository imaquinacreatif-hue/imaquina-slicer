"""Integrado 030: pedidos del usuario tras probar la 029 (sin enviar nada a ninguna impresora).
1) Colores: cada pieza/zona va al spool de su mismo color; sin ese color queda pendiente con su color original, también en
   un proyecto reabierto con una asignación antigua; lo que elige el usuario se respeta.  2) «＋ Placa» en la barra del
   laminador.  3) Todos los avisos en el centro de la pantalla.  4) Cama con la forma real de la placa (modelo 3D del
   perfil) en todas las impresoras.  5) Iluminación como Orca.  6) Tras un envío aceptado se abre esa impresora."""
import json, sys, time
from comun import *

R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]))


def centrado(page, sel, tol=40):
    box = page.locator(sel).first.bounding_box(); vp = page.viewport_size
    return bool(box) and abs(box['x'] + box['width'] / 2 - vp['width'] / 2) < tol and abs(box['y'] + box['height'] / 2 - vp['height'] / 2) < tol, box


with sync_playwright() as p:
    b, page = abrir(p)
    cargar(page, 'Starship.3mf', placa='1')

    # 1) Colores. Proyecto reabierto con una asignación antigua (piezas en T2/T3) y una impresora cuyos spools no
    #    tienen esos colores: nada se asigna por su cuenta, todo queda pendiente y con su color original.
    page.evaluate("""() => { const f = state.form; f.colorChoice = {}; for (const p of printableParts()) { f.mapping[p.id] = 2; for (const z of p.paintZones || []) { f.paintMapping[p.id] = f.paintMapping[p.id] || {}; f.paintMapping[p.id][z.slot] = 3 } } }""")
    page.evaluate("""() => { const n = slotCount(); const slots = Array.from({length: n}, (_, i) => ({slot: i + 1, color: ['#F55A7C', '#7A1FA2', '#F55A7C', '#D81B60'][i % 4], material: 'PLA', present: true}));
        state.palette = {available: true, slots}; state.palettePrinter = state.selected; applyPhysicalPalette(state.palette); render() }"""); page.wait_for_timeout(800)
    asig = page.evaluate("""() => { const out = []; for (const p of printableParts()) { out.push(state.form.mapping[p.id]); for (const z of p.paintZones || []) out.push(state.form.paintMapping[p.id]?.[z.slot]) } return out }""")
    ok('sin spool del mismo color, una asignación antigua no se conserva: todo queda pendiente (0)', asig and all(m == 0 for m in asig), asignacion=asig)
    vis = page.evaluate("""() => printableParts().map(p => { const c = state.form.colors[(state.form.mapping[p.id] ?? p.slot) - 1] || sourceColor(p.slot); return [normColor(c), normColor(sourceColor(p.slot))] })""")
    ok('lo pendiente se dibuja con su color original', all(a == b for a, b in vis), colores=vis)
    ok('Colores por pieza marca lo pendiente de elegir spool', page.evaluate("() => !!document.querySelector('#unassigned-slots')"))
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e030_pendiente_color_original.png'))
    # un spool del color de la pieza aparece: se asigna solo
    src = page.evaluate("() => { const p = printableParts()[0]; return [p.id, normColor(sourceColor(p.slot))] }")
    page.evaluate("""c => { state.palette.slots[1] = {...state.palette.slots[1], color: c}; applyPhysicalPalette(state.palette); render() }""", src[1]); page.wait_for_timeout(500)
    ok('cuando hay un spool de ese color, la pieza se asigna sola a él', page.evaluate("id => state.form.mapping[id]", src[0]) == 2)
    # lo que elige el usuario se respeta en las siguientes lecturas
    otra = page.evaluate("() => (printableParts().find(p => !state.form.mapping[p.id]) || printableParts().at(-1))?.id")
    page.evaluate("id => { setPieceSlot(id, 4); refreshColorRows() }", otra)
    page.evaluate("() => { applyPhysicalPalette(state.palette); render() }"); page.wait_for_timeout(400)
    ok('una elección del usuario no la cambia la asignación automática', otra and page.evaluate("id => state.form.mapping[id]", otra) == 4 and page.evaluate("id => !!state.form.colorChoice[id]", otra))
    page.evaluate("() => { state.palette = null; refreshColorRows() }")

    # 2) «＋ Placa» en la barra de herramientas del laminador
    boton = page.locator('.tool-strip [data-editor-action="add-plate"]')
    ok('la barra de herramientas tiene «＋ Placa»', boton.count() == 1 and boton.is_visible())
    antes = page.evaluate("() => window.imaquinaPlates.list().length")
    page.evaluate("() => ImaquinaEditor.clearSelection ? ImaquinaEditor.clearSelection() : ImaquinaEditor.select([])"); page.wait_for_timeout(200)
    boton.click(); page.wait_for_timeout(800)
    vacia = page.evaluate("() => ({n: window.imaquinaPlates.list().length, actual: state.plate, ultima: window.imaquinaPlates.list().at(-1)})")
    ok('sin selección añade una placa vacía y la abre', vacia['n'] == antes + 1 and vacia['actual'] == vacia['ultima']['id'] and vacia['ultima']['printableParts'] == 0, vacia=vacia)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e030_placa_vacia.png'))
    page.locator('.plate-tabs [data-plate="1"]').first.click(); page.wait_for_timeout(700)
    k = page.evaluate("() => ImaquinaEditor.instanceList()[0].key")
    page.evaluate("k => ImaquinaEditor.select([k])", k); page.wait_for_timeout(200)
    page.locator('.tool-strip [data-editor-action="add-plate"]').click(); page.wait_for_timeout(900)
    con = page.evaluate("() => ({n: window.imaquinaPlates.list().length, actual: state.plate, ultima: window.imaquinaPlates.list().at(-1), objetos: ImaquinaEditor.instanceList().map(i => i.key)})")
    ok('con una pieza seleccionada, la lleva a la placa nueva', con['n'] == antes + 2 and con['actual'] == con['ultima']['id'] and con['objetos'] == [k], con=con)
    page.evaluate("() => ImaquinaEditor.undo()"); page.wait_for_timeout(800)
    ok('Deshacer la devuelve y quita esa placa', page.evaluate("() => window.imaquinaPlates.list().length") == antes + 1)
    page.locator('.plate-tabs [data-plate="1"]').first.click(); page.wait_for_timeout(700)

    # 3) Avisos en el centro de la pantalla
    page.evaluate("() => toast('Aviso de prueba 030')"); page.wait_for_timeout(300)
    c, box = centrado(page, '#notice-dialog')
    ok('un aviso informativo aparece en el centro de la pantalla', c, caja=box)
    page.screenshot(path=str(OUT / 'e2e030_aviso_centrado.png'))
    page.evaluate("() => toast('Error de prueba 030: no se pudo', {level: 'error'})"); page.wait_for_timeout(300)
    c, box = centrado(page, '#notice-dialog')
    ok('un aviso de error también', c, caja=box)
    if page.locator('#dismiss-notice').count(): page.locator('#dismiss-notice').click(); page.wait_for_timeout(200)

    # 4) Cama con la forma real: modelo 3D del perfil para cada impresora registrada
    camas = page.evaluate("""async () => { const out = []; for (const pr of state.fleet.printers) { const r = await api('/slicer-api/profiles?model=' + encodeURIComponent(pr.model)).catch(() => null);
        const m = r?.machine?.bedModel; let bytes = 0; if (m) bytes = await fetch(m).then(r => r.ok ? r.arrayBuffer() : new ArrayBuffer(0)).then(b => b.byteLength); out.push([pr.name, r?.machine?.name, m || null, bytes]) } return out }""")
    con_modelo = [c for c in camas if c[2] and c[3] > 1000]
    ok('cada impresora registrada recibe el modelo 3D de su cama (STL del perfil)', len(con_modelo) == len(camas) and len(camas) >= 5, camas=camas)
    page.locator('.camera-bar button', has_text='Superior').first.click(); page.wait_for_timeout(1200)
    page.locator('.stage').first.screenshot(path=str(OUT / 'e2e030_cama_superior.png'))
    page.locator('.camera-bar button', has_text='Iso').first.click(); page.wait_for_timeout(1200)
    page.locator('.stage').first.screenshot(path=str(OUT / 'e2e030_cama_iso.png'))
    luz = page.evaluate("() => { const c = [...document.querySelectorAll('.stage canvas')].find(c => c.dataset.renderer); return c?.dataset.renderer }")
    ok('el visor 3D dibuja con la iluminación de Orca (sin errores de sombreado)', bool(luz), renderer=luz)

    # 6) Tras un envío aceptado se abre ESA impresora (simulado; no se envía nada)
    pid = page.evaluate("() => state.fleet.printers.at(-1).id")
    page.evaluate("""pid => { state.slicer.jobs.push({id: 'e2e-030', printer: pid, status: 'completed', transfer: {status: 'uploaded'}}); state.followSend = {job: 'e2e-030', printer: pid, at: Date.now()}; followSendCheck() }""", pid)
    page.wait_for_function("pid => state.openedPrinter === pid", arg=pid, timeout=40000)
    abierta = page.evaluate("""() => { const w = document.querySelector('.monitor-frame iframe').contentWindow; return {sel: JSON.parse(w.localStorage.getItem('imaquina-visible-printers') || '[]'), vista: state.monitorView} }""")
    ok('tras el envío se abre la impresora de destino (no solo el módulo)', abierta['sel'] == [pid] and abierta['vista'] == 'floor', abierta=abierta, pid=pid)
    page.wait_for_timeout(1500)
    page.screenshot(path=str(OUT / 'e2e030_impresora_abierta.png'))

    err = errores(page)
    ok('consola sin errores', not err, errores=err[:5])
    b.close()

(OUT / 'e2e_030.json').write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding='utf8')
print(f"{sum(r['ok'] for r in R)}/{len(R)} OK")
sys.exit(0 if all(r['ok'] for r in R) else 1)
