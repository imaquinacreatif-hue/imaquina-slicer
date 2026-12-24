"""Integrado 028: pedidos del usuario tras probar la 027.
0) Sin sección Laminadores.  1) Contraste de piezas oscuras.  2) Menú de clic derecho como Orca y «Separar».
3) Torre de purga sin leyenda fija, con ancho/fondo/alto y colores.  4) Colores por pieza: solo la pieza/zona elegida, con
su color y vista previa inmediata; el conjunto vuelve a mostrar todo.  5) Sin «Vista y opciones».  6) Pantalla completa
resaltada.  7) Menú: Laminador, Impresoras, Cámaras, G-code, Trabajos e historial, Diagnóstico; arranca en el laminador.
8) Tras un envío aceptado se abre Impresoras en esa impresora (simulado: no se envía nada a ninguna impresora)."""
import json, struct, sys, zlib
from comun import *
from e2e_motor import laminar, gcode

R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]))


class _Img:
    def __init__(self, px): self.px = px
    def getdata(self): return self.px


def png_rgb(data):
    """Decodificador PNG mínimo (8 bits, RGB/RGBA, sin entrelazado): basta para las capturas de Playwright."""
    pos, idat, w = 8, b'', 0
    while pos < len(data):
        n, t = struct.unpack('>I4s', data[pos:pos + 8]); body = data[pos + 8:pos + 8 + n]; pos += 12 + n
        if t == b'IHDR': w, h, depth, ctype = struct.unpack('>IIBB', body[:10])
        elif t == b'IDAT': idat += body
    bpp = 4 if ctype == 6 else 3; raw = zlib.decompress(idat); stride = w * bpp; prev = bytearray(stride); out = []; i = 0
    for _ in range(h):
        f = raw[i]; line = bytearray(raw[i + 1:i + 1 + stride]); i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0; b = prev[x]; c = prev[x - bpp] if x >= bpp else 0
            if f == 1: line[x] = (line[x] + a) & 255
            elif f == 2: line[x] = (line[x] + b) & 255
            elif f == 3: line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out.extend(tuple(line[k:k + 3]) for k in range(0, stride, bpp)); prev = line
    return out


def imagen(loc):
    return _Img(png_rgb(loc.screenshot()))


def pixeles(img, fondo_max=60):
    """Píxeles que no son fondo (031: fondo del visor gris claro #e7e7e7, como Orca)."""
    return sum(1 for r, g, b in img.getdata() if not (min(r, g, b) > 222 and max(r, g, b) - min(r, g, b) < 8))


