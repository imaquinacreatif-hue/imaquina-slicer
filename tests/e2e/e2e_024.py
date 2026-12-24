"""Integrado 024: pedidos del usuario tras instalar la 023.
1) Colores por pieza: cambiar el slot de una pieza pintada completa, y elegir color y spool del slot (también uno vacío).
2) Área de modelado a pantalla completa, manipulable, y volver sin perder cambios.
3) Cama con perspectiva real: no se deforma al girar ni al hacer zoom.
4) Menú unificado: sin Impresoras/Cámaras/Laminadores como módulos; secciones del Monitor en la barra lateral."""
import json, sys
import comun
from comun import *

ARCHIVO = sys.argv[1] if len(sys.argv) > 1 else 'Starship.3mf'
PLACA = sys.argv[2] if len(sys.argv) > 2 else '2'
R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:700]))


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1536, 864))
    no_encontrados = []
    page.on('response', lambda r: no_encontrados.append(r.url) if r.status == 404 else None)

    # 4) Menú unificado
    menu = page.locator('#nav button').all_inner_texts()
    menu = [m.replace('\n', ' ').strip() for m in menu]
    ok('menú (028): Laminador, Impresoras y las secciones del Monitor', [m.split(' ', 1)[1] for m in menu] == ['Laminador', 'Impresoras', 'Cámaras', 'G-code', 'Bobinas', 'Costos', 'Avisos', 'Diagnóstico'], menu=menu)
    ok('menú: sin módulos Impresoras, Laminadores ni Monitor integrado aparte', not any(x in ' '.join(menu) for x in ('Laminadores', 'Monitor integrado')) and page.locator('#nav [data-page="impresoras"],#nav [data-page="camaras"],#nav [data-page="laminadores"]').count() == 0)
    # 026: Inicio = centro de operación del Monitor + barra del laminador (laminadores en una ventana).
    page.locator('#nav button[data-monitor-view="dashboard"]').click(); page.wait_for_timeout(800)
    # 028: la sección Laminadores se retiró a petición del usuario (el motor incluido se detecta solo).
    ok('Impresoras sin la sección Laminadores (retirada en 028)', page.locator('.home-bar [data-action="engines"]').count() == 0)
    vistas = {}
    for vista, texto in [('cameras', 'Cámaras'), ('dashboard', 'Impresoras')]:  # 048: sin «Trabajos» en el menú
        page.locator(f'#nav [data-monitor-view="{vista}"]').click()
        page.wait_for_function("v => { const f = document.querySelector('.monitor-frame iframe'); const d = f && f.contentDocument; const el = d && d.getElementById(v + '-view'); return el && !el.hidden }", arg=vista, timeout=30000)
        fr = page.frame_locator('.monitor-frame iframe')
        info = page.evaluate("""v => { const f = document.querySelector('.monitor-frame iframe'), d = f.contentDocument, side = d.querySelector('.sidebar');
            return {visible: !document.querySelector('.monitor-frame').hidden, side: side ? getComputedStyle(side).display : 'none', crumb: document.querySelector('#crumb').textContent, hash: location.hash,
                    activo: document.querySelector('#nav button.active')?.dataset.monitorView} }""", vista)
        vistas[vista] = info
        ok(f'menú → Monitor · {texto}: abre su sección sin el menú interno duplicado', info['visible'] and info['side'] == 'none' and info['activo'] == vista and texto in info['crumb'], info=info)
    page.goto(page.url.split('#')[0] + '#impresoras'); page.wait_for_timeout(1500)
    ok('enlace antiguo #impresoras lleva a Impresoras', page.evaluate("() => state.page === 'monitor' && state.monitorView === 'dashboard'"), estado=page.evaluate("() => [state.page, state.monitorView, location.hash]"))
    page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(500)

    cargar(page, ARCHIVO, placa=PLACA)
    page.evaluate("() => { state.pieceStripFolded = true; refreshPieceStrip(); window.dispatchEvent(new Event('resize')) }"); page.wait_for_timeout(500)  # 059: estas pruebas miden el visor; la tira «Piezas y colores» se pliega
    page.locator('#model-preview').scroll_into_view_if_needed(); soltar_foco(page)

    # 3) Perspectiva: el borde cercano de la cama se ve más ancho que el lejano y las proporciones no cambian con el zoom.
    def cama(zoom, yaw=0.0, tilt=0.6):
        return page.evaluate("""([z, y, t]) => { state.angle = y; state.tilt = t; state.zoom = z; state.pan = [0, 0]; drawPreview(); const g = window.ImaquinaEditor.viewGeometry(), [W, D] = g.bed;
            const q = window.ImaquinaEditor.probe([[0, 0, 0], [W, 0, 0], [0, D, 0], [W, D, 0]]).points; const d = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
            return {cerca: d(q[0], q[1]), lejos: d(q[2], q[3]), lado: d(q[0], q[2]), proy: document.querySelector('#model-preview').dataset.projection} }""", [zoom, yaw, tilt])
    c1, c3 = cama(1), cama(3)
    ok('cama en perspectiva real (borde cercano más ancho que el lejano)', c1['proy'] == 'perspective-rigid' and c1['cerca'] > c1['lejos'] * 1.08, c1=c1)
    ok('el zoom no deforma la cama (mismas proporciones a 1× y 3×)', abs(c1['cerca'] / c1['lado'] - c3['cerca'] / c3['lado']) < 0.01 and abs(c1['cerca'] / c1['lejos'] - c3['cerca'] / c3['lejos']) < 0.01 and c3['cerca'] > c1['cerca'] * 2.5, c1=c1, c3=c3)
    g1, g2 = cama(1, 0.9, 0.5), cama(1, 2.2, 1.1)
    ok('girar no deforma la cama (lados en proporción con la vista)', all(v > 20 for v in (g1['cerca'], g1['lejos'], g2['cerca'], g2['lejos'])), g1=g1, g2=g2)
    page.evaluate("() => { state.angle = .5; state.tilt = .55; state.zoom = 1; state.pan = [0, 0]; drawPreview() }"); page.wait_for_timeout(300)
    page.locator('#model-preview').screenshot(path=str(OUT / 'e2e024_perspectiva.png'))
    # clic sobre una pieza sigue seleccionándola con la proyección nueva (rayo de cámara)
    elegido = None
    for k in page.evaluate("() => window.ImaquinaEditor.instanceList().map(i => i.key)"):
        page.keyboard.press('Escape'); page.wait_for_timeout(100)
        cen = page.evaluate("k => window.ImaquinaEditor.probe([]).centers[k]", k)
        page.mouse.click(cen[0], cen[1]); page.wait_for_timeout(300)
        if page.evaluate("() => window.ImaquinaEditor.selection()") == [k]:
            elegido = k; break
    ok('clic en una pieza la selecciona con la perspectiva', elegido is not None)
    k0 = elegido or page.evaluate("() => window.ImaquinaEditor.instanceList()[0].key")

    # 2) Pantalla completa: mover una pieza dentro y volver sin perder el cambio.
    alto0 = page.locator('.stage').bounding_box()['height']
    page.locator('[data-action="stage-full"]').click(); page.wait_for_timeout(700)
    full = page.evaluate("() => ({cls: document.querySelector('#model-workspace').classList.contains('fullscreen'), h: document.querySelector('.stage').getBoundingClientRect().height, vh: innerHeight, canvas: document.querySelector('#model-preview').clientHeight, toolbar: !!document.querySelector('#model-workspace .object-toolbar, #model-workspace select')})")
    ok('pantalla completa: el área de modelado ocupa la ventana', full['cls'] and full['h'] >= full['vh'] - 160 and full['canvas'] >= full['h'] - 4, full=full, antes=alto0)
    page.screenshot(path=str(OUT / 'e2e024_pantalla_completa.png'))
    antes = page.evaluate("k => JSON.stringify(window.ImaquinaEditor.current(window.ImaquinaEditor.instanceList().find(i => i.key === k)).position)", k0)
    cen = page.evaluate("k => window.ImaquinaEditor.probe([]).centers[k]", k0)
    page.mouse.move(cen[0], cen[1]); page.mouse.down(); page.mouse.move(cen[0] + 40, cen[1] + 10, steps=8); page.mouse.up(); page.wait_for_timeout(500)
    despues = page.evaluate("k => JSON.stringify(window.ImaquinaEditor.current(window.ImaquinaEditor.instanceList().find(i => i.key === k)).position)", k0)
    ok('pantalla completa: se puede manipular la pieza (arrastrar)', despues != antes, antes=antes, despues=despues)
    page.locator('[data-action="stage-full"]').click(); page.wait_for_timeout(700)
    vuelta = page.evaluate("k => ({cls: document.querySelector('#model-workspace').classList.contains('fullscreen'), h: document.querySelector('.stage').getBoundingClientRect().height, pos: JSON.stringify(window.ImaquinaEditor.current(window.ImaquinaEditor.instanceList().find(i => i.key === k)).position)})", k0)
    ok('al volver a la ventana normal se conservan los cambios', not vuelta['cls'] and abs(vuelta['h'] - alto0) < 4 and vuelta['pos'] == despues, vuelta=vuelta, alto0=alto0)
    page.keyboard.press('Control+z'); page.wait_for_timeout(300)

    # 1) Colores por pieza con lectura física simulada (T1 vacío), como en la captura del usuario.
    page.evaluate("() => { syncPrinterPalette = async () => {} }"); page.wait_for_timeout(2500)
    page.evaluate("""() => { state.palettePrinter = state.selected; state.palette = {available: true, timestamp: Date.now(), source: 'prueba', slots: [
        {slot: 1, state: 'empty', color: null, selectable: false, present: false}, {slot: 2, color: '#000000', material: 'PLA'}, {slot: 3, color: '#F55A7C', material: 'PLA'}, {slot: 4, color: '#D81B60', material: 'PLA'}]};
        applyPhysicalPalette(state.palette); refreshColorRows(); drawPreview() }""")
    pintada = page.evaluate("() => printableParts().find(p => p.paintZones && p.paintZones.length >= 2)?.id")
    comun.pestana(page, 'colores'); page.locator('.part-row').first.scroll_into_view_if_needed(); page.locator('.part-row').first.click(); page.wait_for_timeout(1000)
    page.locator(f'#inspection-parts [data-inspect-part="{pintada}"]:not([data-inspect-zone])').click(); page.wait_for_timeout(400)
    # 064 (render AA aprobado): cada color de la pieza es una fila «color original → slots»; un clic aplica.
    for z in page.locator('#piece-slot-picker [data-zone-slot][data-slot="3"]').all(): z.click(); page.wait_for_timeout(300)
    base3 = page.locator('#piece-slot-picker [data-base-slot][data-slot="3"]')
    if base3.count(): base3.first.click(); page.wait_for_timeout(300)
    zonas = page.evaluate("p => ({m: state.form.mapping[p], z: state.form.paintMapping[p]})", pintada)
    ok('pieza pintada: cada color se cambia con un clic en su fila', zonas['z'] and all(v == 3 for v in zonas['z'].values()), zonas=zonas)
    ok('ventana de colores: filamento del slot de la fila', page.locator('#piece-slot-picker #row-filament option').count() >= 1)
    fil = page.locator('#piece-slot-picker #row-filament option').nth(0).get_attribute('value'); fila = int(page.locator('#piece-slot-picker #row-filament').get_attribute('data-row-slot'))
    page.locator('#piece-slot-picker #row-filament').select_option(fil); page.wait_for_timeout(400)
    ok('elegir el filamento del slot desde la fila', page.evaluate("s => state.form.filaments[s - 1]", fila) == fil, slot=fila)
    page.screenshot(path=str(OUT / 'e2e024_colores.png'))
    lista = page.locator(f'#inspection-parts [data-inspect-part="{pintada}"]:not([data-inspect-zone]) b').inner_text()
    ok('la lista de piezas muestra el nuevo slot', 'T3' in lista, lista=lista)
    page.locator('#piece-slot-picker [data-origin-zone]').first.click(); page.wait_for_timeout(400)
    ok('el cuadro del color original devuelve esa zona a su color', page.locator('#piece-slot-picker .origin-swatch.is-original').count() >= 1 and page.locator('#piece-slot-picker .row-left').count() == 1)
    page.locator('#close-inspection').click(); page.wait_for_timeout(400)
    # 5) Piezas negativas y lista de partes (como Orca), con un proyecto que tiene volúmenes negativos.
    cargar(page, 'All-In-One+Shoes.3mf')
    page.evaluate("() => { state.pieceStripFolded = true; refreshPieceStrip(); window.dispatchEvent(new Event('resize')) }"); page.wait_for_timeout(500)  # 059: estas pruebas miden el visor; la tira «Piezas y colores» se pliega
    placa = page.evaluate("() => state.allGeometry.parts.find(p => p.role === 'negative_part')?.plate")
    if page.locator(f'.plate-tabs [data-plate="{placa}"]').count():
        page.locator(f'.plate-tabs [data-plate="{placa}"]').first.click(); page.wait_for_timeout(900)
    page.locator('#model-preview').scroll_into_view_if_needed(); soltar_foco(page)
    neg = page.evaluate("() => state.geometry.parts.filter(p => p.role === 'negative_part').length")
    llamadas = page.evaluate("() => Number(document.querySelector('#model-preview').dataset.drawCalls)")
    normales = page.evaluate("() => state.geometry.parts.filter(p => (p.role || 'normal_part') === 'normal_part').length")
    ok('los volúmenes negativos se leen y se dibujan en el modelo (translúcidos, como Orca)', neg >= 1 and page.evaluate("() => state.showAuxiliary") and llamadas > normales, negativos=neg, llamadas=llamadas, normales=normales)
    k = page.evaluate("() => ImaquinaEditor.instanceList().find(i => i.base.parts.some(p => p.role === 'negative_part')).key")
    page.evaluate("() => window.setObjectTree?.(true)"); page.wait_for_timeout(200)  # 055: la lista de objetos empieza plegada
    page.locator(f'#object-tree [data-tree-object="{k}"]:not([data-tree-part])').click(); page.wait_for_timeout(400)
    partes = page.locator('#object-tree [data-tree-part]').all_inner_texts()
    ok('lista de objetos: al elegir un objeto muestra sus partes y su tipo', page.evaluate("() => ImaquinaEditor.selection()") == [k] and any('Volumen negativo' in t for t in partes) and any('Pieza' in t for t in partes), partes=partes)
    page.locator('#object-tree [data-tree-part].role-negative_part').first.click(); page.wait_for_timeout(400)
    ok('clic en una parte la resalta en el modelo', page.evaluate("() => !!state.highlightPart && state.geometry.parts.find(p => p.id === state.highlightPart)?.role === 'negative_part'"))
    page.locator('#model-preview').screenshot(path=str(OUT / 'e2e024_negativos.png'))
    # 6) Girar la vista con zoom: gira alrededor de la pieza seleccionada (no se escapa de la pantalla).
    page.evaluate("() => { state.zoom = 3; drawPreview() }"); page.wait_for_timeout(300)
    page.evaluate("() => { const E = window.ImaquinaEditor, k = E.selection()[0], c = E.probe([]).centers[k], r = document.querySelector('#model-preview').getBoundingClientRect(); state.pan = [state.pan[0] + (r.left + r.width / 2 - c[0]) * 2 / r.width, state.pan[1] - (r.top + r.height / 2 - c[1]) * 2 / r.height]; drawPreview() }"); page.wait_for_timeout(300)
    c0 = page.evaluate("() => ImaquinaEditor.probe([]).gizmo.center")
    r = page.locator('#model-preview').bounding_box()
    x0, y0 = None, None
    for fx, fy in [(.08, .9), (.92, .1), (.08, .1), (.6, .92)] + [(x / 10, y / 10) for y in (2, 3, 7, 8, 5) for x in (2, 3, 4, 6, 7, 8)]:  # 061: más puntos (la barra de camas deja el visor algo más bajo)
        x, y = r['x'] + r['width'] * fx, r['y'] + r['height'] * fy
        if not page.evaluate("([x, y]) => ImaquinaEditor.pickAt(x, y)", [x, y]) and page.evaluate("([x, y]) => { const el = document.elementFromPoint(x, y); return el && el.id === 'editor-overlay' || el.id === 'model-preview' }", [x, y]):
            x0, y0 = x, y; break
    if x0 is not None:
        page.mouse.move(x0, y0); page.mouse.down(); page.mouse.move(x0 + 160, y0 - 60, steps=10); page.mouse.up(); page.wait_for_timeout(300)
    c1 = page.evaluate("() => ImaquinaEditor.probe([]).gizmo.center")
    deriva = ((c1[0] - c0[0]) ** 2 + (c1[1] - c0[1]) ** 2) ** .5
    ok('con zoom, girar la vista mantiene la selección (objeto o parte elegida) en su sitio', x0 is not None and deriva < 6 and page.evaluate("() => ImaquinaEditor.selection().length") == 1, deriva=round(deriva, 2), antes=c0, despues=c1)
    page.evaluate("() => { state.zoom = 1; state.pan = [0, 0]; drawPreview() }")

    # motion_live.js: el Monitor (sin modificar) la pide y su servidor no la sirve; error previo, documentado en los límites.
    previos = all(u.endswith('/motion_live.js') for u in no_encontrados)
    err = [e for e in errores(page) if not (previos and '404' in e)]
    ok('consola sin errores (salvo el 404 previo de motion_live.js del Monitor)', not err and previos, errores=errores(page), no_encontrados=no_encontrados)
    esperar_guardado(page)
    b.close()

(OUT / 'e2e_024.json').write_text(json.dumps(dict(archivo=ARCHIVO, placa=PLACA, resultados=R), ensure_ascii=False, indent=1, default=str), encoding='utf-8')
print(f"{sum(r['ok'] for r in R)}/{len(R)} correctas")
sys.exit(0 if all(r['ok'] for r in R) else 1)
