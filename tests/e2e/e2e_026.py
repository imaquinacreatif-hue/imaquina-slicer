"""Integrado 026: pedidos del usuario tras instalar la 025.
1) AD5X: el Monitor encuentra el G-code del trabajo enviado (copia en creator_slicer_cache con el nombre remoto).
2) La pieza toma el color del slot elegido (también si el 3MF la trae pintada entera) y el laminado lo respeta.
3) Inicio y Centro de operación en una sola sección, sin perder funciones ni duplicarlas.
4) Vista ampliada: la ventana pasa a pantalla completa (sin la X) y el botón para volver está resaltado.
5) Barra de modelado como la referencia (mover, rotar, escalar, apoyar cara, centrar, sobre cama, acomodar,
   duplicar, eliminar, deshacer, rehacer, valores XYZ, deseleccionar) y "Tipo de cama" en el panel derecho.
No se envía nada a ninguna impresora."""
import json, sys, types
import comun
from comun import *
sys.path.insert(0, str(Path(__file__).resolve().parents[2])); sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'monitor_core'))
from e2e_motor import laminar

R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]))


PALETA = """() => { state.palette = {available: true, slots: [
    {slot: 1, color: '#161616', material: 'PETG', selectable: true, present: true}, {slot: 2, color: '#B07010', material: 'PLA', selectable: true, present: true},
    {slot: 3, color: '#F0F0F0', material: 'PLA', selectable: true, present: true}, {slot: 4, color: '#2040E0', material: 'PLA', selectable: true, present: true}]};
    state.palettePrinter = state.selected; applyPhysicalPalette(state.palette); render() }"""