with sync_playwright() as p:
    limpiar_espacios()
    b = p.chromium.launch(headless=True, args=['--use-angle=d3d11', '--enable-gpu'])
    page = b.new_page(viewport={'width': 1600, 'height': 950})
    page.logs = []; page.missing = []
    page.on('console', lambda m: page.logs.append(f'{m.type}: {m.text}'))
    page.on('pageerror', lambda e: page.logs.append(f'pageerror: {e}'))
    page.on('response', lambda r: page.missing.append(r.url) if r.status == 404 else None)
    page.goto(f'{BASE}/?access={TOKEN}'); page.wait_for_load_state('networkidle'); page.wait_for_timeout(800)

    # 7) Menú y página inicial
    ok('al abrir el programa se muestra primero el laminador', page.evaluate("() => state.page") == 'preparar' and page.locator('#crumb').inner_text() == 'Laminador')
    menu = [m.replace('\n', ' ').strip().split(' ', 1)[1] for m in page.locator('#nav button').all_inner_texts()]
    ok('menú (048: «Trabajos e historial» retirado; el historial está en Costos)', menu == ['Laminador', 'Impresoras', 'Cámaras', 'G-code', 'Bobinas', 'Costos', 'Avisos', 'Diagnóstico'], menu=menu)
    # 048: «Trabajos e historial» se retiró del menú a petición del usuario; sus pruebas ya no aplican.
    page.locator('#nav button[data-monitor-view="dashboard"]').click(); page.wait_for_timeout(1500)
    barra = page.evaluate("() => [...document.querySelectorAll('.home-bar [data-action]')].map(b => b.dataset.action)")
    ok('Impresoras (antes Inicio) sin Laminadores ni abrir proyecto (032); conserva el catálogo', barra == ['printer-catalog'], barra=barra)
    ok('el crumb dice Impresoras', page.locator('#crumb').inner_text() == 'Impresoras')

    # 0) Laminadores retirado (interfaz y rutas)
    antes_logs = len(page.logs)
    rutas = page.evaluate("""async () => { const out = {}; for (const r of ['configure', 'detect', 'open', 'slice']) { const x = await fetch('/slicer-api/' + r, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'}); out[r] = x.status } return out }""")
    # los 404 de esta comprobación son los esperados: no cuentan como errores de consola
    page.logs[antes_logs:] = [l for l in page.logs[antes_logs:] if '404' not in l]; page.missing[:] = [u for u in page.missing if not any(u.endswith('/slicer-api/' + r) for r in ('configure', 'detect', 'open', 'slice'))]
    ok('rutas de la sección Laminadores retiradas (404)', all(v == 404 for v in rutas.values()), rutas=rutas)
    page.evaluate("() => { location.hash = '#laminadores' }"); page.wait_for_timeout(800)
    ok('el enlace antiguo #laminadores abre el laminador', page.evaluate("() => state.page") == 'preparar')

    # 8) Tras un envío aceptado: Impresoras en esa impresora (simulado; no se envía nada)
    pid = page.evaluate("() => state.fleet?.printers?.[0]?.id || printers()[0]?.id")
    page.evaluate("""pid => { state.slicer.jobs.push({id: 'e2e-028', printer: pid, status: 'completed', transfer: {status: 'sending'}}); state.followSend = {job: 'e2e-028', printer: pid, at: Date.now()}; followSendCheck() }""", pid)
    sigue = page.evaluate("() => state.page")
    page.evaluate("() => { state.slicer.jobs.find(j => j.id === 'e2e-028').transfer.status = 'start-requested'; followSendCheck() }")
    page.wait_for_function("() => state.page === 'monitor' && state.monitorView === 'floor'", timeout=10000)
    page.wait_for_function("pid => { const w = document.querySelector('.monitor-frame iframe')?.contentWindow; try { return w && JSON.parse(w.localStorage.getItem('imaquina-visible-printers') || '[]').includes(pid) } catch { return false } }", arg=pid, timeout=15000)
    ok('mientras se envía no cambia de vista; al aceptarlo abre Impresoras en esa impresora', sigue == 'preparar' and page.locator('#crumb').inner_text().startswith('Impresoras'))
    page.evaluate("pid => { state.slicer.jobs.push({id: 'e2e-028b', printer: pid, transfer: {status: 'uncertain'}}); state.followSend = {job: 'e2e-028b', printer: pid, at: Date.now()}; go('preparar'); followSendCheck() }", pid)
    ok('con un envío incierto o con error no se cambia de vista', page.evaluate("() => state.page") == 'preparar' and page.evaluate("() => state.followSend") is None)
    page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(500)

    # 2) Separar una malla con varios cuerpos (como el adaptador de la captura) y menú contextual
    cargar(page, 'Tres_cuerpos_028.stl')
    page.locator('#model-preview').scroll_into_view_if_needed(); page.wait_for_timeout(600)
    rail = page.evaluate("() => ({opciones: !!document.querySelector('.viewport-rail [data-action=\"view-options\"]'), full: document.querySelector('.viewport-rail [data-action=\"stage-full\"]')?.className, bg: getComputedStyle(document.querySelector('.viewport-rail [data-action=\"stage-full\"]')).backgroundImage})")
    ok('barra lateral sin «Vista y opciones»', not rail['opciones'], rail=rail)
    ok('«Pantalla completa» resaltado', 'rail-full-strong' in (rail['full'] or '') and 'gradient' in rail['bg'], rail=rail)
    k0 = page.evaluate("() => ImaquinaEditor.instanceList()[0].key")
    caja0 = page.evaluate("() => ImaquinaEditor.worldBounds()")
    bb = caja0; centro = [(bb[0][0] + bb[1][0]) / 2, (bb[0][1] + bb[1][1]) / 2, bb[1][2]]
    # clic derecho sobre la pieza (sin arrastrar) abre el menú
    pick = None
    for fx in (.15, .3, .5, .7, .85):
        for fy in (.15, .3, .5, .7):
            c = [bb[0][0] + (bb[1][0] - bb[0][0]) * fx, bb[0][1] + (bb[1][1] - bb[0][1]) * fy, bb[1][2] / 2]
            x, y = page.evaluate("c => ImaquinaEditor.screenOf(c)", c)
            if page.evaluate("([x, y]) => ImaquinaEditor.pickAt(x, y)", [x, y]):
                pick = (x, y); break
        if pick: break
    page.mouse.click(pick[0], pick[1], button='right'); page.wait_for_timeout(400)
    items = page.evaluate("() => [...document.querySelectorAll('.ctx-menu [data-ctx]')].map(b => [b.dataset.ctx, b.dataset.ctxArg || '', b.disabled])")
    acciones = {a for a, _, _ in items}
    ok('clic derecho sobre la pieza abre el menú con las funciones de Orca', {'delete', 'clone-ask', 'copy', 'paste', 'add-instance', 'center', 'drop', 'flatten', 'fit-scale', 'rot90', 'split', 'change-filament', 'properties', 'arrange', 'select-all'} <= acciones, items=items)
    ok('el menú indica los cuerpos y permite separar en objetos y en partes', ['split', 'objects', False] in items and ['split', 'parts', False] in items and '3 cuerpos' in page.locator('.ctx-menu').inner_text())
    page.screenshot(path=str(OUT / 'e2e028_menu_contextual.png'))
    page.locator('.ctx-menu [data-ctx="split"][data-ctx-arg="objects"]').click(); page.wait_for_timeout(700)
    lista = page.evaluate("() => ImaquinaEditor.instanceList().map(i => i.key)")
    caja1 = page.evaluate("() => ImaquinaEditor.worldBounds()")
    ok('«Separar en objetos» deja 3 objetos independientes', len(lista) == 3, lista=lista)
    ok('al separar, cada cuerpo se queda donde estaba', all(abs(caja0[i][j] - caja1[i][j]) < 1e-3 for i in range(2) for j in range(3)), antes=caja0, despues=caja1)
    page.keyboard.press('Control+z'); page.wait_for_timeout(500)
    ok('Deshacer vuelve a unir los cuerpos', len(page.evaluate("() => ImaquinaEditor.instanceList()")) == 1)
    page.keyboard.press('Control+y'); page.wait_for_timeout(500)
    ok('Rehacer los vuelve a separar', len(page.evaluate("() => ImaquinaEditor.instanceList()")) == 3)
    k2 = page.evaluate("() => ImaquinaEditor.instanceList()[2].key")
    page.evaluate("k => ImaquinaEditor.select([k])", k2); page.wait_for_timeout(200)
    page.locator('#model-preview').focus(); page.keyboard.press('ArrowRight'); page.keyboard.press('ArrowRight'); page.wait_for_timeout(300)
    page.evaluate("() => window.setObjectTree?.(true)"); page.wait_for_timeout(200)  # 055: la lista de objetos empieza plegada
    arbol = page.locator('#object-tree').inner_text()
    ok('el árbol de la derecha muestra los 3 objetos', 'Objetos' in arbol and page.locator('#object-tree .tree-object').count() == 3, arbol=arbol[:300])  # 055: «Objetos» y su número en un botón
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e028_separado.png'))
    job, err = laminar(page)
    g = gcode(page, job['id']) if job else ''
    objetos = sorted({l.split('=')[-1].strip() for l in g.splitlines() if l.startswith('; printing object') or l.startswith('; start printing object')})
    ok('el laminado acepta las piezas separadas (Orca recibe 3 objetos)', bool(g) and (len(objetos) >= 3 or g.count('EXCLUDE_OBJECT_DEFINE') >= 3 or g.count('; stop printing object') >= 3), err=err, objetos=objetos[:6])
    # Separar en partes: un objeto con 3 partes en el árbol
    page.evaluate("() => { for (let i = 0; i < 10 && ImaquinaEditor.instanceList().length > 1; i++) ImaquinaEditor.undo() }"); page.wait_for_timeout(500)
    page.evaluate("() => { const k = ImaquinaEditor.instanceList()[0].key; ImaquinaEditor.select([k]) }")
    page.evaluate("() => ImaquinaEditor.action('split', 'parts')"); page.wait_for_timeout(500)
    partes = page.evaluate("() => ({objetos: ImaquinaEditor.instanceList().length, partes: ImaquinaEditor.instanceList()[0].base.parts.length})")
    ok('«Separar en partes» deja 1 objeto con 3 partes movibles por separado', partes == {'objetos': 1, 'partes': 3}, partes=partes)
    # clic derecho en el árbol abre el mismo menú
    page.locator('#object-tree [data-tree-object]').first.click(button='right'); page.wait_for_timeout(300)
    ok('clic derecho en el árbol de objetos abre el mismo menú', page.locator('.ctx-menu').count() == 1)
    page.keyboard.press('Escape'); page.wait_for_timeout(200)
    ok('Esc cierra el menú', page.locator('.ctx-menu').count() == 0)

    # 3) Torre de purga con volumen y colores (proyecto multicolor)
    cargar(page, 'Llavero_unas_seguras_bambu_nfcf.3mf', placa='1')
    page.locator('#model-preview').scroll_into_view_if_needed(); page.wait_for_timeout(1200)
    page.wait_for_function("() => window.ImaquinaEditor.towerInfo() && window.ImaquinaEditor.towerInfo().size", timeout=20000)
    tw = page.evaluate("() => { const t = ImaquinaEditor.towerInfo(); return {size: t.size, colors: t.colors, slots: activeSlotList(), alto: ImaquinaEditor.worldBounds()[1][2], ancho: state.layoutSettings?.primeTower?.width} }")
    s = tw['size']
    ok('torre: ancho = prime_tower_width, alto = el objeto más alto, fondo según purga (mín. 20 mm)', abs(s['width'] - tw['ancho']) < 1e-6 and abs(s['height'] - tw['alto']) < .01 and s['depth'] >= 20, torre=tw)
    ok('torre: una franja por cada color que se purgará', len(tw['colors']) == len(tw['slots']) >= 2, torre=tw)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e028_torre.png'))

    # 1) Contraste de piezas oscuras: una pieza negra se ve con detalle (grises, no un bloque del color del fondo)
    page.evaluate("() => { state.form.colors = state.form.colors.map(() => '#000000'); drawPreview() }"); page.wait_for_timeout(700)
    img = imagen(page.locator('#model-preview'))
    grises = [max(px) for px in img.getdata() if abs(px[0] - px[1]) < 14 and abs(px[1] - px[2]) < 14]
    medios = sum(1 for v in grises if 18 <= v <= 40); tonos = len({v for v in grises if 18 <= v <= 40})
    ok('piezas negras: oscuras y sombreadas sobre fondo claro (como Orca)', medios > 500 and tonos >= 8, medios=medios, tonos=tonos)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e028_contraste_negro.png'))
    page.keyboard.press('Control+z')
    page.evaluate("() => { state.form.colors = state.form.colors.map((c, i) => ['#d81b60', '#2196f3', '#ffeb3b', '#4caf50'][i % 4]); drawPreview() }"); page.wait_for_timeout(300)

    # 4) Colores por pieza: aislar pieza/zona, color elegido y vista previa inmediata
    cargar(page, 'Starship.3mf')
    page.wait_for_timeout(800)
    zona = page.evaluate("() => { const p = printableParts().find(p => p.paintZones?.length > 1); return p ? [p.id, p.paintZones[1].slot] : null }")
    page.evaluate("z => selectPiece(z[0], z[1])", zona); page.wait_for_timeout(1200)
    canvas = page.locator('#inspection-canvas')
    aislada = pixeles(imagen(canvas))
    titulo = page.locator('#inspection-title').inner_text()
    page.evaluate("() => { const el = document.querySelector('#edit-color'); el.value = '#00ff00'; el.dispatchEvent(new Event('input', {bubbles: true})) }"); page.wait_for_timeout(500)
    verde = sum(1 for r, g, b2 in imagen(canvas).getdata() if g > 120 and g > r * 1.8 and g > b2 * 1.8)
    page.locator('#piece-inspection').screenshot(path=str(OUT / 'e2e028_zona_aislada.png'))
    ok('032: al elegir una zona el resto queda semitransparente', int(page.evaluate("() => document.querySelector('#inspection-canvas').dataset.ghosts")) > 0 and 'vista aislada' in titulo and not page.evaluate("() => state.inspectAll"), titulo=titulo)
    ok('al cambiar el color se ve de inmediato en el modelo (antes de aplicar)', verde > 300, verde=verde)
    page.locator(f'#inspection-parts .inspect-part button[data-inspect-part="{zona[0]}"]:not([data-inspect-zone])').first.click(); page.wait_for_timeout(1000)
    completo = pixeles(imagen(canvas))
    ok('al pulsar el conjunto de la pieza se ve todo el modelo de nuevo', page.evaluate("() => state.inspectAll && document.querySelector('#inspection-canvas').dataset.ghosts === '0'"), aislada=aislada, completo=completo)
    page.locator('#piece-inspection').screenshot(path=str(OUT / 'e2e028_conjunto.png'))
    page.locator('#close-inspection').click(); page.wait_for_timeout(300)

    err = errores(page)
    ok('consola sin errores (salvo el 404 previo de motion_live.js del Monitor)', not err, errores=err[:5])
    b.close()

(OUT / 'e2e_028.json').write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding='utf8')
print(f"{sum(r['ok'] for r in R)}/{len(R)} OK")
sys.exit(0 if all(r['ok'] for r in R) else 1)