AZUL = """() => { const c = document.querySelector('#model-preview'), d = document.createElement('canvas'); d.width = c.width; d.height = c.height;
    const x = d.getContext('2d'); x.drawImage(c, 0, 0); const im = x.getImageData(0, 0, c.width, c.height).data; let n = 0;
    for (let i = 0; i < im.length; i += 4) if (im[i + 2] > 120 && im[i + 2] > im[i] * 1.6) n++; return n }"""

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1600, 950))
    page.evaluate("() => { window.__expandida = []; window.pywebview = {api: {set_expanded: v => { window.__expandida.push(v); return Promise.resolve({ok: true}) }}} }")
    no_encontrados = []
    page.on('response', lambda r: no_encontrados.append(r.url) if r.status == 404 else None)

    # 3) Inicio unificado
    menu = [m.replace('\n', ' ').strip().split(' ', 1)[1] for m in page.locator('#nav button').all_inner_texts()]
    ok('menú (028): Impresoras es el centro de operación (sin entrada aparte)', menu == ['Laminador', 'Impresoras', 'Cámaras', 'G-code', 'Bobinas', 'Costos', 'Avisos', 'Diagnóstico'], menu=menu)
    page.locator('#nav button[data-monitor-view="dashboard"]').click()
    page.wait_for_function("() => { const f = document.querySelector('.monitor-frame iframe'), d = f && f.contentDocument, el = d && d.getElementById('dashboard-view'); return el && !el.hidden }", timeout=30000)
    info = page.evaluate("""() => ({crumb: document.querySelector('#crumb').textContent, bar: [...document.querySelectorAll('.home-bar button')].map(b => b.dataset.action),
        barVisible: !document.querySelector('.home-bar').hidden, activo: document.querySelector('#nav button.active')?.innerText.trim(), hash: location.hash})""")
    ok('Impresoras muestra el centro de operación del Monitor', info['crumb'] == 'Impresoras' and info['activo'].endswith('Impresoras'), info=info)
    ok('Impresoras solo conserva el catálogo (abrir proyecto y recientes son del Laminador desde 032)', info['barVisible'] and info['bar'] == ['printer-catalog'], info=info)
    dup = page.evaluate("() => { const d = document.querySelector('.monitor-frame iframe').contentDocument; return {slicerMetrics: document.querySelectorAll('#content .metric').length, monitorAdd: !!d.querySelector('[data-home-add]')} }")
    ok('sin duplicados: las métricas y el alta de impresoras son las del Monitor', dup['slicerMetrics'] == 0 and dup['monitorAdd'], dup=dup)
    page.evaluate("() => go('preparar')"); page.wait_for_timeout(600)
    page.locator('#content [data-action="recent-projects"]').first.click(); page.wait_for_timeout(300)
    rec = page.evaluate("() => { const rows = [...document.querySelectorAll('#modal [data-project]')].map(b => state.slicer.projects[b.dataset.project]); return {n: rows.length, unicos: new Set(rows.map(p => p.name + '|' + p.bytes)).size, total: state.slicer.projects.length} }")
    ok('proyectos recientes sin repetidos', rec['n'] == rec['unicos'] and rec['n'] >= 1, rec=rec)
    page.locator('#close-modal').click()
    page.evaluate("() => go('monitor', 'dashboard')"); page.wait_for_timeout(800)
    page.locator('.home-bar [data-action="printer-catalog"]').click(); page.wait_for_timeout(300)
    ok('catálogo de impresoras (Bambu Lab, OpenCreator) sigue disponible', page.locator('#modal [data-add]').count() >= 5)
    page.locator('#close-modal').click()
    page.locator('#nav button[data-monitor-view="cameras"]').click(); page.wait_for_timeout(600)
    ok('la barra del laminador solo aparece en Inicio', page.evaluate("() => document.querySelector('.home-bar').hidden"))
    page.goto(f'{BASE}/slicer/#inicio'); page.wait_for_load_state('networkidle'); page.wait_for_timeout(1500)
    ok('enlace antiguo #inicio abre el Inicio unificado', page.evaluate("() => state.page === 'monitor' && state.monitorView === 'dashboard'"))
    page.evaluate("() => { window.__expandida = []; window.pywebview = {api: {set_expanded: v => { window.__expandida.push(v); return Promise.resolve({ok: true}) }}} }")

    # 4) Vista ampliada del Monitor (G-code/pieza): la ventana se pone a pantalla completa y vuelve
    page.evaluate("""() => { const d = document.querySelector('.monitor-frame iframe').contentDocument; d.body.classList.add('model-expanded-open') }"""); page.wait_for_timeout(300)
    page.evaluate("""() => { const d = document.querySelector('.monitor-frame iframe').contentDocument; d.body.classList.remove('model-expanded-open') }"""); page.wait_for_timeout(300)
    ok('ampliar una vista del Monitor oculta la X (pantalla completa) y al volver se restaura', page.evaluate("() => window.__expandida") == [True, False], llamadas=page.evaluate("() => window.__expandida"))
    css = page.evaluate("() => document.querySelector('.monitor-frame iframe').contentDocument.getElementById('imaquina-embed')?.textContent || ''")
    ok('botón "Volver a la vista original" del Monitor resaltado', '.model-restore' in css and '#e51982' in css)

    # 2) Color de la pieza
    page.evaluate("() => document.querySelector('.monitor-frame iframe').focus()")
    page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(500)
    ok('al pasar de Inicio a Preparar el teclado no queda dentro del Monitor', page.evaluate("() => !document.querySelector('.monitor-frame').contains(document.activeElement)"))
    page.evaluate("() => { state.selected = printers().find(p => /AD5X/.test(p.model || p.name)).id; render() }"); page.wait_for_timeout(800)
    cargar(page, 'Letter_and_Name.3mf', placa='1')
    page.evaluate(PALETA); page.wait_for_timeout(1500)
    pintada = page.evaluate("() => { const p = state.geometry.parts[0]; return {zonas: (p.paintZones || []).map(z => z.slot), caras: p.indices.length / 3} }")
    comun.pestana(page, 'colores'); sel = page.locator('[data-part]').first; sel.select_option('4'); page.wait_for_timeout(800)
    page.locator('#model-preview').scroll_into_view_if_needed()
    page.evaluate("() => { state.selection = null; drawPreview() }"); page.wait_for_timeout(300)
    azul = page.evaluate(AZUL)
    ok('pieza pintada entera con T1: al elegir T4 se ve del color de T4', azul > 3000, pintada=pintada, pixeles=azul, mapeo=page.evaluate("() => [state.form.mapping, state.form.paintMapping]"))
    page.evaluate("() => { state.selection = {part: state.geometry.parts[0].id}; drawPreview() }"); page.wait_for_timeout(300)
    ok('la pieza seleccionada sigue mostrando su color (resaltado suave)', page.evaluate(AZUL) > 3000, pixeles=page.evaluate(AZUL))
    page.evaluate("() => { state.selection = null; drawPreview() }")
    page.locator('#model-preview').screenshot(path=str(OUT / 'e2e026_color_pieza.png'))

    # 5) Tipo de cama en el panel derecho
    ok('Tipo de cama junto al perfil de máquina', page.locator('#bed-type').count() == 1)
    comun.pestana(page, 'impresora'); page.locator('#bed-type').select_option('High Temp Plate'); page.wait_for_timeout(300)
    job, err = laminar(page); jid = job['id'] if job else None
    rep = page.evaluate("id => state.slicer.jobs.find(j => j.id === id)?.report || null", jid) if jid else None
    ok('el laminado imprime la pieza con T4 (slot elegido)', rep and rep.get('activeSlots') == [4], err=err, activos=rep and rep.get('activeSlots'))
    ok('el laminado usa la placa elegida en el panel', rep and rep.get('bedType') == 'High Temp Plate', placa=rep and rep.get('bedType'), temps=rep and rep.get('bedTemps'))

    # 1) Monitor: la copia del paquete Flashforge se reconoce como el archivo activo
    if jid:
        import subprocess
        py = DEV / '.venv-app' / 'Scripts' / 'python.exe'
        res = subprocess.run([str(py), str(Path(__file__).with_name('monitor_copia.py')), jid], capture_output=True, text=True, encoding='utf-8', timeout=300)
        m = json.loads(res.stdout.strip().splitlines()[-1]) if res.returncode == 0 else dict(error=res.stderr[-800:])
        ok('AD5X: el Monitor reconoce la copia enviada (nombre, modelo y capas)', m.get('compatible') == [True] and m.get('mismo_nombre') and m.get('carpeta') == 'creator_slicer_cache', monitor=m)
        ok('AD5X: otra lectura (otras capas u otro modelo) no se confunde con esta copia', m.get('otras_capas') == [False] and m.get('otro_modelo') == [False], monitor=m)
    else:
        ok('AD5X: el Monitor reconoce la copia enviada (nombre, modelo y capas)', False, motivo='sin laminado')

    # 5) Barra de modelado
    try: page.wait_for_function("() => !state.previewLoading && state.view === 'layers'", timeout=60000, polling=250)
    except Exception: pass
    page.wait_for_timeout(500)
    page.locator('[data-action="view-model"]').first.click(); page.wait_for_timeout(800)
    page.wait_for_function("() => document.querySelectorAll('.tool-strip [data-editor-action]').length > 0", timeout=15000)
    page.keyboard.press('Escape')
    acciones = page.evaluate("() => [...document.querySelectorAll('.tool-strip [data-gizmo], .tool-strip [data-editor-action]')].map(b => b.dataset.gizmo || b.dataset.editorAction)")
    ok('barra de modelado con todas las funciones de la referencia', all(a in acciones for a in ['move', 'rotate', 'scale', 'flatten', 'center', 'drop', 'arrange', 'duplicate', 'delete', 'undo', 'redo', 'properties', 'clear']), acciones=acciones)
    k0 = page.evaluate("() => window.ImaquinaEditor.instanceList()[0].key")
    page.evaluate("k => window.ImaquinaEditor.select([k])", k0)  # 058: sin desplegable de piezas; se elige con clic; page.wait_for_timeout(300)
    page.locator('.tool-strip [data-editor-action="properties"]').click(); page.wait_for_timeout(300)
    ok('Valores XYZ abre el panel numérico', page.locator('#object-editor [data-object-field]').count() >= 6)
    n0 = page.evaluate("() => window.ImaquinaEditor.instanceList().length")
    page.locator('.tool-strip [data-editor-action="duplicate"]').click(); page.wait_for_timeout(400)
    n1 = page.evaluate("() => window.ImaquinaEditor.instanceList().length")
    page.locator('.tool-strip [data-editor-action="undo"]').click(); page.wait_for_timeout(400)
    n2 = page.evaluate("() => window.ImaquinaEditor.instanceList().length")
    ok('Duplicar y Deshacer desde la barra', (n0, n1, n2) == (n0, n0 + 1, n0), cuentas=(n0, n1, n2))
    page.evaluate("k => window.ImaquinaEditor.select([k])", k0)  # 058: sin desplegable de piezas; se elige con clic; page.wait_for_timeout(200)
    page.locator('.tool-strip [data-gizmo="rotate"]').click()
    ok('Rotar activa su manipulador', page.evaluate("() => state.gizmo") == 'rotate')
    page.locator('.tool-strip [data-gizmo="move"]').click()
    page.locator('.tool-strip [data-editor-action="clear"]').click(); page.wait_for_timeout(200)
    ok('Deseleccionar quita la selección y cierra el panel', page.evaluate("() => window.ImaquinaEditor.selection().length") == 0 and page.locator('#object-editor').count() == 0)
    caja = page.locator('.tool-strip').bounding_box(); rail = page.locator('.viewport-rail').bounding_box()
    ok('la barra no tapa el panel derecho del visor', caja['x'] + caja['width'] <= rail['x'] + 1, barra=caja, panel=rail)
    page.locator('#model-preview').screenshot(path=str(OUT / 'e2e026_barra.png'))

    # 4) Pantalla completa del modelado
    page.evaluate("() => { window.__expandida = [] }")
    page.locator('[data-action="stage-full"]').click(); page.wait_for_timeout(600)
    boton = page.locator('[data-action="stage-full"]')
    estilo = boton.evaluate("b => ({texto: b.textContent, fondo: getComputedStyle(b).backgroundColor})")
    ok('modelado ampliado: botón "Volver a la vista original" resaltado, sin ✕', 'Volver a la vista original' in estilo['texto'] and '✕' not in estilo['texto'] and estilo['fondo'] in ('rgb(229, 25, 130)', 'rgb(214, 21, 122)'), estilo=estilo)
    page.screenshot(path=str(OUT / 'e2e026_ampliado.png'))
    restaurado = page.evaluate("() => window.__imaquinaRestoreView()"); page.wait_for_timeout(500)
    ok('al ampliar la ventana va a pantalla completa y al volver se restaura', page.evaluate("() => window.__expandida") == [True, False] and not page.evaluate("() => state.stageFull"), llamadas=page.evaluate("() => window.__expandida"), restaurado=restaurado)

    previos = all(u.endswith('/motion_live.js') for u in no_encontrados)
    err = [e for e in errores(page) if not (previos and '404' in e)]
    ok('consola sin errores (salvo el 404 previo de motion_live.js del Monitor)', not err, errores=err[:5], no_encontrados=no_encontrados)
    b.close()

json.dump(R, open(OUT / 'e2e_026.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f"\n{sum(r['ok'] for r in R)}/{len(R)} OK")
sys.exit(0 if all(r['ok'] for r in R) else 1)
